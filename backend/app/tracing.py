"""Trace xuyên dịch vụ (ADR-011): mỗi yêu cầu một trace_id, mỗi bước một span.

Dùng:

    with tracing.span("rag.retrieve", top_k=8) as s:
        hits = ...
        s.set(chunk_ids=[h.id for h in hits])

- Không có trace đang chạy thì `span()` tự mở trace mới (luồng nền, script).
- Span chỉ chứa SỐ ĐO. Nội dung (câu hỏi, SQL) nằm ở audit_logs, nối bằng trace_id (ADR-011 mục 4).
- Ghi span không bao giờ làm hỏng yêu cầu chính: lỗi ghi chỉ log, hàng đợi đầy thì bỏ span.
- Định dạng mã theo W3C Trace Context: trace_id 32 hex, span_id 16 hex, header `traceparent`.
"""

from __future__ import annotations

import hashlib
import logging
import queue
import re
import secrets
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from app.config import settings

log = logging.getLogger("tracing")

SERVICE = "backend"  # knowledge_mcp.main() đổi thành "knowledge-mcp"

_TRACEPARENT = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}$")
_MAX_STR = 300  # thuộc tính dạng chuỗi bị cắt ở độ dài này: span không phải nơi chứa nội dung


# ------------------------------------------------------------------ mã


def new_trace_id() -> str:
    return secrets.token_hex(16)


def new_span_id() -> str:
    return secrets.token_hex(8)


def parse_traceparent(value: str | None) -> tuple[str, str] | None:
    """(trace_id, parent_span_id) nếu header hợp lệ. Mã toàn số 0 là không hợp lệ theo W3C."""
    m = _TRACEPARENT.match((value or "").strip().lower())
    if not m or set(m.group(1)) == {"0"} or set(m.group(2)) == {"0"}:
        return None
    return m.group(1), m.group(2)


def trace_id_from_message(message_id: str | None) -> str | None:
    """trace_id suy từ mã tin nhắn LibreChat: mọi lời gọi MCP trong một lượt chat chung một trace.

    PHẢI giống hệt erp_mcp/tracing.py. Placeholder chưa được thay (còn "{{") hoặc rỗng thì trả None.
    """
    v = (message_id or "").strip()
    if not v or "{{" in v or len(v) > 200:
        return None
    return hashlib.sha256(f"librechat:{v}".encode()).hexdigest()[:32]


# Header LibreChat gửi kèm khi gọi MCP (librechat.yaml, mcpServers.*.requestHeaders, ADR-011 mục 2).
H_MESSAGE = "x-librechat-message-id"
H_CONVERSATION = "x-librechat-conversation-id"


def from_headers(headers: dict[str, str]) -> dict[str, Any]:
    """Tham số mở span gốc từ header đến: traceparent > mã tin nhắn LibreChat > sinh mới."""
    h = {k.lower(): v for k, v in (headers or {}).items()}
    attrs: dict[str, Any] = {}
    conv = (h.get(H_CONVERSATION) or "").strip()
    if conv and "{{" not in conv:
        attrs["librechat.conversation_id"] = conv[:64]
    parsed = parse_traceparent(h.get("traceparent"))
    if parsed:
        return {"trace_id": parsed[0], "parent_id": parsed[1], **attrs}
    from_msg = trace_id_from_message(h.get(H_MESSAGE))
    if from_msg:
        attrs["librechat.message_id"] = h[H_MESSAGE].strip()[:64]
        return {"trace_id": from_msg, "parent_id": None, **attrs}
    return {"trace_id": new_trace_id(), "parent_id": None, **attrs}


def sampled(trace_id: str) -> bool:
    """Lấy mẫu theo trace_id: cùng một trace thì mọi dịch vụ ra cùng một quyết định."""
    rate = settings.trace_sample_rate
    if rate >= 1:
        return True
    if rate <= 0:
        return False
    return int(trace_id[:8], 16) / 0xFFFFFFFF < rate


# ------------------------------------------------------------------ span


@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_id: str | None
    name: str
    service: str
    user_email: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    start_ts: datetime = field(default_factory=lambda: datetime.now(UTC))
    _t0: float = field(default_factory=time.perf_counter)
    duration_ms: int = 0
    recording: bool = True

    def set(self, **attrs: Any) -> Span:
        self.attrs.update({k: _clean(v) for k, v in attrs.items()})
        return self

    def error(self, exc: BaseException | str) -> Span:
        self.status = "error"
        self.attrs["error.type"] = exc if isinstance(exc, str) else type(exc).__name__
        return self

    def traceparent(self) -> str:
        return f"00-{self.trace_id}-{self.span_id}-01"

    def to_row(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id, "span_id": self.span_id, "parent_id": self.parent_id,
            "name": self.name[:64], "service": self.service[:32], "start_ts": self.start_ts,
            "duration_ms": self.duration_ms, "status": self.status,
            "user_email": (self.user_email or None) and self.user_email[:255], "attrs": self.attrs,
        }


def _clean(v: Any) -> Any:
    """Chỉ giữ kiểu đơn giản; chuỗi bị cắt ngắn, danh sách tối đa 50 phần tử."""
    if v is None or isinstance(v, bool | int | float):
        return v
    if isinstance(v, str):
        return v[:_MAX_STR]
    if isinstance(v, list | tuple | set):
        return [_clean(x) for x in list(v)[:50]]
    if isinstance(v, dict):
        return {str(k)[:64]: _clean(x) for k, x in list(v.items())[:30]}
    return str(v)[:_MAX_STR]


_current: ContextVar[Span | None] = ContextVar("current_span", default=None)


def current() -> Span | None:
    return _current.get()


def current_trace_id() -> str | None:
    s = _current.get()
    return s.trace_id if s else None


def outgoing_headers() -> dict[str, str]:
    """Header gắn vào request gọi ra dịch vụ khác (model local, OCR, STT)."""
    s = _current.get()
    return {"traceparent": s.traceparent()} if s else {}


def bind(name: str, fn, **attrs: Any):
    """Gói `fn` để chạy ở luồng nền (ThreadPoolExecutor không tự sao chép contextvars) trong span `name`,
    là con của span đang mở lúc gọi bind(). Job nền vì thế cùng trace với request đã tạo ra nó
    (ADR-011 mục 6)."""
    import contextvars

    ctx = contextvars.copy_context()

    def run(*args, **kwargs):
        def inner():
            with span(name, **attrs):
                return fn(*args, **kwargs)

        return ctx.run(inner)

    return run


def set_user(email: str | None) -> None:
    """Gắn người gọi cho span hiện tại và span gốc của nó (gọi sau khi xác thực xong)."""
    s = _current.get()
    while s is not None and email:
        s.user_email = s.user_email or email
        s = _parents.get(s.span_id)


# span_id -> span cha đang mở, để set_user() gắn được email lên span gốc. Xoá khi span đóng.
_parents: dict[str, Span] = {}


@contextmanager
def span(name: str, *, trace_id: str | None = None, parent_id: str | None = None,
         user_email: str | None = None, service: str | None = None, **attrs: Any) -> Iterator[Span]:
    """Mở một span. Có trace đang chạy thì là span con; truyền trace_id thì là span gốc của trace đó."""
    parent = None if trace_id else _current.get()
    if parent is not None:
        tid, pid = parent.trace_id, parent.span_id
        user_email = user_email or parent.user_email
        recording = parent.recording
    else:
        tid = trace_id or new_trace_id()
        pid = parent_id
        recording = settings.trace_enabled and sampled(tid)
    s = Span(tid, new_span_id(), pid, name, service or SERVICE, user_email, recording=recording)
    s.set(**attrs)
    if parent is not None:
        _parents[s.span_id] = parent
    token = _current.set(s)
    try:
        yield s
    except BaseException as e:
        s.error(e)
        raise
    finally:
        _current.reset(token)
        _parents.pop(s.span_id, None)
        s.duration_ms = int((time.perf_counter() - s._t0) * 1000)
        if s.recording:
            get_sink().emit(s)


# ------------------------------------------------------------------ nơi ghi


class SpanSink(Protocol):
    def emit(self, s: Span) -> None: ...


class ListSpanSink:
    """Dùng trong test."""

    def __init__(self) -> None:
        self.spans: list[Span] = []

    def emit(self, s: Span) -> None:
        self.spans.append(s)

    def names(self) -> list[str]:
        return [s.name for s in self.spans]


class DbSpanSink:
    """Đẩy span vào hàng đợi; một luồng nền ghi theo lô. Request không chờ DB."""

    def __init__(self, max_queue: int = 5000, batch: int = 200, interval: float = 1.0) -> None:
        self._q: queue.Queue[Span] = queue.Queue(maxsize=max_queue)
        self._batch, self._interval = batch, interval
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.dropped = 0

    def emit(self, s: Span) -> None:
        self._ensure_thread()
        try:
            self._q.put_nowait(s)
        except queue.Full:
            self.dropped += 1
            if self.dropped % 100 == 1:
                log.warning("Hàng đợi span đầy, đã bỏ %d span", self.dropped)

    def _ensure_thread(self) -> None:
        if self._thread is None:
            with self._lock:
                if self._thread is None:
                    self._thread = threading.Thread(target=self._run, name="trace-writer", daemon=True)
                    self._thread.start()

    def _run(self) -> None:
        while True:
            items = [self._q.get()]
            deadline = time.monotonic() + self._interval
            while len(items) < self._batch and (left := deadline - time.monotonic()) > 0:
                try:
                    items.append(self._q.get(timeout=left))
                except queue.Empty:
                    break
            self.write(items)

    def flush(self, timeout: float = 5.0) -> None:
        """Ghi hết những gì đang chờ (dùng khi tắt tiến trình và trong test)."""
        items: list[Span] = []
        while True:
            try:
                items.append(self._q.get_nowait())
            except queue.Empty:
                break
        if items:
            self.write(items)

    @staticmethod
    def write(items: list[Span]) -> None:
        from app.db import SessionLocal
        from app.models import TraceSpan

        try:
            with SessionLocal() as db:
                db.add_all([TraceSpan(**s.to_row()) for s in items])
                db.commit()
        except Exception:  # noqa: BLE001 - trace không được làm hỏng gì
            log.warning("Không ghi được %d span", len(items), exc_info=True)


_sink: SpanSink | None = None


def get_sink() -> SpanSink:
    global _sink
    if _sink is None:
        _sink = DbSpanSink()
    return _sink


def set_sink(sink: SpanSink | None) -> None:
    """Test thay bằng ListSpanSink; None = về mặc định."""
    global _sink
    _sink = sink


# ------------------------------------------------------------------ middleware

# Không trace chính trang xem trace (mở trang là sinh trace mới, làm nhiễu danh sách) và kiểm tra sức khoẻ.
_SKIP_PATHS = ("/healthz", "/readyz", "/health", "/api/admin/traces")
_UNMATCHED = "(không khớp route)"


def route_template(scope) -> str:
    """Mẫu đường dẫn đầy đủ, vd /api/ocr/jobs/{job_id}.

    FastAPI >= 0.16x gắn router con lồng nhau: `scope["route"].path` chỉ còn phần sau tiền tố
    (/jobs/{job_id}).
    Ghép lại tiền tố từ đường dẫn thật: bỏ đi số đoạn cuối bằng số đoạn của mẫu.
    """
    route = scope.get("route")
    if route is None:
        return _UNMATCHED
    tpl = getattr(route, "path", None) or ""  # @router.get("") có mẫu rỗng: cả đường dẫn là tiền tố
    path = scope.get("path", "")
    n = len([p for p in tpl.split("/") if p])
    segs = [p for p in path.split("/") if p]
    if "{" in tpl and ":path}" in tpl or n > len(segs):
        return tpl  # tham số kiểu path chứa "/": không tách được, giữ phần đã biết
    prefix = "/".join(segs[: len(segs) - n])
    return f"/{prefix}{tpl}" if prefix else tpl


class TraceMiddleware:
    """ASGI thuần (không dùng BaseHTTPMiddleware): mở span gốc `http.request` cho mỗi request.

    Nhận `traceparent` từ BFF của portal; không có thì sinh mới. Trả lại header `x-trace-id` để portal hiện
    được mã trace khi có lỗi. Endpoint đồng bộ chạy trong threadpool của anyio vẫn thấy span này
    (contextvars được sao chép sang luồng).
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("path", "").startswith(_SKIP_PATHS):
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        parsed = parse_traceparent(headers.get("traceparent"))
        tid, pid = parsed if parsed else (None, None)
        with span("http.request", trace_id=tid or new_trace_id(), parent_id=pid,
                  **{"http.request.method": scope.get("method", "")}) as s:

            async def send_with_trace(message) -> None:
                if message["type"] == "http.response.start":
                    status = int(message.get("status", 0))
                    s.set(**{"http.response.status_code": status})
                    if status >= 500:
                        s.error(f"http_{status}")
                    message.setdefault("headers", [])
                    message["headers"] = [*message["headers"], (b"x-trace-id", s.trace_id.encode())]
                await send(message)

            try:
                await self.app(scope, receive, send_with_trace)
            except BaseException:
                # Lỗi chưa bắt: ServerErrorMiddleware (ngoài lớp này) dựng phản hồi 500, không qua send ở đây.
                s.set(**{"http.response.status_code": 500})
                raise
            finally:
                # Mẫu đường dẫn (vd /api/ocr/jobs/{job_id}) thay vì đường dẫn thật: gọn, không lộ mã.
                # Không khớp route nào thì không ghi đường dẫn, vì ai cũng gửi được chuỗi tuỳ ý vào đó.
                s.set(**{"http.route": route_template(scope)})


# ------------------------------------------------------------------ audit, usage, DB


def install_orm_hooks() -> None:
    """Dòng audit_logs / usage_logs nào chưa có trace_id thì lấy từ trace đang chạy (ADR-011 mục 5)."""
    from sqlalchemy import event

    from app.models import AuditLog, UsageLog

    def fill(_mapper, _conn, target) -> None:
        if getattr(target, "trace_id", None) is None:
            target.trace_id = current_trace_id()

    for model in (AuditLog, UsageLog):
        if not event.contains(model, "before_insert", fill):
            event.listen(model, "before_insert", fill)


def migrate(engine=None) -> None:
    """Tạo trace_spans và thêm cột trace_id vào bảng có sẵn. Chạy lại bao nhiêu lần cũng được."""
    from sqlalchemy import text

    from app.models import TraceSpan

    if engine is None:
        from app.db import engine
    TraceSpan.__table__.create(bind=engine, checkfirst=True)
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as conn:
        for table in ("audit_logs", "usage_logs"):
            exists = conn.execute(text("SELECT to_regclass(:t)"), {"t": table}).scalar()
            if exists:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS trace_id varchar(32)"))
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_trace_id ON {table} (trace_id)"))


def shutdown() -> None:
    """Ghi nốt span đang chờ khi tắt tiến trình, để trace của request cuối không mất span gốc."""
    sink = _sink
    if isinstance(sink, DbSpanSink):
        sink.flush()


def startup() -> None:
    """Chạy nền lúc khởi động: DB tắt không được chặn API (cùng kiểu prompt_service.startup)."""
    try:
        migrate()
    except Exception:  # noqa: BLE001
        log.exception("Không migrate được bảng trace")


install_orm_hooks()
