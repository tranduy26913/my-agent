"""knowledge-mcp: MCP server (streamable HTTP) cho LibreChat tra cứu kho tri thức CTA.

    python -m app.knowledge_mcp          # nghe ở 0.0.0.0:8100/mcp

Xác thực (docs/06 giai đoạn 4.3): chỉ nhận `Authorization: Bearer <access token Zitadel>`; LibreChat điền
{{LIBRECHAT_OPENID_ACCESS_TOKEN}}. Token được kiểm chữ ký/iss/aud rồi lấy email đã xác minh trong đó, không
tin email do client tự khai. Sau khi có email, phòng ban/vai trò tra trong DB (không nhận từ client).
Không có token hợp lệ -> từ chối hết (fail closed), kể cả khi chạy dev. Đã gỡ X-KB-Token ở giai đoạn 6.
"""

import functools
import logging
import re
from datetime import date

import anyio
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from app import tracing
from app.auth.oidc import OidcError, OidcVerifier, get_verifier
from app.config import settings
from app.db import SessionLocal
from app.rag.acl import load_principal
from app.rag.answer import ask

log = logging.getLogger("knowledge-mcp")

mcp = MCPServer(
    name="knowledge-mcp",
    instructions=(
        "Tra cứu quy chế, quy trình, chính sách, hướng dẫn nội bộ của Công ty A (CTA) bằng ask_knowledge, "
        "hỏi số liệu nghỉ phép (số dư phép, đơn nghỉ) bằng query_data, "
        "phân loại email/ticket kèm soạn nháp trả lời bằng triage_message, "
        "và so sánh hai phiên bản của một văn bản (sửa đổi, thay thế) bằng compare_versions. "
        "Kết quả đã được lọc theo quyền của người đang chat."
    ),
)


def authenticate_headers(headers: dict[str, str], verifier: OidcVerifier | None) -> str:
    """Email của người đang chat, hoặc PermissionError. Tách khỏi Context để test không cần dựng MCP."""
    headers = {k.lower(): v for k, v in headers.items()}
    auth = headers.get("authorization", "").strip()
    # "{{" (hoặc chuỗi rỗng sau "Bearer") = LibreChat chưa thay biến vì người dùng không đăng nhập bằng OIDC
    # (vd vẫn dùng email/mật khẩu): không có token để kiểm.
    if not auth.lower().startswith("bearer ") or "{{" in auth or not auth[7:].strip():
        raise PermissionError("knowledge-mcp: thiếu Bearer token (hãy đăng nhập LibreChat bằng Zitadel)")
    if verifier is None:
        raise PermissionError("knowledge-mcp: chưa cấu hình OIDC để kiểm Bearer token")
    try:
        return verifier.identity(auth[7:].strip()).email
    except OidcError as e:
        raise PermissionError(f"knowledge-mcp: {e}") from e


def _authenticate(ctx: Context) -> str:
    try:
        email = authenticate_headers(dict(ctx.headers or {}), get_verifier())
    except PermissionError:
        if s := tracing.current():
            s.set(auth="denied")
        raise
    tracing.set_user(email)
    return email


def traced(fn):
    """Span gốc `mcp.tool` cho mỗi lời gọi tool (ADR-011). LibreChat gửi mã tin nhắn qua header nên mọi tool
    trong một lượt chat (kể cả ở erp-mcp) chung một trace_id. Giữ nguyên chữ ký để MCP dựng được schema."""

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        ctx = kwargs.get("ctx")
        headers = dict(getattr(ctx, "headers", None) or {}) if ctx is not None else {}
        with tracing.span("mcp.tool", **tracing.from_headers(headers),
                          **{"mcp.server": "knowledge-mcp", "mcp.tool": fn.__name__}):
            return await fn(*args, **kwargs)

    return wrapper


_YEAR = re.compile(r"(?<!\d)(19|20)\d{2}(?!\d)")
# "12/3", "12-03-2025", "ngày 5 tháng 3", "tháng 3"
_DATE_HINT = re.compile(r"\d{1,2}\s*[/\-.]\s*\d{1,2}|ngày\s*\d{1,2}|tháng\s*\d{1,2}", re.IGNORECASE)


def usable_as_of(question: str, ref: date) -> bool:
    """Mô hình nhỏ hay tự điền as_of dù người dùng không nói gì (vd 2023-10-05) -> lọc hết tài liệu.
    Chỉ tin as_of khi chính câu hỏi nhắc năm trùng với as_of, hoặc có ngày/tháng cụ thể."""
    years = {int(m.group(0)) for m in _YEAR.finditer(question)}
    if years:
        return ref.year in years
    return bool(_DATE_HINT.search(question))


def _ask_sync(email: str, question: str, as_of: date | None) -> str:
    with SessionLocal() as db:
        p = load_principal(db, email)
        if p is None:
            return "Tài khoản của bạn chưa có trong danh bạ nhân sự CTA nên không tra cứu được tài liệu."
        if not p.active:
            return "Tài khoản nhân sự của bạn không còn hoạt động nên không tra cứu được tài liệu nội bộ."
        return ask(db, question, p, as_of=as_of).render()


MCP_ROWS = 30  # bảng trong khung chat: đủ đọc, không làm tràn ngữ cảnh của model chat


def _md_cell(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v).replace("|", "/").replace("\n", " ")


def render_data_answer(a) -> str:
    """DataAnswer -> văn bản cho model chat trình bày lại. Luôn kèm phạm vi và câu SQL (ADR-008 điểm 6)."""
    parts = [f"Phạm vi: {a.scope_note}"]
    if a.status == "denied":
        parts.append("Tài khoản của bạn chưa được xem dữ liệu nào qua công cụ này.")
    elif a.status == "clarify":
        parts.append(f"Cần hỏi lại người dùng: {a.clarify_question}")
    elif a.status == "failed":
        parts.append(f"Không trả lời được sau {a.attempts} lần thử. Lỗi cuối: {a.error}")
    else:
        if a.summary:
            parts.append(f"Tóm tắt: {a.summary}")
        if a.rows:
            head = a.rows[:MCP_ROWS]
            table = ["| " + " | ".join(a.columns) + " |", "|" + "---|" * len(a.columns)]
            table += ["| " + " | ".join(_md_cell(v) for v in r) + " |" for r in head]
            more = len(a.rows) - len(head)
            if more > 0 or a.truncated:
                cut = ", kết quả đã bị cắt ở giới hạn" if a.truncated else ""
                table.append(f"(còn {more} dòng nữa{cut}; xem đủ ở portal, mục Hỏi dữ liệu)")
            parts.append("\n".join(table))
        else:
            parts.append("Không có dòng nào phù hợp trong phạm vi dữ liệu của người dùng.")
    if a.assumptions:
        parts.append("Giả định: " + "; ".join(a.assumptions))
    if a.review_reasons:
        parts.append("Cần kiểm tra lại: " + "; ".join(a.review_reasons))
    if a.sql:
        parts.append(f"SQL đã chạy: {a.sql}")
    return "\n\n".join(parts)


def _query_data_sync(email: str, question: str) -> str:
    from app.text2sql.generate import LlmUnavailable
    from app.text2sql.run import Text2SqlDisabled
    from app.text2sql.service import ask_data

    with SessionLocal() as db:
        p = load_principal(db, email)
        if p is None:
            return "Tài khoản của bạn chưa có trong danh bạ nhân sự CTA nên không hỏi được dữ liệu."
        if not p.active:
            return "Tài khoản nhân sự của bạn không còn hoạt động nên không hỏi được dữ liệu nội bộ."
        try:
            return render_data_answer(ask_data(db, p, question))
        except (Text2SqlDisabled, LlmUnavailable) as e:
            return f"Công cụ Hỏi dữ liệu chưa được bật: {e}"


@mcp.tool()
@traced
async def query_data(question: str, ctx: Context) -> str:
    """Trả lời câu hỏi SỐ LIỆU về nghỉ phép của CTA bằng cách truy vấn cơ sở dữ liệu: số dư phép (được hưởng,
    đã dùng, còn lại, tồn) và đơn nghỉ (loại, ngày, số ngày, trạng thái duyệt) của những nhân viên người
    dùng được
    xem. Ví dụ: "phòng nào dùng nhiều phép nhất", "đơn nào đang chờ duyệt", "tôi còn mấy ngày phép".
    KHÔNG dùng cho câu hỏi về quy định (dùng ask_knowledge). Không có dữ liệu lương, dự án, số điện thoại.

    Kết quả đã được lọc theo quyền của người đang chat ở tầng cơ sở dữ liệu. Khi trình bày lại: luôn nói rõ
    dòng
    "Phạm vi", giữ nguyên các con số, không tự tính thêm. Nếu kết quả bảo cần hỏi lại thì hỏi lại người dùng.

    Args:
        question: câu hỏi đầy đủ bằng tiếng Việt, viết lại rõ nghĩa nếu đang hỏi tiếp câu trước.
    """
    try:
        email = _authenticate(ctx)
    except PermissionError as e:
        log.warning("%s", e)
        return f"Từ chối truy cập: {e}"
    # Gọi LLM local + DB là việc đồng bộ -> chạy trong thread để không chặn event loop
    return await anyio.to_thread.run_sync(_query_data_sync, email, " ".join(question.split())[:500])


def render_triage(r) -> str:
    """TriageResult -> văn bản cho model chat trình bày lại. Luôn nhắc đây là NHÁP chưa gửi."""
    if r.status == "blocked":
        return f"Không xử lý được: {r.error}"
    if r.status == "failed":
        return f"Không phân loại được: {r.error}"
    parts = [
        f"Loại: {r.loai_ten} · Ưu tiên: {r.uu_tien_ten} (phản hồi đầu tiên trong {r.sla_gio} giờ làm việc) · "
        f"Chuyển: {r.phong_ten}",
        f"Tóm tắt: {r.tom_tat}",
    ]
    parts += r.uu_tien_ly_do
    if r.draft:
        d = r.draft
        parts.append(f"BẢN NHÁP (chưa gửi, người dùng phải đọc và sửa)\nTiêu đề: {d.tieu_de}\n\n{d.noi_dung}")
        if d.thieu_thong_tin:
            parts.append("Cần hỏi lại người gửi: " + "; ".join(d.thieu_thong_tin))
    elif r.soan == "khong":
        parts.append("Loại này không cần soạn trả lời.")
    if r.review_reasons:
        parts.append("Cần kiểm tra lại: " + "; ".join(r.review_reasons))
    return "\n\n".join(parts)


def _triage_sync(email: str, subject: str, body: str) -> str:
    from app.triage.generate import LlmUnavailable
    from app.triage.service import TriageInput, triage_message

    with SessionLocal() as db:
        p = load_principal(db, email)
        if p is None:
            return "Tài khoản của bạn chưa có trong danh bạ nhân sự CTA nên không dùng được công cụ này."
        if not p.active:
            return "Tài khoản nhân sự của bạn không còn hoạt động nên không dùng được công cụ này."
        try:
            return render_triage(triage_message(db, p, TriageInput(subject=subject, body=body)))
        except LlmUnavailable as e:
            return f"Công cụ phân loại chưa được bật: {e}"


@mcp.tool()
@traced
async def triage_message(body: str, ctx: Context, subject: str = "") -> str:
    """Phân loại một email hoặc ticket đến (loại, mức ưu tiên, phòng nên xử lý) và soạn NHÁP thư trả lời. Dùng khi
    người dùng dán một email/ticket và nhờ "phân loại", "xem thư này của ai xử lý", "soạn giúp thư trả lời".
    KHÔNG gửi thư và không tạo ticket. Khi trình bày lại: nói rõ đây là bản nháp, giữ nguyên các dòng trích dẫn
    nguồn và mục "Cần kiểm tra lại", không tự thêm con số hay cam kết nào vào nháp.

    Args:
        body: toàn bộ nội dung email hoặc ticket, chép nguyên văn.
        subject: tiêu đề (bỏ trống nếu không có).
    """
    try:
        email = _authenticate(ctx)
    except PermissionError as e:
        log.warning("%s", e)
        return f"Từ chối truy cập: {e}"
    return await anyio.to_thread.run_sync(_triage_sync, email, " ".join(subject.split())[:300], body[:20_000])


def render_compare(r: dict, max_changes: int = 12) -> str:
    """Kết quả so sánh -> văn bản cho model chat trình bày lại. Chỉ có phần code tìm được, không có lời giải thích
    của model khác: model chat tự diễn đạt, nên phải nhắc nó giữ nguyên con số."""
    left, right, c = r["left"], r["right"], r["counts"]

    def head(v: dict) -> str:
        eff = f"hiệu lực từ {v['effective_from']}" if v["effective_from"] else "chưa rõ ngày hiệu lực"
        return f"{v['doc_id']} ({v['so_hieu'] or 'chưa có số hiệu'}, {eff})"

    parts = [
        f"So sánh bản cũ {head(left)} với bản mới {head(right)}.",
        f"Tổng hợp: {c['sua']} mục sửa, {c['them']} mục thêm, {c['bo']} mục bỏ, {c['di_chuyen']} mục chỉ đổi số "
        f"hoặc vị trí, {c['giu_nguyen']} mục giữ nguyên.",
    ]
    shown = [x for x in r["changes"] if x["loai"] in ("sua", "them", "bo")][:max_changes]
    for x in shown:
        kind = {"sua": "SỬA", "them": "THÊM", "bo": "BỎ"}[x["loai"]]
        title = x["label"] + (f" (trước là {x['label_trai']})" if x["doi_so"] and x["label_trai"] else "")
        lines = [f"- [{kind} · mức {x['muc_do']}] {title}. {'; '.join(x['ly_do_muc_do'])}"]
        for ln in x["lines"]:
            if ln["kieu"] == "giu":
                continue
            who = f"{ln['khoan']}: " if ln["khoan"] else ""
            if ln["kieu"] == "sua":
                lines.append(f"    {who}CŨ: {ln['truoc']}\n    {' ' * len(who)}MỚI: {ln['sau']}")
            elif ln["kieu"] == "them":
                lines.append(f"    {who}MỚI THÊM: {ln['sau']}")
            else:
                lines.append(f"    {who}BỊ BỎ: {ln['truoc']}")
        parts.append("\n".join(lines))
    rest = len([x for x in r["changes"] if x["loai"] in ("sua", "them", "bo")]) - len(shown)
    if rest > 0:
        parts.append(f"(còn {rest} thay đổi nữa; xem đủ và xuất bảng so sánh ở portal, mục So sánh phiên bản)")
    moved = [f"{x['label_trai']} → {x['label_phai']}" for x in r["changes"] if x["loai"] == "di_chuyen"]
    if moved:
        parts.append("Chỉ đổi số hoặc vị trí, nội dung không đổi: " + "; ".join(moved))
    if r["review_reasons"]:
        parts.append("Cần kiểm tra lại: " + "; ".join(r["review_reasons"]))
    return "\n\n".join(parts)


def _compare_sync(email: str, document: str, from_date: date | None, to_date: date | None) -> str:
    from app.compare.service import CompareError, compare_documents, resolve_versions

    with SessionLocal() as db:
        p = load_principal(db, email)
        if p is None:
            return "Tài khoản của bạn chưa có trong danh bạ nhân sự CTA nên không so sánh được văn bản."
        if not p.active:
            return "Tài khoản nhân sự của bạn không còn hoạt động nên không so sánh được văn bản nội bộ."
        try:
            left, right = resolve_versions(db, p, document, from_date, to_date)
            # Đường chat: văn bản Mật không đi qua (kết quả sẽ tới model chat, có thể là cloud); không gọi LLM ở đây
            return render_compare(compare_documents(db, p, left, right, allow_classified_text=False))
        except CompareError as e:
            return e.message


@mcp.tool()
@traced
async def compare_versions(document: str, ctx: Context, from_date: str | None = None,
                           to_date: str | None = None) -> str:
    """So sánh hai phiên bản của MỘT văn bản nội bộ CTA (bản cũ và bản thay thế nó) và liệt kê chính xác những chỗ
    khác nhau: Điều nào sửa, thêm, bỏ, con số nào đổi từ gì sang gì. Dùng khi người dùng hỏi "quy chế X năm 2026
    khác năm 2024 chỗ nào", "bản mới thay đổi gì", "so sánh hai bản". Phần tìm chỗ khác nhau do chương trình làm, không
    phải do đoán. KHÔNG dùng để hỏi quy định hiện hành (dùng ask_knowledge).

    Khi trình bày lại: giữ nguyên con số và tên Điều trong kết quả, nêu rõ Điều/khoản, không thêm thay đổi nào ngoài
    danh sách, không suy đoán lý do ban hành. Nếu kết quả báo có nhiều văn bản khớp thì hỏi lại người dùng.

    Args:
        document: mã, số hiệu hoặc tên văn bản (vd "CTA-QC-003", "01/2026/QĐ-CTA", "quy chế nghỉ phép").
        from_date: ngày YYYY-MM-DD của bản cũ cần so (hệ thống lấy bản có hiệu lực ngày đó). Bỏ trống = bản liền trước.
        to_date: ngày YYYY-MM-DD của bản mới cần so. Bỏ trống = bản đang có hiệu lực hôm nay.
    """
    try:
        email = _authenticate(ctx)
    except PermissionError as e:
        log.warning("%s", e)
        return f"Từ chối truy cập: {e}"
    try:
        frm = date.fromisoformat(from_date) if from_date else None
        to = date.fromisoformat(to_date) if to_date else None
    except ValueError:
        return "from_date và to_date phải có dạng YYYY-MM-DD."
    return await anyio.to_thread.run_sync(_compare_sync, email, " ".join(document.split())[:200], frm, to)


@mcp.tool()
@traced
async def ask_knowledge(question: str, ctx: Context, as_of: str | None = None) -> str:
    """Trả lời câu hỏi về quy định nội bộ CTA: nghỉ phép, nội quy, giờ làm việc, lương thưởng, công tác phí,
    mua sắm – thanh toán, tuyển dụng, CNTT, an toàn thông tin, dự án... Câu trả lời đã có trích dẫn [n] và
    danh sách nguồn: hãy giữ nguyên trích dẫn và nguồn khi trình bày lại cho người dùng, không thêm thông tin
    ngoài kết quả này. Nếu kết quả nói không tìm thấy, hãy nói đúng như vậy, không trả lời từ kiến thức chung.

    Args:
        question: câu hỏi đầy đủ, viết lại rõ nghĩa nếu đang hỏi tiếp câu trước (vd "còn nghỉ ốm thì sao?"
            -> "Quy định nghỉ ốm như thế nào?").
        as_of: ngày tham chiếu YYYY-MM-DD, CHỈ điền khi người dùng hỏi về quy định tại một thời điểm khác
            hôm nay (vd "năm 2024 được mấy ngày phép" -> "2024-06-30"). Bỏ trống trong mọi trường hợp khác.
    """
    try:
        email = _authenticate(ctx)
    except PermissionError as e:
        log.warning("%s", e)
        return f"Từ chối truy cập: {e}"
    ref = None
    if as_of:
        try:
            ref = date.fromisoformat(as_of)
        except ValueError:
            return "as_of phải có dạng YYYY-MM-DD."
        if not usable_as_of(question, ref):
            log.info("bỏ as_of=%s do mô hình tự điền, câu hỏi không nhắc thời điểm: %r", as_of, question)
            ref = None
    # DB + embedding là code đồng bộ -> chạy trong thread để không chặn event loop của server
    return await anyio.to_thread.run_sync(_ask_sync, email, question, ref)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    tracing.SERVICE = "knowledge-mcp"
    tracing.startup()
    if get_verifier() is None:
        log.warning("OIDC chưa cấu hình (OIDC_ISSUER, OIDC_PROJECT_ID): mọi request sẽ bị từ chối")
    # Chống DNS rebinding: chỉ nhận Host là localhost hoặc host.docker.internal (LibreChat trong Docker).
    security = TransportSecuritySettings(
        allowed_hosts=["127.0.0.1:*", "localhost:*", "host.docker.internal:*"],
        allowed_origins=["http://127.0.0.1:*", "http://localhost:*"],
    )
    mcp.run(
        transport="streamable-http", host=settings.kb_mcp_host, port=settings.kb_mcp_port,
        transport_security=security, stateless_http=True,
    )


if __name__ == "__main__":
    main()
