"""Router /api/data: tool Hỏi dữ liệu cho /tools/hoi-du-lieu (docs/10, ADR-008).

Mọi nhân viên đang làm việc dùng được (get_principal). Xem được dữ liệu của ai do RLS ở Postgres quyết định
theo
phạm vi ADR-003, không do router. Router chỉ nhận request, gọi app.text2sql.service, đổi sang JSON camelCase.
"""

from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_principal
from app.api.kb import CamelModel
from app.rag.acl import Principal
from app.text2sql import generate as gen
from app.text2sql.run import QueryContext, Text2SqlDisabled, scope_note
from app.text2sql.service import DataAnswer, ask_data

router = APIRouter(tags=["data"])


class AskIn(CamelModel):
    question: str = Field(min_length=3, max_length=500)


class AnswerOut(CamelModel):
    status: str  # ok | clarify | denied | failed
    question: str
    scope_note: str
    sql: str
    columns: list[str]
    rows: list[list[str | float | int | bool | None]]
    truncated: bool
    assumptions: list[str]
    summary: str
    needs_review: bool
    review_reasons: list[str]
    clarify_question: str
    error: str
    attempts: int
    model: str
    latency_ms: int


class ColumnOut(CamelModel):
    name: str
    description: str


class ViewOut(CamelModel):
    name: str
    description: str
    columns: list[ColumnOut]


class CatalogOut(CamelModel):
    scope_note: str
    can_ask: bool
    views: list[ViewOut]
    suggestions: list[str]


def _json_cell(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    return str(v)


def to_out(a: DataAnswer) -> AnswerOut:
    return AnswerOut(
        status=a.status, question=a.question, scope_note=a.scope_note, sql=a.sql, columns=a.columns,
        rows=[[_json_cell(v) for v in r] for r in a.rows], truncated=a.truncated, assumptions=a.assumptions,
        summary=a.summary, needs_review=a.needs_review, review_reasons=a.review_reasons,
        clarify_question=a.clarify_question, error=a.error, attempts=a.attempts, model=a.model,
        latency_ms=a.latency_ms,
    )


# Câu gợi ý theo phạm vi rộng nhất của người hỏi: nhân viên thấy câu về chính mình, quản lý thấy câu về nhóm.
_SUGGEST = {
    "own": ["Tôi còn bao nhiêu ngày phép năm nay?", "Tôi đã nộp những đơn nghỉ nào, trạng thái ra sao?"],
    "team": ["Nhóm của tôi có những đơn nào đang chờ duyệt?", "Ai trong nhóm còn nhiều ngày phép nhất?"],
    "dept": ["Ai trong phòng còn ít ngày phép nhất năm nay?",
             "Số ngày nghỉ của phòng theo từng tháng năm nay"],
    "all": ["Phòng nào đã dùng nhiều ngày phép nhất năm nay?", "Có bao nhiêu đơn nghỉ đang chờ duyệt?",
            "Tổng số ngày nghỉ ốm đã duyệt theo từng tháng năm nay"],
}


def suggestions(ctx: QueryContext) -> list[str]:
    scopes = set(ctx.balance_scopes) | set(ctx.request_scopes)
    for s in ("all", "dept", "team"):
        if s in scopes:
            return _SUGGEST[s] + _SUGGEST["own"][:1]
    return _SUGGEST["own"] if scopes else []


@router.get("/catalog", response_model=CatalogOut)
def catalog(p: Principal = Depends(get_principal)) -> CatalogOut:
    ctx = QueryContext.of(p)
    views = [
        ViewOut(name=name, description=v["mo_ta"],
                columns=[ColumnOut(name=c, description=d) for c, d in v["cot"].items()])
        for name, v in gen.load_catalog()["views"].items()
    ]
    return CatalogOut(
        scope_note=scope_note(ctx), can_ask=not ctx.empty, views=views, suggestions=suggestions(ctx)
    )


# `def` thường: gọi LLM và DB đều đồng bộ, FastAPI chạy trong thread pool.
@router.post("/ask", response_model=AnswerOut)
def ask(body: AskIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> AnswerOut:
    try:
        return to_out(ask_data(db, p, body.question))
    except (Text2SqlDisabled, gen.LlmUnavailable) as e:
        raise HTTPException(503, f"Công cụ Hỏi dữ liệu chưa được bật: {e}") from e
