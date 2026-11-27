"""GET /api/admin/traces và /api/admin/traces/{id} (ADR-011). Dữ liệu trong transaction rollback, năm 2099."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app import tracing
from app.api.deps import Actor, get_admin, get_db
from app.main import create_app
from app.models import AuditLog, TraceSpan
from tests.kb_testkit import ADMIN_EMAIL, _kb_db  # noqa: F401  (_kb_db = fixture kb_db)

T1, T2 = "a" * 31 + "1", "b" * 31 + "2"


def ts(minute: int, ms: int = 0) -> datetime:
    return datetime(2099, 1, 5, 9, minute, tzinfo=UTC) + timedelta(milliseconds=ms)


@pytest.fixture(name="api")
def _api(kb_db):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: kb_db
    app.dependency_overrides[get_admin] = lambda: Actor(ADMIN_EMAIL)
    kb_db.add_all([
        # T1: một lượt chat gọi knowledge-mcp rồi erp-mcp (chung trace nhờ mã tin nhắn), có một bước lỗi
        TraceSpan(trace_id=T1, span_id="1" * 16, parent_id=None, name="mcp.tool", service="knowledge-mcp",
                  start_ts=ts(0), duration_ms=1200, status="ok", user_email="test.trace@test.example",
                  attrs={"mcp.server": "knowledge-mcp", "mcp.tool": "ask_knowledge"}),
        TraceSpan(trace_id=T1, span_id="2" * 16, parent_id="1" * 16, name="llm.call", service="knowledge-mcp",
                  start_ts=ts(0, 100), duration_ms=1000, status="error", user_email="test.trace@test.example",
                  attrs={"gen_ai.request.model": "qwen3-4b", "error.type": "ReadTimeout"}),
        TraceSpan(trace_id=T1, span_id="3" * 16, parent_id=None, name="mcp.tool", service="erp-mcp",
                  start_ts=ts(0, 2000), duration_ms=40, status="ok", user_email="test.trace@test.example",
                  attrs={"mcp.server": "erp-mcp", "mcp.tool": "project_overview"}),
        TraceSpan(trace_id=T2, span_id="4" * 16, parent_id="f" * 16, name="http.request", service="backend",
                  start_ts=ts(1), duration_ms=30, status="ok", user_email="khac@test.example",
                  attrs={"http.request.method": "POST", "http.route": "/api/kb/ask"}),
        AuditLog(ts=ts(0), event="rag_ask", trace_id=T1,
                 detail={"email": "test.trace@test.example", "question": "BÍ MẬT: lương của sếp?",
                         "found": True, "model": "local:qwen3-4b", "latency_ms": 1200}),
    ])
    kb_db.flush()
    return TestClient(app), kb_db


DAY = {"since": "2099-01-05", "until": "2099-01-05"}


def test_danh_sach_trace_gop_theo_trace_id(api):
    c, _ = api
    r = c.get("/api/admin/traces", params=DAY)
    assert r.status_code == 200
    items = {t["traceId"]: t for t in r.json()["items"]}
    assert set(items) == {T1, T2}
    t1 = items[T1]
    assert t1["spans"] == 3 and t1["errors"] == 1 and t1["services"] == ["erp-mcp", "knowledge-mcp"]
    assert t1["root"] == "knowledge-mcp · ask_knowledge" and t1["durationMs"] == 2040
    assert items[T2]["root"] == "POST /api/kb/ask"  # cha ở dịch vụ khác (portal) không có span -> coi là gốc
    assert r.json()["items"][0]["traceId"] == T2  # mới nhất trước


def test_loc_trace(api):
    c, _ = api
    ids = lambda **p: [t["traceId"] for t in c.get("/api/admin/traces", params={**DAY, **p}).json()["items"]]  # noqa: E731
    assert ids(onlyErrors="true") == [T1]
    assert ids(user="khac@") == [T2]
    assert ids(service="erp-mcp") == [T1]
    first = c.get("/api/admin/traces", params={**DAY, "limit": 1}).json()
    assert [t["traceId"] for t in first["items"]] == [T2] and first["nextCursor"]
    assert ids(before=first["nextCursor"]) == [T1]


def test_chi_tiet_trace_kem_audit_da_loc_noi_dung(api):
    c, _ = api
    r = c.get(f"/api/admin/traces/{T1}")
    assert r.status_code == 200
    body = r.json()
    names = [s["name"] for s in body["spans"]]
    assert names == ["knowledge-mcp · ask_knowledge", "llm.call", "erp-mcp · project_overview"]
    (a,) = body["audit"]
    assert a["event"] == "rag_ask" and a["traceId"] == T1
    assert "BÍ MẬT" not in r.text  # câu hỏi không lộ qua trang trace (cùng bộ lọc với Nhật ký)


def test_nhat_ky_tra_trace_id(api):
    c, _ = api
    items = c.get("/api/admin/audit", params={**DAY, "event": "rag_ask"}).json()["items"]
    assert items[0]["traceId"] == T1


def test_ma_trace_sai_va_khong_co(api):
    c, _ = api
    assert c.get("/api/admin/traces/xyz").status_code == 422
    assert c.get("/api/admin/traces/" + "c" * 32).status_code == 404


def test_audit_tu_gan_trace_id_dang_chay(kb_db):
    with tracing.span("http.request") as s:
        kb_db.add(AuditLog(event="rag_ask", detail={}))
        kb_db.flush()
    row = kb_db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    assert row.trace_id == s.trace_id


def test_can_quyen_admin():
    app = create_app()
    app.dependency_overrides[get_db] = lambda: None
    assert TestClient(app).get("/api/admin/traces").status_code == 401
