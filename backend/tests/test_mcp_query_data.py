"""Tool query_data của knowledge-mcp (bước 7 docs/10): đăng ký, từ chối khi thiếu token, trình bày kết quả.

Luồng sinh SQL -> guard -> RLS đã kiểm ở test_text2sql_api.py (cùng gọi service.ask_data). Ở đây chỉ kiểm phần
riêng của MCP: xác thực và định dạng văn bản trả cho model chat.
"""

import anyio

from app import knowledge_mcp
from app.knowledge_mcp import render_data_answer
from app.text2sql.service import DataAnswer

NOTE = "Kết quả chỉ gồm dữ liệu của chính bạn (không tính người đã nghỉ việc)."


def test_tool_duoc_dang_ky_cung_ask_knowledge():
    names = {t.name for t in anyio.run(knowledge_mcp.mcp.list_tools)}
    assert {"ask_knowledge", "query_data"} <= names


def test_thieu_token_bi_tu_choi_truoc_khi_cham_db():
    class Ctx:
        headers = {}

    out = anyio.run(knowledge_mcp.query_data, "Tôi còn mấy ngày phép?", Ctx())
    assert out.startswith("Từ chối truy cập")


def test_ket_qua_co_bang_pham_vi_va_sql():
    a = DataAnswer(status="ok", question="q", scope_note=NOTE, sql="SELECT con_lai FROM so_du_phep LIMIT 501",
                   columns=["nam", "con_lai"], rows=[(2026, 7.5)], summary="Bạn còn 7,5 ngày phép.",
                   assumptions=["Hiểu là năm 2026"])
    out = render_data_answer(a)
    assert out.startswith(f"Phạm vi: {NOTE}")
    assert "| nam | con_lai |" in out and "| 2026 | 7.5 |" in out
    assert "Giả định: Hiểu là năm 2026" in out
    assert out.rstrip().endswith("SQL đã chạy: SELECT con_lai FROM so_du_phep LIMIT 501")


def test_bang_dai_bi_cat_va_chi_sang_portal():
    a = DataAnswer(status="ok", question="q", scope_note=NOTE, sql="SELECT 1", columns=["n"],
                   rows=[(i,) for i in range(45)])
    out = render_data_answer(a)
    assert "| 29 |" in out and "| 30 |" not in out
    assert "còn 15 dòng nữa" in out and "portal" in out


def test_o_du_lieu_khong_pha_vo_bang_markdown():
    a = DataAnswer(status="ok", question="q", scope_note=NOTE, sql="SELECT 1", columns=["ten"],
                   rows=[("A | B\nC",)])
    assert "| A / B C |" in render_data_answer(a)


def test_hoi_lai_va_that_bai():
    clarify = DataAnswer(status="clarify", question="q", scope_note=NOTE, clarify_question="Năm nào?")
    failed = DataAnswer(status="failed", question="q", scope_note=NOTE, attempts=3, error="Hàm pg_sleep()")
    assert "Cần hỏi lại người dùng: Năm nào?" in render_data_answer(clarify)
    assert "sau 3 lần thử" in render_data_answer(failed)
