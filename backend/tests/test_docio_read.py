"""docio bước (a): đọc docx thành khối, báo tính năng không đọc được, từ chối tệp nguy hiểm, không bị XXE
(ADR-007, ca kiểm thử 1 đến 4). Mọi tệp docx dựng bằng code trong test, không có tệp nhị phân trong repo.
"""

import io
import zipfile

import docx
import pytest
from docx import Document as PyDocument
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from app.docio import DocioError, find_paragraph, read_docx

W = nsdecls("w")
MB = 1024 * 1024
R_NS = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def save(d) -> bytes:
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def add_parts(data: bytes, parts: dict[str, bytes], drop: tuple[str, ...] = ()) -> bytes:
    """Thêm hoặc thay các thành phần trong zip của docx."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for i in zin.infolist():
            if i.filename not in parts and i.filename not in drop:
                zout.writestr(i, zin.read(i.filename))
        for name, b in parts.items():
            zout.writestr(name, b)
    return out.getvalue()


def sample() -> bytes:
    d = PyDocument()
    d.add_heading("QUY CHẾ NGHỈ PHÉP", 1)
    d.add_heading("Điều 3. Số ngày nghỉ phép năm", 2)
    p = d.add_paragraph("Người lao động đủ 12 tháng được nghỉ ")
    p.add_run("14 ").bold = True
    p.add_run("ngày").bold = True  # liền kề, cùng định dạng: phải gộp thành một run
    p.add_run(" phép năm, xem ")
    p.add_run("Điều 4").italic = True
    d.add_paragraph()  # đoạn rỗng: bị bỏ nhưng vẫn chiếm một chỉ số
    d.add_paragraph("Mục gạch đầu dòng", style="List Bullet")
    hp = d.add_paragraph("Liên hệ: ")
    rid = d.part.relate_to("https://cty-a.example/hr", RT.HYPERLINK, is_external=True)
    hp._p.append(parse_xml(f'<w:hyperlink {W} {R_NS} r:id="{rid}"><w:r><w:rPr><w:u w:val="single"/></w:rPr>'
                           f'<w:t>hr@cty-a.example</w:t></w:r></w:hyperlink>'))
    t = d.add_table(rows=2, cols=3)
    t.cell(0, 0).text, t.cell(0, 1).text = "Thâm niên", "Số ngày"
    t.cell(0, 0).merge(t.cell(0, 1))  # gộp ô: hàng 0 còn 2 ô vật lý
    t.cell(1, 0).text, t.cell(1, 1).text, t.cell(1, 2).text = "5 năm", "15 ngày thêm", "ghi chú"
    inner = t.cell(1, 2).add_table(rows=1, cols=1)
    inner.cell(0, 0).text = "bảng lồng"
    d.add_paragraph("Đoạn sau bảng")
    d.sections[0].header.paragraphs[0].text = "CÔNG TY A"
    d.sections[0].footer.paragraphs[0].text = "Trang cuối"
    return save(d)


# ------------------------------------------------------------------ ca 1: đọc ra đúng khối


def test_doc_heading_doan_va_dinh_dang_run():
    doc = read_docx(sample())
    kinds = [(b.kind, b.level, b.text) for b in doc.blocks[:3]]
    assert kinds[0] == ("heading", 1, "QUY CHẾ NGHỈ PHÉP") and kinds[1] == ("heading", 2, "Điều 3. Số ngày nghỉ phép năm")
    para = doc.blocks[2]
    assert para.kind == "paragraph" and para.text == "Người lao động đủ 12 tháng được nghỉ 14 ngày phép năm, xem Điều 4"
    assert [(r.text, r.bold, r.italic) for r in para.runs] == [
        ("Người lao động đủ 12 tháng được nghỉ ", False, False), ("14 ngày", True, False),  # hai run đậm liền kề đã gộp
        (" phép năm, xem ", False, False), ("Điều 4", False, True)]
    assert "".join(r.text for r in para.runs) == para.text


def test_danh_sach_hyperlink_va_doan_rong():
    doc = read_docx(sample())
    bullet = next(b for b in doc.blocks if b.kind == "list_item")
    assert bullet.text == "Mục gạch đầu dòng" and bullet.level == 1
    contact = next(b for b in doc.blocks if b.text.startswith("Liên hệ"))
    assert contact.text == "Liên hệ: hr@cty-a.example"
    link = contact.runs[-1]
    assert link.link == "https://cty-a.example/hr" and link.underline and link.text == "hr@cty-a.example"
    # đoạn rỗng bị bỏ khỏi danh sách khối nhưng chỉ số vẫn tính: đoạn bullet là body:4 chứ không phải body:3
    assert [b.loc for b in doc.blocks[:5]] == ["body:0", "body:1", "body:2", "body:4", "body:5"]


def test_bang_chu_trong_o_bang_co_mat_o_gop_o_va_bang_long():
    doc = read_docx(sample())
    table = next(b for b in doc.blocks if b.kind == "table")
    assert table.loc == "body:6" and table.text == ""
    assert len(table.rows[0]) == 2  # hàng 0: ô gộp + ô thứ ba = 2 ô vật lý, không nhân đôi ô gộp
    assert [[c.text for c in cell] for cell in table.rows[1][:2]] == [["5 năm"], ["15 ngày thêm"]]  # chữ trong bảng
    inner = table.rows[1][2][1]  # ô (1,2) có đoạn "ghi chú" rồi tới bảng lồng
    assert [b.text for b in table.rows[1][2] if b.kind != "table"] == ["ghi chú"]
    assert inner.kind == "table" and inner.loc == "body:6/r1/c2:1" and inner.rows[0][0][0].text == "bảng lồng"
    assert inner.rows[0][0][0].loc == "body:6/r1/c2:1/r0/c0:0"
    texts = [b.text for b in doc.walk()]
    assert "15 ngày thêm" in texts and "bảng lồng" in texts
    assert texts.index("Thâm niên") < texts.index("5 năm") < texts.index("Đoạn sau bảng")  # thứ tự đọc


def test_header_footer_tach_rieng_khoi_than_van_ban():
    doc = read_docx(sample())
    assert [(b.loc, b.text) for b in doc.header_footer] == [("hdr0:0", "CÔNG TY A"), ("ftr0:0", "Trang cuối")]
    assert "CÔNG TY A" not in [b.text for b in doc.walk()]
    assert [b.text for b in doc.walk(header_footer=True)][-2:] == ["CÔNG TY A", "Trang cuối"]


def test_loc_tro_nguoc_dung_doan_trong_tep():
    """`loc` là khoá ghi ngược: mọi đoạn đọc ra phải tìm lại được đúng đoạn đó trong tệp."""
    data = sample()
    py = docx.Document(io.BytesIO(data))
    n = 0
    for b in read_docx(data).walk(header_footer=True):
        assert find_paragraph(py, b.loc).text == b.text, b.loc
        n += 1
    assert n >= 10
    with pytest.raises(DocioError) as e:
        find_paragraph(py, "body:999")
    assert e.value.code == "bad_loc"
    with pytest.raises(DocioError):
        find_paragraph(py, "toi-tuy-y")


def test_so_thu_tu_tu_dong_duoc_bao_con_gach_dau_dong_thi_khong():
    d = PyDocument()
    d.add_paragraph("Một", style="List Number")
    d.add_paragraph("Hai", style="List Number")
    d.add_paragraph("Ý", style="List Bullet")
    rep = read_docx(save(d)).report
    [f] = [f for f in rep.unsupported if f.code == "auto_numbering"]
    assert f.count == 2 and rep.blocking("translate") == []  # chỉ cảnh báo


# ------------------------------------------------------------------ ca 2: tính năng không đọc được


def with_body_xml(*xmls: str) -> bytes:
    d = PyDocument()
    d.add_paragraph("Đoạn thường")
    for x in xmls:
        d.add_paragraph()._p.append(parse_xml(x))
    return save(d)


INS = f'<w:ins {W} w:id="1" w:author="A" w:date="2026-01-01T00:00:00Z"><w:r><w:t>chèn mới</w:t></w:r></w:ins>'
DEL = f'<w:del {W} w:id="2" w:author="A" w:date="2026-01-01T00:00:00Z"><w:r><w:delText>xoá cũ</w:delText></w:r></w:del>'
TXBX = (f'<w:r {W}><w:pict><v:textbox xmlns:v="urn:schemas-microsoft-com:vml"><w:txbxContent><w:p><w:r>'
        '<w:t>Chữ trong hộp</w:t></w:r></w:p></w:txbxContent></v:textbox></w:pict></w:r>')
MATH = '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"><m:r><m:t>x</m:t></m:r></m:oMath>'
FIELD = f'<w:fldSimple {W} w:instr=" DATE "><w:r><w:t>25/11/2026</w:t></w:r></w:fldSimple>'
SDT = f'<w:sdt {W}><w:sdtContent><w:r><w:t>trong khung</w:t></w:r></w:sdtContent></w:sdt>'


def codes(data: bytes) -> dict[str, int]:
    return {f.code: f.count for f in read_docx(data).report.unsupported}


def test_theo_doi_thay_doi_bi_bao_va_chu_chen_khong_vao_khoi():
    data = with_body_xml(INS, DEL)
    doc = read_docx(data)
    assert codes(data) == {"track_changes": 2}
    assert "chèn mới" not in " ".join(b.text for b in doc.walk())  # chữ đọc ra sai: đúng là lý do phải chặn
    assert {t: bool(doc.report.blocking(t)) for t in ("translate", "check", "compare")} == {
        "translate": True, "check": True, "compare": True}


def test_hop_van_ban_chan_dich_va_kiem_the_thuc_nhung_chi_canh_bao_so_sanh():
    data = with_body_xml(TXBX)
    assert codes(data) == {"text_box": 1}
    r = read_docx(data).report
    assert [f.code for f in r.blocking("translate")] == ["text_box"] and r.blocking("check")
    assert r.blocking("compare") == [] and [f.code for f in r.warnings("compare")] == ["text_box"]


def test_cong_thuc_chi_chan_dich():
    r = read_docx(with_body_xml(MATH)).report
    assert [f.code for f in r.unsupported] == ["math"]
    assert r.blocking("translate") and not r.blocking("check") and not r.blocking("compare")


def test_truong_content_control_va_cac_phan_phu_chi_canh_bao():
    data = with_body_xml(FIELD, SDT)
    assert codes(data) == {"field": 1, "content_control": 1}
    for tool in ("translate", "check", "compare"):
        assert read_docx(data).report.blocking(tool) == []
    foot = (f'<w:footnotes {W}><w:footnote w:type="separator" w:id="-1"/><w:footnote w:id="1"><w:p><w:r>'
            f'<w:t>Ghi chú</w:t></w:r></w:p></w:footnote></w:footnotes>').encode()
    cm = f'<w:comments {W}><w:comment w:id="0" w:author="A"><w:p/></w:comment></w:comments>'.encode()
    got = codes(add_parts(data, {"word/footnotes.xml": foot, "word/comments.xml": cm}))
    assert got["footnote"] == 1 and got["comment"] == 1  # footnote phân cách không tính


def test_van_ban_sach_khong_co_canh_bao_nao():
    assert codes(sample()) == {}


def test_header_trang_dau_co_chu_duoc_bao_vi_chua_doc():
    d = PyDocument()
    d.add_paragraph("Thân")
    s = d.sections[0]
    s.different_first_page_header_footer = True
    s.first_page_header.is_linked_to_previous = False
    s.first_page_header.paragraphs[0].text = "Header trang đầu"
    assert codes(save(d)) == {"header_variants": 1}


# ------------------------------------------------------------------ ca 3: từ chối tệp nguy hiểm trước khi mở


def zip_with(entries: dict[str, bytes], **kw) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in entries.items():
            z.writestr(n, b)
    return out.getvalue()


def reject(data: bytes, code: str, **limits) -> DocioError:
    with pytest.raises(DocioError) as e:
        read_docx(data, **limits)
    assert e.value.code == code and e.value.message, e.value
    return e.value


def test_zip_bomb_bi_chan_theo_tong_dung_luong_ma_khong_giai_nen():
    base = {"[Content_Types].xml": b"<x/>", "word/document.xml": b"<x/>", "word/bomb.xml": b"0" * (5 * MB)}
    data = zip_with(base)
    assert len(data) < 100 * 1024  # 5 MB số 0 nén còn rất nhỏ: đúng kiểu zip bomb
    reject(data, "zip_bomb", max_unzipped=1 * MB)


def test_muc_nen_bat_thuong_bi_chan_du_tong_nho():
    data = zip_with({"[Content_Types].xml": b"<x/>", "word/document.xml": b"<x/>", "word/bomb.xml": b"0" * (3 * MB)})
    err = reject(data, "zip_bomb")  # ngưỡng mặc định: 3 MB số 0 nén ~1000 lần > 300
    assert "bất thường" in err.message


def test_xml_nho_nen_nhieu_lan_khong_bi_chan_nham():
    d = PyDocument()
    for _ in range(200):
        d.add_paragraph("Một đoạn văn lặp đi lặp lại. " * 20)
    assert len(read_docx(save(d)).blocks) == 200  # document.xml lặp nén tốt nhưng dưới 1 MB: không kiểm tỉ lệ


def test_qua_nhieu_thanh_phan_hoac_qua_lon():
    many = zip_with({"[Content_Types].xml": b"<x/>", "word/document.xml": b"<x/>", **{f"f{i}": b"x" for i in range(30)}})
    reject(many, "zip_bomb", max_entries=10)
    reject(sample(), "too_large", max_bytes=1000)
    reject(b"", "empty")


def test_tep_co_macro_bi_tu_choi():
    data = add_parts(sample(), {"word/vbaProject.bin": b"\x00macro"})
    assert "macro" in reject(data, "macro").message


def test_tep_duoi_docx_nhung_la_ma_thuc_thi_hoac_rac():
    reject(b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 200, "corrupt")  # PE/exe giả đuôi .docx
    reject(b"%PDF-1.7 ...", "corrupt")
    reject(sample()[:200], "corrupt")  # zip bị cắt cụt


def test_dinh_dang_khac_duoc_chi_ro_de_nguoi_dung_biet_phai_lam_gi():
    assert ".doc" in reject(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64, "unsupported_format").message
    assert "RTF" in reject(b"{\\rtf1\\ansi hello}", "unsupported_format").message
    assert "Excel" in reject(zip_with({"xl/workbook.xml": b"<x/>", "[Content_Types].xml": b"<x/>"}), "unsupported_format").message
    odt = zip_with({"mimetype": b"application/vnd.oasis.opendocument.text", "content.xml": b"<x/>"})
    assert "OpenDocument" in reject(odt, "unsupported_format").message


def test_tep_dat_mat_khau_bi_tu_choi():
    data = bytearray(zip_with({"[Content_Types].xml": b"<x/>", "word/document.xml": b"<x/>"}))
    # zipfile không cho tự đặt cờ mã hoá, nên sửa thẳng thư mục trung tâm: cờ nằm cách chữ ký "PK" 8 byte
    i = 0
    while (i := data.find(b"PK", i)) != -1:
        data[i + 8] |= 0x1
        i += 4
    reject(bytes(data), "encrypted")


def test_qua_nhieu_doan_va_xml_hong():
    d = PyDocument()
    for i in range(50):
        d.add_paragraph(f"Đoạn {i}")
    reject(save(d), "too_many_blocks", max_blocks=10)
    broken = add_parts(sample(), {"word/document.xml": b"<w:document xmlns:w='x'><w:body>"})  # XML cụt
    reject(broken, "corrupt")


# ------------------------------------------------------------------ ca 4: không bị XXE


def test_thuc_the_ngoai_khong_duoc_nap(tmp_path):
    secret = tmp_path / "bi-mat.txt"
    secret.write_text("MAT-KHAU-12345", encoding="utf-8")
    xml = (
        '<?xml version="1.0"?>'
        f'<!DOCTYPE d [<!ENTITY x SYSTEM "{secret.as_uri()}">]>'
        f'<w:document {W}><w:body><w:p><w:r><w:t>&x;</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>Đoạn thật</w:t></w:r></w:p></w:body></w:document>'
    ).encode()
    doc = read_docx(add_parts(sample(), {"word/document.xml": xml}))
    assert "MAT-KHAU-12345" not in " ".join(b.text for b in doc.walk(header_footer=True))
    assert [b.text for b in doc.blocks] == ["Đoạn thật"]
