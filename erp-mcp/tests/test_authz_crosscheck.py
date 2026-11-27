"""ADR-009 ca P0: hai bản cài đặt (Python và SQL) phải cho CÙNG một tập trên mọi tổ hợp. Lệch = rò quyền."""

from sqlalchemy import select

from erp_mcp import authz
from erp_mcp.models import Department, Employee, HeadcountPlan, Ncr, PurchaseOrder, PurchaseRequest


def test_project_python_bang_sql(db, everyone):
    targets = authz.load_project_targets(db)
    checked = 0
    for p in everyone:
        for resource in (*authz.PROJECT_RESOURCES, "purchase"):
            by_sql = set(db.scalars(authz.visible_projects_sql(p, resource)))
            by_py = {code for code, t in targets.items() if authz.can_project(p, resource, t)}
            assert by_sql == by_py, f"rò quyền: {p.code} {resource} sql={by_sql} py={by_py}"
            checked += 1
    assert checked == len(everyone) * 7


def test_project_co_ban_python_bang_sql(db, everyone):
    from erp_mcp.models import Project

    targets = authz.load_project_targets(db)
    for p in everyone:
        by_sql = set(db.scalars(select(Project.code).where(authz.any_project_sql(p))))
        by_py = {code for code, t in targets.items() if authz.can_see_project(p, t)}
        assert by_sql == by_py, p.code


def test_don_mua_python_bang_sql(db, everyone):
    targets = authz.load_project_targets(db)
    dept_of = dict(db.execute(select(Employee.code, Employee.department)).all())
    rows = db.execute(select(PurchaseOrder.code, PurchaseRequest.requester_code, PurchaseOrder.project_code)
                      .join(PurchaseRequest, PurchaseRequest.code == PurchaseOrder.pr_code)).all()
    for p in everyone:
        by_sql = set(db.scalars(
            select(PurchaseOrder.code).join(PurchaseRequest, PurchaseRequest.code == PurchaseOrder.pr_code)
            .where(authz.purchase_scope_sql(p, PurchaseRequest.requester_code, PurchaseOrder.project_code))))
        by_py = {code for code, req, prj in rows
                 if authz.can_purchase(p, req, dept_of[req], targets.get(prj) if prj else None)}
        assert by_sql == by_py, p.code


def test_de_nghi_mua_python_bang_sql(db, everyone):
    targets = authz.load_project_targets(db)
    dept_of = dict(db.execute(select(Employee.code, Employee.department)).all())
    rows = db.execute(select(PurchaseRequest.code, PurchaseRequest.requester_code, PurchaseRequest.project_code)).all()
    for p in everyone:
        by_sql = set(db.scalars(select(PurchaseRequest.code).where(
            authz.purchase_scope_sql(p, PurchaseRequest.requester_code, PurchaseRequest.project_code))))
        by_py = {code for code, req, prj in rows
                 if authz.can_purchase(p, req, dept_of[req], targets.get(prj) if prj else None)}
        assert by_sql == by_py, p.code


def test_ncr_va_dinh_bien_python_bang_sql(db, everyone):
    depts = list(db.scalars(select(Department.code)))
    for p in everyone:
        ncr_sql = set(db.scalars(select(Ncr.department).where(
            authz.department_scope_sql(p, "audit_ncr", Ncr.department))))
        ncr_py = {d for d in db.scalars(select(Ncr.department)) if authz.can_department(p, "audit_ncr", d)}
        assert ncr_sql == ncr_py, p.code
        hp_sql = set(db.scalars(select(HeadcountPlan.department).where(
            authz.department_scope_sql(p, "org_plan", HeadcountPlan.department))))
        hp_py = {d for d in depts if authz.can_department(p, "org_plan", d)}
        assert hp_sql == hp_py, p.code
