"""Xuất "Bảng so sánh sửa đổi" ra docx (docs/09 mục 5, bước 7): việc pháp chế, HCNS vẫn làm tay.

Nhận dict kết quả của service (cùng dạng API trả), không biết DB. Mỗi thay đổi một hàng: Mục | Bản cũ | Bản mới |
Mức độ và giải thích. Chỗ bị bỏ gạch ngang màu đỏ, chỗ thêm in đậm màu xanh. Mục chỉ đổi số hoặc vị trí liệt kê riêng,
mục giữ nguyên chỉ đếm.
"""

from io import BytesIO

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

RED, GREEN, GREY = RGBColor(0xB4, 0x23, 0x18), RGBColor(0x0B, 0x6B, 0x3A), RGBColor(0x66, 0x66, 0x66)
LOAI = {"sua": "Sửa", "them": "Thêm mới", "bo": "Bỏ", "di_chuyen": "Đổi số/vị trí", "giu_nguyen": "Giữ nguyên"}
MUC = {"cao": "Cao", "trung_binh": "Trung bình", "thap": "Thấp"}
FONT = "Times New Roman"


def _date(s: str | None) -> str:
    return f"{s[8:10]}/{s[5:7]}/{s[:4]}" if s else "—"


def _run(p, text: str, *, bold=False, italic=False, color=None, strike=False, size=None):
    r = p.add_run(text)
    r.bold, r.italic, r.font.strike = bold, italic, strike
    if color is not None:
        r.font.color.rgb = color
    if size:
        r.font.size = Pt(size)
    return r


def _cell_lines(cell, lines: list[dict], side: str) -> None:
    """side = "truoc" (bản cũ) hoặc "sau" (bản mới). Dòng không đổi được in nhạt để thấy ngữ cảnh."""
    first = True
    for ln in lines:
        text = ln[side]
        if not text and not (ln["kieu"] == "sua" and ln["segments"]):
            continue
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(3)
        if ln["kieu"] == "sua":
            for s in ln["segments"]:
                if s["op"] == "equal":
                    _run(p, s["text"])
                elif s["op"] == "delete" and side == "truoc":
                    _run(p, s["text"], color=RED, strike=True)
                elif s["op"] == "insert" and side == "sau":
                    _run(p, s["text"], bold=True, color=GREEN)
        elif ln["kieu"] in ("bo", "them"):
            _run(p, text, color=RED if ln["kieu"] == "bo" else GREEN, bold=ln["kieu"] == "them",
                 strike=ln["kieu"] == "bo")
        else:
            _run(p, text, color=GREY)
    if first:
        _run(cell.paragraphs[0], "—", color=GREY)


def _set_font(doc: Document) -> None:
    st = doc.styles["Normal"]
    st.font.name, st.font.size = FONT, Pt(11)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)


def build_docx(result: dict, generated_at: str) -> bytes:
    doc = Document()
    _set_font(doc)
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Cm(1.8))

    left, right = result["left"], result["right"]
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(h, "BẢNG SO SÁNH SỬA ĐỔI", bold=True, size=16)
    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(sub, right["title"], italic=True)

    info = doc.add_table(rows=3, cols=3)
    info.style = "Table Grid"
    for j, t in enumerate(("", "Bản cũ (bên trái)", "Bản mới (bên phải)")):
        _run(info.cell(0, j).paragraphs[0], t, bold=True)
    rows = (("Mã và số hiệu", lambda v: f"Tệp tải lên: {v['title']}" if v.get("upload")
             else f"{v['doc_id']} · {v['so_hieu'] or 'chưa có số hiệu'}"),
            ("Hiệu lực", lambda v: "—" if v.get("upload") else
             f"từ {_date(v['effective_from'])} đến {_date(v['effective_to']) if v['effective_to'] else 'nay'}"))
    for i, (name, fn) in enumerate(rows, 1):
        _run(info.cell(i, 0).paragraphs[0], name, bold=True)
        _run(info.cell(i, 1).paragraphs[0], fn(left))
        _run(info.cell(i, 2).paragraphs[0], fn(right))

    c = result["counts"]
    doc.add_paragraph()
    _run(doc.add_paragraph(), f"Tổng hợp: {c['sua']} mục sửa, {c['them']} mục thêm mới, {c['bo']} mục bỏ, "
         f"{c['di_chuyen']} mục chỉ đổi số hoặc vị trí, {c['giu_nguyen']} mục giữ nguyên.", bold=True)

    changed = [x for x in result["changes"] if x["loai"] in ("sua", "them", "bo")]
    if changed:
        t = doc.add_table(rows=1, cols=5)
        t.style = "Table Grid"
        widths = (Cm(1.0), Cm(4.5), Cm(8.0), Cm(8.0), Cm(5.2))
        for j, name in enumerate(("STT", "Mục", "Bản cũ", "Bản mới", "Mức độ và giải thích")):
            _run(t.rows[0].cells[j].paragraphs[0], name, bold=True)
        for n, ch in enumerate(changed, 1):
            row = t.add_row().cells
            _run(row[0].paragraphs[0], str(n))
            p = row[1].paragraphs[0]
            _run(p, ch["label"], bold=True)
            _run(p, f"\n{LOAI[ch['loai']]}" + (f" (trước là {ch['label_trai']})" if ch["doi_so"] and ch["label_trai"] else ""),
                 italic=True, color=GREY)
            _cell_lines(row[2], ch["lines"], "truoc")
            _cell_lines(row[3], ch["lines"], "sau")
            p = row[4].paragraphs[0]
            _run(p, MUC[ch["muc_do"]], bold=True)
            for why in ch["ly_do_muc_do"]:
                _run(doc_p(row[4]), why, size=9, color=GREY)
            e = ch["giai_thich"]
            if e:
                _run(doc_p(row[4]), e["tom_tat"])
                if e["vi_sao_quan_trong"]:
                    _run(doc_p(row[4]), e["vi_sao_quan_trong"], italic=True)
                if e["doi_tuong_anh_huong"]:
                    _run(doc_p(row[4]), "Ảnh hưởng: " + "; ".join(e["doi_tuong_anh_huong"]), size=9)
        for r in t.rows:
            for w, cell in zip(widths, r.cells, strict=True):
                cell.width = w

    moved = [x for x in result["changes"] if x["loai"] == "di_chuyen"]
    if moved:
        doc.add_paragraph()
        _run(doc.add_paragraph(), "Mục nội dung không đổi, chỉ đổi số Điều hoặc vị trí:", bold=True)
        for m in moved:
            _run(doc.add_paragraph(style="List Bullet"), f"{m['label_trai']} → {m['label_phai']}")

    if result.get("review_reasons"):
        doc.add_paragraph()
        _run(doc.add_paragraph(), "Cần kiểm tra lại:", bold=True)
        for r in result["review_reasons"]:
            _run(doc.add_paragraph(style="List Bullet"), r)

    doc.add_paragraph()
    _run(doc.add_paragraph(),
         f"Bảng này do hệ thống tạo ngày {generated_at}. Phần tìm chỗ khác nhau do chương trình so từng từ; "
         "lời giải thích (nếu có) do model AI viết và chưa được ai duyệt. Cần người có thẩm quyền đối chiếu "
         "với văn bản gốc trước khi sử dụng.", italic=True, size=9, color=GREY)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def doc_p(cell):
    """Thêm một đoạn mới vào ô và trả về đoạn đó."""
    return cell.add_paragraph()
