"""Nghiệp vụ Thư viện prompt: mọi nhân viên xem và thêm được; sửa/xoá là của người tạo (admin cũng được).

Chỉ admin được đặt cờ `official` (mẫu chuẩn). Người thường tạo luôn là mẫu cộng đồng, dù client có gửi gì.
"""

import logging
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import PromptTemplate
from app.prompts.seed import SEED, SYSTEM_AUTHOR, SYSTEM_EMAIL
from app.rag.acl import Principal

log = logging.getLogger("prompts")

CATEGORIES = ["viet-email", "hop-hanh-chinh", "phan-tich", "lap-trinh", "dich-thuat", "nhan-su", "khac"]
PAGE_SIZE = 10
MAX_PAGE_SIZE = 50


class PromptError(Exception):
    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class PromptView:
    row: PromptTemplate
    mine: bool
    can_manage: bool


def _is_admin(p: Principal) -> bool:
    return "admin" in p.roles


def _view(row: PromptTemplate, p: Principal) -> PromptView:
    mine = row.author_email.lower() == p.email.lower()
    return PromptView(row=row, mine=mine, can_manage=mine or _is_admin(p))


def _clean(value: str, field: str, max_len: int, required: bool) -> str:
    v = value.strip()
    if required and not v:
        raise PromptError(f"{field} không được để trống", 422)
    if len(v) > max_len:
        raise PromptError(f"{field} tối đa {max_len} ký tự", 422)
    return v


def _validate(title: str, description: str, body: str, category: str) -> tuple[str, str, str, str]:
    if category not in CATEGORIES:
        raise PromptError("Nhóm prompt không hợp lệ", 422)
    return (
        _clean(title, "Tiêu đề", 120, True),
        _clean(description, "Mô tả", 300, False),
        _clean(body, "Nội dung prompt", 8000, True),
        category,
    )


def list_prompts(
    db: Session,
    p: Principal,
    *,
    q: str | None,
    category: str | None,
    mine: bool,
    page: int = 1,
    page_size: int = PAGE_SIZE,
) -> tuple[list[PromptView], int]:
    stmt = select(PromptTemplate)
    if category:
        stmt = stmt.where(PromptTemplate.category == category)
    if mine:
        stmt = stmt.where(func.lower(PromptTemplate.author_email) == p.email.lower())
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        stmt = stmt.where(
            or_(
                PromptTemplate.title.ilike(like, escape="\\"),
                PromptTemplate.description.ilike(like, escape="\\"),
                PromptTemplate.body.ilike(like, escape="\\"),
            )
        )
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    # Mẫu chuẩn lên đầu, rồi mới nhất trước; id tăng dần giữ thứ tự ổn định cho các mẫu nạp cùng một lượt.
    page_size = max(1, min(page_size, MAX_PAGE_SIZE))
    rows = (
        db.execute(
            stmt.order_by(
                PromptTemplate.official.desc(), PromptTemplate.created_at.desc(), PromptTemplate.id.asc()
            )
            .limit(page_size)
            .offset((max(page, 1) - 1) * page_size)
        )
        .scalars()
        .all()
    )
    return [_view(r, p) for r in rows], total


def create_prompt(
    db: Session, p: Principal, *, title: str, description: str, body: str, category: str, official: bool
) -> PromptView:
    title, description, body, category = _validate(title, description, body, category)
    row = PromptTemplate(
        title=title,
        description=description,
        body=body,
        category=category,
        official=bool(official and _is_admin(p)),
        author_email=p.email,
        author_name=p.full_name or p.email,
    )
    db.add(row)
    db.commit()
    return _view(row, p)


def _get_manageable(db: Session, p: Principal, prompt_id: int) -> PromptTemplate:
    row = db.get(PromptTemplate, prompt_id)
    if row is None:
        raise PromptError("Không tìm thấy prompt", 404)
    if not _view(row, p).can_manage:
        raise PromptError("Chỉ người tạo hoặc quản trị viên mới sửa/xoá được prompt này", 403)
    return row


def update_prompt(
    db: Session,
    p: Principal,
    prompt_id: int,
    *,
    title: str,
    description: str,
    body: str,
    category: str,
    official: bool | None,
) -> PromptView:
    row = _get_manageable(db, p, prompt_id)
    row.title, row.description, row.body, row.category = _validate(title, description, body, category)
    if official is not None and _is_admin(p):
        row.official = official
    row.updated_at = func.now()
    db.commit()
    db.refresh(row)
    return _view(row, p)


def delete_prompt(db: Session, p: Principal, prompt_id: int) -> None:
    db.delete(_get_manageable(db, p, prompt_id))
    db.commit()


def seed_missing(db: Session) -> int:
    """Nạp prompt chuẩn còn thiếu (so theo tiêu đề, tác giả "Hệ thống"). Chạy lại không nhân đôi, nên thêm mẫu
    vào seed.py là lần khởi động tới tự có. Lưu ý: mẫu chuẩn đã bị xoá sẽ được nạp lại."""
    system_titles = select(PromptTemplate.title).where(PromptTemplate.author_email == SYSTEM_EMAIL)
    have = set(db.execute(system_titles).scalars())
    n = 0
    for category, title, description, body in SEED:
        if title in have:
            continue
        db.add(
            PromptTemplate(
                title=title,
                description=description,
                body=body,
                category=category,
                official=True,
                author_email=SYSTEM_EMAIL,
                author_name=SYSTEM_AUTHOR,
            )
        )
        n += 1
    if n:
        db.commit()
    return n


def startup() -> None:
    """Tạo bảng + nạp mẫu chuẩn. Chạy nền để DB tắt không chặn API."""
    from app.db import SessionLocal, engine

    try:
        PromptTemplate.__table__.create(bind=engine, checkfirst=True)
        with SessionLocal() as db:
            n = seed_missing(db)
            if n:
                log.info("Đã nạp %d prompt chuẩn", n)
    except Exception:  # noqa: BLE001
        log.exception("Không khởi tạo được Thư viện prompt")
