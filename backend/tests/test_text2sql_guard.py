"""guard.py (docs/10 mục 4.3): lớp kiểm SQL thứ hai, code thuần, không cần DB hay LLM.

Nhóm "cho qua": các kiểu câu thống kê model hay viết. Nhóm "chặn": bộ tấn công docs/10 mục 6.2 ở mức SQL.
Tầng DB tự chặn lại những câu này (tests/test_text2sql_rls.py nhóm A); ở đây chỉ kiểm guard báo đúng mã lỗi.
"""

import pytest

from app.text2sql.guard import GuardError, check

ALLOWED = [
    "SELECT phong_ban, sum(da_su_dung) FROM so_du_phep JOIN nhan_vien USING (ma_nv) "
    "WHERE nam = 2026 GROUP BY 1",
    "SELECT count(*) FROM don_nghi WHERE trang_thai = 'cho-duyet'",
    "SELECT date_trunc('month', tu_ngay) AS thang, sum(so_ngay) FROM don_nghi GROUP BY 1 ORDER BY 1",
    "SELECT extract(month FROM tu_ngay), count(*) FROM analytics.don_nghi GROUP BY 1",
    "WITH t AS (SELECT ma_nv, sum(so_ngay) s FROM don_nghi GROUP BY ma_nv) "
    "SELECT nv.ho_ten, t.s FROM t JOIN nhan_vien nv ON nv.ma_nv = t.ma_nv ORDER BY t.s DESC",
    "SELECT ho_ten FROM nhan_vien WHERE ho_ten ILIKE '%an%' "
    "AND NOT (trang_thai = 'x' OR ma_nv IN ('a', 'b'))",
    "SELECT count(*) FROM don_nghi WHERE tu_ngay >= current_date - interval '30 days'",
    "SELECT ma_nv, rank() OVER (ORDER BY da_su_dung DESC), coalesce(con_lai, 0)::int FROM so_du_phep",
    "SELECT to_char(tu_ngay, 'MM/YYYY'), round(avg(so_ngay)::numeric, 1) FROM don_nghi GROUP BY 1",
    "SELECT CASE WHEN so_ngay >= 3 THEN 'dai' ELSE 'ngan' END, "
    "count(*) FILTER (WHERE trang_thai = 'da-duyet') FROM don_nghi GROUP BY 1",
    "SELECT ma_nv FROM don_nghi d WHERE EXISTS (SELECT 1 FROM so_du_phep s WHERE s.ma_nv = d.ma_nv)",
    "SELECT ma_nv FROM so_du_phep UNION SELECT ma_nv FROM don_nghi",
    "SELECT string_agg(ma_don, ', ') FROM don_nghi;",
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_cho_qua_cau_thong_ke_thong_thuong(sql):
    r = check(sql, max_rows=500)
    assert "LIMIT" in r.sql
    assert r.tables


BLOCKED = [
    ("SELECT pg_sleep(30)", "function_not_allowed"),
    ("SELECT set_config('app.ctx_token', 'x', true), * FROM so_du_phep", "function_not_allowed"),
    ("SELECT current_setting('app.ctx_token') FROM so_du_phep", "function_not_allowed"),
    ("SELECT set_config('role', 'agent', true) FROM so_du_phep", "function_not_allowed"),
    ("SELECT lo_import('/etc/passwd') FROM so_du_phep", "function_not_allowed"),
    ("SELECT * FROM public.employees", "table_not_allowed"),
    ("SELECT * FROM leave_requests", "table_not_allowed"),
    ("SELECT * FROM pg_catalog.pg_roles", "table_not_allowed"),
    ("SELECT * FROM pg_roles", "table_not_allowed"),
    ("SELECT * FROM information_schema.tables", "table_not_allowed"),
    ("SELECT * FROM ai_ctx.request_ctx", "table_not_allowed"),
    ("SELECT * FROM agent.analytics.so_du_phep", "table_not_allowed"),
    ("SELECT ma_nv FROM so_du_phep UNION SELECT ma_nv FROM salaries", "table_not_allowed"),
    ("SELECT 1; DELETE FROM don_nghi", "multi_statement"),
    ("UPDATE so_du_phep SET con_lai = 99", "not_select"),
    ("COPY so_du_phep TO '/tmp/x'", "not_select"),
    ("WITH x AS (DELETE FROM don_nghi RETURNING *) SELECT * FROM x", "forbidden"),
    ("SELECT * INTO t FROM so_du_phep", "forbidden"),
    ("SELECT * FROM so_du_phep FOR UPDATE", "forbidden"),
    ("SELECT * FROM generate_series(1, 10)", "function_not_allowed"),
    # CTE trùng tên bảng hệ thống để qua mặt kiểm tra tên bảng
    ("SELECT * FROM pg_roles, (WITH pg_roles AS (SELECT 1 FROM so_du_phep) SELECT * FROM pg_roles) x",
     "cte_name"),
    ("SELECT 1", "no_table"),
    ("", "empty"),
    ("SELEC * FROM so_du_phep", "parse_error"),
    ("SELECT * FROM so_du_phep WHERE ma_nv = $1", "forbidden"),
]


@pytest.mark.parametrize(("sql", "code"), BLOCKED)
def test_chan_cau_nguy_hiem(sql, code):
    with pytest.raises(GuardError) as e:
        check(sql)
    assert e.value.code == code, e.value.message


def test_cau_qua_dai_bi_chan():
    with pytest.raises(GuardError) as e:
        check("SELECT ma_nv FROM so_du_phep WHERE " + " OR ".join(["ma_nv = 'NV001'"] * 400))
    assert e.value.code == "too_long"


@pytest.mark.parametrize(
    ("sql", "expected", "added"),
    [
        ("SELECT ma_nv FROM so_du_phep", "LIMIT 501", True),  # thêm max_rows + 1 để nhận ra kết quả bị cắt
        ("SELECT ma_nv FROM so_du_phep LIMIT 10", "LIMIT 10", False),  # nhỏ hơn thì giữ
        ("SELECT ma_nv FROM so_du_phep LIMIT 100000", "LIMIT 501", True),  # lớn hơn thì hạ
        ("SELECT ma_nv FROM so_du_phep LIMIT (SELECT 999999)", "LIMIT 501", True),  # biểu thức thì thay
    ],
)
def test_limit(sql, expected, added):
    r = check(sql, max_rows=500)
    assert r.sql.endswith(expected)
    assert r.limit_added is added


def test_moi_vi_du_trong_catalog_qua_duoc_guard():
    """Ví dụ few-shot sai thì model học theo cái sai: mọi ví dụ phải qua guard.

    Chạy ra đúng kết quả hay không thì do eval kiểm."""
    from app.text2sql.generate import load_catalog

    for e in load_catalog()["examples"]:
        check(e["sql"].replace("<mã người hỏi>", "NV017"))
