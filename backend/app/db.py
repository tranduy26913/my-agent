"""SQLAlchemy 2.0 setup (tương đương DbContext của EF Core)."""

from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# connect_timeout: DB tắt/treo thì báo lỗi sau 5 giây thay vì treo vô hạn (/readyz cần trả 503 nhanh).
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """FastAPI dependency: mỗi request một session (scoped lifetime như AddDbContext)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Tạo extension pgvector + bảng. Production nên dùng Alembic migration."""
    from app import models  # noqa: F401  (đăng ký model vào metadata)

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))
        # unaccent() chỉ là STABLE nên Postgres không cho dùng trong generated column / index.
        # Bọc lại thành hàm IMMUTABLE với dictionary cố định -> an toàn vì dictionary không đổi.
        conn.execute(text(
            "CREATE OR REPLACE FUNCTION f_unaccent(text) RETURNS text "
            "LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT "
            "AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$"
        ))
        Base.metadata.create_all(conn)
        _upgrade_log_ids(conn)
        conn.execute(text("ALTER TABLE ocr_jobs ADD COLUMN IF NOT EXISTS lease_until TIMESTAMPTZ"))


def _upgrade_log_ids(conn) -> None:
    # create_all only creates missing tables. Upgrade rows written before employee IDs were separated.
    conn.execute(text("ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS employee_id INTEGER"))
    conn.execute(text("ALTER TABLE usage_logs ADD COLUMN IF NOT EXISTS employee_id INTEGER"))
    conn.execute(text("ALTER TABLE usage_logs ALTER COLUMN user_id DROP NOT NULL"))
    conn.execute(text("""
        UPDATE audit_logs SET employee_id = user_id, user_id = NULL
        WHERE event IN ('rag_ask', 'rag_error') AND employee_id IS NULL AND user_id IS NOT NULL
    """))
    conn.execute(text("""
        UPDATE usage_logs SET employee_id = user_id, user_id = NULL
        WHERE purpose = 'rag' AND employee_id IS NULL AND user_id IS NOT NULL
    """))
