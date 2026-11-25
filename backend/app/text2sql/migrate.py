"""Migration cho tool Hỏi dữ liệu (ADR-008): role ai_reader, schema ai_ctx + analytics, RLS.

    python -m app.text2sql.migrate            # chỉ in SQL sẽ chạy (không đụng DB, mật khẩu bị che)
    python -m app.text2sql.migrate --apply    # chạy trong MỘT transaction, chạy lại nhiều lần được

Phải chạy bằng kết nối `database_url` (role agent, chủ bảng). Mật khẩu của ai_reader lấy từ
TEXT2SQL_DATABASE_URL để chỉ có một chỗ khai báo.

Đọc theo thứ tự các khối bên dưới, mỗi khối ứng với một điểm của ADR-008:
  1. role ai_reader               (điểm 2)
  2. ai_ctx: bảng ngữ cảnh + hàm  (điểm 4, 5)
  3. RLS trên bảng gốc            (điểm 5)
  4. quyền theo cột               (điểm 3, lớp 2)
  5. analytics: view              (điểm 3, lớp 1; docs/10 mục 4.1)
"""

import argparse
import re
import sys

from psycopg import sql as psql
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.config import settings
from app.db import engine

ROLE = "ai_reader"

# ---------------------------------------------------------------- 1. role (ADR-008 điểm 2)
# NOINHERIT + không là thành viên của role nào -> set_config('role', ...) không đổi được sang role khác.
ROLE_SQL = """
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ai_reader') THEN
    CREATE ROLE ai_reader LOGIN;
  END IF;
END $$;
ALTER ROLE ai_reader LOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT NOCREATEDB NOCREATEROLE NOREPLICATION
  CONNECTION LIMIT 5 PASSWORD {password};
ALTER ROLE ai_reader SET statement_timeout = '5s';
ALTER ROLE ai_reader SET default_transaction_read_only = on;
-- Model viết `FROM don_nghi` thay vì `FROM analytics.don_nghi`.
ALTER ROLE ai_reader SET search_path = analytics;
-- Không tạo bảng tạm. Thu từ PUBLIC (role agent là superuser nên không bị ảnh hưởng).
REVOKE TEMPORARY ON DATABASE {db} FROM PUBLIC;
-- Không tạo gì trong public. USAGE vẫn giữ: view security_invoker cần đọc bảng gốc trong public.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
"""

# ---------------------------------------------------------------- 2. ai_ctx (ADR-008 điểm 4, 5)
CTX_SQL = """
CREATE SCHEMA IF NOT EXISTS ai_ctx;
REVOKE ALL ON SCHEMA ai_ctx FROM PUBLIC;
-- USAGE để policy (chạy với quyền ai_reader) gọi được visible_codes(). KHÔNG cấp gì trên bảng request_ctx.
GRANT USAGE ON SCHEMA ai_ctx TO ai_reader;

CREATE TABLE IF NOT EXISTS ai_ctx.request_ctx (
  token          uuid PRIMARY KEY,
  user_code      text NOT NULL,
  department     text NOT NULL,
  balance_scopes text[] NOT NULL,   -- scopes_of(p, "leave_balance:read")
  request_scopes text[] NOT NULL,   -- scopes_of(p, "leave_request:read")
  see_inactive   boolean NOT NULL,  -- "directory:read:inactive" in permissions(p)
  expires_at     timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS request_ctx_expires_idx ON ai_ctx.request_ctx (expires_at);

-- Ngữ cảnh của request hiện tại. Không có token / sai định dạng / hết hạn -> 0 dòng (fail closed).
-- Kiểm định dạng trước khi ép kiểu: chuỗi rác không gây lỗi cast mà chỉ cho 0 dòng.
CREATE OR REPLACE FUNCTION ai_ctx.current_ctx() RETURNS SETOF ai_ctx.request_ctx
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, ai_ctx
AS $$
  SELECT r.*
  FROM ai_ctx.request_ctx r
  WHERE r.token = (
          SELECT CASE WHEN t ~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
                      THEN t::uuid END
          FROM (SELECT lower(current_setting('app.ctx_token', true)) AS t) s)
    AND r.expires_at > now()
$$;

-- Bản SQL thứ BA của bảng "Phạm vi" ADR-003 (hai bản kia: authz.can() và authz.scope_sql()).
-- Chỉ ánh xạ phạm vi -> điều kiện; phạm vi nào được cấp do Python (scopes_of) quyết định.
-- SECURITY DEFINER do agent sở hữu -> đọc employees không bị RLS lồng nhau.
CREATE OR REPLACE FUNCTION ai_ctx.visible_codes(resource text) RETURNS SETOF text
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, ai_ctx
AS $$
  SELECT e.code
  FROM public.employees e
  CROSS JOIN ai_ctx.current_ctx() c
  CROSS JOIN LATERAL (
    SELECT CASE resource
             WHEN 'leave_balance' THEN c.balance_scopes
             WHEN 'leave_request' THEN c.request_scopes
           END AS sc
  ) s
  WHERE (e.status = 'dang-lam' OR c.see_inactive)
    AND (   ('own'  = ANY (s.sc) AND e.code = c.user_code)
         OR ('team' = ANY (s.sc) AND e.manager_code = c.user_code)
         OR ('dept' = ANY (s.sc) AND e.department = c.department)
         OR ('all'  = ANY (s.sc)))
$$;

REVOKE ALL ON FUNCTION ai_ctx.current_ctx() FROM PUBLIC;
REVOKE ALL ON FUNCTION ai_ctx.visible_codes(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION ai_ctx.visible_codes(text) TO ai_reader;
"""

# ---------------------------------------------------------------- 3. RLS (ADR-008 điểm 5)
# Policy chỉ áp TO ai_reader. agent là superuser nên bỏ qua RLS: API HR hiện có không đổi.
# (SELECT ...) bọc hàm -> Postgres tính một lần cho cả truy vấn (initplan), không tính lại từng dòng.
RLS_SQL = """
ALTER TABLE public.employees      ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leave_balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.leave_requests ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS ai_reader_employees ON public.employees;
-- Chưa có quyền danh bạ (quyết định 2026-11-25): chỉ thấy người đã được xem dữ liệu phép.
CREATE POLICY ai_reader_employees ON public.employees FOR SELECT TO ai_reader
  USING (code IN (SELECT ai_ctx.visible_codes('leave_balance')
                  UNION SELECT ai_ctx.visible_codes('leave_request')));

DROP POLICY IF EXISTS ai_reader_leave_balances ON public.leave_balances;
CREATE POLICY ai_reader_leave_balances ON public.leave_balances FOR SELECT TO ai_reader
  USING (employee_code IN (SELECT ai_ctx.visible_codes('leave_balance')));

DROP POLICY IF EXISTS ai_reader_leave_requests ON public.leave_requests;
CREATE POLICY ai_reader_leave_requests ON public.leave_requests FOR SELECT TO ai_reader
  USING (employee_code IN (SELECT ai_ctx.visible_codes('leave_request')));
"""

# ---------------------------------------------------------------- 4. quyền theo cột (ADR-008 điểm 3)
# Cột KHÔNG có ở đây = không đọc được, kể cả khi model bỏ qua view và chọn thẳng bảng gốc.
# Loại: employees.email, employees.roles, employees.leave_balance, leave_requests.note,
#       cả bảng employee_contacts.
COLUMN_GRANTS = {
    "employees": ["code", "full_name", "department", "title", "manager_code", "status"],
    "leave_balances": [
        "employee_code", "year", "entitled", "carried_over", "carried_expired", "used", "remaining",
    ],
    "leave_requests": [
        "code", "employee_code", "kind", "from_date", "to_date", "days", "status", "approver_code",
    ],
}


def grants_sql() -> str:
    lines = []
    for table, cols in COLUMN_GRANTS.items():
        # Thu sạch trước rồi cấp lại -> bỏ cột khỏi danh sách là thu được quyền ở lần chạy sau.
        lines.append(f"REVOKE ALL ON public.{table} FROM ai_reader;")
        lines.append(f"GRANT SELECT ({', '.join(cols)}) ON public.{table} TO ai_reader;")
    lines.append("REVOKE ALL ON public.employee_contacts FROM ai_reader;")
    return "\n".join(lines)


# ---------------------------------------------------------------- 5. analytics (docs/10 mục 4.1)
# security_invoker: view chạy bằng quyền NGƯỜI HỎI (ai_reader) -> RLS + quyền theo cột vẫn áp dụng.
# Thiếu tuỳ chọn này thì view chạy bằng quyền agent (superuser) và bỏ qua toàn bộ RLS.
# CREATE OR REPLACE VIEW không đổi được tên/thứ tự cột cũ: muốn đổi thì DROP VIEW trước.
VIEWS_SQL = """
CREATE SCHEMA IF NOT EXISTS analytics;
REVOKE ALL ON SCHEMA analytics FROM PUBLIC;
GRANT USAGE ON SCHEMA analytics TO ai_reader;

CREATE OR REPLACE VIEW analytics.nhan_vien WITH (security_invoker = true) AS
  SELECT code AS ma_nv, full_name AS ho_ten, department AS phong_ban, title AS chuc_danh,
         manager_code AS ma_quan_ly, status AS trang_thai
  FROM public.employees;

CREATE OR REPLACE VIEW analytics.so_du_phep WITH (security_invoker = true) AS
  SELECT employee_code AS ma_nv, year AS nam, entitled AS phep_duoc_huong,
         carried_over AS phep_ton_chuyen_sang, carried_expired AS phep_ton_da_huy,
         used AS da_su_dung, remaining AS con_lai
  FROM public.leave_balances;

CREATE OR REPLACE VIEW analytics.don_nghi WITH (security_invoker = true) AS
  SELECT code AS ma_don, employee_code AS ma_nv, kind AS loai_nghi, from_date AS tu_ngay,
         to_date AS den_ngay, days AS so_ngay, status AS trang_thai, approver_code AS nguoi_duyet
  FROM public.leave_requests;

GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO ai_reader;
"""


def build_sql(password_literal: str, db_name: str) -> list[str]:
    """Các khối SQL theo thứ tự. `password_literal` đã được quote sẵn (psycopg.sql.Literal).

    Không dùng tham số bind: psycopg3 bind phía server, mà ALTER ROLE ... PASSWORD không nhận $1, và một
    lần execute có tham số chỉ được một câu lệnh.
    """
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", db_name):
        raise SystemExit(f"Tên database lạ: {db_name!r}")
    role = ROLE_SQL.replace("{db}", db_name).replace("{password}", password_literal)
    return [role, CTX_SQL, RLS_SQL, grants_sql(), VIEWS_SQL]


def _reader_url():
    if not settings.text2sql_database_url:
        raise SystemExit("Chưa đặt TEXT2SQL_DATABASE_URL trong backend/.env (xem .env.example).")
    url = make_url(settings.text2sql_database_url)
    if url.username != ROLE or not url.password:
        raise SystemExit(f"TEXT2SQL_DATABASE_URL phải đăng nhập bằng {ROLE} và có mật khẩu.")
    return url


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="chạy migration (mặc định chỉ in SQL)")
    args = ap.parse_args()

    url = _reader_url()
    if not args.apply:
        for sql in build_sql("'***'", url.database):
            print(sql)
        print("-- Chưa chạy gì. Thêm --apply để chạy.")
        return

    with engine.begin() as conn:
        is_super = conn.execute(text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")).scalar()
        if not is_super:
            raise SystemExit("Cần chạy bằng role chủ bảng (hiện là agent, superuser).")
        dbapi = conn.connection  # cùng transaction với `conn`
        password = psql.Literal(url.password).as_string(dbapi.driver_connection)
        cur = dbapi.cursor()
        for i, sql in enumerate(build_sql(password, url.database), 1):
            try:
                cur.execute(sql)  # không tham số -> psycopg cho nhiều câu lệnh trong một lần gọi
            except Exception as e:
                raise SystemExit(f"Khối {i} lỗi, đã rollback toàn bộ: {e}") from e
    print("Xong. Kiểm lại: pytest tests/test_text2sql_rls.py")


if __name__ == "__main__":
    main()
