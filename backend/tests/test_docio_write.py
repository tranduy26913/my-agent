"""docio bước (b): ghi chữ ngược vào docx gốc, thẻ giữ chỗ định dạng, sao chép định dạng run (ADR-007, ca 5 đến 7)."""

import io
import zipfile

import docx
import pytest
from docx import Document as PyDocument
from docx.oxml import parse_xml
from docx.shared import Pt, RGBColor
from lxml import etree

from app.docio import (
    DocioError,
    Run,
    apply,
    find_paragraph,
    from_tagged,
    read_docx,
    to_tagged,
    unsafe_paragraphs,
)
from app.docio.read import W as WNS
from tests.test_docio_read import MB, R_NS, W, add_parts, sample, save  # noqa: F401


def blocks(data: bytes):
    return list(read_docx(data).walk(header_footer=True))


def loc_of(data: bytes, text: str) -> str:
    return next(b.loc for b in blocks(data) if b.text == text)


def c14n(el) -> bytes:
    return etree.tostring(el, method="c14n")


def run_of(data: bytes, loc: str):
    return find_paragraph(docx.Document(io.BytesIO(data)), loc)


def err(fn, *a, **kw) -> DocioError:
    with pytest.raises(DocioError) as e:
        fn(*a, **kw)
    return e.value


# ------------------------------------------------------------------ ca 5: ghi tại chỗ, phần còn lại không đổi


def test_sua_doan_trong_than_bang_o_long_header_footer_va_gioi_nguyen_cau_truc():
    data = sample()
    edits = {
        loc_of(data, "Điều 3. Số ngày nghỉ phép năm"): "Article 3. Annual leave",
        loc_of(data, "15 ngày thêm"): "15 extra days",
        loc_of(data, "bảng lồng"): "nested table",
        loc_of(data, "CÔNG TY A"): "COMPANY A",
        loc_of(data, "Trang cuối"): "Last page",
    }
    out = apply(data, edits)
    before, after = blocks(data), blocks(out)
    assert [(b.kind, b.level, b.style, b.loc) for b in before] == [(b.kind, b.level, b.style, b.loc) for b in after]
    changed = {b.loc: b.text for b in after if b.loc in edits}
    assert changed == edits
    for b, a in zip(before, after, strict=True):  # đoạn không đụng tới: chữ và run y hệt (kể cả hyperlink)
        if b.loc not in edits:
            assert (b.text, b.runs) == (a.text, a.runs), b.loc
    link = next(b for b in after if b.text.startswith("Liên hệ")).runs[-1]
    assert link.link == "https://cty-a.example/hr" and link.underline


def test_phan_khong_dung_toi_giong_het_ve_xml():
    data = sample()
    out = apply(data, {loc_of(data, "Đoạn sau bảng"): "Paragraph after table"})
    with zipfile.ZipFile(io.BytesIO(data)) as a, zipfile.ZipFile(io.BytesIO(out)) as b:
        assert sorted(a.namelist()) == sorted(b.namelist())
        for name in a.namelist():
            if name == "word/document.xml":
                continue
            x, y = a.read(name), b.read(name)
            same = c14n(etree.fromstring(x)) == c14n(etree.fromstring(y)) if name.endswith((".xml", ".rels")) else x == y
            assert same, name
    pa, pb = docx.Document(io.BytesIO(data)), docx.Document(io.BytesIO(out))
    xa, xb = list(pa.element.body.iter(f"{{{WNS}}}p")), list(pb.element.body.iter(f"{{{WNS}}}p"))
    assert len(xa) == len(xb) > 10
    diff = [i for i, (p, q) in enumerate(zip(xa, xb, strict=True)) if c14n(p) != c14n(q)]
    assert len(diff) == 1 and "Paragraph after table" in "".join(xb[diff[0]].itertext())  # đúng một đoạn khác


def test_mot_chinh_sua_loi_thi_khong_tra_ve_gi_va_bao_dung_vi_tri():
    data = sample()
    good, bad = loc_of(data, "Đoạn sau bảng"), loc_of(data, "Điều 3. Số ngày nghỉ phép năm")
    e = err(apply, data, {good: "ok", "body:999": "x"})
    assert e.code == "bad_loc" and "body:999" in e.message
    para = loc_of(data, "Người lao động đủ 12 tháng được nghỉ 14 ngày phép năm, xem Điều 4")
    e = err(apply, data, {good: "ok", para: "không có thẻ nào"})
    assert e.code == "bad_tags" and e.message.startswith(f"{para}:")
    assert bad  # nội dung `data` không đổi (apply không sửa đầu vào)
    assert blocks(data)[0].text == "QUY CHẾ NGHỈ PHÉP"


def test_chi_sua_duoc_doan_khong_phai_bang_hay_doan_rong():
    data = sample()
    assert err(apply, data, {"body:6": "x"}).code == "not_paragraph"  # body:6 là bảng
    assert err(apply, data, {"body:3": "x"}).code == "empty_paragraph"  # đoạn rỗng giữa văn bản
    assert err(apply, b"PK\x03\x04bom", {"body:0": "x"}).code in {"corrupt", "zip_bomb"}
    big = zipfile.ZipFile(io.BytesIO(), "w")
    big.close()
    assert err(apply, sample(), {"body:0": "x"}, max_bytes=100).code == "too_large"  # dùng cùng bộ kiểm tệp với read


def test_ky_tu_xml_khong_hop_le_bi_bo_va_xuong_dong_tab_thanh_br_tab():
    data = sample()
    loc = loc_of(data, "Đoạn sau bảng")
    out = apply(data, {loc: "a\x00b\tc\nd"})
    p = run_of(out, loc)
    assert p.text == "ab\tc\nd"
    assert p._p.xpath(".//w:tab") and p._p.xpath(".//w:br")


# ------------------------------------------------------------------ ca 6: thẻ giữ chỗ


MIXED = [Run("Người lao động được nghỉ "), Run("14 ngày", bold=True), Run(" phép năm, xem "),
         Run("Điều 4", italic=True), Run(" và "), Run("liên kết", underline=True, link="https://x.example")]


def test_to_tagged_chi_gan_the_cho_run_khac_run_thuong():
    assert to_tagged(MIXED) == ("Người lao động được nghỉ <r2>14 ngày</r2> phép năm, xem <r4>Điều 4</r4> và "
                                "<r6>liên kết</r6>")
    assert to_tagged([Run("chỉ một run", bold=True)]) == "chỉ một run"  # đoạn một run: không thẻ
    assert to_tagged([Run("a", bold=True), Run("b", italic=True)]) == "<r1>a</r1><r2>b</r2>"  # không có run thường: thẻ hết


def test_vong_di_ve_to_tagged_from_tagged():
    segs = from_tagged(to_tagged(MIXED), MIXED)
    assert "".join(s.text for s in segs) == "".join(r.text for r in MIXED)
    assert [(s.text, s.ref) for s in segs if s.ref is not None] == [("14 ngày", 1), ("Điều 4", 3), ("liên kết", 5)]
    raw = [Run("a < b & c > d &amp; &lt;r1&gt;")]
    assert from_tagged(to_tagged(raw), raw)[0].text == raw[0].text  # thoát/bỏ thoát đối xứng
    assert from_tagged("x & y < z", [Run("q")])[0].text == "x & y < z"  # "&" và "<" trần của model được giữ


def test_doi_thu_tu_the_duoc_phep_nhung_the_sai_thi_bao_loi_ro_rang():
    segs = from_tagged("<r4>Article 4</r4> and <r2>14 days</r2>", MIXED[:4])
    assert [s.ref for s in segs if s.ref is not None] == [3, 1]
    cases = {
        "Chữ <r2>14 ngày phép năm": "không được đóng",
        "<r2>a</r2> <r4>b</r4> <r9>c</r9>": "không có trong đoạn gốc",
        "<r2>a</r2> <r2>b</r2> <r4>c</r4>": "nhiều hơn một lần",
        "<r2>a <r4>b</r4></r2>": "không được lồng nhau",
        "<r2>a</r2>": "Thiếu thẻ <r4>",
        "a</r2> <r2>b</r2> <r4>c</r4>": "không khớp thẻ mở",
        "<r2>a</r4> <r4>b</r4>": "chưa đóng",
        "không thẻ": "Thiếu thẻ <r2>, <r4>",
    }
    for text, msg in cases.items():
        e = err(from_tagged, text, MIXED[:4])
        assert e.code == "bad_tags" and msg in e.message, (text, e.message)
    assert err(from_tagged, "<r1>x</r1>", [Run("một run")]).code == "bad_tags"


def test_ghi_nguyen_tat_ca_doan_bang_chinh_chu_cua_no_khong_lam_doi_gi():
    """Vòng đi-về đầy đủ qua tệp thật: to_tagged -> apply -> đọc lại = như cũ, kể cả hyperlink và định dạng."""
    data = sample()
    para = [b for b in blocks(data) if b.runs]
    out = apply(data, {b.loc: to_tagged(b.runs) for b in para})
    after = {b.loc: b for b in blocks(out)}
    assert len(after) == len(blocks(data))
    for b in para:
        assert (after[b.loc].text, after[b.loc].runs, after[b.loc].style) == (b.text, b.runs, b.style), b.loc
    d = docx.Document(io.BytesIO(out))
    assert len(d.element.body.xpath(".//w:hyperlink")) == 1


def test_dich_co_doi_thu_tu_va_giu_lien_ket_dung_url():
    data = sample()
    b = next(b for b in blocks(data) if b.text.startswith("Liên hệ"))
    assert to_tagged(b.runs) == "Liên hệ: <r2>hr@cty-a.example</r2>"
    out = apply(data, {b.loc: "<r2>hr@cty-a.example</r2> is our contact"})
    again = next(x for x in blocks(out) if x.text.endswith("is our contact"))
    assert again.runs[0].link == "https://cty-a.example/hr" and again.runs[0].underline
    assert again.runs[1].link is None and not again.runs[1].underline


def test_chu_ngoai_the_khi_khong_co_run_thuong_khong_mang_dam_nghieng_cua_run_dau():
    d = PyDocument()
    p = d.add_paragraph()
    p.add_run("A").bold = True
    p.add_run("B").italic = True
    data = save(d)
    loc = blocks(data)[0].loc
    out = apply(data, {loc: "X <r1>A</r1><r2>B</r2>"})
    r = run_of(out, loc).runs
    assert [(x.text, x.bold, x.italic) for x in r] == [("X ", None, None), ("A", True, None), ("B", None, True)]


# ------------------------------------------------------------------ ca 7: sao chép định dạng của run gốc


def rich() -> bytes:
    d = PyDocument()
    d.add_heading("Tiêu đề", 2)
    p = d.add_paragraph()
    a = p.add_run("Chào ")
    a.font.name, a.font.size, a.font.color.rgb = "Arial", Pt(11), RGBColor(0x1F, 0x38, 0x64)
    b = p.add_run("Thế giới")
    b.bold, b.font.name, b.font.size, b.font.color.rgb = True, "Times New Roman", Pt(14), RGBColor(0xFF, 0, 0)
    c = p.add_run(" nhé")
    c.font.name, c.font.size, c.font.color.rgb = "Arial", Pt(11), RGBColor(0x1F, 0x38, 0x64)
    return save(d)


def test_run_moi_chep_dung_rpr_cua_run_goc_font_co_mau_dam():
    data = rich()
    loc = blocks(data)[1].loc
    assert to_tagged(blocks(data)[1].runs) == "Chào <r2>Thế giới</r2> nhé"  # run 1 và 3 cùng rPr: là "thường", không thẻ
    before = run_of(data, loc).runs
    out = apply(data, {loc: "Hello <r2>World</r2> ok"})
    after = run_of(out, loc).runs
    assert [r.text for r in after] == ["Hello ", "World", " ok"]
    rpr = lambda r: c14n(r._r.rPr)  # noqa: E731
    assert rpr(after[0]) == rpr(before[0]) == rpr(after[2])  # chữ thường: rPr của run thường gốc
    assert rpr(after[1]) == rpr(before[1])  # chữ trong thẻ: rPr của run 2 gốc
    f = after[1].font
    assert (f.name, f.size.pt, str(f.color.rgb), after[1].bold) == ("Times New Roman", 14.0, "FF0000", True)
    g = after[0].font
    assert (g.name, g.size.pt, str(g.color.rgb), after[0].bold) == ("Arial", 11.0, "1F3864", None)


def test_doi_thu_tu_van_giu_dinh_dang_theo_the_va_kieu_doan_khong_doi():
    data = rich()
    loc = blocks(data)[1].loc
    out = apply(data, {loc: "<r2>World</r2> says hello", blocks(data)[0].loc: "Title"})
    p = run_of(out, loc)
    assert [(r.text, r.bold, r.font.size.pt) for r in p.runs] == [("World", True, 14.0), (" says hello", None, 11.0)]
    assert [(b.kind, b.level, b.style, b.text) for b in blocks(out)][0] == ("heading", 2, "Heading 2", "Title")


def test_doan_mot_run_dam_van_giu_dam_khi_sua_chu():
    d = PyDocument()
    d.add_paragraph().add_run("Tiêu đề in đậm").bold = True
    data = save(d)
    loc = blocks(data)[0].loc
    p = run_of(apply(data, {loc: "Bold title"}), loc)
    assert [(r.text, r.bold) for r in p.runs] == [("Bold title", True)]


# ------------------------------------------------------------------ đoạn không ghi lại được thì từ chối, không làm mất nội dung


def unsafe_doc() -> bytes:
    d = PyDocument()
    for text, xml in [
        ("Có hình", f'<w:r {W}><w:drawing/></w:r>'),
        ("Có trường", f'<w:fldSimple {W} w:instr=" PAGE "><w:r><w:t>3</w:t></w:r></w:fldSimple>'),
        ("Có theo dõi", f'<w:ins {W} w:id="1" w:author="A" w:date="2026-01-01T00:00:00Z"><w:r><w:t>x</w:t></w:r></w:ins>'),
        ("Có ngắt trang", f'<w:r {W}><w:br w:type="page"/></w:r>'),
        ("Có footnote", f'<w:r {W}><w:footnoteReference w:id="1"/></w:r>'),
        ("Có trường phức", f'<w:r {W}><w:fldChar w:fldCharType="begin"/></w:r>'),
    ]:
        d.add_paragraph(text)._p.append(parse_xml(xml))
    d.add_paragraph("Đoạn sạch")
    return save(d)


def test_unsafe_paragraphs_liet_ke_ly_do_va_apply_tu_choi_tung_doan():
    data = unsafe_doc()
    locs = [f"body:{i}" for i in range(7)]
    why = unsafe_paragraphs(data, locs)
    assert list(why) == locs[:6] and "body:6" not in why
    assert "hình" in why["body:0"] and "trường" in why["body:1"] and "theo dõi" in why["body:2"]
    assert "ngắt trang" in why["body:3"] and "chú thích" in why["body:4"] and "trường" in why["body:5"]
    for loc in locs[:6]:
        e = err(apply, data, {loc: "x"})
        assert e.code == "unsafe_paragraph" and e.message.startswith(f"{loc}:")
    assert run_of(apply(data, {"body:6": "Clean paragraph"}), "body:6").text == "Clean paragraph"


def test_doan_co_hyperlink_va_dau_trang_va_dau_cau_khong_bi_coi_la_khong_an_toan():
    assert unsafe_paragraphs(sample(), [b.loc for b in blocks(sample())]) == {}
