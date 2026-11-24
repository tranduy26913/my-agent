"""/api/prompts: ai cũng xem và thêm được; chỉ người tạo hoặc admin sửa/xoá; chỉ admin đặt được cờ `official`.

Postgres thật qua transaction rollback (kb_db). Mọi dữ liệu mẫu có tiền tố TEST- ở tiêu đề.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.auth.oidc import get_verifier
from app.main import create_app
from app.models import PromptTemplate
from app.prompts import service
from app.prompts.seed import SEED
from tests.kb_testkit import _kb_db, add_employee  # noqa: F401  (_kb_db = fixture kb_db)
from tests.oidc_testkit import Idp, bearer

A = "test.a@test.example"
B = "test.b@test.example"
ADM = "test.adm@test.example"


@pytest.fixture(name="env")
def _env(kb_db):
    PromptTemplate.__table__.create(bind=kb_db.get_bind(), checkfirst=True)
    idp = Idp()
    add_employee(kb_db, "TEST-A", A, roles=["employee"])
    add_employee(kb_db, "TEST-B", B, roles=["employee"])
    add_employee(kb_db, "TEST-ADM", ADM, roles=["employee", "admin"])
    app = create_app()
    app.dependency_overrides[get_db] = lambda: kb_db
    app.dependency_overrides[get_verifier] = idp.verifier
    c = TestClient(app, raise_server_exceptions=False)

    def call(method, path="", who=A, **kw):
        return c.request(
            method, f"/api/prompts{path}", headers=bearer(idp.token(email=who, sub=f"s-{who}")), **kw
        )

    return call, kb_db


def payload(**over):
    return {"title": "TEST-mau", "description": "mo ta", "body": "Viết {{x}}", "category": "khac", **over}


def test_can_dang_nhap(env):
    c = TestClient(create_app())
    assert c.get("/api/prompts").status_code == 401


def test_ai_cung_them_va_xem_duoc(env):
    call, _ = env
    r = call("POST", json=payload(), who=A)
    assert r.status_code == 201
    assert r.json()["mine"] is True and r.json()["official"] is False
    listed = call("GET", params={"q": "TEST-mau"}, who=B).json()
    assert [i["title"] for i in listed["items"]] == ["TEST-mau"]
    assert listed["items"][0]["mine"] is False and listed["items"][0]["canManage"] is False


def test_nguoi_thuong_khong_tu_phong_official_admin_thi_duoc(env):
    call, _ = env
    assert call("POST", json=payload(official=True), who=A).json()["official"] is False
    assert call("POST", json=payload(official=True), who=ADM).json()["official"] is True


def test_chi_nguoi_tao_hoac_admin_sua_xoa(env):
    call, _ = env
    pid = call("POST", json=payload(), who=A).json()["id"]
    assert call("PUT", f"/{pid}", json=payload(title="TEST-sua"), who=B).status_code == 403
    assert call("DELETE", f"/{pid}", who=B).status_code == 403
    assert call("PUT", f"/{pid}", json=payload(title="TEST-sua"), who=A).json()["title"] == "TEST-sua"
    assert call("PUT", f"/{pid}", json=payload(title="TEST-admin-sua"), who=ADM).status_code == 200
    assert call("DELETE", f"/{pid}", who=A).status_code == 204
    assert call("DELETE", f"/{pid}", who=A).status_code == 404


def test_kiem_tra_dau_vao(env):
    call, _ = env
    assert call("POST", json=payload(title="  "), who=A).status_code == 422
    assert call("POST", json=payload(body=""), who=A).status_code == 422
    assert call("POST", json=payload(category="la"), who=A).status_code == 422
    assert call("POST", json=payload(title="x" * 121), who=A).status_code == 422


def test_loc_theo_nhom_va_cua_toi(env):
    call, _ = env
    call("POST", json=payload(title="TEST-1", category="lap-trinh"), who=A)
    call("POST", json=payload(title="TEST-2", category="khac"), who=B)
    titles = lambda r: sorted(i["title"] for i in r.json()["items"])  # noqa: E731
    assert titles(call("GET", params={"q": "TEST-", "category": "lap-trinh"})) == ["TEST-1"]
    assert titles(call("GET", params={"q": "TEST-", "mine": "true"}, who=B)) == ["TEST-2"]
    assert titles(call("GET", params={"q": "TEST_"})) == []  # `_` là ký tự thường, không phải ký tự đại diện


def test_phan_trang(env):
    call, _ = env
    for i in range(12):
        call("POST", json=payload(title=f"TEST-pt-{i:02d}"), who=A)
    r1 = call("GET", params={"q": "TEST-pt-", "page_size": 5}).json()
    r3 = call("GET", params={"q": "TEST-pt-", "page_size": 5, "page": 3}).json()
    assert (r1["total"], r1["page"], r1["pageSize"], len(r1["items"])) == (12, 1, 5, 5)
    assert len(r3["items"]) == 2  # 12 = 5 + 5 + 2
    assert not {i["id"] for i in r1["items"]} & {i["id"] for i in r3["items"]}
    assert call("GET", params={"page_size": 0}).status_code == 422
    assert call("GET", params={"page_size": 51}).status_code == 422


def test_nap_mau_chuan_chi_nap_cai_con_thieu(env):
    _, db = env
    db.query(PromptTemplate).delete()
    n = service.seed_missing(db)
    assert n == len(SEED) > 13
    assert service.seed_missing(db) == 0
    db.query(PromptTemplate).filter_by(title=SEED[0][1]).delete()
    assert service.seed_missing(db) == 1  # chỉ nạp lại mẫu bị thiếu
    assert db.query(PromptTemplate).filter_by(official=True).count() == len(SEED)
