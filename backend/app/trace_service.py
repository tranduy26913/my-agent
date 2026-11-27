"""Nghiệp vụ cho /api/admin/traces (ADR-011, docs/15 mục 4.4). Không phụ thuộc FastAPI.

Trace chỉ có số đo. Dòng audit cùng trace_id được trả kèm qua đúng bộ lọc danh sách trắng của trang Nhật ký
(admin_service.safe_detail), nên trang trace không lộ thêm nội dung nào so với trang Nhật ký.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import Integer, and_, cast, func, select
from sqlalchemy.orm import Session

from app import admin_service
from app.models import AuditLog, TraceSpan

TRACE_ID = re.compile(r"^[0-9a-f]{32}$")


@dataclass(frozen=True)
class TraceSummary:
    trace_id: str
    start_ts: datetime
    duration_ms: int
    spans: int
    errors: int
    root: str  # tên tool MCP hoặc đường dẫn HTTP của span gốc
    services: list[str]
    user_email: str | None


@dataclass(frozen=True)
class TraceList:
    items: list[TraceSummary]
    next_cursor: str | None  # ISO start_ts của trace cuối, truyền lại làm `before`


@dataclass(frozen=True)
class SpanRow:
    span_id: str
    parent_id: str | None
    name: str
    service: str
    start_ts: datetime
    duration_ms: int
    status: str
    user_email: str | None
    attrs: dict


@dataclass(frozen=True)
class TraceDetail:
    trace_id: str
    spans: list[SpanRow]
    audit: list[admin_service.AuditRow]


def _label(name: str, attrs: dict) -> str:
    if name == "mcp.tool":
        return f"{attrs.get('mcp.server', 'mcp')} · {attrs.get('mcp.tool', '?')}"
    if name == "http.request":
        return f"{attrs.get('http.request.method', '')} {attrs.get('http.route', '')}".strip()
    return name


def list_traces(
    db: Session,
    *,
    user: str | None = None,
    service: str | None = None,
    only_errors: bool = False,
    since: date | None = None,
    until: date | None = None,
    before: datetime | None = None,
    limit: int = 50,
) -> TraceList:
    limit = max(1, min(limit, 200))
    span_end = TraceSpan.start_ts + func.make_interval(0, 0, 0, 0, 0, 0, TraceSpan.duration_ms / 1000.0)
    end_expr = func.max(span_end)
    start = func.min(TraceSpan.start_ts).label("start")
    errors = func.sum(cast(TraceSpan.status == "error", Integer)).label("errors")
    stmt = (
        select(
            TraceSpan.trace_id, start, end_expr.label("end"), func.count().label("n"), errors,
            func.array_agg(func.distinct(TraceSpan.service)).label("services"),
            func.max(TraceSpan.user_email).label("user_email"),
        )
        .group_by(TraceSpan.trace_id)
        .order_by(start.desc())
        .limit(limit + 1)
    )
    if since:
        stmt = stmt.where(TraceSpan.start_ts >= datetime(since.year, since.month, since.day, tzinfo=UTC))
    if until:
        stmt = stmt.where(
            TraceSpan.start_ts < datetime(until.year, until.month, until.day, tzinfo=UTC) + timedelta(days=1)
        )
    having = []
    if before:
        having.append(func.min(TraceSpan.start_ts) < before)
    if only_errors:
        having.append(func.sum(cast(TraceSpan.status == "error", Integer)) > 0)
    if user and user.strip():
        like = f"%{_escape_like(user.strip())}%"
        having.append(func.max(TraceSpan.user_email).ilike(like, escape="\\"))
    if service:
        having.append(func.bool_or(TraceSpan.service == service))
    if having:
        stmt = stmt.having(and_(*having))

    rows = db.execute(stmt).all()
    more = len(rows) > limit
    rows = rows[:limit]
    roots = _roots(db, [r.trace_id for r in rows])
    items = [
        TraceSummary(
            r.trace_id, r.start, max(0, int((r.end - r.start).total_seconds() * 1000)), r.n,
            int(r.errors or 0),
            roots.get(r.trace_id, "?"), sorted(s for s in r.services if s), r.user_email,
        )
        for r in rows
    ]
    return TraceList(items, items[-1].start_ts.isoformat() if more and items else None)


def _roots(db: Session, trace_ids: list[str]) -> dict[str, str]:
    """Nhãn span gốc sớm nhất của mỗi trace (span không có cha, hoặc có cha ở dịch vụ khác chưa ghi span)."""
    if not trace_ids:
        return {}
    rows = db.execute(
        select(TraceSpan.trace_id, TraceSpan.span_id, TraceSpan.parent_id, TraceSpan.name, TraceSpan.attrs,
               TraceSpan.start_ts)
        .where(TraceSpan.trace_id.in_(trace_ids))
        .order_by(TraceSpan.start_ts)
    ).all()
    ids = {(r.trace_id, r.span_id) for r in rows}
    out: dict[str, str] = {}
    for r in rows:
        if r.trace_id not in out and (r.parent_id is None or (r.trace_id, r.parent_id) not in ids):
            out[r.trace_id] = _label(r.name, r.attrs or {})
    return out


def get_trace(db: Session, trace_id: str) -> TraceDetail | None:
    spans = db.execute(
        select(TraceSpan).where(TraceSpan.trace_id == trace_id).order_by(TraceSpan.start_ts, TraceSpan.id)
    ).scalars().all()
    audit_rows = db.execute(
        select(AuditLog.id, AuditLog.ts, AuditLog.event, AuditLog.detail, admin_service._actor_expr())
        .where(AuditLog.trace_id == trace_id)
        .order_by(AuditLog.id)
    ).all()
    if not spans and not audit_rows:
        return None
    audit = [
        admin_service.to_row(id_, ts, event, detail, actor, trace_id)
        for id_, ts, event, detail, actor in audit_rows
    ]
    return TraceDetail(
        trace_id,
        [SpanRow(s.span_id, s.parent_id, _label(s.name, s.attrs or {}), s.service, s.start_ts, s.duration_ms,
                 s.status, s.user_email, s.attrs or {}) for s in spans],
        audit,
    )


def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

