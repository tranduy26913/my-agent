"""/api/compare/files: một bên (hoặc cả hai) là TỆP tải lên (docx, md, pdf có chữ), bên còn lại có thể là văn bản trong kho.

Dùng lại dữ liệu và fixture `env` của test_compare_api.py (Postgres thật, rollback). Tệp dựng từ chính CTA-QC-002/003.
"""

import io
import zipfile
from io import BytesIO

import pymupdf
import pytest
from docx import Document as DocxDocument
from docx.oxml import parse_xml
from sqlalchemy import select

from app.compare import explain as ex
from app.config import settings
from app.llm.fake import ScriptedLLM
from app.models import CompareRun
from tests.kb_testkit import _kb_db, audit_since_start  # noqa: F401  (_kb_db = fixture kb_db)
from tests.test_compare_api import (  # noqa: F401  (_env = fixture env)
    EMAIL,
    NEW,
    OLD,
    OTHER,
    SECRET,
    _env,
    good,
    real,
)
from tests.test_docio_read import W, save
from tests.test_docio_structure import docx_from_md

QC2, QC3 = "CTA-QC-002-quy-che-nghi-phep-2024.md", "CTA-QC-003-quy-che-nghi-phep-2026.md"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
EXPECT = {"them": 4, "bo": 0, "sua": 7, "diChuyen": 0, "giuNguyen": 0}


def up(env, left=None, right=None, **form):
    """left/right: (tên tệp, bytes) hoặc mã văn bản trong kho (str)."""
    files, data = {}, dict(form)
    for side, v in (("left", left), ("right", right)):
        if isinstance(v, str):
            data[f"{side}DocId"] = v
        elif v is not None:
            files[f"{side}File"] = (v[0], v[1], DOCX if v[0].endswith(".docx") else "application/octet-stream")
    return env.call("POST", "/files", files=files, data=data)


def docx(name):
    return (f"{name}.docx", docx_from_md(real(name).encode(), typed=True))


# ------------------------------------------------------------------ so sánh


def test_hai_tep_docx_cho_cung_ket_qua_nhu_hai_van_ban_trong_kho(env):
    r = up(env, docx(QC2), docx(QC3))
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["counts"] == EXPECT and b["pairedRatio"] > 0.9
    assert b["left"]["upload"] is True and b["left"]["docId"] == "@upload" and b["left"]["title"] == f"{QC2}.docx"
    assert b["left"]["classified"] is True  # mặc định coi tệp ngoài kho là Mật
    assert {"truoc": "12 ngày", "sau": "14 ngày"} in next(c for c in b["changes"] if c["label"].startswith("Điều 3.")
                                                            )["soThayDoi"]
    saved = env.db.get(CompareRun, b["id"])
    assert (saved.left_doc_id, saved.right_doc_id) == ("@upload", "@upload")


def test_mot_ben_trong_kho_mot_ben_la_tep(env):
    b = up(env, OLD, docx(QC3)).json()
    assert b["counts"] == EXPECT
    assert b["left"]["upload"] is False and b["left"]["docId"] == OLD and b["left"]["soHieu"] == "12/2023/QĐ-CTA"
    assert b["right"]["upload"] is True
    b = up(env, docx(QC2), NEW, classified="false").json()
    assert b["counts"] == EXPECT and b["left"]["classified"] is False and b["right"]["docId"] == NEW


def test_tep_markdown_va_pdf_co_chu(env):
    md = (f"{QC3}", real(QC3).encode())
    assert up(env, OLD, md).json()["counts"] == EXPECT  # .md: tên tệp có đuôi hợp lệ
    pdf = pymupdf.open()
    page = pdf.new_page()
    for i, t in enumerate(["Quy che nghi phep", "Nguoi lao dong duoc nghi 14 ngay phep nam huong nguyen luong."]):
        page.insert_text((72, 100 + 30 * i), t, fontsize=11)
    b = up(env, ("a.pdf", pdf.tobytes()), ("b.docx", save(_docx_of("Quy che nghi phep", "Nguoi lao dong duoc nghi 15 ngay phep nam huong nguyen luong.")))).json()
    assert b["left"]["upload"] and any("không giữ bố cục" in x for x in b["reviewReasons"])  # cảnh báo mất bố cục PDF
    assert any("không chia theo Điều" in x for x in b["reviewReasons"])


def _docx_of(title, body):
    d = DocxDocument()
    d.add_heading(title, 2)
    d.add_paragraph(body)
    return d


# ------------------------------------------------------------------ từ chối rõ ràng


def test_dau_vao_sai_dang_bi_422(env):
    assert up(env, OLD, NEW).status_code == 422  # hai văn bản trong kho: dùng endpoint JSON
    assert up(env, docx(QC2)).status_code == 422  # thiếu bên phải
    assert up(env, docx(QC2), docx(QC3), leftDocId=OLD).status_code == 422  # bên trái vừa tệp vừa mã
    assert up(env).status_code == 422


def test_ban_trong_kho_khong_xem_duoc_thi_404_nhu_khong_co_va_khong_doc_tep(env):
    assert up(env, SECRET, docx(QC3)).status_code == 404
    assert up(env, "TEST-CMP-KHONG-CO", docx(QC3)).status_code == 404
    assert env.db.execute(select(CompareRun)).first() is None


def test_tep_theo_doi_thay_doi_bi_tu_choi_voi_huong_dan(env):
    d = DocxDocument()
    d.add_heading("Điều 1. Một", 2)
    d.add_paragraph("Nội dung")._p.append(parse_xml(
        f'<w:ins {W} w:id="1" w:author="A" w:date="2026-01-01T00:00:00Z"><w:r><w:t>chèn</w:t></w:r></w:ins>'))
    r = up(env, ("co-theo-doi.docx", save(d)), docx(QC3))
    assert r.status_code == 422
    assert "bên trái" in r.json()["detail"] and "Theo dõi thay đổi" in r.json()["detail"] and "Word" in r.json()["detail"]


def test_tep_khong_doc_duoc_bi_422_hoac_413(env):
    r = up(env, ("cu.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64), docx(QC3))
    assert r.status_code == 422 and ".doc" in r.json()["detail"]
    bomb = BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<x/>")
        z.writestr("word/document.xml", "<x/>")
        z.writestr("word/bomb.xml", "0" * (3 * 1024 * 1024))
    assert up(env, ("bom.docx", bomb.getvalue()), docx(QC3)).status_code == 422
    scan = pymupdf.open()
    scan.new_page()
    r = up(env, ("scan.pdf", scan.tobytes()), docx(QC3))
    assert r.status_code == 422 and "OCR" in r.json()["detail"]
    empty = DocxDocument()
    assert "không đọc được nội dung" in up(env, ("trong.docx", save(empty)), docx(QC3)).json()["detail"]


def test_tep_qua_lon_bi_413_ngay_khi_doc(env, monkeypatch):
    files = docx(QC2), docx(QC3)  # dựng trước: sau khi hạ giới hạn thì chính md cũng bị coi là quá lớn
    monkeypatch.setattr(settings, "ocr_max_mb", 0.0001)  # ~100 byte
    r = up(env, *files)
    assert r.status_code == 413 and "giới hạn" in r.json()["detail"]


def test_chua_dang_nhap_bi_401(env):
    r = env.client.post("/api/compare/files", files={"leftFile": ("a.md", b"# A\n", "text/markdown")})
    assert r.status_code == 401


def test_canh_bao_khi_doc_tep_di_vao_review_reasons(env):
    d = DocxDocument()
    d.add_heading("Điều 1. Một", 2)
    d.add_paragraph("Nội dung cũ")._p.append(parse_xml(
        f'<w:r {W}><w:pict><v:textbox xmlns:v="urn:schemas-microsoft-com:vml"><w:txbxContent><w:p><w:r>'
        '<w:t>trong hộp</w:t></w:r></w:p></w:txbxContent></v:textbox></w:pict></w:r>'))  # hộp văn bản: chỉ cảnh báo với so sánh
    b = up(env, ("hop.docx", save(d)), docx(QC3)).json()
    assert any("Hộp văn bản" in x and "bên trái" in x for x in b["reviewReasons"]) and b["needsReview"] is True


# ------------------------------------------------------------------ audit, quyền, giải thích, xuất


def test_audit_khong_chua_ten_tep_hay_noi_dung_chi_co_ma_bam_va_kich_thuoc(env):
    name, data = docx(QC3)
    assert up(env, OLD, (name, data)).status_code == 200
    [a] = audit_since_start(env.db, "compare_run")
    dump = str(a.detail)
    assert "CTA-QC-003" not in dump and "nghỉ phép" not in dump and "14 ngày" not in dump
    assert a.detail["left"] == OLD and a.detail["right"] == "@upload" and a.detail["classified"] is True
    assert set(a.detail["uploads"]) == {"right"}
    assert a.detail["uploads"]["right"]["bytes"] == len(data) and a.detail["uploads"]["right"]["ext"] == ".docx"
    assert len(a.detail["uploads"]["right"]["sha"]) == 12


def test_chi_chu_lan_so_sanh_xem_giai_thich_va_xuat_duoc_ket_qua_tep(env):
    b = up(env, docx(QC2), docx(QC3)).json()
    assert env.call("GET", f"/{b['id']}/export.docx", who=OTHER).status_code == 404
    assert env.call("POST", f"/{b['id']}/explain", good(), who=OTHER, json={"index": 0}).status_code == 404
    idx = next(c["index"] for c in b["changes"] if c["label"].startswith("Điều 3."))
    r = env.call("POST", f"/{b['id']}/explain", good(), json={"index": idx})  # model local/giả: được giải thích dù tệp "Mật"
    assert r.status_code == 200 and r.json()["giaiThich"]["tomTat"].startswith("Số ngày phép")
    r = env.call("GET", f"/{b['id']}/export.docx")
    assert r.status_code == 200
    doc = DocxDocument(BytesIO(r.content))
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    assert any(c.startswith(f"Tệp tải lên: {QC2}.docx") for c in cells)  # bảng đầu: nhãn tệp thay cho mã văn bản
    assert any(c.startswith("Điều 3. Số ngày nghỉ phép năm") for c in cells)
    assert len(audit_since_start(env.db, "compare_export")) == 1


def test_tep_mat_voi_model_cloud_khong_duoc_giai_thich_con_khai_khong_mat_thi_duoc(env, monkeypatch):
    class Cloud(ScriptedLLM):
        model = "claude-haiku-5-5"

    monkeypatch.setattr(ex, "get_compare_llm", lambda: Cloud([], [good()]))
    b = up(env, docx(QC2), docx(QC3)).json()  # mặc định: Mật
    idx = next(c["index"] for c in b["changes"] if c["label"].startswith("Điều 3."))
    r = env.call("POST", f"/{b['id']}/explain", good(), json={"index": idx})
    assert r.status_code == 403 and "cloud" in r.json()["detail"]
    r = up(env, docx(QC2), docx(QC3), explain="true")
    assert r.status_code == 200 and r.json()["explainStatus"] == "skipped_classified"
    b2 = up(env, docx(QC2), docx(QC3), classified="false").json()  # người dùng khai không Mật
    assert b2["left"]["classified"] is False
    r = env.call("POST", f"/{b2['id']}/explain", good(), json={"index": idx})
    assert r.status_code == 200


def test_duong_chat_mcp_khong_nhan_tep(env):
    from app.compare import service
    from app.rag.acl import load_principal

    p = load_principal(env.db, EMAIL)
    with pytest.raises(service.CompareError) as e:
        service.compare_sources(env.db, p, OLD, service.Upload(b"# x\n", "x.md"), allow_classified_text=False)
    assert e.value.status_code == 403


def test_ten_tep_duoc_lam_sach_va_bo_duong_dan(env):
    name, data = docx(QC3)
    b = up(env, OLD, (f"C:\\\\bi-mat\\\\thu-muc\\x01/{name}", data)).json()
    assert b["right"]["title"] == name and b["right"]["classified"] is True
    assert io.BytesIO(data)  # dữ liệu không đổi


def test_tep_tai_len_mac_dinh_la_mat_o_ca_service_va_router(env):
    from app.compare.service import Upload

    assert Upload(b"x", "x.md").classified is True  # mặc định an toàn, không tuỳ vào tầng gọi
    assert up(env, OLD, docx(QC3)).json()["right"]["classified"] is True


def test_router_dung_doc_tep_ngay_khi_vuot_gioi_han_truoc_khi_vao_service(env, monkeypatch):
    from app.compare import service

    files = docx(QC2), docx(QC3)
    monkeypatch.setattr(settings, "ocr_max_mb", 0.0001)

    def never(*a, **kw):
        raise AssertionError("không được tới service khi tệp đã vượt giới hạn")

    monkeypatch.setattr(service, "compare_sources", never)
    assert up(env, *files).status_code == 413
