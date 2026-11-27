"""Tool compare_versions của knowledge-mcp: đăng ký, từ chối khi thiếu token, trình bày kết quả cho model chat.

Quyền, tìm bản theo ngày, chặn văn bản Mật đã kiểm ở test_compare_api.py (cùng gọi app.compare.service). Ở đây chỉ kiểm
phần riêng của MCP: xác thực và định dạng văn bản trả cho model chat.
"""

from pathlib import Path

import anyio

from app import knowledge_mcp
from app.compare.service import Side, compare_sides
from app.compare.structure import parse_units
from app.knowledge_mcp import render_compare
from app.rag.chunking import chunk_markdown
from app.rag.kb_service import _strip_frontmatter

KB = Path(__file__).resolve().parents[2] / "data" / "knowledge"


def side(name: str, doc_id: str) -> Side:
    md = (KB / name).read_text(encoding="utf-8")
    units = parse_units([(c.section, c.content) for c in chunk_markdown(_strip_frontmatter(md).strip())])
    return Side(doc_id, None, doc_id, None, None, None, False, units)


def result() -> dict:
    return compare_sides(side("CTA-QC-002-quy-che-nghi-phep-2024.md", "CTA-QC-002"),
                         side("CTA-QC-003-quy-che-nghi-phep-2026.md", "CTA-QC-003"))


def test_tool_duoc_dang_ky():
    names = {t.name for t in anyio.run(knowledge_mcp.mcp.list_tools)}
    assert {"ask_knowledge", "query_data", "triage_message", "compare_versions"} <= names


def test_thieu_token_bi_tu_choi_truoc_khi_cham_db():
    class Ctx:
        headers = {}

    out = anyio.run(knowledge_mcp.compare_versions, "CTA-QC-003", Ctx())
    assert out.startswith("Từ chối truy cập")


def test_ngay_sai_dinh_dang_bi_tu_choi(monkeypatch):
    monkeypatch.setattr(knowledge_mcp, "_authenticate", lambda ctx: "a@b.c")
    out = anyio.run(lambda: knowledge_mcp.compare_versions("CTA-QC-003", object(), from_date="30/6/2025"))
    assert "YYYY-MM-DD" in out


def test_ket_qua_liet_ke_cu_moi_tung_dieu_va_con_so():
    out = render_compare(result())
    assert "7 mục sửa, 4 mục thêm" in out
    assert "[SỬA · mức cao] Điều 3. Số ngày nghỉ phép năm (trước là Điều 2. Số ngày nghỉ phép năm)" in out
    assert "CŨ: 1. Người lao động làm việc đủ 12 tháng được nghỉ 12 ngày" in out
    assert "MỚI: 1. Người lao động làm việc đủ 12 tháng được nghỉ 14 ngày" in out
    assert "[THÊM · mức cao] Điều 7. Nghỉ ốm" in out and "Đổi con số" in out


def test_ket_qua_dai_bi_cat_va_chi_sang_portal():
    out = render_compare(result(), max_changes=3)
    assert "(còn 8 thay đổi nữa" in out and "portal" in out
    assert out.count("[SỬA") + out.count("[THÊM") <= 3
