"""Chạy một câu SELECT bằng role ai_reader, dưới đúng phạm vi của người hỏi (ADR-008 điểm 4).

File này CHỈ lo phần quyền và thực thi. Chưa có:
- kiểm SQL bằng sqlglot (guard.py, docs/10 mục 4.3). Vì vậy run_select() chưa được nối vào API.
- sinh SQL bằng LLM (generate.py), audit, UsageLog (service.py).

Luồng mỗi lần chạy (mỗi lần một token mới):
  1. engine `agent`     : INSERT ngữ cảnh + token vào ai_ctx.request_ctx, COMMIT
  2. engine `ai_reader` : SET LOCAL app.ctx_token, chạy câu SELECT, đóng transaction
  3. engine `agent`     : DELETE token (trong finally)
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text

from app import tracing
from app.config import settings
from app.hr.authz import INACTIVE, permissions, scopes_of
from app.rag.acl import Principal


class Text2SqlDisabled(RuntimeError):
    """Chưa đặt TEXT2SQL_DATABASE_URL: tool tắt. KHÔNG được rơi về database_url (superuser)."""


@dataclass(frozen=True)
class QueryContext:
    """Phạm vi của người hỏi, tính MỘT lần cho mỗi câu hỏi bằng luật ADR-003 (Python là nguồn sự thật)."""

    user_code: str
    department: str
    balance_scopes: tuple[str, ...]
    request_scopes: tuple[str, ...]
    see_inactive: bool

    @property
    def empty(self) -> bool:
        return not self.balance_scopes and not self.request_scopes

    @classmethod
    def of(cls, p: Principal) -> "QueryContext":
        return cls(
            user_code=p.code,
            department=p.department,
            balance_scopes=tuple(scopes_of(p, "leave_balance:read")),
            request_scopes=tuple(scopes_of(p, "leave_request:read")),
            see_inactive=INACTIVE in permissions(p),
        )


_SCOPE_TEXT = {
    "own": "của chính bạn",
    "team": "của nhân viên do bạn quản lý trực tiếp",
    "dept": "của nhân viên phòng {dept}",
    "all": "của toàn công ty",
}


def scope_note(ctx: QueryContext) -> str:
    """Câu báo phạm vi cho người dùng (ADR-008 điểm 6). Do code dựng, KHÔNG để LLM viết."""
    if ctx.empty:
        return "Bạn chưa có quyền xem dữ liệu phép nào qua công cụ này."
    scopes = dict.fromkeys(ctx.balance_scopes + ctx.request_scopes)  # giữ thứ tự, bỏ trùng
    if "all" in scopes:
        parts = [_SCOPE_TEXT["all"]]
    else:
        parts = [_SCOPE_TEXT[s].format(dept=ctx.department) for s in scopes]
    note = "Kết quả chỉ gồm dữ liệu " + ", ".join(parts)
    if not ctx.see_inactive:
        note += " (không tính người đã nghỉ việc)"
    return note + "."


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool  # còn dòng phía sau max_rows


@lru_cache(maxsize=1)
def reader_engine() -> Engine:
    if not settings.text2sql_database_url:
        raise Text2SqlDisabled("Chưa cấu hình TEXT2SQL_DATABASE_URL")
    url = settings.text2sql_database_url.replace("@localhost:", "@127.0.0.1:")
    # pool nhỏ: role có CONNECTION LIMIT 5. pre_ping để bỏ kết nối chết.
    return create_engine(url, pool_size=2, max_overflow=1, pool_pre_ping=True,
                         connect_args={"connect_timeout": 5})


def _admin_engine() -> Engine:
    from app.db import engine

    return engine


def issue_token(ctx: QueryContext, admin: Engine | None = None, ttl: int | None = None) -> uuid.UUID:
    """Ghi ngữ cảnh bằng kết nối agent và COMMIT ngay, để kết nối ai_reader (phiên khác) nhìn thấy."""
    token = uuid.uuid4()
    ttl = ttl if ttl is not None else settings.text2sql_token_ttl
    with (admin or _admin_engine()).begin() as c:
        # Dọn luôn các token sót lại (process chết giữa chừng) thay cho job riêng. Rẻ: có index expires_at.
        c.execute(text("DELETE FROM ai_ctx.request_ctx WHERE expires_at < now() - interval '1 hour'"))
        c.execute(
            text(
                "INSERT INTO ai_ctx.request_ctx (token, user_code, department, balance_scopes,"
                " request_scopes, see_inactive, expires_at) VALUES (:t, :u, :d, :b, :r, :i, now() + :ttl)"
            ),
            {"t": token, "u": ctx.user_code, "d": ctx.department, "b": list(ctx.balance_scopes),
             "r": list(ctx.request_scopes), "i": ctx.see_inactive, "ttl": timedelta(seconds=ttl)},
        )
    return token


def revoke_token(token: uuid.UUID, admin: Engine | None = None) -> None:
    with (admin or _admin_engine()).begin() as c:
        c.execute(text("DELETE FROM ai_ctx.request_ctx WHERE token = :t"), {"t": token})


def execute_as_reader(
    token: uuid.UUID | None, sql: str, max_rows: int, reader: Engine | None = None
) -> QueryResult:
    """Chạy `sql` bằng ai_reader với token đã cấp. Tách riêng để test tấn công gọi thẳng (bỏ qua guard)."""
    # Span không ghi câu SQL hay dữ liệu: câu SQL đã nằm trong audit cùng trace_id (ADR-011 mục 4).
    with tracing.span("db.query", **{"db.system": "postgresql", "db.user": "ai_reader"}) as s:
        res = _execute_as_reader(token, sql, max_rows, reader)
        s.set(rows=len(res.rows), truncated=res.truncated, columns=len(res.columns))
        return res


def _execute_as_reader(
    token: uuid.UUID | None, sql: str, max_rows: int, reader: Engine | None = None
) -> QueryResult:
    with (reader or reader_engine()).connect() as conn, conn.begin():
        if token is not None:
            # set_config(..., true) = SET LOCAL: tự mất khi transaction kết thúc -> pool không giữ token cũ.
            conn.execute(text("SELECT set_config('app.ctx_token', :t, true)"), {"t": str(token)})
        # Cursor thô, không tham số: SQLAlchemy/psycopg không diễn giải ':x' hay '%' trong câu của model.
        cur = conn.connection.cursor()
        try:
            cur.execute(sql)
            columns = [d.name for d in cur.description or []]
            rows = [tuple(r) for r in cur.fetchmany(max_rows + 1)]
        finally:
            cur.close()
    return QueryResult(columns, rows[:max_rows], truncated=len(rows) > max_rows)


def run_select(ctx: QueryContext, sql: str, *, max_rows: int | None = None,
               admin: Engine | None = None, reader: Engine | None = None) -> QueryResult:
    """Một lần chạy SQL = một token mới (quyết định 2026-11-25). `sql` PHẢI đã qua guard (chưa có)."""
    if ctx.empty:
        # Không có phạm vi nào: không cấp token, không chạm DB. Service sẽ trả scope_note cho người dùng.
        return QueryResult([], [], truncated=False)
    token = issue_token(ctx, admin)
    try:
        return execute_as_reader(token, sql, max_rows or settings.text2sql_max_rows, reader)
    finally:
        revoke_token(token, admin)
