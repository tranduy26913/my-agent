"""docio bước (d): khối -> Điều, dùng chung `Unit` với văn bản trong kho (ADR-007 mục 8, ca 10 và 11)."""

import re
from pathlib import Path

import pymupdf
import pytest
from docx import Document as PyDocument

from app.compare import diff
from app.compare.structure import parse_units
from app.docio import Run, read_docx, read_md, read_pdf
from app.docio.structure import parse_blocks
from app.rag.chunking import chunk_markdown
from app.rag.kb_service import _strip_frontmatter
from tests.test_docio_read import sample, save

KB = Path(__file__).resolve().parents[2] / "data" / "knowledge"
FILES = sorted(KB.glob("*.md")) if KB.exists() else []
BOLD_LINE = re.compile(r"^\*\*[^*].*\*\*[ \t]*$", re.MULTILINE)
ARIAL = Path("C:/Windows/Fonts/arial.ttf")


def sig(units):
    return [(u.key, u.label, u.so, u.title, u.path, u.text) for u in units]


def chunk_units(raw: bytes):
    chunks = chunk_markdown(_strip_frontmatter(raw.decode("utf-8")).strip())
    return parse_units([(c.section, c.content) for c in chunks])


def docx_from_md(raw: bytes, *, typed: bool = False) -> bytes:
    """docx dựng từ khối md. `typed`: Điều/Chương là đoạn in đậm gõ tay (không dùng style Heading), như tệp Word hành chính
    thường gặp. Danh sách và trích dẫn gõ tay ký hiệu ("1. ", "> ") vì docx không có marker."""
    out = PyDocument()

    def fill(p, runs):
        for r in runs:
            x = p.add_run(r.text)
            x.bold, x.italic = r.bold or None, r.italic or None

    for b in read_md(raw).blocks:
        if b.kind == "heading":
            if typed and re.match(r"^(Điều|Chương)\s", b.text):
                fill(out.add_paragraph(), [Run(b.text, bold=True)])
            else:
                out.add_heading(b.text, b.level)
        elif b.kind == "list_item":
            fill(out.add_paragraph(b.marker + " "), b.runs)
        elif b.kind == "table":
            t = out.add_table(rows=len(b.rows), cols=len(b.rows[0]))
            for i, row in enumerate(b.rows):
                for j, cell in enumerate(row):
                    t.cell(i, j).text = " ".join(x.text for x in cell)
        elif b.style == "hr":
            continue
        else:
            fill(out.add_paragraph("> " if b.style == "quote" else ""), b.runs)
    return save(out)


# ------------------------------------------------------------------ khối md = chunk của kho


@pytest.mark.skipif(not FILES, reason="không có kho data/knowledge")
@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name[:12])
def test_khoi_md_cho_dung_cac_don_vi_nhu_chunk_cua_kho(path):
    raw = path.read_bytes()
    assert sig(parse_blocks(read_md(raw))) == sig(chunk_units(raw))  # kể cả marker "1." ghép lại, bảng, trích dẫn


# ------------------------------------------------------------------ ca 10: docx dựng từ cùng văn bản


@pytest.mark.skipif(not FILES, reason="không có kho data/knowledge")
@pytest.mark.parametrize("typed", [False, True], ids=["heading-style", "dieu-in-dam-go-tay"])
@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name[:12])
def test_docx_cho_dung_cac_don_vi_nhu_chunk_tru_dong_in_dam_toan_dong(path, typed):
    """docx và md khác nhau ở MỘT chỗ có chủ ý: dòng in đậm trọn vẹn là heading trong Markdown của kho (FAQ `**H1. ...**`)
    nhưng chỉ là nhấn mạnh trong Word. Tài liệu không có dòng đó phải khớp chunk; tài liệu có thì phải khớp đường md
    đã tắt quy tắc ấy (nên docx và md không lệch nhau ở bất kỳ chỗ nào khác)."""
    raw = path.read_bytes()
    units = parse_blocks(read_docx(docx_from_md(raw, typed=typed)))
    if BOLD_LINE.search(raw.decode("utf-8")):
        assert sig(units) == sig(parse_blocks(read_md(raw), bold_headings=False))
    else:
        assert sig(units) == sig(chunk_units(raw))


def read_units(name: str, typed: bool = False):
    return parse_blocks(read_docx(docx_from_md((KB / name).read_bytes(), typed=typed)))


@pytest.mark.skipif(not FILES, reason="không có kho data/knowledge")
def test_so_sanh_qc002_qc003_tu_docx_cho_cung_ket_qua_nhu_tu_kho():
    n2, n3 = "CTA-QC-002-quy-che-nghi-phep-2024.md", "CTA-QC-003-quy-che-nghi-phep-2026.md"
    from_kho = diff.compare_units(chunk_units((KB / n2).read_bytes()), chunk_units((KB / n3).read_bytes()))
    from_docx = diff.compare_units(read_units(n2, typed=True), read_units(n3, typed=True))
    cross = diff.compare_units(chunk_units((KB / n2).read_bytes()), read_units(n3, typed=True))  # bản trong kho vs bản upload
    expect = {"them": 4, "bo": 0, "sua": 7, "di_chuyen": 0, "giu_nguyen": 0}
    for ch in (from_kho, from_docx, cross):
        assert diff.counts(ch) == expect
        assert {n for c in ch for n in c.so_thay_doi} >= {("12 ngày", "14 ngày"), ("15 ngày", "30 ngày"), ("31/3", "30/6")}
    assert [(c.loai, c.label) for c in from_docx] == [(c.loai, c.label) for c in from_kho] == [
        (c.loai, c.label) for c in cross]


# ------------------------------------------------------------------ ca 11: Điều gõ tay


def manual_doc() -> bytes:
    d = PyDocument()
    d.add_paragraph("QUY CHẾ MẪU")
    d.add_paragraph().add_run("Chương II. NGHỈ PHÉP").bold = True
    d.add_paragraph().add_run("Điều 3. Số ngày nghỉ phép").bold = True
    d.add_paragraph("1. Người lao động được nghỉ 14 ngày.")
    d.add_paragraph("Theo Điều 4 của Quy chế này, phép tồn được chuyển sang năm sau.")  # câu tham chiếu, không phải tiêu đề
    d.add_paragraph("Điều 4 quy định thời hạn dùng phép tồn.")  # bắt đầu bằng "Điều 4" nhưng không có dấu sau số
    d.add_paragraph("Lưu ý quan trọng").add_run().bold = True
    d.add_paragraph().add_run("Phần in đậm chỉ để nhấn mạnh").bold = True  # không được tách mục trong Word
    d.add_paragraph("Điều 5. " + "một dòng dài " * 20)  # quá dài để là tiêu đề
    d.add_paragraph("Mục danh sách bắt đầu bằng Điều", style="List Number")
    d.add_paragraph().add_run("Điều 6. Thủ tục").bold = True
    d.add_paragraph("Nộp đơn trước 05 ngày.")
    return save(d)


def test_dieu_in_dam_gotay_duoc_nhan_nhung_cau_tham_chieu_va_dong_dai_thi_khong():
    us = parse_blocks(read_docx(manual_doc()))
    assert [(u.key, u.label) for u in us] == [
        ("mo-dau", "Phần mở đầu"), ("dieu:3", "Điều 3. Số ngày nghỉ phép"), ("dieu:6", "Điều 6. Thủ tục")]
    assert us[1].path == "Chương II. NGHỈ PHÉP > Điều 3. Số ngày nghỉ phép"  # Chương gõ tay vào đường dẫn
    body = us[1].text.splitlines()
    assert body[0] == "1. Người lao động được nghỉ 14 ngày."
    assert "Theo Điều 4 của Quy chế này, phép tồn được chuyển sang năm sau." in body
    assert "Điều 4 quy định thời hạn dùng phép tồn." in body
    assert "Phần in đậm chỉ để nhấn mạnh" in body  # in đậm trong Word không tách mục
    assert any(x.startswith("Điều 5. một dòng dài") for x in body)  # dòng dài không phải tiêu đề
    assert "Mục danh sách bắt đầu bằng Điều" in body and us[2].text == "Nộp đơn trước 05 ngày."


def test_dong_in_dam_chi_tach_muc_khi_nguon_la_markdown_hoac_duoc_bat():
    md = b"# T\n\n**Phan A**\nnoi dung a\n\n**Phan B**\nnoi dung b\n"
    assert [(u.key, u.text) for u in parse_blocks(read_md(md))] == [
        ("muc:phan a", "noi dung a"), ("muc:phan b", "noi dung b")]
    assert [u.key for u in parse_blocks(read_md(md), bold_headings=False)] == ["mo-dau"]
    d = PyDocument()
    d.add_paragraph().add_run("Phan A").bold = True
    d.add_paragraph("noi dung a")
    doc = read_docx(save(d))
    assert [u.key for u in parse_blocks(doc)] == ["mo-dau"]
    assert [u.key for u in parse_blocks(doc, bold_headings=True)] == ["muc:phan a"]


def test_header_khong_vao_don_vi_con_chu_trong_bang_thi_co():
    us = parse_blocks(read_docx(sample()))
    assert [u.key for u in us] == ["dieu:3"]  # tiêu đề cấp 1 không có chữ riêng nên không có phần mở đầu
    assert all("CÔNG TY A" not in u.text for u in us)  # header/footer không phải nội dung để so sánh
    table = next(u for u in us if "15 ngày thêm" in u.text)  # chữ trong bảng vào đơn vị, theo dạng dòng `| a | b |`
    assert "| 5 năm | 15 ngày thêm |" in table.text and "|---|" in table.text


def test_khong_co_noi_dung_thi_khong_co_don_vi():
    assert parse_blocks([]) == []
    assert parse_blocks(read_md(b"# Chi co tieu de\n")) == []


# ------------------------------------------------------------------ pdf


@pytest.mark.skipif(not ARIAL.exists(), reason="cần font có dấu tiếng Việt")
def test_pdf_cung_tach_duoc_dieu():
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for text in ("QUY CHẾ MẪU", "Điều 1. Phạm vi áp dụng", "Quy chế này áp dụng cho mọi người lao động của công ty.",
                 "Điều 2. Nghỉ phép", "Người lao động được nghỉ 14 ngày phép năm hưởng nguyên lương."):
        page.insert_text((72, y), text, fontsize=11, fontname="arial", fontfile=str(ARIAL))
        y += 30
    us = parse_blocks(read_pdf(doc.tobytes()))
    assert [(u.key, u.text) for u in us] == [
        ("mo-dau", "QUY CHẾ MẪU"), ("dieu:1", "Quy chế này áp dụng cho mọi người lao động của công ty."),
        ("dieu:2", "Người lao động được nghỉ 14 ngày phép năm hưởng nguyên lương.")]

