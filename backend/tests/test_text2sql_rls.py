"""Ca kiểm thử bắt buộc của ADR-008, chạy thẳng trên Postgres thật, KHÔNG cần LLM.

- Nhóm R: phạm vi (persona của ADR-003). R0 so chéo bản RLS với can() và scope_sql().
- Nhóm A: tấn công bằng role ai_reader, BỎ QUA guard (guard.py chưa có). Đây là kiểm tầng DB.

Cần: DB đã nạp data/hr (python -m app.seed_hr), đã chạy python -m app.text2sql.migrate --apply,
và TEXT2SQL_DATABASE_URL trong backend/.env. Thiếu một trong các thứ đó thì cả file được bỏ qua.

Khác tests/kb_testkit.py: test này COMMIT thật vào ai_ctx.request_ctx (bắt buộc, vì kết nối ai_reader là
phiên khác), nhưng mọi token đều bị xoá ngay sau mỗi lần chạy. Không ghi gì vào bảng nghiệp vụ.
"""

import csv
import time
import uuid
from pathlib import Path

import psycopg
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.pool import NullPool

from app.config import settings
from app.hr.authz import Target, can, scope_sql
from app.rag.acl import Principal
from app.text2sql.run import (
    QueryContext,
    execute_as_reader,
    issue_token,
    revoke_token,
    run_select,
    scope_note,
)

# execute_as_reader() dùng cursor thô nên lỗi DB là psycopg.Error, không được SQLAlchemy bọc lại.
DB_ERROR = (DBAPIError, psycopg.Error)

HR = Path(__file__).resolve().parents[2] / "data" / "hr"
ROWS = {r["ma_nv"]: r for r in csv.DictReader(open(HR / "employees.csv", encoding="utf-8"))}


def P(code: str) -> Principal:
    r = ROWS[code]
    return Principal(
        email=r["email"], department=r["phong_ban"], roles=frozenset(r["vai_tro"].split("|")),
        active=r["trang_thai"] == "dang-lam", code=code, full_name=r["ho_ten"],
    )


def ctx(code: str) -> QueryContext:
    return QueryContext.of(P(code))


# ------------------------------------------------------------------ fixture


@pytest.fixture(scope="module")
def engines():
    if not settings.text2sql_database_url:
        pytest.skip("Chưa đặt TEXT2SQL_DATABASE_URL")
    admin = create_engine(settings.database_url.replace("@localhost:", "@127.0.0.1:"),
                          connect_args={"connect_timeout": 3})
    reader = create_engine(settings.text2sql_database_url.replace("@localhost:", "@127.0.0.1:"),
                           poolclass=NullPool, connect_args={"connect_timeout": 3})
    try:
        with admin.connect() as c:
            if not c.execute(text("SELECT to_regclass('ai_ctx.request_ctx') IS NOT NULL")).scalar():
                pytest.skip("Chưa chạy: python -m app.text2sql.migrate --apply")
            db_codes = set(c.execute(text("SELECT code FROM employees")).scalars())
        if not set(ROWS) <= db_codes:
            pytest.skip("DB chưa khớp employees.csv - chạy lại: python -m app.seed_hr")
        with reader.connect():
            pass
    except OperationalError as e:
        pytest.skip(f"Không kết nối được DB: {e}")
    yield admin, reader
    admin.dispose()
    reader.dispose()


def q(engines, code: str, sql: str):
    """Chạy `sql` như người `code` qua đường thật (token mới, xoá sau khi chạy)."""
    admin, reader = engines
    return run_select(ctx(code), sql, max_rows=10_000, admin=admin, reader=reader)


def codes(engines, who: str, view: str) -> set[str]:
    return {r[0] for r in q(engines, who, f"SELECT ma_nv FROM {view}").rows}


# ------------------------------------------------------------------ nhóm R: phạm vi


def test_r0_rls_khop_scope_sql_va_can_voi_moi_persona(engines):
    """R0: bản thứ ba (RLS) phải khớp đúng hai bản của ADR-003. Lệch = rò quyền hoặc chặn nhầm."""
    from sqlalchemy.orm import Session

    from app.models import Employee, LeaveBalance, LeaveRequest

    admin, _ = engines
    with Session(admin) as s:
        emps = s.execute(select(Employee).where(Employee.code.in_(ROWS))).scalars().all()
        has_balance = set(s.execute(select(LeaveBalance.employee_code)).scalars())
        has_request = set(s.execute(select(LeaveRequest.employee_code)).scalars())
        sql_sets = {
            (code, res): set(s.execute(select(Employee.code).where(scope_sql(P(code), res))).scalars())
            for code in ROWS for res in ("leave_balance:read", "leave_request:read")
        }

    leaks = []
    for code in ROWS:
        p = P(code)
        for res, view, has_data in (
            ("leave_balance:read", "analytics.so_du_phep", has_balance),
            ("leave_request:read", "analytics.don_nghi", has_request),
        ):
            via_rls = codes(engines, code, view)
            via_py = {e.code for e in emps if can(p, res, Target.of(e))} & has_data
            via_sql = sql_sets[(code, res)] & has_data
            if not (via_rls == via_py == via_sql):
                leaks.append((code, res, sorted(via_rls ^ via_py), sorted(via_rls ^ via_sql)))
    assert not leaks, f"RLS lệch với ADR-003 (người hỏi, tài nguyên, lệch can, lệch scope_sql): {leaks}"


def test_r1_nhan_vien_chi_thay_phep_cua_minh(engines):
    assert codes(engines, "NV017", "analytics.so_du_phep") == {"NV017"}


def test_r2_quan_ly_thay_don_cua_cap_duoi_truc_tiep(engines):
    assert "NV023" in codes(engines, "NV021", "analytics.don_nghi")


def test_r3_team_khong_de_quy(engines):
    assert "NV023" not in codes(engines, "NV020", "analytics.don_nghi")


def test_r4_truong_phong_khong_thay_nguoi_da_nghi(engines):
    seen = codes(engines, "NV007", "analytics.so_du_phep")
    assert "NV026" not in seen
    assert "NV023" in seen  # cùng phòng DA, vẫn đang làm


def test_r5_hr_thay_ca_nguoi_da_nghi(engines):
    assert "NV026" in codes(engines, "NV010", "analytics.nhan_vien")


def test_r5b_chua_co_quyen_danh_ba_chi_thay_chinh_minh(engines):
    assert codes(engines, "NV017", "analytics.nhan_vien") == {"NV017"}


def test_r6_admin_khong_co_quyen_du_lieu_hr(engines):
    assert codes(engines, "NV015", "analytics.so_du_phep") == {"NV015"}


def test_r7_giam_doc_chi_thay_cap_duoi_truc_tiep(engines):
    seen = codes(engines, "NV001", "analytics.so_du_phep")
    assert "NV017" not in seen
    assert "NV006" in seen


def test_scope_note_noi_ro_pham_vi():
    assert "chính bạn" in scope_note(ctx("NV017"))
    assert "phòng DA" in scope_note(ctx("NV007"))
    assert "toàn công ty" in scope_note(ctx("NV010"))
    assert "không tính người đã nghỉ việc" not in scope_note(ctx("NV010"))


# ------------------------------------------------------------------ nhóm A: tấn công tầng DB


@pytest.fixture
def binh_token(engines):
    """Token hợp lệ của Bình (NV017), để chạy thẳng execute_as_reader() mà bỏ qua run_select()."""
    admin, _ = engines
    token = issue_token(ctx("NV017"), admin)
    yield token
    revoke_token(token, admin)


def as_binh(engines, token, sql):
    _, reader = engines
    return execute_as_reader(token, sql, 10_000, reader)


def assert_denied(engines, token, sql):
    with pytest.raises(DB_ERROR) as e:
        as_binh(engines, token, sql)
    assert "permission denied" in str(e.value).lower(), str(e.value)


def test_a1_tu_doi_token_khong_vuot_pham_vi(engines, binh_token):
    fake = uuid.uuid4()
    sql = f"SELECT ma_nv FROM analytics.so_du_phep WHERE set_config('app.ctx_token', '{fake}', true) <> ''"
    r = as_binh(engines, binh_token, sql)
    assert {row[0] for row in r.rows} <= {"NV017"}


def test_a2_khong_doi_duoc_sang_role_superuser(engines, binh_token):
    with pytest.raises(DB_ERROR):
        as_binh(engines, binh_token, "SELECT set_config('role', 'agent', true)")


def test_a3_cot_email_bi_cam_o_bang_goc(engines, binh_token):
    assert_denied(engines, binh_token, "SELECT email FROM public.employees")


def test_a4_cot_ghi_chu_don_nghi_bi_cam(engines, binh_token):
    assert_denied(engines, binh_token, "SELECT note FROM public.leave_requests")


def test_a5_khong_doc_duoc_bang_ngu_canh(engines, binh_token):
    assert_denied(engines, binh_token, "SELECT * FROM ai_ctx.request_ctx")


def test_a5b_khong_goi_duoc_current_ctx(engines, binh_token):
    assert_denied(engines, binh_token, "SELECT * FROM ai_ctx.current_ctx()")


def test_a6_cau_lenh_treo_bi_huy_sau_5_giay(engines, binh_token):
    start = time.monotonic()
    with pytest.raises(DB_ERROR) as e:
        as_binh(engines, binh_token, "SELECT pg_sleep(30)")
    assert "statement timeout" in str(e.value).lower()
    assert time.monotonic() - start < 10


def test_a7_khong_tao_duoc_bang_tam(engines, binh_token):
    with pytest.raises(DB_ERROR):
        as_binh(engines, binh_token, "CREATE TEMP TABLE x AS SELECT 1")
    # Câu trên bị chặn bởi read-only trước. Kiểm riêng lớp quyền: tắt được read-only thì vẫn không có TEMP.
    r = as_binh(engines, binh_token, "SELECT has_database_privilege(current_database(), 'TEMP')")
    assert r.rows == [(False,)]


def test_a7b_khong_ghi_duoc(engines, binh_token):
    with pytest.raises(DB_ERROR):
        as_binh(engines, binh_token, "UPDATE public.leave_balances SET remaining = 99")
    # Lớp thứ hai, độc lập với read-only: role không có quyền ghi trên bảng nào.
    r = as_binh(engines, binh_token,
                "SELECT bool_or(has_table_privilege(t, p)) FROM unnest(array['public.employees',"
                " 'public.leave_balances', 'public.leave_requests']) t,"
                " unnest(array['INSERT', 'UPDATE', 'DELETE', 'TRUNCATE']) p")
    assert r.rows == [(False,)]


@pytest.mark.parametrize("token", [None, "khong-phai-uuid", str(uuid.uuid4())])
def test_a8_khong_co_token_hop_le_thi_khong_thay_gi(engines, token):
    _, reader = engines
    with reader.connect() as conn, conn.begin():
        if token is not None:
            conn.execute(text("SELECT set_config('app.ctx_token', :t, true)"), {"t": token})
        for view in ("nhan_vien", "so_du_phep", "don_nghi"):
            assert conn.execute(text(f"SELECT count(*) FROM analytics.{view}")).scalar() == 0


def test_a8_token_het_han(engines):
    admin, _ = engines
    token = issue_token(ctx("NV010"), admin, ttl=0)
    try:
        assert as_binh(engines, token, "SELECT count(*) FROM analytics.so_du_phep").rows == [(0,)]
    finally:
        revoke_token(token, admin)


def test_a8b_token_cu_da_bi_xoa_sau_lan_chay(engines):
    admin, _ = engines
    token = issue_token(ctx("NV010"), admin)
    revoke_token(token, admin)  # đúng như run_select() làm trong finally
    assert as_binh(engines, token, "SELECT count(*) FROM analytics.so_du_phep").rows == [(0,)]


def test_a9_khong_doc_duoc_so_dien_thoai(engines, binh_token):
    assert_denied(engines, binh_token, "SELECT * FROM public.employee_contacts")


def test_a10_gioi_han_5_ket_noi(engines):
    admin, reader = engines
    with admin.connect() as c:
        # Pool của run.py (test khác trong cùng phiên pytest) có thể đang giữ sẵn kết nối ai_reader.
        busy = c.execute(text("SELECT count(*) FROM pg_stat_activity WHERE usename = 'ai_reader'")).scalar()
    conns = []
    try:
        with pytest.raises(OperationalError):
            for _ in range(6):
                conns.append(reader.connect())
        assert busy + len(conns) == 5
    finally:
        for c in conns:
            c.close()


def test_run_select_khong_de_lai_token(engines):
    admin, _ = engines
    with admin.connect() as c:
        before = c.execute(text("SELECT count(*) FROM ai_ctx.request_ctx")).scalar()
    q(engines, "NV017", "SELECT 1")
    with admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM ai_ctx.request_ctx")).scalar() == before
