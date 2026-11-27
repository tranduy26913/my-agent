"""ADR-011: mã trace, cây span, middleware, truyền ngữ cảnh sang luồng. Không cần DB."""

import anyio
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import tracing
from app.config import settings


@pytest.fixture(name="sink")
def _sink():
    prev = tracing.get_sink()
    s = tracing.ListSpanSink()
    tracing.set_sink(s)
    yield s
    tracing.set_sink(prev)  # trả lại sink của conftest, không để test sau ghi span vào DB thật


# ---------------------------------------------------------------- mã


def test_traceparent_hop_le_va_khong_hop_le():
    tid, sid = "4bf92f3577b34da6a3ce929d0e0e4736", "00f067aa0ba902b7"
    assert tracing.parse_traceparent(f"00-{tid}-{sid}-01") == (tid, sid)
    assert tracing.parse_traceparent(f"00-{tid.upper()}-{sid}-01") == (tid, sid)
    for bad in [None, "", "abc", f"01-{tid}-{sid}", f"00-{'0' * 32}-{sid}-01", f"00-{tid}-{'0' * 16}-01",
                f"00-{tid[:-1]}-{sid}-01"]:
        assert tracing.parse_traceparent(bad) is None


def test_trace_id_tu_ma_tin_nhan_on_dinh_va_bo_placeholder():
    a = tracing.trace_id_from_message("msg-123")
    assert a == tracing.trace_id_from_message(" msg-123 ") and len(a) == 32
    assert a != tracing.trace_id_from_message("msg-124")
    # Giá trị cố định: erp_mcp/tracing.py phải ra đúng chuỗi này (test cùng tên ở erp-mcp/tests).
    assert a == "95f2bbb4c5d297c742a810e8d11fb432"
    for bad in [None, "", "  ", "{{LIBRECHAT_BODY_MESSAGEID}}", "x" * 201]:
        assert tracing.trace_id_from_message(bad) is None


def test_lay_mau_theo_trace_id(monkeypatch):
    monkeypatch.setattr(settings, "trace_sample_rate", 0.0)
    assert not tracing.sampled("f" * 32)
    monkeypatch.setattr(settings, "trace_sample_rate", 0.5)
    assert tracing.sampled("0" * 31 + "1") and not tracing.sampled("f" * 32)


# ---------------------------------------------------------------- span


def test_cay_span_va_thuoc_tinh(sink):
    with tracing.span("http.request", user_email="a@x.example"):
        with tracing.span("rag.retrieve", top_k=8) as child:
            child.set(chunk_ids=[1, 2, 3], note="x" * 1000)
    assert sink.names() == ["rag.retrieve", "http.request"]  # con đóng trước
    c, r = sink.spans
    assert c.trace_id == r.trace_id and c.parent_id == r.span_id and r.parent_id is None
    assert c.user_email == "a@x.example"  # kế thừa người gọi
    assert c.attrs["top_k"] == 8 and c.attrs["chunk_ids"] == [1, 2, 3]
    assert len(c.attrs["note"]) == 300  # span không phải nơi chứa nội dung
    assert tracing.current() is None


def test_loi_danh_dau_span_va_van_nem_tiep(sink):
    with pytest.raises(ValueError), tracing.span("llm.call"):
        raise ValueError("mất kết nối")
    assert sink.spans[0].status == "error" and sink.spans[0].attrs["error.type"] == "ValueError"


def test_set_user_gan_len_span_goc(sink):
    with tracing.span("mcp.tool"), tracing.span("auth"):
        tracing.set_user("b@x.example")
    assert [s.user_email for s in sink.spans] == ["b@x.example", "b@x.example"]


def test_tat_trace_thi_khong_ghi(sink, monkeypatch):
    monkeypatch.setattr(settings, "trace_enabled", False)
    with tracing.span("http.request"), tracing.span("llm.call") as s:
        assert s.trace_id  # vẫn có mã để gắn vào audit
    assert sink.spans == []


def test_outgoing_headers():
    assert tracing.outgoing_headers() == {}
    with tracing.span("x") as s:
        assert tracing.outgoing_headers() == {"traceparent": f"00-{s.trace_id}-{s.span_id}-01"}


def test_ngu_canh_sang_luong_cua_anyio(sink):
    def work():
        with tracing.span("db.query"):
            pass

    async def main():
        with tracing.span("mcp.tool"):
            await anyio.to_thread.run_sync(work)

    anyio.run(main)
    child, root = sink.spans
    assert child.trace_id == root.trace_id and child.parent_id == root.span_id


def test_ghi_span_loi_khong_lam_hong_request(monkeypatch):
    import app.db

    def boom():
        raise RuntimeError("DB tắt")

    monkeypatch.setattr(app.db, "SessionLocal", boom)
    tracing.DbSpanSink.write([tracing.Span("a" * 32, "b" * 16, None, "x", "backend")])  # không ném lỗi


def test_db_sink_bo_span_khi_hang_doi_day(monkeypatch):
    sink = tracing.DbSpanSink(max_queue=1)
    monkeypatch.setattr(sink, "_ensure_thread", lambda: None)  # không có luồng ghi -> hàng đợi không vơi
    s = tracing.Span("a" * 32, "b" * 16, None, "x", "backend")
    sink.emit(s)
    sink.emit(s)
    assert sink.dropped == 1


# ---------------------------------------------------------------- middleware


def _app():
    app = FastAPI()
    app.add_middleware(tracing.TraceMiddleware)

    @app.get("/items/{item_id}")
    def item(item_id: int):  # đồng bộ: chạy trong threadpool
        with tracing.span("db.query", rows=1):
            return {"trace": tracing.current_trace_id()}

    @app.get("/boom")
    def boom():
        raise RuntimeError("x")

    @app.get("/healthz")
    def health():
        return {}

    return app


def test_middleware_nhan_traceparent_va_tra_x_trace_id(sink):
    tid, sid = "4bf92f3577b34da6a3ce929d0e0e4736", "00f067aa0ba902b7"
    r = TestClient(_app()).get("/items/42", headers={"traceparent": f"00-{tid}-{sid}-01"})
    assert r.headers["x-trace-id"] == tid and r.json()["trace"] == tid
    child, root = sink.spans
    assert root.name == "http.request" and root.parent_id == sid and child.parent_id == root.span_id
    assert root.attrs["http.route"] == "/items/{item_id}"  # mẫu đường dẫn, không phải /items/42
    assert root.attrs["http.response.status_code"] == 200 and root.status == "ok"


def test_middleware_sinh_ma_moi_va_bao_loi_500(sink):
    c = TestClient(_app(), raise_server_exceptions=False)
    r = c.get("/boom", headers={"traceparent": "garbage"})
    assert r.status_code == 500  # lỗi chưa bắt: phản hồi do Starlette dựng ở lớp ngoài, không có x-trace-id
    root = sink.spans[-1]
    assert root.status == "error" and root.attrs["error.type"] == "RuntimeError"
    assert root.attrs["http.response.status_code"] == 500 and len(root.trace_id) == 32


def test_middleware_ghi_du_tien_to_cua_router(sink):
    from fastapi import APIRouter

    app = FastAPI()
    app.add_middleware(tracing.TraceMiddleware)
    r = APIRouter()

    @r.get("/jobs/{job_id}")
    def job(job_id: str):
        return {}

    @r.get("/")
    def root():
        return {}

    me = APIRouter()

    @me.get("")  # như /api/me, /api/prompts: mẫu đường dẫn rỗng
    def get_me():
        return {}

    app.include_router(r, prefix="/api/ocr")
    app.include_router(me, prefix="/api/me")
    c = TestClient(app)
    c.get("/api/ocr/jobs/abc")
    c.get("/api/ocr/")
    c.get("/api/me")
    c.get("/khong-co/123")
    routes = [s.attrs["http.route"] for s in sink.spans]
    assert routes == ["/api/ocr/jobs/{job_id}", "/api/ocr/", "/api/me", "(không khớp route)"]


def test_middleware_bo_qua_health(sink):
    TestClient(_app()).get("/healthz")
    assert sink.spans == []


def test_set_user_tu_luong_dependency_len_span_goc(sink):
    from fastapi import Depends

    app = FastAPI()
    app.add_middleware(tracing.TraceMiddleware)

    def who() -> str:  # dependency đồng bộ: chạy ở luồng khác, như OidcVerifier.identity()
        tracing.set_user("c@x.example")
        return "c"

    @app.get("/me")
    def me(_w: str = Depends(who)):
        return {}

    TestClient(app).get("/me")
    assert sink.spans[0].user_email == "c@x.example"
