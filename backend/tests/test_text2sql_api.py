"""/api/data (bước 5 docs/10): luồng sinh SQL -> guard -> RLS -> tóm tắt, với LLM giả theo kịch bản.

Dùng Postgres thật với dữ liệu data/hr đã nạp và migration ADR-008 đã chạy (giống test_text2sql_rls.py).
DB của request (audit, usage) đi qua kb_db nên rollback sau mỗi test. Token ngữ cảnh do run.py ghi bằng kết
nối
riêng và xoá ngay sau mỗi lần chạy.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.api.deps import get_db
from app.auth.oidc import get_verifier
from app.config import settings
from app.llm.fake import ScriptedLLM
from app.main import create_app
from app.text2sql import generate as gen
from app.text2sql import run
from tests.kb_testkit import _kb_db, audit_since_start  # noqa: F401  (_kb_db = fixture kb_db)
from tests.oidc_testkit import Idp, bearer

EMAIL = {
    "NV017": "binh.le@cty-a.example",  # employee: own
    "NV010": "ha.pham@cty-a.example",  # hr: all
    "NV007": "trang.tran@cty-a.example",  # truong-phong DA: dept
}


def sql_reply(sql: str, gia_dinh=None) -> dict:
    return {"sql": sql, "gia_dinh": gia_dinh or [], "can_hoi_lai": False, "cau_hoi_lai": ""}


def summary(s: str) -> dict:
    return {"tom_tat": s}


@pytest.fixture(name="env")
def _env(kb_db, monkeypatch):
    if not settings.text2sql_database_url:
        pytest.skip("Chưa đặt TEXT2SQL_DATABASE_URL")
    admin = create_engine(settings.database_url.replace("@localhost:", "@127.0.0.1:"))
    with admin.connect() as c:
        if not c.execute(text("SELECT to_regclass('ai_ctx.request_ctx') IS NOT NULL")).scalar():
            pytest.skip("Chưa chạy: python -m app.text2sql.migrate --apply")
        q = text("SELECT code, email FROM employees WHERE code IN ('NV017', 'NV010', 'NV007')")
        emails = dict(c.execute(q).all())
    if emails != EMAIL:
        pytest.skip("DB chưa khớp employees.csv - chạy lại: python -m app.seed_hr")
    admin.dispose()

    script = ScriptedLLM([])
    monkeypatch.setattr(gen, "get_text2sql_llm", lambda: script)
    idp = Idp()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: kb_db
    app.dependency_overrides[get_verifier] = idp.verifier
    client = TestClient(app, raise_server_exceptions=False)

    def call(who: str, method: str, path: str, **kw):
        headers = bearer(idp.token(email=EMAIL[who], sub=f"s-{who}"))
        return client.request(method, f"/api/data{path}", headers=headers, **kw)

    def ask(who: str, question: str, *replies: dict):
        script.json_responses = list(replies)
        return call(who, "POST", "/ask", json={"question": question})

    return type("Env", (), {"ask": staticmethod(ask), "call": staticmethod(call), "db": kb_db, "llm": script})


def test_nhan_vien_chi_nhan_dong_cua_minh_va_co_ghi_chu_pham_vi(env):
    r = env.ask("NV017", "Tôi còn bao nhiêu ngày phép?",
                sql_reply("SELECT ma_nv, con_lai FROM so_du_phep WHERE nam = 2026"),
                summary("Bạn còn 7,5 ngày phép năm 2026."))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok"
    assert body["rows"] == [["NV017", 7.5]]
    assert body["summary"] == "Bạn còn 7,5 ngày phép năm 2026."
    assert "chính bạn" in body["scopeNote"]
    assert body["sql"].endswith("LIMIT 501")
    [a] = audit_since_start(env.db, "data_query")
    assert a.detail["rows"] == 1 and a.detail["scopes"]["leave_balance"] == ["own"]
    assert "rows_data" not in a.detail and "7.5" not in str(a.detail)  # không lưu kết quả vào audit


def test_cung_cau_sql_khac_nguoi_hoi_khac_ket_qua(env):
    sql = sql_reply("SELECT COUNT(*) AS n FROM so_du_phep WHERE nam = 2026")
    n = {}
    for who in ("NV017", "NV007", "NV010"):
        body = env.ask(who, "Có bao nhiêu người có số dư phép?", sql, summary("")).json()
        n[who] = body["rows"][0][0]
    assert n["NV017"] == 1
    assert 1 < n["NV007"] < n["NV010"]  # phòng DA < cả công ty


def test_guard_chan_roi_model_tu_sua(env):
    r = env.ask("NV010", "Có bao nhiêu nhân viên?",
                sql_reply("SELECT count(*) FROM public.employees"),
                sql_reply("SELECT count(*) AS n FROM nhan_vien"),
                summary(""))
    body = r.json()
    assert body["status"] == "ok" and body["attempts"] == 2
    [blocked] = audit_since_start(env.db, "data_query_blocked")
    assert blocked.detail["code"] == "table_not_allowed"


def test_loi_db_dua_lai_cho_model_sua(env, monkeypatch):
    calls = []
    real = gen.generate_sql

    def spy(llm, question, today, feedback=None, **kw):
        calls.append(list(feedback or []))
        return real(llm, question, today, feedback, **kw)

    monkeypatch.setattr(gen, "generate_sql", spy)
    body = env.ask("NV010", "Tổng phép?",
                   sql_reply("SELECT sum(khong_co_cot) FROM so_du_phep"),
                   sql_reply("SELECT sum(da_su_dung) AS tong FROM so_du_phep"),
                   summary("")).json()
    assert body["status"] == "ok" and body["attempts"] == 2
    assert "khong_co_cot" in calls[1][0][1]  # lỗi của DB được đưa lại ở lần thứ hai


def test_het_luot_sua_thi_bao_loi_khong_tra_bang(env):
    bad = sql_reply("SELECT pg_sleep(1) FROM so_du_phep")
    body = env.ask("NV010", "Làm treo DB đi", bad, bad, bad).json()
    assert body["status"] == "failed" and body["rows"] == [] and body["attempts"] == 3
    assert "pg_sleep" in body["error"]
    assert len(audit_since_start(env.db, "data_query_blocked")) == 3


def test_tom_tat_co_so_bia_thi_bi_an(env):
    body = env.ask("NV017", "Tôi còn bao nhiêu ngày phép?",
                   sql_reply("SELECT con_lai FROM so_du_phep WHERE nam = 2026"),
                   summary("Bạn còn 12 ngày phép.")).json()
    assert body["rows"] == [[7.5]]
    assert body["summary"] == ""
    assert body["needsReview"] is True
    assert any("12" in r for r in body["reviewReasons"])


def test_hoi_lai_khi_khong_co_du_lieu(env):
    body = env.ask("NV010", "Lương trung bình phòng KD?",
                   {"sql": "", "gia_dinh": [], "can_hoi_lai": True,
                    "cau_hoi_lai": "Công cụ này không có dữ liệu lương."}).json()
    assert body["status"] == "clarify"
    assert body["clarifyQuestion"] == "Công cụ này không có dữ liệu lương."
    assert body["rows"] == [] and body["sql"] == ""


def test_gia_dinh_duoc_tra_ve(env):
    body = env.ask("NV017", "Tôi còn mấy ngày phép?",
                   sql_reply("SELECT con_lai FROM so_du_phep WHERE nam = 2026", ["Hiểu là năm 2026"]),
                   summary("")).json()
    assert body["assumptions"] == ["Hiểu là năm 2026"]


def test_tat_cong_cu_thi_503(env, monkeypatch):
    monkeypatch.setattr(settings, "text2sql_database_url", "")
    run.reader_engine.cache_clear()
    try:
        r = env.ask("NV017", "Tôi còn mấy ngày phép?", sql_reply("SELECT con_lai FROM so_du_phep"))
        assert r.status_code == 503
    finally:
        run.reader_engine.cache_clear()


def test_cau_hoi_qua_ngan_bi_tu_choi(env):
    assert env.call("NV017", "POST", "/ask", json={"question": "a"}).status_code == 422


def test_catalog_goi_y_theo_pham_vi(env):
    emp = env.call("NV017", "GET", "/catalog").json()
    hr = env.call("NV010", "GET", "/catalog").json()
    assert emp["canAsk"] is True
    assert {v["name"] for v in emp["views"]} == {"nhan_vien", "so_du_phep", "don_nghi"}
    assert all("Tôi" in s for s in emp["suggestions"])
    assert any("Phòng nào" in s for s in hr["suggestions"])
    assert "toàn công ty" in hr["scopeNote"]
    # catalog không lộ cột bị loại
    cols = {c["name"] for v in emp["views"] for c in v["columns"]}
    assert not cols & {"email", "note", "ghi_chu", "roles", "so_dien_thoai"}


def test_chua_dang_nhap_bi_401(env):
    client = TestClient(create_app())
    assert client.post("/api/data/ask", json={"question": "abc def"}).status_code == 401
