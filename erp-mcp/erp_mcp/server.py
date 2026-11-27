"""erp-mcp: cổng MCP DUY NHẤT để chat đọc dữ liệu ERP giả lập của CTA. FastAPI chứa MCP (streamable HTTP).

    python -m erp_mcp.server        # nghe ở 127.0.0.1:8101, MCP ở /mcp, kiểm tra sức khoẻ ở /health

- Chat (LibreChat) không có kết nối DB nào tới ERP: muốn có số liệu thì phải gọi tool ở đây.
- Mọi tool đều chỉ đọc, do code dựng truy vấn (không có tool cho model tự viết SQL), không gọi LLM.
- Mỗi lời gọi: kiểm token Zitadel → tra danh bạ ERP theo email → lọc theo ADR-009 → ghi audit.
"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime

import anyio
from fastapi import FastAPI
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy import text

from erp_mcp import authz, service, tracing
from erp_mcp.auth import AuthError, dev_token_map, email_from_headers, get_verifier
from erp_mcp.config import settings
from erp_mcp.db import SessionLocal, engine
from erp_mcp.models import AuditLog
from erp_mcp.render import render_overview, render_result

log = logging.getLogger("erp-mcp")

mcp = MCPServer(
    name="erp-mcp",
    instructions=(
        "Hệ thống ERP của Công ty A (CTA): dự án, tiến độ, rủi ro, tài chính dự án, hoá đơn và công nợ, đơn mua, "
        "chất lượng (lỗi, kiểm thử, NCR), phân bổ nhân sự, phòng ban. Mọi kết quả đã được lọc theo quyền của người "
        "đang chat. Bắt đầu bằng list_projects nếu chưa biết mã dự án; hỏi 'dự án X thế nào' thì dùng "
        "project_overview; hỏi một con số tổng hợp thì dùng get_metric; cần danh sách chi tiết thì dùng list_records."
    ),
)


def _email(ctx: Context) -> str:
    return email_from_headers(dict(ctx.headers or {}), get_verifier(), dev_token_map())


def _audit(db, email: str, tool: str, args: dict, event: str, project: str | None, detail: str) -> None:
    db.add(AuditLog(at=datetime.now(), email=email, tool=tool, args=json.dumps(args, ensure_ascii=False),
                    event=event, project_code=project, detail=detail[:2000],
                    trace_id=tracing.current_trace_id()))
    db.commit()
    if s := tracing.current():
        s.set(event=event, project=project)
        s.user_email = s.user_email or email


def run_tool(email: str, tool: str, args: dict, fn) -> str:
    """Tra danh bạ → gọi nghiệp vụ → ghi audit. Đồng bộ (chạy trong thread)."""
    with SessionLocal() as db:
        p = authz.load_principal(db, email)
        if p is None:
            _audit(db, email, tool, args, "auth_denied", None, "email không có trong danh bạ ERP")
            return "Tài khoản của bạn chưa có trong danh bạ nhân sự của ERP nên không tra cứu được."
        if not p.active:
            _audit(db, email, tool, args, "auth_denied", None, "nhân viên đã nghỉ việc")
            return "Tài khoản nhân sự của bạn không còn hoạt động nên không tra cứu được dữ liệu ERP."
        out, event, project, detail = fn(db, p)
        _audit(db, email, tool, args, event, project, detail)
        return out


async def _call(ctx: Context, tool: str, args: dict, fn) -> str:
    with tracing.tool_span(dict(ctx.headers or {}), tool) as s:
        try:
            email = _email(ctx)
        except AuthError as e:
            s.set(auth="denied")
            return f"Từ chối truy cập: {e}."
        s.user_email = email
        # anyio sao chép contextvars sang luồng: _audit() trong run_tool thấy span này.
        return await anyio.to_thread.run_sync(run_tool, email, tool, args, fn)


def _result(res: service.Result, project: str | None = None):
    event = "data_denied" if res.error else "data_list"
    return render_result(res), event, project, res.error or f"{len(res.rows)} dòng"


# ------------------------------------------------------------------ tools

@mcp.tool()
async def list_projects(ctx: Context) -> str:
    """Liệt kê các dự án người dùng được xem: mã, tên, khách hàng, PM, trạng thái, phân loại và đèn
    tiến độ/chi phí/chất lượng. Dùng khi người dùng hỏi "có những dự án nào", "dự án nào đang đèn đỏ",
    hoặc khi cần tìm mã dự án trước khi gọi tool khác."""
    return await _call(ctx, "list_projects", {}, lambda db, p: _result(service.list_projects(db, p)))


@mcp.tool()
async def project_overview(project: str, ctx: Context) -> str:
    """Tổng quan một dự án (Project 360): tình trạng và mốc kế tiếp, rủi ro lớn nhất, tài chính, doanh thu và
    công nợ, đơn mua, chất lượng, phân bổ nhân sự. Dùng khi hỏi "dự án X đang thế nào", "tình hình PNC".
    Mục nào người dùng không có quyền thì kết quả ghi rõ, phải nói lại đúng như vậy.

    Args:
        project: mã dự án (vd DA-2026-07) hoặc một phần tên/khách hàng (vd "PNC", "Tín Phát").
    """
    def fn(db, p):
        ov = service.overview(db, p, project)
        if ov.error:
            return ov.error, "project_denied", project, ov.error
        denied = [s.title for s in ov.sections if not s.allowed]
        detail = "mục bị từ chối: " + (", ".join(denied) or "không") + ("; ghi chú PM bị giữ lại" if ov.flagged_note else "")
        return render_overview(ov), "project_view", ov.project.split(" – ")[0], detail

    return await _call(ctx, "project_overview", {"project": project}, fn)


@mcp.tool()
async def get_metric(metric: str, ctx: Context, project: str | None = None) -> str:
    """Tính một chỉ số chuẩn (định nghĩa cố định, lần nào hỏi cũng ra cùng một con số). Chọn đúng một mã:
    ngan_sach_da_dung (% ngân sách đã dùng) · chi_phi_theo_hang_muc (chi phí so với ngân sách từng hạng mục) ·
    du_bao_chi_phi (EAC, dự báo chi phí khi xong) · tien_do (% kế hoạch/thực tế, đèn, mốc kế tiếp) ·
    moc_tre (mốc trễ) · loi_dang_mo (lỗi mở theo mức độ) · ty_le_loi_lot (lỗi lọt UAT/production) ·
    cong_no_qua_han (hoá đơn quá hạn chưa thu) · don_mua_qua_han (PO quá hạn giao) ·
    giao_dung_han_ncc (tỷ lệ giao đúng hạn theo nhà cung cấp) · ncr_qua_han (NCR quá hạn) ·
    phan_bo_vuot_100 (nhân sự bị phân bổ quá 100%).

    Args:
        metric: một mã trong danh sách trên.
        project: mã hoặc tên dự án để chỉ tính cho một dự án; bỏ trống để tính cho mọi dự án người dùng được xem.
    """
    def fn(db, p):
        return _result(service.metric(db, p, metric.strip(), project), project)

    return await _call(ctx, "get_metric", {"metric": metric, "project": project}, fn)


@mcp.tool()
async def list_records(kind: str, ctx: Context, project: str | None = None, only_open: bool = False) -> str:
    """Danh sách bản ghi chi tiết của ERP. Chọn đúng một loại `kind`:
    phong_ban · thanh_vien (thành viên dự án) · moc · bao_cao_tuan · rui_ro · ngan_sach · chi_phi · hoa_don ·
    de_nghi_mua · don_mua · dot_kiem_thu · loi · ncr · phan_bo (phân bổ nhân sự tháng này) · dinh_bien.
    Dùng get_metric thay cho tool này nếu người dùng hỏi một con số tổng hợp.

    Args:
        kind: một loại trong danh sách trên.
        project: mã hoặc tên dự án để lọc; bỏ trống để lấy mọi dự án người dùng được xem.
        only_open: True để chỉ lấy mục còn mở (rủi ro/lỗi/NCR mở, mốc chưa xong, đơn mua đang giao,
            hoá đơn chưa thu đủ, đề nghị mua chờ duyệt, thành viên còn trong dự án).
    """
    def fn(db, p):
        res = service.list_records(db, p, kind.strip(), project, only_open, settings.max_rows)
        return _result(res, project)

    return await _call(ctx, "list_records", {"kind": kind, "project": project, "only_open": only_open}, fn)


@mcp.tool()
async def my_access(ctx: Context) -> str:
    """Cho biết người dùng đang được xem những mục nào của ERP, ở phạm vi nào và áp dụng cho dự án nào. Dùng khi
    người dùng hỏi "tôi xem được gì", hoặc khi cần giải thích vì sao một kết quả bị giới hạn."""
    return await _call(ctx, "my_access", {}, lambda db, p: _result(service.my_access(db, p)))


# ------------------------------------------------------------------ FastAPI

# Chống DNS rebinding: chỉ nhận Host là localhost hoặc host.docker.internal (LibreChat trong Docker).
SECURITY = TransportSecuritySettings(
    allowed_hosts=["127.0.0.1:*", "localhost:*", "host.docker.internal:*"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*"],
)


def create_app() -> FastAPI:
    mcp_app = mcp.streamable_http_app(streamable_http_path="/mcp", stateless_http=True,
                                      transport_security=SECURITY, host=settings.host)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        tracing.ensure_audit_column(engine)  # DB tạo trước ADR-011 chưa có cột trace_id
        if get_verifier() is None and not dev_token_map():
            log.warning("OIDC chưa cấu hình (ERP_OIDC_ISSUER, ERP_OIDC_PROJECT_ID): mọi lời gọi tool sẽ bị từ chối")
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="erp-mcp", description="ERP giả lập của CTA, chỉ mở qua MCP", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> dict:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            as_of = service.as_of(db).isoformat()
        return {"status": "ok", "as_of": as_of}

    app.mount("/", mcp_app)  # route /mcp của MCP; /health ở trên được ưu tiên
    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run(create_app(), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
