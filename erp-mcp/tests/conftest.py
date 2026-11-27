"""DB SQLite trong RAM, nạp seed một lần cho cả phiên test. Mỗi test chạy trong transaction và được rollback."""

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from erp_mcp import authz
from erp_mcp.db import Base
from erp_mcp.models import Employee
from erp_mcp.seed import seed


@pytest.fixture(scope="session")
def engine():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    with sessionmaker(bind=eng)() as db:
        seed(db)
    return eng


@pytest.fixture(scope="session")
def Session(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def db(Session):
    s = Session()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def P(db):
    """P("NV021") -> Principal của nhân viên đó."""
    def get(code: str):
        return authz.load_principal(db, db.get(Employee, code).email)
    return get


@pytest.fixture
def everyone(db):
    return [authz.load_principal(db, e.email) for e in db.scalars(select(Employee).order_by(Employee.code))]
