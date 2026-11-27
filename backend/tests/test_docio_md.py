"""docio bước (c): đọc và xuất Markdown, sửa khối cho md/pdf (ADR-007, ca 8)."""

from pathlib import Path

import pytest

from app.docio import (
    DocioError,
    Run,
    apply_blocks,
    parse_inline,
    read,
    read_docx,
    read_md,
    render_inline,
    to_markdown,
    to_tagged,
)
from tests.test_docio_read import sample

KB = Path(__file__).resolve().parents[2] / "data" / "knowledge"


def md(text: str):
    return read_md(text.encode("utf-8"))


def fmt(runs):
    return [(r.text, r.bold, r.italic, r.link) for r in runs]


def err(fn, *a, **kw) -> DocioError:
    with pytest.raises(DocioError) as e:
        fn(*a, **kw)
    return e.value


# ------------------------------------------------------------------ inline


def test_inline_dam_nghieng_ca_hai_va_lien_ket():
    assert fmt(parse_inline("a **đậm** b *nghiêng* c ***cả hai*** d")) == [
        ("a ", False, False, None), ("đậm", True, False, None), (" b ", False, False, None),
        ("nghiêng", False, True, None), (" c ", False, False, None), ("cả hai", True, True, None), (" d", False, False, None)]
    assert fmt(parse_inline("xem [**trang** chủ](https://x.example/a?b=1) nhé")) == [
        ("xem ", False, False, None), ("trang", True, False, "https://x.example/a?b=1"),
        (" chủ", False, False, "https://x.example/a?b=1"), (" nhé", False, False, None)]


def test_inline_nhung_thu_trong_giong_dau_in_dam_nhung_khong_phai():
    cases = {
        "2 * 3 * 4": "2 * 3 * 4",  # dấu sao có khoảng trắng hai bên
        "tên_biến_dài và snake_case": "tên_biến_dài và snake_case",  # gạch dưới giữa chữ
        "chưa đóng **dậm": "chưa đóng **dậm",
        r"thoát \*không đậm\*": "thoát *không đậm*",
        "mã `a*b*c` giữ": "mã `a*b*c` giữ",
        "ảnh ![logo](a.png) ở đây": "ảnh ![logo](a.png) ở đây",  # ảnh giữ nguyên văn
    }
    for src, want in cases.items():
        runs = parse_inline(src)
        assert "".join(r.text for r in runs) == want and not any(r.bold or r.italic for r in runs), src


def test_inline_xuat_roi_doc_lai_ra_dung_cac_run_ke_ca_khoang_trang_va_ky_tu_dac_biet():
    for runs in (
        [Run("a "), Run("b c", bold=True), Run(" d")],
        [Run("a"), Run(" đậm có khoảng trắng ", bold=True), Run("b")],
        [Run("x * y _ z [1] \\ `k`"), Run(" nghiêng", italic=True)],
        [Run("a*b*c và 2*3*4, __init__ và a_b_c")],  # dấu sao dính chữ: không được thành in nghiêng sau khi xuất
        [Run("snake_case và _trước"), Run("liên kết", link="https://x.example"), Run("cả hai", bold=True, italic=True)],
    ):
        back = parse_inline(render_inline(runs))
        assert "".join(r.text for r in back) == "".join(r.text for r in runs)
        assert [(r.bold, r.italic, r.link) for r in back if r.text.strip()] == [
            (r.bold, r.italic, r.link) for r in runs if r.text.strip()], render_inline(runs)


# ------------------------------------------------------------------ khối


DOC = r"""---
doc_id: X-1
---
# Tiêu đề

Dòng một của đoạn
dòng hai cùng đoạn.
Dòng ba\
sau ngắt cứng.

## Điều 1. Một
1. Khoản **một**.
   Nối tiếp khoản một.
2. Khoản hai:
   - gạch lồng
   - gạch nữa
- mục khác

> trích dẫn
> hai dòng

```
mã  giữ
nguyên
```

---

| Cột A | Cột B |
|---|:-:|
| a \\| b | |
| c |
"""


def test_cau_truc_khoi_marker_cap_lop_bang_trich_dan_ma_ke_ngang():
    d = md(DOC)
    kinds = [(b.kind, b.level, b.marker, b.style, b.text) for b in d.blocks]
    assert kinds[:2] == [("heading", 1, "", None, "Tiêu đề"),
                         ("paragraph", None, "", None, "Dòng một của đoạn\ndòng hai cùng đoạn.\nDòng ba\nsau ngắt cứng.")]  # mỗi dòng giữ nguyên
    assert kinds[2] == ("heading", 2, "", None, "Điều 1. Một")
    assert kinds[3] == ("list_item", 1, "1.", None, "Khoản một.\nNối tiếp khoản một.")  # marker tách khỏi text
    assert kinds[4] == ("list_item", 1, "2.", None, "Khoản hai:")
    assert kinds[5][:3] == ("list_item", 2, "-") and kinds[6][1] == 2  # lồng theo thụt lề
    assert kinds[7][:3] == ("list_item", 1, "-")
    assert kinds[8] == ("paragraph", None, "", "quote", "trích dẫn\nhai dòng")
    assert kinds[9] == ("paragraph", None, "", "code", "mã  giữ\nnguyên")
    assert kinds[10][3] == "hr" and kinds[10][4] == ""
    assert [b.loc for b in d.blocks] == [f"md:{i}" for i in range(len(d.blocks))]
    assert d.report.notes == ["Đã bỏ phần frontmatter (siêu dữ liệu YAML) ở đầu tệp."]


def test_bang_o_trong_hang_thieu_o_thoat_gach_dung():
    t = md(DOC).blocks[-1]
    assert t.kind == "table" and t.loc == "md:11"
    assert [len(r) for r in t.rows] == [2, 2, 2]  # hàng thiếu ô được bù cho đủ cột
    assert [[c[0].text if c else "" for c in r] for r in t.rows] == [["Cột A", "Cột B"], ["a | b", ""], ["c", ""]]
    assert t.rows[1][0][0].loc == "md:11/r1/c0:0"
    assert [b.text for b in md(DOC).blocks[-1].walk()] == ["Cột A", "Cột B", "a | b", "c"]


def test_crlf_bom_va_find_theo_loc():
    d = read_md("﻿# A\r\n\r\nB\r\n".encode())
    assert [(b.kind, b.text) for b in d.blocks] == [("heading", "A"), ("paragraph", "B")]
    assert d.find("md:1").text == "B"
    assert err(d.find, "md:9").code == "bad_loc"


def test_anh_duoc_bao_va_giu_nguyen_van():
    d = md("Có ![sơ đồ](so-do.png) ở đây.")
    assert d.blocks[0].text == "Có ![sơ đồ](so-do.png) ở đây."
    assert [(f.code, f.count) for f in d.report.unsupported] == [("image", 1)]


def test_tep_khong_hop_le_bi_tu_choi():
    assert err(read_md, b"").code == "empty"
    assert err(read_md, b"abc\x00def").code == "corrupt"
    assert err(read_md, "Tiếng Việt".encode("utf-16")).code == "corrupt"
    assert err(read_md, b"x" * 100, max_bytes=10).code == "too_large"
    assert err(read_md, ("a\n\n" * 50).encode(), max_blocks=10).code == "too_many_blocks"


# ------------------------------------------------------------------ vòng đi-về


def sig(d):
    return [(b.kind, b.level, b.text, b.marker, b.style, fmt(b.runs),
             b.rows and [[[x.text for x in c] for c in r] for r in b.rows]) for b in d.blocks]


@pytest.mark.skipif(not KB.exists(), reason="không có kho data/knowledge")
@pytest.mark.parametrize("path", sorted(KB.glob("*.md")) if KB.exists() else [], ids=lambda p: p.name[:12])
def test_doc_xuat_doc_lai_ra_dung_cac_khoi_tren_kho_that(path):
    d = read_md(path.read_bytes())
    again = read_md(to_markdown(d).encode())
    assert sig(again) == sig(d)
    assert len(d.blocks) > 5


def test_xuat_markdown_dung_dinh_dang():
    out = to_markdown(md(DOC))
    assert out.startswith("# Tiêu đề\n\nDòng một của đoạn\ndòng hai cùng đoạn.\nDòng ba\nsau ngắt cứng.\n\n## Điều 1. Một\n\n")
    assert "1. Khoản **một**.\n   Nối tiếp khoản một.\n2. Khoản hai:\n  - gạch lồng\n  - gạch nữa\n- mục khác\n" in out  # danh sách liền nhau
    assert "\n\n---\n\n| Cột A | Cột B |\n|---|---|\n| a \\| b |  |\n| c |  |\n" in out
    assert "```\nmã  giữ\nnguyên\n```" in out and out.endswith("\n") and not out.endswith("\n\n")


def test_docx_sang_md_giu_heading_dam_lien_ket_bang_va_bo_gach_chan():
    out = to_markdown(read_docx(sample()))
    assert "# QUY CHẾ NGHỈ PHÉP\n\n## Điều 3. Số ngày nghỉ phép năm\n\n" in out
    assert "được nghỉ **14 ngày** phép năm, xem *Điều 4*" in out
    assert "- Mục gạch đầu dòng" in out
    assert "Liên hệ: [hr@cty-a.example](https://cty-a.example/hr)" in out  # gạch chân của liên kết mất, liên kết giữ
    assert "| 5 năm | 15 ngày thêm | ghi chú<br>bảng lồng |" in out  # bảng lồng làm phẳng thành chữ, cùng ô
    assert "| Thâm niên<br>Số ngày |  |  |" in out  # ô gộp: hai đoạn trong một ô
    assert "CÔNG TY A" not in out  # header không được xuất


def test_doan_bat_dau_bang_dau_hieu_markdown_duoc_thoat_de_khong_thanh_heading():
    d = read_docx(sample())
    d.blocks[2].runs[:] = [Run("# không phải heading")]
    assert to_markdown([d.blocks[2]]).startswith("\\# không phải heading")


# ------------------------------------------------------------------ sửa khối (dịch md)


def test_apply_blocks_doi_chu_giu_dam_marker_va_khong_sua_ban_goc():
    d = md("## Điều 3\n\n1. Được nghỉ **14 ngày** phép năm, xem *Điều 4*.\n\n| A | B |\n|---|---|\n| x | **y** |\n")
    item = d.blocks[1]
    assert to_tagged(item.runs) == "Được nghỉ <r2>14 ngày</r2> phép năm, xem <r4>Điều 4</r4>."
    out = apply_blocks(d, {
        "md:0": "Article 3", item.loc: "Entitled to <r2>14 days</r2> of leave, see <r4>Article 4</r4>.",
        "md:2/r1/c1:0": "z"})
    text = to_markdown(out)
    assert "## Article 3" in text and "1. Entitled to **14 days** of leave, see *Article 4*." in text
    assert "| x | **z** |" in text  # ô bảng: đoạn một run đậm vẫn đậm
    assert to_markdown(d).count("Điều 3") == 1 and d.blocks[0].text == "Điều 3"  # bản gốc không bị đổi


def test_apply_blocks_loi_thi_khong_doi_gi_va_bao_dung_vi_tri():
    d = md("# A\n\nMột **hai** ba\n\n---\n\n| A |\n|---|\n| x |\n")
    assert err(apply_blocks, d, {"md:0": "ok", "md:1": "không thẻ"}).code == "bad_tags"
    assert err(apply_blocks, d, {"md:0": "ok", "md:1": "không thẻ"}).message.startswith("md:1:")
    assert err(apply_blocks, d, {"md:2": "x"}).code == "empty_paragraph"  # kẻ ngang
    assert err(apply_blocks, d, {"md:3": "x"}).code == "not_paragraph"
    assert err(apply_blocks, d, {"md:99": "x"}).code == "bad_loc"
    assert d.blocks[0].text == "A"


def test_read_chon_bo_doc_theo_noi_dung_va_duoi():
    assert read(b"# A\n", "ghi-chu.md").source == "md"
    assert read(b"plain text", "a.TXT").blocks[0].text == "plain text"
    assert read(sample(), "x.docx").source == "docx"
    assert read(sample(), "dat-sai-duoi.md.docx").source == "docx"
    assert err(read, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64, "cu.doc").code == "unsupported_format"
