"""Trace cho erp-mcp (ADR-011). Bản rút gọn của backend/app/tracing.py: erp-mcp là dự án tách riêng, không import
được backend.

- Mỗi lời gọi tool là một span gốc `mcp.tool`. trace_id lấy theo thứ tự: header `traceparent` > mã tin nhắn
  LibreChat (`X-LibreChat-Message-Id`) > sinh mới. Cách suy từ mã tin nhắn PHẢI giống hệt backend, để các tool của
  knowledge-mcp và erp-mcp trong cùng một lượt chat chung một trace.
- trace_id luôn được ghi vào audit_logs của ERP. Span chỉ được ghi khi có `ERP_TRACE_DATABASE_URL` (bảng
  `trace_spans` của backend): bảng span là nơi tập trung, dữ liệu nghiệp vụ ERP vẫn ở DB riêng.
- Span chỉ có số đo (tool, sự kiện, mã dự án, độ trễ), không có nội dung kết quả.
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
from typing import Any

log = logging.getLogger("erp-mcp.tracing")

SERVICE = "erp-mcp"
H_MESSAGE = "x-librechat-message-id"
H_CONVERSATION = "x-librechat-conversation-id"
_TRACEPARENT = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}$")


def parse_traceparent(value: str | None) -> tuple[str, str] | None:
    m = _TRACEPARENT.match((value or "").strip().lower())
    if not m or set(m.group(1)) == {"0"} or set(m.group(2)) == {"0"}:
        return None
    return m.group(1), m.group(2)


def trace_id_from_message(message_id: str | None) -> str | None:
    """PHẢI giống hệt backend/app/tracing.py::trace_id_from_message."""
    v = (message_id or "").strip()
    if not v or "{{" in v or len(v) > 200:
        return None
    return hashlib.sha256(f"librechat:{v}".encode()).hexdigest()[:32]


@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_id: str | None
    name: str
    user_email: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)
    status: str = "ok"
    start_ts: datetime = field(default_factory=lambda: datetime.now(UTC))
    duration_ms: int = 0

    def set(self, **attrs: Any) -> Span:
        for k, v in attrs.items():
            self.attrs[k] = v[:300] if isinstance(v, str) else v
        return self

    def to_row(self) -> dict[str, Any]:
        return {"trace_id": self.trace_id, "span_id": self.span_id, "parent_id": self.parent_id, "name": self.name,
                "service": SERVICE, "start_ts": self.start_ts, "duration_ms": self.duration_ms,
                "status": self.status, "user_email": self.user_email, "attrs": self.attrs}


_current: ContextVar[Span | None] = ContextVar("erp_current_span", default=None)


def current() -> Span | None:
    return _current.get()


def current_trace_id() -> str | None:
    s = _current.get()
    return s.trace_id if s else None


@contextmanager
def tool_span(headers: dict[str, str], tool: str) -> Iterator[Span]:
    h = {k.lower(): v for k, v in (headers or {}).items()}
    parsed = parse_traceparent(h.get("traceparent"))
    from_msg = trace_id_from_message(h.get(H_MESSAGE))
    tid, pid = parsed if parsed else (from_msg or secrets.token_hex(16), None)
    s = Span(tid, secrets.token_hex(8), pid, "mcp.tool")
    s.set(**{"mcp.server": SERVICE, "mcp.tool": tool})
    conv = (h.get(H_CONVERSATION) or "").strip()
    if conv and "{{" not in conv:
        s.set(**{"librechat.conversation_id": conv[:64]})
    if from_msg and not parsed:
        s.set(**{"librechat.message_id": h[H_MESSAGE].strip()[:64]})
    token = _current.set(s)
    t0 = time.perf_counter()
    try:
        yield s
    except BaseException as e:
        s.status = "error"
        s.set(**{"error.type": type(e).__name__})
        raise
    finally:
        _current.reset(token)
        s.duration_ms = int((time.perf_counter() - t0) * 1000)
        get_sink().emit(s)


# ------------------------------------------------------------------ nơi ghi


class NullSink:
    def emit(self, s: Span) -> None:
        pass


class ListSink:
    def __init__(self) -> None:
        self.spans: list[Span] = []

    def emit(self, s: Span) -> None:
        self.spans.append(s)


class DbSink:
    """Ghi vào trace_spans của backend ở luồng nền. DB backend tắt không làm chậm tool."""

    def __init__(self, url: str) -> None:
        from sqlalchemy import JSON, Column, DateTime, Integer, MetaData, String, Table, create_engine

        kwargs = {"connect_args": {"connect_timeout": 3}} if url.startswith("postgresql") else {}
        self._engine = create_engine(url, pool_pre_ping=True, **kwargs)
        # Khai lại cột tối thiểu thay vì import model của backend (hai dự án tách biệt).
        self._table = Table(
            "trace_spans", MetaData(),
            Column("id", Integer, primary_key=True), Column("trace_id", String(32)), Column("span_id", String(16)),
            Column("parent_id", String(16)), Column("name", String(64)), Column("service", String(32)),
            Column("start_ts", DateTime(timezone=True)), Column("duration_ms", Integer), Column("status", String(8)),
            Column("user_email", String(255)), Column("attrs", JSON),
        )
        self._q: queue.Queue[Span] = queue.Queue(maxsize=2000)
        threading.Thread(target=self._run, name="erp-trace-writer", daemon=True).start()

    def emit(self, s: Span) -> None:
        try:
            self._q.put_nowait(s)
        except queue.Full:
            pass

    def _run(self) -> None:
        while True:
            items = [self._q.get()]
            while len(items) < 200:
                try:
                    items.append(self._q.get(timeout=0.5))
                except queue.Empty:
                    break
            try:
                with self._engine.begin() as conn:
                    conn.execute(self._table.insert(), [s.to_row() for s in items])
            except Exception:  # trace không được làm hỏng gì
                log.warning("Không ghi được %d span vào DB trace", len(items), exc_info=True)


_sink = None


def get_sink():
    global _sink
    if _sink is None:
        from erp_mcp.config import settings

        _sink = DbSink(settings.trace_database_url) if settings.trace_database_url else NullSink()
    return _sink


def set_sink(sink) -> None:
    global _sink
    _sink = sink


def ensure_audit_column(engine) -> None:
    """Thêm cột trace_id vào audit_logs đã có sẵn (DB ERP tạo trước ADR-011). Chạy lại bao nhiêu lần cũng được."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    if not insp.has_table("audit_logs"):
        return
    if "trace_id" not in {c["name"] for c in insp.get_columns("audit_logs")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE audit_logs ADD COLUMN trace_id VARCHAR(32)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_audit_logs_trace_id ON audit_logs (trace_id)"))
