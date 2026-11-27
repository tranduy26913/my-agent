"""Phân quyền dữ liệu dự án theo ADR-009 (mở rộng ADR-003).

Quyền = vai trò → permission `tài_nguyên:phạm_vi` (RBAC), còn phạm vi project / project_lead / project_sales
được tính theo QUAN HỆ của người hỏi với từng dự án (ai là PM, ai là thành viên đang tham gia).

Có HAI bản cài đặt cùng một luật, viết độc lập để so chéo (tests/test_authz_crosscheck.py):
1. `can_*()`        Python thuần, kiểm từng bản ghi.
2. `*_scope_sql()`  mệnh đề WHERE của SQLAlchemy, dùng cho mọi truy vấn danh sách.
ADR-009 điểm 9 còn bản thứ ba bằng Postgres RLS. Bản này chưa làm: erp-mcp không có tool nào cho model tự viết
SQL, mọi truy vấn đều do code dựng và luôn đi qua `*_scope_sql()` (docs/14 mục 4).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import and_, exists, false, func, or_, select, true

from erp_mcp.models import Employee, Project, ProjectMember

# ------------------------------------------------------------------ ma trận ADR-009 điểm 4 (nguồn sự thật)

PROJECT_RESOURCES = ("project_status", "project_ops", "project_finance", "revenue", "quality", "org_plan")
RESOURCES = (*PROJECT_RESOURCES, "purchase", "audit_ncr")
PROJECT_SCOPES = ("project", "project_lead", "project_sales", "dept", "all")

RESOURCE_LABEL = {
    "project_status": "Tình trạng dự án",
    "project_ops": "Rủi ro",
    "project_finance": "Tài chính dự án",
    "revenue": "Doanh thu và công nợ",
    "quality": "Chất lượng (QA/QC)",
    "org_plan": "Phân bổ nhân sự và định biên",
    "purchase": "Đơn mua",
    "audit_ncr": "Đánh giá quy trình (NCR)",
}

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    # Phạm vi theo quan hệ tự giới hạn: ai không là PM dự án nào thì project_lead không khớp dự án nào.
    "employee": frozenset({
        "project_status:project", "project_status:project_lead",
        "project_ops:project", "project_ops:project_lead",
        "project_finance:project_lead",
        "revenue:project_lead", "revenue:project_sales",
        "purchase:own", "purchase:project_lead",
        "quality:project", "quality:project_lead",
        "org_plan:project_lead",
    }),
    "truong-phong": frozenset(f"{r}:dept" for r in RESOURCES),
    "ke-toan": frozenset({"project_finance:all", "revenue:all", "purchase:all"}),
    "qa": frozenset({"project_status:all", "quality:all", "audit_ncr:all"}),
    "executive": frozenset(f"{r}:all" for r in RESOURCES),
    "hr": frozenset({"org_plan:all"}),
    # manager: quản lý trực tiếp KHÔNG tự động xem được dự án của cấp dưới.
    # admin: quản trị hệ thống không đồng nghĩa được đọc dữ liệu nghiệp vụ (ADR-003 quy tắc 2).
    "manager": frozenset(),
    "admin": frozenset(),
}

NOT_FOUND = "Không tìm thấy dự án phù hợp."  # dùng chung cho "không tồn tại" và "không có quyền" (ADR-009 điểm 6)


@dataclass(frozen=True)
class Principal:
    """Người đang hỏi, tra trong danh bạ ERP theo email đã xác thực. Không nhận vai trò do client khai."""

    code: str
    email: str
    full_name: str
    department: str
    roles: frozenset[str]
    active: bool


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    scope: str | None = None

    def __bool__(self) -> bool:
        return self.allowed


@dataclass(frozen=True)
class ProjectTarget:
    code: str
    owner_dept: str
    pm_code: str
    sponsor_code: str | None
    members: frozenset[tuple[str, str]]  # (mã NV, role_std) của thành viên ĐANG tham gia (left IS NULL)


def load_principal(db, email: str) -> Principal | None:
    emp = db.scalar(select(Employee).where(func.lower(Employee.email) == email.strip().lower()))
    if emp is None:
        return None
    # `employee` là vai trò nền của MỌI nhân viên (ADR-003), kể cả khi cột vai_tro chỉ ghi "manager".
    roles = frozenset({"employee", *(r.strip() for r in emp.roles.split("|") if r.strip())})
    return Principal(emp.code, emp.email, emp.full_name, emp.department, roles, emp.status == "dang-lam")


def load_project_targets(db) -> dict[str, ProjectTarget]:
    members: dict[str, set[tuple[str, str]]] = {}
    for m in db.scalars(select(ProjectMember).where(ProjectMember.left.is_(None))):
        members.setdefault(m.project_code, set()).add((m.employee_code, m.role_std))
    return {
        pr.code: ProjectTarget(pr.code, pr.owner_dept, pr.pm_code, pr.sponsor_code,
                               frozenset(members.get(pr.code, ())))
        for pr in db.scalars(select(Project))
    }


def permissions(p: Principal) -> frozenset[str]:
    """Hợp permission của mọi vai trò. Đã nghỉ việc → rỗng (từ chối tất cả, trước khi xét vai trò)."""
    if not p.active:
        return frozenset()
    out: set[str] = set()
    for role in p.roles:
        out |= ROLE_PERMISSIONS.get(role, frozenset())  # vai trò lạ: không cấp gì (fail closed)
    return frozenset(out)


def scopes_of(p: Principal, resource: str) -> list[str]:
    perms = permissions(p)
    return [s for s in (*PROJECT_SCOPES, "own") if f"{resource}:{s}" in perms]


# ------------------------------------------------------------------ bản 1: Python thuần

def can_project(p: Principal, resource: str, t: ProjectTarget) -> Decision:
    """Người hỏi có được đọc `resource` của dự án `t` không. `purchase` ở đây chỉ xét phạm vi theo dự án
    (phạm vi `own` là theo người đề nghị, xem can_purchase)."""
    if resource not in RESOURCES or resource == "audit_ncr":
        return Decision(False, f"Tài nguyên không xét theo dự án: {resource}")
    if not p.active:
        return Decision(False, "Tài khoản nhân sự không còn hoạt động.")
    active_member_roles = {role for code, role in t.members if code == p.code}
    for scope in scopes_of(p, resource):
        if (
            scope == "all"
            or (scope == "dept" and t.owner_dept == p.department)
            or (scope == "project_lead" and p.code in (t.pm_code, t.sponsor_code))
            or (scope == "project" and active_member_roles)
            or (scope == "project_sales" and "sales" in active_member_roles)
        ):
            return Decision(True, f"Khớp {resource}:{scope}", scope)
    return Decision(False, f"Không có quyền {resource} với dự án {t.code}")


def can_see_project(p: Principal, t: ProjectTarget) -> bool:
    """Thấy thông tin cơ bản (tên, khách hàng, PM) khi và chỉ khi có ít nhất một quyền với dự án (ADR-009 điểm 1)."""
    return any(can_project(p, r, t) for r in (*PROJECT_RESOURCES, "purchase"))


def can_purchase(p: Principal, requester_code: str, requester_dept: str, project: ProjectTarget | None) -> Decision:
    if not p.active:
        return Decision(False, "Tài khoản nhân sự không còn hoạt động.")
    for scope in scopes_of(p, "purchase"):
        if scope == "all" or (scope == "own" and requester_code == p.code):
            return Decision(True, f"Khớp purchase:{scope}", scope)
        if project is None:
            # Đơn mua không gắn dự án: `dept` tính theo phòng của NGƯỜI ĐỀ NGHỊ (ADR-009 điểm 4).
            if scope == "dept" and requester_dept == p.department:
                return Decision(True, "Khớp purchase:dept", scope)
        elif scope in ("dept", "project_lead") and can_project(p, "purchase", project):
            return Decision(True, f"Khớp purchase:{scope}", scope)
    return Decision(False, "Không có quyền xem đơn mua này")


def can_department(p: Principal, resource: str, department: str) -> Decision:
    """Tài nguyên gắn với phòng ban: audit_ncr (NCR của phòng) và org_plan (định biên của phòng)."""
    if resource not in ("audit_ncr", "org_plan") or not p.active:
        return Decision(False, "Không có quyền")
    for scope in scopes_of(p, resource):
        if scope == "all" or (scope == "dept" and department == p.department):
            return Decision(True, f"Khớp {resource}:{scope}", scope)
    return Decision(False, "Không có quyền")


# ------------------------------------------------------------------ bản 2: SQL (viết độc lập với bản 1)

def project_scope_sql(p: Principal, resource: str):
    """WHERE trên bảng projects: các dự án người hỏi được đọc `resource`."""
    if not p.active or resource not in RESOURCES or resource == "audit_ncr":
        return false()
    granted = permissions(p)

    def has(scope: str) -> bool:
        return f"{resource}:{scope}" in granted

    if has("all"):
        return true()
    active_member = and_(
        ProjectMember.project_code == Project.code,
        ProjectMember.employee_code == p.code,
        ProjectMember.left.is_(None),
    )
    conds = []
    if has("dept"):
        conds.append(Project.owner_dept == p.department)
    if has("project_lead"):
        conds.append(or_(Project.pm_code == p.code, Project.sponsor_code == p.code))
    if has("project"):
        conds.append(exists().where(active_member))
    if has("project_sales"):
        conds.append(exists().where(active_member, ProjectMember.role_std == "sales"))
    return or_(*conds) if conds else false()


def visible_projects_sql(p: Principal, resource: str):
    """SELECT mã dự án được đọc `resource`: dùng làm `cột_ma_du_an.in_(...)` cho bảng con."""
    return select(Project.code).where(project_scope_sql(p, resource))


def any_project_sql(p: Principal):
    """Dự án người hỏi thấy được thông tin cơ bản: hợp mọi tài nguyên theo dự án."""
    return or_(*(project_scope_sql(p, r) for r in (*PROJECT_RESOURCES, "purchase")))


def purchase_scope_sql(p: Principal, requester_col, project_col):
    """WHERE cho đề nghị mua / đơn mua. `requester_col`, `project_col` là cột của bảng đang truy vấn."""
    if not p.active:
        return false()
    granted = permissions(p)
    if "purchase:all" in granted:
        return true()
    conds = []
    if "purchase:own" in granted:
        conds.append(requester_col == p.code)
    if "purchase:dept" in granted:
        conds.append(and_(
            project_col.is_(None),
            requester_col.in_(select(Employee.code).where(Employee.department == p.department)),
        ))
    if "purchase:dept" in granted or "purchase:project_lead" in granted:
        conds.append(project_col.in_(visible_projects_sql(p, "purchase")))
    return or_(*conds) if conds else false()


def department_scope_sql(p: Principal, resource: str, department_col):
    if not p.active or resource not in ("audit_ncr", "org_plan"):
        return false()
    granted = permissions(p)
    if f"{resource}:all" in granted:
        return true()
    if f"{resource}:dept" in granted:
        return department_col == p.department
    return false()
