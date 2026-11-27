"""/api/compare: quyền xem CẢ HAI bản, tìm bản theo mốc ngày, lưu tạm + giải thích từng thay đổi, xuất docx, audit.

Dữ liệu là các văn bản TEST-CMP-* dựng từ chính CTA-QC-002/003 (cùng cách nạp: chunk_markdown + tiền tố ngữ cảnh),
nằm trong transaction của `kb_db` nên rollback sau mỗi test. LLM giả; không cần LocalAI.
"""

from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import get_db
from app.auth.oidc import get_verifier
from app.compare import explain as ex
from app.config import settings
from app.llm.fake import ScriptedLLM
from app.main import create_app
from app.models import DIM, Chunk, CompareRun, Document, Employee
from app.rag.chunking import chunk_markdown
from app.rag.kb_service import _strip_frontmatter
from tests.kb_testkit import _kb_db, add_employee, audit_since_start  # noqa: F401  (_kb_db = fixture kb_db)
from tests.oidc_testkit import Idp, bearer

KB = Path(__file__).resolve().parents[2] / "data" / "knowledge"
EMAIL = "binh.le@cty-a.example"  # NV017, nhân viên thường
OTHER = "test.cmp.khac@cty-a.example"
OLD, NEW, SECRET, MAT, MAT_CLOUD = "TEST-CMP-OLD", "TEST-CMP-NEW", "TEST-CMP-SECRET", "TEST-CMP-MAT", "x"


def add_md_doc(db, doc_id: str, md: str, **fields) -> Document:
    """Nạp như kb_ingest: chunk theo heading, mỗi chunk có dòng tiền tố ngữ cảnh. Vector 0 (không tìm kiếm ở đây)."""
    title = fields.pop("title", f"Quy chế nghỉ phép {doc_id}")
    d = Document(doc_id=doc_id, title=title, source=f"test/{doc_id}.md", department="HCNS", **fields)
    d.chunks = [
        Chunk(ordinal=i, section=c.section[:256], content=f"[{doc_id} · {title} · {c.section}]\n{c.content}",
              embedding=[0.0] * DIM)
        for i, c in enumerate(chunk_markdown(_strip_frontmatter(md).strip()))
    ]
    db.add(d)
    db.commit()
    return d


def real(name: str) -> str:
    return (KB / name).read_text(encoding="utf-8")


@pytest.fixture(name="env")
def _env(kb_db, monkeypatch):
    if kb_db.execute(select(func.count()).select_from(Employee).where(Employee.email == EMAIL)).scalar_one() == 0:
        pytest.skip("DB chưa có nhân viên mẫu - chạy: python -m app.seed_hr")
    CompareRun.__table__.create(bind=kb_db.connection(), checkfirst=True)  # trong transaction test: rollback cùng
    add_employee(kb_db, "TESTC01", OTHER, department="KD")
    qc2, qc3 = real("CTA-QC-002-quy-che-nghi-phep-2024.md"), real("CTA-QC-003-quy-che-nghi-phep-2026.md")
    add_md_doc(kb_db, OLD, qc2, so_hieu="12/2023/QĐ-CTA", version="1", effective_from=date(2024, 1, 1),
               effective_to=date(2026, 1, 1), superseded_by=NEW)
    add_md_doc(kb_db, NEW, qc3, so_hieu="01/2026/QĐ-CTA", version="2", effective_from=date(2026, 1, 1),
               supersedes=OLD)
    add_md_doc(kb_db, SECRET, qc3, visibility="han-che", allowed_roles=["vai-tro-khong-ai-co"])
    add_md_doc(kb_db, MAT, qc3.replace("14 ngày", "15 ngày"), classification="Mat")

    script = ScriptedLLM([])
    monkeypatch.setattr(ex, "get_compare_llm", lambda: script)
    idp = Idp()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: kb_db
    app.dependency_overrides[get_verifier] = idp.verifier
    client = TestClient(app, raise_server_exceptions=False)

    def call(method, path, *replies, who=EMAIL, **kw):
        script.json_responses = list(replies)
        return client.request(method, f"/api/compare{path}", headers=bearer(idp.token(email=who, sub=f"s-{who}")), **kw)

    return type("Env", (), {"call": staticmethod(call), "db": kb_db, "client": client, "script": script})


def run(env, left=OLD, right=NEW, **kw):
    return env.call("POST", "", json={"leftDocId": left, "rightDocId": right, **kw})


def change(body, prefix):
    [c] = [c for c in body["changes"] if c["label"].startswith(prefix)]
    return c


# ------------------------------------------------------------------ so sánh hai bản


def test_so_sanh_hai_ban_tra_json_camel_case(env):
    r = run(env)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["left"]["docId"] == OLD and b["right"]["soHieu"] == "01/2026/QĐ-CTA" and b["right"]["classified"] is False
    assert b["counts"] == {"them": 4, "bo": 0, "sua": 7, "diChuyen": 0, "giuNguyen": 0}
    assert b["explainStatus"] == "off" and b["pairedRatio"] > 0.9 and b["needsReview"] is False
    phep = change(b, "Điều 3.")
    assert phep["loai"] == "sua" and phep["mucDo"] == "cao" and phep["doiSo"] is True
    assert phep["labelTrai"] == "Điều 2. Số ngày nghỉ phép năm"
    assert {"truoc": "12 ngày", "sau": "14 ngày"} in phep["soThayDoi"]
    # nhóm theo mức độ: mức cao đứng trước mức thấp
    ranks = {"cao": 0, "trungBinh": 1, "thap": 2}
    levels = [ranks[c["mucDo"].replace("_b", "B")] for c in b["changes"]]
    assert levels == sorted(levels)


def test_luu_tam_va_audit_khong_chua_noi_dung_van_ban(env):
    b = run(env).json()
    saved = env.db.get(CompareRun, b["id"])
    assert saved is not None and saved.left_doc_id == OLD and saved.result["counts"]["sua"] == 7
    [a] = audit_since_start(env.db, "compare_run")
    dump = str(a.detail)
    assert "nghỉ phép năm" not in dump and "14 ngày" not in dump
    assert a.detail["left"] == OLD and a.detail["right"] == NEW and a.detail["actor"] == EMAIL
    assert a.detail["counts"]["them"] == 4 and a.detail["classified"] is False


def test_khong_xem_duoc_mot_trong_hai_ban_thi_404_nhu_khong_co(env):
    khong_co = run(env, right="TEST-CMP-KHONG-CO")
    bi_han_che = run(env, right=SECRET)
    assert khong_co.status_code == bi_han_che.status_code == 404
    assert khong_co.json() == bi_han_che.json()  # không lộ ra bản đó có tồn tại
    assert run(env, left=SECRET, right=NEW).status_code == 404
    assert env.db.execute(select(func.count()).select_from(CompareRun)).scalar_one() == 0


def test_ban_bi_cach_ly_thi_an(env):
    env.db.execute(Document.__table__.update().where(Document.doc_id == NEW).values(quarantined=True))
    assert run(env).status_code == 404


def test_hai_ban_phai_khac_nhau_va_dung_che_do(env):
    assert run(env, left=NEW, right=NEW).status_code == 422
    assert env.call("POST", "", json={}).status_code == 422
    assert env.call("POST", "", json={"leftDocId": OLD, "rightDocId": NEW, "document": "x"}).status_code == 422
    assert env.call("POST", "", json={"leftDocId": OLD}).status_code == 422


def test_chua_dang_nhap_bi_401(env):
    assert env.client.post("/api/compare", json={"leftDocId": OLD, "rightDocId": NEW}).status_code == 401


# ------------------------------------------------------------------ tìm bản theo mốc ngày


def by_date(env, **kw):
    return env.call("POST", "", json={"document": NEW, **kw})


def test_hai_moc_ngay_chon_dung_ban_co_hieu_luc(env):
    b = by_date(env, fromDate="2025-06-30", toDate="2026-06-30").json()
    assert (b["left"]["docId"], b["right"]["docId"]) == (OLD, NEW)


def test_nhac_ten_van_ban_va_khong_khai_ngay_thi_so_voi_ban_lien_truoc(env):
    assert by_date(env).json()["left"]["docId"] == OLD
    b = env.call("POST", "", json={"document": "01/2026/QĐ-CTA"}).json()  # theo số hiệu
    assert (b["left"]["docId"], b["right"]["docId"]) == (OLD, NEW)


def test_chi_khai_mot_moc_ngay(env):
    assert by_date(env, fromDate="2025-03-01").json()["right"]["docId"] == NEW  # đến bản đang hiệu lực
    b = by_date(env, toDate="2026-06-30").json()  # bản liền trước bản hiệu lực ngày đó
    assert b["left"]["docId"] == OLD


def test_hai_moc_cung_mot_ban_hoac_khong_co_ban_thi_loi_ro_rang(env):
    r = by_date(env, fromDate="2026-02-01", toDate="2026-09-01")
    assert r.status_code == 422 and "cùng rơi vào một bản" in r.json()["detail"]
    r = by_date(env, fromDate="2020-01-01", toDate="2026-09-01")
    assert r.status_code == 404 and "01/01/2020" in r.json()["detail"]


def test_chuoi_phien_ban_dung_o_ban_khong_xem_duoc(env):
    """Bản trước bị hạn chế: người dùng chỉ thấy chuỗi còn lại, nên không so sánh được và không biết vì sao."""
    env.db.execute(Document.__table__.update().where(Document.doc_id == OLD).values(
        visibility="han-che", allowed_roles=["vai-tro-khong-ai-co"]))
    r = by_date(env)
    assert r.status_code == 422 and "chưa có phiên bản nào khác" in r.json()["detail"] and OLD not in r.text


def test_nhieu_van_ban_khop_ten_thi_hoi_lai(env):
    r = env.call("POST", "", json={"document": "Quy chế nghỉ phép"})  # khớp cả OLD/NEW lẫn SECRET/MAT (bản khác chuỗi)
    assert r.status_code == 422 and "Có nhiều văn bản khớp" in r.json()["detail"]
    assert SECRET not in r.json()["detail"]  # bản không xem được không xuất hiện


def test_goi_y_cap_van_ban(env):
    b = env.call("GET", "/documents").json()
    assert {"leftDocId": OLD, "rightDocId": NEW, "leftTitle": f"Quy chế nghỉ phép {OLD}",
            "rightTitle": f"Quy chế nghỉ phép {NEW}"} in b["pairs"]
    ids = {d["docId"] for d in b["documents"]}
    assert {OLD, NEW, MAT} <= ids and SECRET not in ids


# ------------------------------------------------------------------ giải thích từng thay đổi


def good(text="Số ngày phép năm tăng từ 12 lên 14 ngày."):
    return {"tom_tat": text, "doi_tuong_anh_huong": ["Người lao động đủ 12 tháng"], "vi_sao_quan_trong": "Tăng quyền lợi."}


def test_giai_thich_tung_thay_doi_va_luu_vao_ket_qua(env):
    b = run(env).json()
    idx = change(b, "Điều 3.")["index"]
    r = env.call("POST", f"/{b['id']}/explain", good(), json={"index": idx})
    assert r.status_code == 200, r.text
    assert r.json()["giaiThich"]["tomTat"].startswith("Số ngày phép năm tăng") and r.json()["giaiThich"]["doiTuongAnhHuong"]
    saved = env.db.get(CompareRun, b["id"]).result
    assert saved["explain_status"] == "ok"
    assert [c for c in saved["changes"] if c["index"] == idx][0]["giai_thich"]["tom_tat"].startswith("Số ngày")
    [a] = audit_since_start(env.db, "compare_explain")
    assert a.detail["ok"] is True and a.detail["index"] == idx and "tăng" not in str(a.detail)


def test_giai_thich_co_con_so_bia_thi_bi_bo(env):
    b = run(env).json()
    idx = change(b, "Điều 3.")["index"]
    r = env.call("POST", f"/{b['id']}/explain", good("Số ngày phép tăng từ 12 lên 21 ngày."), json={"index": idx})
    assert r.status_code == 502 and "21" in r.json()["detail"]
    saved = env.db.get(CompareRun, b["id"]).result
    assert [c for c in saved["changes"] if c["index"] == idx][0]["giai_thich"] is None


def test_muc_giu_nguyen_khong_can_giai_thich(env):
    b = env.call("POST", "", json={"leftDocId": NEW, "rightDocId": MAT}).json()
    assert b["counts"]["sua"] >= 1
    r = env.call("POST", f"/{b['id']}/explain", good(), json={"index": 9999})
    assert r.status_code == 422


def test_van_ban_mat_voi_model_cloud_khong_duoc_giai_thich(env, monkeypatch):
    class Cloud(ScriptedLLM):
        model = "claude-haiku-5-5"

    monkeypatch.setattr(ex, "get_compare_llm", lambda: Cloud([]))
    b = env.call("POST", "", json={"leftDocId": NEW, "rightDocId": MAT}).json()  # so sánh tất định vẫn chạy
    assert b["right"]["classified"] is True and b["counts"]["sua"] >= 1
    idx = [c for c in b["changes"] if c["loai"] == "sua"][0]["index"]
    r = env.call("POST", f"/{b['id']}/explain", good(), json={"index": idx})
    assert r.status_code == 403 and "cloud" in r.json()["detail"]
    r = env.call("POST", "", json={"leftDocId": NEW, "rightDocId": MAT, "explain": True})  # một lần, có explain
    assert r.status_code == 200 and r.json()["explainStatus"] == "skipped_classified"


def test_explain_mot_lan_khi_tao(env):
    replies = [good()] * 11  # 7 sửa + 4 thêm
    b = env.call("POST", "", *replies, json={"leftDocId": OLD, "rightDocId": NEW, "explain": True}).json()
    done = [c for c in b["changes"] if c["giaiThich"]]
    # các lời giải thích có "21"/số lạ bị bỏ, những cái chỉ có 12 và 14 giữ lại: ít nhất phải có mục Điều 3
    assert any(c["label"].startswith("Điều 3.") for c in done) and b["explainStatus"] == "ok"
    assert b["model"] == "fake"


def test_model_chua_cau_hinh_thi_503(env, monkeypatch):
    monkeypatch.undo()  # trả get_compare_llm bản thật
    monkeypatch.setattr(settings, "compare_llm", "khong-co")
    r = env.call("POST", "", json={"leftDocId": OLD, "rightDocId": NEW, "explain": True})
    assert r.status_code == 503


# ------------------------------------------------------------------ quyền theo chủ và xuất docx


def test_chi_chu_lan_so_sanh_xem_va_xuat_duoc(env):
    b = run(env).json()
    assert env.call("GET", f"/{b['id']}/export.docx", who=OTHER).status_code == 404
    assert env.call("POST", f"/{b['id']}/explain", good(), who=OTHER, json={"index": 0}).status_code == 404
    assert env.call("GET", "/khong-co/export.docx").status_code == 404


def test_het_quyen_xem_ban_nao_thi_khong_xuat_duoc(env):
    b = run(env).json()
    env.db.execute(Document.__table__.update().where(Document.doc_id == OLD).values(
        visibility="han-che", allowed_roles=["vai-tro-khong-ai-co"]))
    assert env.call("GET", f"/{b['id']}/export.docx").status_code == 404


def test_xuat_docx_co_bang_so_sanh_va_ghi_audit(env):
    b = run(env).json()
    idx = change(b, "Điều 3.")["index"]
    env.call("POST", f"/{b['id']}/explain", good(), json={"index": idx})
    r = env.call("GET", f"/{b['id']}/export.docx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert "wordprocessingml" in r.headers["content-type"] and "so-sanh-TEST-CMP-OLD-TEST-CMP-NEW.docx" in r.headers["content-disposition"]
    doc = DocxDocument(BytesIO(r.content))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "BẢNG SO SÁNH SỬA ĐỔI" in text and "7 mục sửa, 4 mục thêm mới" in text
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    assert any(c.startswith("Điều 3. Số ngày nghỉ phép năm") for c in cells)
    assert any("Số ngày phép năm tăng từ 12 lên 14" in c for c in cells)  # lời giải thích đã duyệt số
    assert any("12" in c and "14" in c for c in cells)
    assert "chưa được ai duyệt" in text
    assert len(audit_since_start(env.db, "compare_export")) == 1


def test_duong_chat_khong_nhan_van_ban_mat(env):
    """MCP (kết quả đi tới model chat, có thể là cloud) gọi với allow_classified_text=False: văn bản Mật bị chặn."""
    from app.compare import service
    from app.rag.acl import load_principal

    p = load_principal(env.db, EMAIL)
    with pytest.raises(service.CompareError) as e:
        service.compare_documents(env.db, p, NEW, MAT, allow_classified_text=False)
    assert e.value.status_code == 403 and "portal" in e.value.message
    assert service.compare_documents(env.db, p, OLD, NEW, allow_classified_text=False)["counts"]["sua"] == 7
