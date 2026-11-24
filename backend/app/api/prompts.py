"""Router /api/prompts: Thư viện prompt cho /tools/prompt.

Mọi nhân viên đang làm việc (get_principal) xem và thêm được; sửa/xoá do người tạo hoặc admin
(app.prompts.service quyết định, không tin cờ nào từ client).
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_principal
from app.api.kb import CamelModel
from app.prompts import service
from app.rag.acl import Principal

router = APIRouter(tags=["prompts"])


class PromptOut(CamelModel):
    id: int
    title: str
    description: str
    body: str
    category: str
    official: bool
    author_name: str
    mine: bool
    can_manage: bool
    created_at: datetime


class PromptListOut(CamelModel):
    items: list[PromptOut]
    total: int
    page: int
    page_size: int
    categories: list[str]
    is_admin: bool


class PromptIn(CamelModel):
    title: str = Field(max_length=200)
    description: str = Field(default="", max_length=500)
    body: str = Field(max_length=20000)
    category: str = Field(max_length=32)
    official: bool | None = None  # chỉ admin có tác dụng


def _out(v: service.PromptView) -> PromptOut:
    r = v.row
    return PromptOut(
        id=r.id,
        title=r.title,
        description=r.description,
        body=r.body,
        category=r.category,
        official=r.official,
        author_name=r.author_name,
        mine=v.mine,
        can_manage=v.can_manage,
        created_at=r.created_at,
    )


def _raise(e: service.PromptError) -> HTTPException:
    return HTTPException(e.status_code, str(e))


@router.get("", response_model=PromptListOut)
def list_prompts(
    q: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=32),
    mine: bool = False,
    page: int = Query(default=1, ge=1, le=10000),
    page_size: int = Query(default=service.PAGE_SIZE, ge=1, le=service.MAX_PAGE_SIZE),
    p: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> PromptListOut:
    items, total = service.list_prompts(
        db, p, q=q, category=category, mine=mine, page=page, page_size=page_size
    )
    return PromptListOut(
        items=[_out(v) for v in items],
        total=total,
        page=page,
        page_size=page_size,
        categories=service.CATEGORIES,
        is_admin="admin" in p.roles,
    )


@router.post("", response_model=PromptOut, status_code=201)
def create_prompt(
    body: PromptIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)
) -> PromptOut:
    try:
        v = service.create_prompt(
            db,
            p,
            title=body.title,
            description=body.description,
            body=body.body,
            category=body.category,
            official=bool(body.official),
        )
    except service.PromptError as e:
        raise _raise(e) from e
    return _out(v)


@router.put("/{prompt_id}", response_model=PromptOut)
def update_prompt(
    prompt_id: int, body: PromptIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)
) -> PromptOut:
    try:
        v = service.update_prompt(
            db,
            p,
            prompt_id,
            title=body.title,
            description=body.description,
            body=body.body,
            category=body.category,
            official=body.official,
        )
    except service.PromptError as e:
        raise _raise(e) from e
    return _out(v)


@router.delete("/{prompt_id}", status_code=204)
def delete_prompt(
    prompt_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)
) -> Response:
    try:
        service.delete_prompt(db, p, prompt_id)
    except service.PromptError as e:
        raise _raise(e) from e
    return Response(status_code=204)
