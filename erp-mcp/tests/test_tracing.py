"""ADR-011: erp-mcp gắn trace_id vào audit và cùng trace với knowledge-mcp trong một lượt chat."""

import anyio
import pytest
from sqlalchemy import create_engine, inspect, select, text

from erp_mcp import server, tracing
from erp_mcp.models import AuditLog
from tests.test_tools import Ctx, wired  # noqa: F401  (fixture)


@pytest.fixture(name="sink")
def _sink():
    s = tracing.ListSink()
    tracing.set_sink(s)
    yield s
    tracing.set_sink(None)


def test_trace_id_tu_ma_tin_nhan_giong_backend():
    # Cùng giá trị với backend/tests/test_tracing.py: hai server suy ra cùng một trace cho cùng một tin nhắn.
    assert tracing.trace_id_from_message("msg-123") == "95f2bbb4c5d297c742a810e8d11fb432"
    assert tracing.trace_id_from_message("{{LIBRECHAT_BODY_MESSAGEID}}") is None


def test_tool_ghi_trace_id_vao_audit_va_span(wired, Session, sink):  # noqa: F811
    headers = {"Authorization": "Bearer tok-son", "X-LibreChat-Message-Id": "msg-123",
               "X-LibreChat-Conversation-Id": "conv-9"}
    anyio.run(lambda: server.project_overview("PNC", Ctx(headers)))
    with Session() as db:
        last = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert last.trace_id == "95f2bbb4c5d297c742a810e8d11fb432"
    (s,) = sink.spans
    assert s.trace_id == last.trace_id and s.name == "mcp.tool" and s.user_email == "son.trinh@cty-a.example"
    assert s.attrs["mcp.tool"] == "project_overview" and s.attrs["event"] == "project_view"
    assert s.attrs["project"] == "DA-2026-07" and s.attrs["librechat.conversation_id"] == "conv-9"
    assert "Tài chính" not in str(s.attrs)  # span không chứa nội dung kết quả


def test_traceparent_duoc_uu_tien(wired, sink):  # noqa: F811
    tid, sid = "4bf92f3577b34da6a3ce929d0e0e4736", "00f067aa0ba902b7"
    anyio.run(lambda: server.list_projects(Ctx({"Authorization": "Bearer tok-son", "traceparent": f"00-{tid}-{sid}-01",
                                                "X-LibreChat-Message-Id": "msg-123"})))
    assert sink.spans[0].trace_id == tid and sink.spans[0].parent_id == sid


def test_tu_choi_van_co_span(wired, sink):  # noqa: F811
    out = anyio.run(lambda: server.list_projects(Ctx({})))
    assert out.startswith("Từ chối truy cập") and sink.spans[0].attrs["auth"] == "denied"
    assert len(sink.spans[0].trace_id) == 32


def test_them_cot_trace_id_cho_db_cu(tmp_path):
    eng = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE audit_logs (id INTEGER PRIMARY KEY, at DATETIME, email VARCHAR(200), "
                       "tool VARCHAR(50), args TEXT, event VARCHAR(30), project_code VARCHAR(20), detail TEXT)"))
    tracing.ensure_audit_column(eng)
    tracing.ensure_audit_column(eng)  # chạy lại không lỗi
    assert "trace_id" in {c["name"] for c in inspect(eng).get_columns("audit_logs")}
