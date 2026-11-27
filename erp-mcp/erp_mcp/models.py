"""Mô hình dữ liệu của ERP giả lập (docs/13 mục 4.2, ADR-009 điểm 1–2).

Chỉ dùng kiểu cột chung (chạy được cả Postgres lẫn SQLite). Tiền VND là số nguyên đồng.
Các cột ghi chú `# NHẠY CẢM` không bao giờ được trả ra MCP (xem tests/test_tools.py).
"""

from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from erp_mcp.db import Base


class Meta(Base):
    """Khoá/giá trị: as_of = ngày chốt số liệu của bộ seed."""

    __tablename__ = "meta"
    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


# ------------------------------------------------------------------ bộ máy

class Department(Base):
    __tablename__ = "departments"
    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    head_code: Mapped[str | None] = mapped_column(String(10))


class Employee(Base):
    __tablename__ = "employees"
    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    department: Mapped[str] = mapped_column(ForeignKey("departments.code"))
    title: Mapped[str] = mapped_column(String(100))
    level: Mapped[str] = mapped_column(String(5))
    manager_code: Mapped[str | None] = mapped_column(String(10))
    roles: Mapped[str] = mapped_column(String(200))  # "employee|manager|truong-phong"
    status: Mapped[str] = mapped_column(String(20))  # dang-lam | da-nghi-viec


class HeadcountPlan(Base):
    __tablename__ = "headcount_plan"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    department: Mapped[str] = mapped_column(ForeignKey("departments.code"))
    quarter: Mapped[str] = mapped_column(String(10))  # 2026-Q4
    planned: Mapped[int] = mapped_column(Integer)


class StandardRate(Base):
    """Đơn giá chuẩn theo cấp bậc (VND/giờ). Chi phí nhân công tính theo bảng này, KHÔNG theo lương thật
    (ADR-009 điểm 5): một dự án chỉ có một người thì vẫn không suy ngược ra lương."""

    __tablename__ = "standard_rates"
    level: Mapped[str] = mapped_column(String(5), primary_key=True)
    rate_per_hour: Mapped[int] = mapped_column(BigInteger)


# ------------------------------------------------------------------ đối tác

class Customer(Base):
    __tablename__ = "customers"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))


class Supplier(Base):
    __tablename__ = "suppliers"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    bank_account: Mapped[str] = mapped_column(String(50))  # NHẠY CẢM


# ------------------------------------------------------------------ dự án

class Project(Base):
    __tablename__ = "projects"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    customer_code: Mapped[str | None] = mapped_column(ForeignKey("customers.code"))
    pm_code: Mapped[str] = mapped_column(String(10))
    sponsor_code: Mapped[str | None] = mapped_column(String(10))
    owner_dept: Mapped[str] = mapped_column(ForeignKey("departments.code"))
    status: Mapped[str] = mapped_column(String(30))  # dang-trien-khai | da-dong
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    budget: Mapped[int] = mapped_column(BigInteger)
    contract_value: Mapped[int | None] = mapped_column(BigInteger)  # thuộc tài nguyên revenue:read
    classification: Mapped[str] = mapped_column(String(20))  # Mat | Noi-bo


class ProjectMember(Base):
    __tablename__ = "project_members"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    employee_code: Mapped[str] = mapped_column(ForeignKey("employees.code"), index=True)
    role_text: Mapped[str] = mapped_column(String(100))  # chuỗi tự do từ hệ thống nguồn
    role_std: Mapped[str] = mapped_column(String(10))  # pm | sales | member (ADR-009 điểm 2)
    joined: Mapped[date] = mapped_column(Date)
    left: Mapped[date | None] = mapped_column(Date)


class Allocation(Base):
    __tablename__ = "allocations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    employee_code: Mapped[str] = mapped_column(ForeignKey("employees.code"))
    month: Mapped[str] = mapped_column(String(7))  # 2026-11
    pct: Mapped[int] = mapped_column(Integer)


class Milestone(Base):
    __tablename__ = "milestones"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    code: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(200))
    baseline_date: Mapped[date] = mapped_column(Date)  # mốc gốc trong hợp đồng/điều lệ
    planned_date: Mapped[date] = mapped_column(Date)  # mốc kế hoạch hiện tại (đã điều chỉnh)
    actual_date: Mapped[date | None] = mapped_column(Date)


class StatusReport(Base):
    __tablename__ = "status_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    week: Mapped[date] = mapped_column(Date)
    pct_plan: Mapped[int] = mapped_column(Integer)
    pct_actual: Mapped[int] = mapped_column(Integer)
    light_schedule: Mapped[str] = mapped_column(String(5))  # xanh | vang | do
    light_cost: Mapped[str] = mapped_column(String(5))
    light_quality: Mapped[str] = mapped_column(String(5))
    pm_note: Mapped[str] = mapped_column(Text)  # văn bản tự do: có thể chứa lệnh chèn (ADR-009 điểm 8)


class Risk(Base):
    __tablename__ = "risks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    code: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    probability: Mapped[int] = mapped_column(Integer)  # 1–5
    impact: Mapped[int] = mapped_column(Integer)  # 1–5
    owner_code: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20))  # mo | da-dong
    description: Mapped[str] = mapped_column(Text)  # NHẠY CẢM: văn bản tự do


# ------------------------------------------------------------------ tài chính

class BudgetLine(Base):
    __tablename__ = "budget_lines"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    category: Mapped[str] = mapped_column(String(30))  # nhan-cong | thue-ngoai | mua-sam | cong-tac-phi | du-phong
    amount: Mapped[int] = mapped_column(BigInteger)


class CostEntry(Base):
    """Chi phí thực. Dòng nhân công gộp theo dự án × tháng × cấp bậc, KHÔNG có mã nhân viên."""

    __tablename__ = "cost_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    month: Mapped[str] = mapped_column(String(7))
    category: Mapped[str] = mapped_column(String(30))
    ref: Mapped[str | None] = mapped_column(String(30))  # PO, phiếu công tác…
    amount: Mapped[int] = mapped_column(BigInteger)  # có thể âm (bút toán điều chỉnh)
    note: Mapped[str] = mapped_column(String(300))


class Invoice(Base):
    """Hoá đơn bán theo đợt thanh toán của hợp đồng."""

    __tablename__ = "invoices"
    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    installment: Mapped[str] = mapped_column(String(100))
    amount: Mapped[int] = mapped_column(BigInteger)
    issue_date: Mapped[date | None] = mapped_column(Date)  # None = chưa phát hành
    due_date: Mapped[date | None] = mapped_column(Date)
    paid_amount: Mapped[int] = mapped_column(BigInteger, default=0)


# ------------------------------------------------------------------ đơn hàng (mua)

class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"
    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    requester_code: Mapped[str] = mapped_column(ForeignKey("employees.code"))
    project_code: Mapped[str | None] = mapped_column(ForeignKey("projects.code"), index=True)
    request_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(300))
    amount: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(20))  # cho-duyet | da-duyet | tu-choi


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    pr_code: Mapped[str] = mapped_column(ForeignKey("purchase_requests.code"))
    supplier_code: Mapped[str] = mapped_column(ForeignKey("suppliers.code"))
    project_code: Mapped[str | None] = mapped_column(ForeignKey("projects.code"), index=True)
    category: Mapped[str] = mapped_column(String(30))  # thue-ngoai | mua-sam
    description: Mapped[str] = mapped_column(String(300))
    order_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date)
    delivered_date: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3))
    amount_original: Mapped[float] = mapped_column(Float)
    fx_rate: Mapped[float] = mapped_column(Float)  # tỷ giá ngày đặt hàng
    amount_vnd: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(20))  # dang-giao | da-giao | huy


# ------------------------------------------------------------------ QA/QC

class TestCycle(Base):
    __tablename__ = "test_cycles"
    __test__ = False  # không phải test của pytest
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    passed: Mapped[int] = mapped_column(Integer)
    failed: Mapped[int] = mapped_column(Integer)
    blocked: Mapped[int] = mapped_column(Integer)


class Defect(Base):
    __tablename__ = "defects"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_code: Mapped[str] = mapped_column(ForeignKey("projects.code"), index=True)
    code: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    severity: Mapped[str] = mapped_column(String(15))  # cao | trung-binh | thap
    found_in: Mapped[str] = mapped_column(String(15))  # noi-bo | uat | production
    status: Mapped[str] = mapped_column(String(15))  # mo | da-dong
    opened: Mapped[date] = mapped_column(Date)
    closed: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text)  # NHẠY CẢM: văn bản tự do


class Ncr(Base):
    """Phiếu không phù hợp từ đánh giá nội bộ quy trình."""

    __tablename__ = "ncr"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    department: Mapped[str] = mapped_column(ForeignKey("departments.code"))
    project_code: Mapped[str | None] = mapped_column(ForeignKey("projects.code"))
    title: Mapped[str] = mapped_column(String(300))
    opened: Mapped[date] = mapped_column(Date)
    due: Mapped[date] = mapped_column(Date)
    closed: Mapped[date | None] = mapped_column(Date)


# ------------------------------------------------------------------ audit

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    email: Mapped[str] = mapped_column(String(200))
    tool: Mapped[str] = mapped_column(String(50))
    args: Mapped[str] = mapped_column(Text)
    event: Mapped[str] = mapped_column(String(30))  # project_view | project_denied | data_list | auth_denied
    project_code: Mapped[str | None] = mapped_column(String(20))
    detail: Mapped[str] = mapped_column(Text)
    # ADR-011: cùng trace_id với các bước khác của lượt chat (knowledge-mcp, backend).
    trace_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
