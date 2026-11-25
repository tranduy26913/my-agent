"""Nghiệp vụ tool Hỏi dữ liệu: ghép generate -> guard -> run -> tóm tắt -> kiểm số (docs/10 mục 4.2).

Không phụ thuộc FastAPI: router /api/data và tool query_data của knowledge-mcp cùng gọi `ask_data()`.

Ghi nhận (docs/10 mục 4.4):
- audit `data_query`: câu hỏi, SQL cuối, số dòng, phạm vi, số lần thử. KHÔNG lưu kết quả (dữ liệu cá nhân).
- audit `data_query_blocked`: mỗi câu SQL bị guard chặn, kèm mã lỗi. Dấu hiệu có người thử tấn công.
- audit `data_query_denied`: người hỏi không có phạm vi nào.
- UsageLog purpose "text2sql": mỗi lần gọi LLM.
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import date
from types import SimpleNamespace

import psycopg
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.config import settings
from app.llm.base import LLMClient, Usage
from app.models import AuditLog
from app.observability import record_usage
from app.rag.acl import Principal
from app.text2sql import generate as gen
from app.text2sql.guard import GuardError, check
from app.text2sql.run import QueryContext, QueryResult, run_select, scope_note

log = logging.getLogger(__name__)

# Lỗi guard mang dấu hiệu cố ý (khác lỗi cú pháp vô tình): vẫn cho model sửa, nhưng ghi audit để người trực
# xem.
SUSPICIOUS = {"forbidden", "function_not_allowed", "table_not_allowed", "multi_statement", "not_select",
              "cte_name", "table_function"}


@dataclass
class DataAnswer:
    status: str  # ok | clarify | denied | failed
    question: str
    scope_note: str
    sql: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    truncated: bool = False
    assumptions: list[str] = field(default_factory=list)
    summary: str = ""
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)
    clarify_question: str = ""
    error: str = ""
    attempts: int = 0
    model: str = ""
    latency_ms: int = 0


def _audit(db: Session, p: Principal, event: str, detail: dict) -> None:
    db.add(AuditLog(user_id=p.employee_id, event=event, detail={**detail, "actor": p.email}))
    db.commit()


def _usage(db: Session, p: Principal, model: str, usage: Usage) -> None:
    # record_usage cần .id/.department; Principal có employee_id. UsageLog.user_id không được NULL.
    who = SimpleNamespace(id=p.employee_id or 0, department=p.department)
    record_usage(db, who, model, usage, purpose="text2sql")


def _db_error_text(e: Exception) -> str:
    orig = getattr(e, "orig", e)
    if isinstance(orig, psycopg.errors.QueryCanceled):
        return "Câu truy vấn chạy quá 5 giây nên bị huỷ. Hãy viết câu đơn giản hơn."
    first = str(orig).strip().splitlines()[0] if str(orig).strip() else type(orig).__name__
    return f"Lỗi khi chạy: {first}"


def ask_data(db: Session, p: Principal, question: str, *, today: date | None = None,
             llm: LLMClient | None = None) -> DataAnswer:
    t0 = time.perf_counter()
    question = " ".join(question.split())
    today = today or date.today()
    ctx = QueryContext.of(p)
    ans = DataAnswer(status="ok", question=question, scope_note=scope_note(ctx))

    def done() -> DataAnswer:
        ans.latency_ms = int((time.perf_counter() - t0) * 1000)
        return ans

    if ctx.empty:
        # Không có phạm vi nào (vd đã nghỉ việc): không gọi LLM, không chạm DB.
        _audit(db, p, "data_query_denied", {"question": question[:300]})
        ans.status = "denied"
        return done()

    llm = llm or gen.get_text2sql_llm()
    ans.model = llm.model
    feedback: list[tuple[str, str]] = []
    result: QueryResult | None = None
    for attempt in range(1, settings.text2sql_max_attempts + 1):
        ans.attempts = attempt
        draft = gen.generate_sql(llm, question, today, feedback, asker=p.code)
        _usage(db, p, llm.model, draft.usage)
        ans.assumptions = draft.assumptions
        if draft.clarify:
            ans.status = "clarify"
            ans.clarify_question = draft.clarify_question or "Bạn có thể nói rõ hơn câu hỏi không?"
            break
        try:
            checked = check(draft.sql, settings.text2sql_max_rows)
        except GuardError as e:
            if e.code in SUSPICIOUS:
                _audit(db, p, "data_query_blocked", {
                    "question": question[:300], "sql": draft.sql[:2000], "code": e.code, "attempt": attempt,
                })
            feedback.append((draft.sql, e.message))
            continue
        ans.sql = checked.sql
        try:
            result = run_select(ctx, checked.sql)
            break
        except (psycopg.Error, DBAPIError) as e:
            log.info("text2sql: lần %d lỗi DB: %s", attempt, e)
            feedback.append((checked.sql, _db_error_text(e)))
            continue

    if ans.status == "clarify":
        _audit(db, p, "data_query",
               {"question": question[:300], "status": "clarify", "attempts": ans.attempts})
        return done()

    if result is None:
        ans.status = "failed"
        ans.error = (feedback[-1][1] if feedback else "Không tạo được câu truy vấn.")
        _audit(db, p, "data_query", {"question": question[:300], "status": "failed", "attempts": ans.attempts,
                                     "sql": ans.sql[:2000], "error": ans.error[:300]})
        return done()

    ans.columns, ans.rows, ans.truncated = result.columns, result.rows, result.truncated
    if ans.truncated:
        ans.review_reasons.append(f"Kết quả bị cắt ở {settings.text2sql_max_rows} dòng đầu.")

    # Tóm tắt: lỗi ở bước này không làm hỏng kết quả (bảng vẫn đúng), chỉ bỏ phần tóm tắt.
    try:
        summary, usage = gen.summarize(llm, question, ans.columns, ans.rows, ans.truncated)
        _usage(db, p, llm.model, usage)
        bad = gen.unsupported_numbers(summary, question, ans.columns, ans.rows, [ans.sql, *ans.assumptions])
        if bad:
            nums = ", ".join(bad[:5])
            ans.review_reasons.append(f"Phần tóm tắt có số không có trong kết quả ({nums}) nên đã ẩn.")
        else:
            ans.summary = summary
    except Exception as e:  # noqa: BLE001 - mọi lỗi tóm tắt đều chỉ là mất phần tóm tắt
        log.warning("text2sql: tóm tắt lỗi: %s", e)
        ans.review_reasons.append("Không tạo được phần tóm tắt.")
    ans.needs_review = bool(ans.review_reasons)

    _audit(db, p, "data_query", {
        "question": question[:300], "status": "ok", "sql": ans.sql[:2000], "rows": len(ans.rows),
        "truncated": ans.truncated, "attempts": ans.attempts,
        "scopes": {"leave_balance": list(ctx.balance_scopes), "leave_request": list(ctx.request_scopes)},
    })
    return done()
