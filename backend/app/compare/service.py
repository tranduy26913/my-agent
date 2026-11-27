"""Nghiệp vụ tool So sánh phiên bản văn bản (docs/12, kế hoạch gốc docs/09 mục 5).

    code tìm thay đổi (diff.py)  ->  LLM giải thích từng thay đổi, theo yêu cầu (explain.py)  ->  người đọc

Hai lớp, giống app/triage/service.py:
- `compare_sides()`: luồng thuần, không biết DB hay FastAPI. Test chạy lớp này.
- `compare_documents()` và các hàm còn lại: nối DB (quyền xem, lưu tạm, audit, UsageLog). Router và MCP gọi lớp này.

Quyền (ADR-001): người dùng phải xem được CẢ HAI bản. Thiếu quyền một bản, hoặc bản không tồn tại, hoặc bị cách ly:
cùng một thông báo 404, không cho biết bản đó có hay không. Chuỗi phiên bản chỉ đi qua các bản người đó xem được.

Ghi nhận: `compare_run` / `compare_explain` / `compare_export` vào audit_logs, KHÔNG lưu nội dung văn bản, chỉ mã văn bản,
số lượng thay đổi và cờ. UsageLog purpose "compare" cho mỗi lần gọi LLM.
"""

import copy
import hashlib
import logging
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.compare import diff
from app.compare import explain as ex
from app.compare.diff import BO, SUA, THEM, Change, Line, Segment
from app.compare.structure import Unit, parse_units
from app.config import settings
from app.docio import DocioError
from app.docio import read as docio_read
from app.docio.structure import parse_blocks
from app.llm.base import LLMClient, Usage
from app.models import AuditLog, Chunk, CompareRun, Document
from app.observability import record_usage
from app.rag.acl import Principal, acl_sql

log = logging.getLogger(__name__)

NOT_FOUND = "Không tìm thấy văn bản này hoặc bạn không có quyền xem."
MIN_PAIRED = 0.3  # dưới ngần này số Điều ghép được: nhiều khả năng không phải hai phiên bản của nhau
CLASSIFIED_NO_CHAT = "Văn bản Mật chỉ so sánh được trên portal (CTA-CS-007 Điều 5), không so sánh qua khung chat."


class CompareError(Exception):
    """Lỗi nghiệp vụ có mã HTTP và thông báo đọc được. Router đổi thành HTTPException."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.message, self.status_code = message, status_code


@dataclass
class Side:
    doc_id: str
    so_hieu: str | None
    title: str
    version: str | None
    effective_from: date | None
    effective_to: date | None
    classified: bool
    units: list[Unit] = field(default_factory=list)
    upload: bool = False  # tệp người dùng tải lên, không phải văn bản trong kho
    warnings: list[str] = field(default_factory=list)  # điều đáng nói khi đọc tệp (hộp văn bản bị bỏ, mất bố cục PDF...)

    def info(self) -> dict:
        return {
            "doc_id": self.doc_id, "so_hieu": self.so_hieu, "title": self.title, "version": self.version,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "effective_to": self.effective_to.isoformat() if self.effective_to else None,
            "classified": self.classified, "n_units": len(self.units), "upload": self.upload,
        }


# ------------------------------------------------------------------ luồng thuần


def _seg(s: Segment) -> dict:
    return {"op": s.op, "text": s.text}


def change_to_dict(c: Change) -> dict:
    quiet = c.loai in (diff.GIU_NGUYEN, diff.DI_CHUYEN)  # nội dung không đổi: không cần gửi từng dòng
    e = c.giai_thich
    return {
        "index": c.index, "loai": c.loai, "label": c.label,
        "label_trai": c.trai.label if c.trai else None, "label_phai": c.phai.label if c.phai else None,
        "doi_so": c.doi_so, "doi_ten": c.doi_ten, "doi_cho": c.doi_cho, "do_giong": c.do_giong,
        "muc_do": c.muc_do, "ly_do_muc_do": c.ly_do_muc_do,
        "so_thay_doi": [{"truoc": a, "sau": b} for a, b in c.so_thay_doi],
        "lines": [] if quiet else [
            {"kieu": ln.kieu, "khoan": ln.khoan, "truoc": ln.truoc, "sau": ln.sau,
             "segments": [_seg(s) for s in ln.segments]}
            for ln in c.lines
        ],
        "giai_thich": {"tom_tat": e.tom_tat, "doi_tuong_anh_huong": e.doi_tuong_anh_huong,
                       "vi_sao_quan_trong": e.vi_sao_quan_trong} if e else None,
    }


def change_from_dict(d: dict) -> Change:
    """Dựng lại Change từ kết quả đã lưu để giải thích từng cái theo yêu cầu. Chỉ cần những gì explain.py đọc."""
    def unit(label: str | None) -> Unit | None:
        return Unit(key="", label=label, so=None, title=label, path="", text="", ordinal=0) if label else None

    lines = [Line(x["kieu"], x["khoan"], x["truoc"], x["sau"], [Segment(s["op"], s["text"]) for s in x["segments"]])
             for x in d["lines"]]
    return Change(
        index=d["index"], loai=d["loai"], trai=unit(d["label_trai"]), phai=unit(d["label_phai"]),
        doi_so=d["doi_so"], doi_ten=d["doi_ten"], doi_cho=d["doi_cho"], do_giong=d["do_giong"], lines=lines,
        so_thay_doi=[(x["truoc"], x["sau"]) for x in d["so_thay_doi"]], muc_do=d["muc_do"],
        ly_do_muc_do=d["ly_do_muc_do"],
    )


def sort_for_display(changes: list[dict]) -> list[dict]:
    """Sắp theo mức độ (cao trước) rồi theo thứ tự đọc; mục giữ nguyên xuống cuối."""
    def key(c: dict):
        return (c["loai"] == diff.GIU_NGUYEN, diff.LEVEL_RANK[c["muc_do"]], c["index"])

    return sorted(changes, key=key)


def compare_sides(left: Side, right: Side) -> dict:
    """So sánh tất định hai bản. Trả dict kết quả (chưa có lời giải thích, chưa có id)."""
    t0 = time.perf_counter()
    changes = diff.compare_units(left.units, right.units)
    ratio = diff.paired_ratio(changes)
    reasons: list[str] = []
    if ratio < MIN_PAIRED:
        reasons.append("Hai văn bản có rất ít Điều giống nhau: có thể chúng không phải hai phiên bản của cùng một văn bản.")
    if left.effective_from and right.effective_from and left.effective_from > right.effective_from:
        reasons.append("Bản bên trái có hiệu lực SAU bản bên phải: kết quả đọc theo chiều từ bản mới về bản cũ.")
    if not left.units or not right.units:
        reasons.append("Một trong hai văn bản chưa có nội dung để so sánh.")
    reasons += [*left.warnings, *right.warnings]
    # Văn bản không chia theo Điều thì so theo heading, kém chắc chắn hơn
    for s, name in ((left, "trái"), (right, "phải")):
        if s.units and not any(u.so is not None for u in s.units):
            reasons.append(f"Bản {name} không chia theo Điều: đã so theo từng mục có tiêu đề, độ chính xác thấp hơn.")
    return {
        "left": left.info(), "right": right.info(),
        "counts": diff.counts(changes), "paired_ratio": round(ratio, 3),
        "changes": sort_for_display([change_to_dict(c) for c in changes]),
        "explain_status": "off", "needs_review": bool(reasons), "review_reasons": reasons,
        "model": "", "latency_ms": int((time.perf_counter() - t0) * 1000),
    }


def explain_change(llm: LLMClient, change: Change, doc_title: str) -> tuple[ex.Explanation | None, str, Usage]:
    """Giải thích MỘT thay đổi và kiểm số. Trả (giải thích hoặc None, lý do bỏ nếu có, usage)."""
    try:
        e = ex.explain(llm, change, doc_title)
    except Exception as exc:  # noqa: BLE001 - mọi lỗi model/mạng đều chỉ là "chưa giải thích được"
        log.warning("compare: giải thích lỗi: %s", exc)
        return None, "Model chưa giải thích được thay đổi này.", Usage()
    bad = ex.bad_numbers(e, change)
    if bad:
        return None, "Lời giải thích của model có con số không có trong thay đổi (" + ", ".join(bad[:3]) + ") nên đã bỏ.", e.usage
    if len(e.tom_tat) < 10:
        return None, "Model trả lời giải thích quá ngắn.", e.usage
    return e, "", e.usage


def explain_all(result: dict, llm: LLMClient, doc_title: str, on_usage: Callable[[Usage], None] | None = None,
                limit: int | None = None) -> dict:
    """Giải thích các thay đổi (mức cao trước) trong `result`, tối đa `limit`. Sửa tại chỗ và trả `result`."""
    track = on_usage or (lambda u: None)
    cap = settings.compare_max_explain if limit is None else limit
    todo = [c for c in result["changes"] if c["loai"] in (SUA, THEM, BO) and not c["giai_thich"]]
    done = 0
    for d in todo[:cap]:
        e, why, usage = explain_change(llm, change_from_dict(d), doc_title)
        track(usage)
        if e:
            d["giai_thich"] = {"tom_tat": e.tom_tat, "doi_tuong_anh_huong": e.doi_tuong_anh_huong,
                               "vi_sao_quan_trong": e.vi_sao_quan_trong}
            done += 1
        else:
            result["review_reasons"].append(f"{d['label']}: {why}")
    if len(todo) > cap:
        result["review_reasons"].append(f"Chỉ giải thích {cap}/{len(todo)} thay đổi (mức cao trước): "
                                        "bấm vào từng mục còn lại để giải thích tiếp.")
    result["explain_status"] = "ok" if done else result["explain_status"]
    result["needs_review"] = bool(result["review_reasons"])
    result["model"] = llm.model
    return result


# ------------------------------------------------------------------ nối DB: quyền, dữ liệu


def _visible_stmt(p: Principal):
    return select(Document).where(acl_sql(p), Document.quarantined.is_(False))


def get_visible(db: Session, p: Principal, doc_id: str) -> Document:
    d = db.execute(_visible_stmt(p).where(Document.doc_id == doc_id)).scalar_one_or_none()
    if d is None:
        raise CompareError(NOT_FOUND, 404)
    return d


def load_side(db: Session, d: Document) -> Side:
    rows = db.execute(
        # chỉ 2 cột cần: không kéo cột vector 1024 chiều
        select(Chunk.section, Chunk.content).where(Chunk.document_id == d.id).order_by(Chunk.ordinal)
    ).all()
    return Side(
        doc_id=d.doc_id, so_hieu=d.so_hieu, title=d.title, version=d.version, effective_from=d.effective_from,
        effective_to=d.effective_to, classified=d.classification == "Mat",
        units=parse_units([(s, c) for s, c in rows], d.doc_id),
    )


def _in_force(d: Document, day: date) -> bool:
    return (d.effective_from is None or d.effective_from <= day) and (d.effective_to is None or day < d.effective_to)


def version_chain(db: Session, p: Principal, start: Document) -> list[Document]:
    """Các phiên bản của cùng một văn bản, từ cũ tới mới, CHỈ gồm bản người này xem được: đi theo
    supersedes/superseded_by và dừng ở bản không xem được (không lộ ra là có bản đó)."""
    def fetch(doc_id: str | None) -> Document | None:
        if not doc_id:
            return None
        return db.execute(_visible_stmt(p).where(Document.doc_id == doc_id)).scalar_one_or_none()

    seen = {start.doc_id}
    older, cur = [], start
    while len(seen) < 50 and (prev := fetch(cur.supersedes)) and prev.doc_id not in seen:
        older.append(prev)
        seen.add(prev.doc_id)
        cur = prev
    newer, cur = [], start
    while len(seen) < 50 and (nxt := fetch(cur.superseded_by)) and nxt.doc_id not in seen:
        newer.append(nxt)
        seen.add(nxt.doc_id)
        cur = nxt
    return [*reversed(older), start, *newer]


def find_documents(db: Session, p: Principal, text: str) -> list[Document]:
    """Tìm văn bản người này xem được theo mã, số hiệu hoặc các từ trong tên. Khớp chính xác mã/số hiệu thắng."""
    t = " ".join(text.split())
    if not t:
        return []
    low = t.lower()
    exact = db.execute(_visible_stmt(p).where(
        (func.lower(Document.doc_id) == low) | (func.lower(Document.so_hieu) == low))).scalars().all()
    if exact:
        return list(exact)
    stmt = _visible_stmt(p)
    for w in t.split():
        stmt = stmt.where(Document.title.ilike(f"%{w.replace('%', '').replace('_', '')}%"))
    return list(db.execute(stmt.order_by(Document.effective_from)).scalars().all())


def resolve_versions(db: Session, p: Principal, document: str, from_date: date | None, to_date: date | None,
                     today: date | None = None) -> tuple[str, str]:
    """(doc_id bản cũ, doc_id bản mới) từ tên/mã văn bản và các mốc ngày (docs/09 đầu vào c).

    Không khai ngày: so bản đứng trước với bản người dùng nêu (hoặc bản mới nhất của chuỗi). Chỉ khai `from_date`:
    đến hôm nay. Chỉ khai `to_date`: từ bản đứng ngay trước bản có hiệu lực ngày đó."""
    today = today or date.today()
    found = find_documents(db, p, document)
    if not found:
        raise CompareError(NOT_FOUND, 404)
    chains = {tuple(d.doc_id for d in version_chain(db, p, f)) for f in found}
    if len(chains) > 1:
        names = "; ".join(f"{f.doc_id} ({f.title})" for f in found[:6])
        raise CompareError(f"Có nhiều văn bản khớp \"{document}\": {names}. Hãy nêu rõ mã văn bản.", 422)
    chain = version_chain(db, p, found[0])
    if len(chain) < 2:
        raise CompareError(f"{chain[0].doc_id} chưa có phiên bản nào khác để so sánh.", 422)

    def at(day: date) -> Document:
        d = next((c for c in chain if _in_force(c, day)), None)
        if d is None:
            raise CompareError(f"Không có phiên bản nào của văn bản này có hiệu lực vào ngày {day.strftime('%d/%m/%Y')}.", 404)
        return d

    if from_date is None and to_date is None:
        # bản người dùng nêu tên (nếu nêu đúng mã) so với bản liền trước; nêu theo tên chung thì so hai bản mới nhất
        i = next((k for k, c in enumerate(chain) if c.doc_id == found[0].doc_id), len(chain) - 1) \
            if len(found) == 1 else len(chain) - 1
        i = max(i, 1)
        left, right = chain[i - 1], chain[i]
    else:
        right = at(to_date or today)
        if from_date is None:
            k = chain.index(right)
            if k == 0:
                raise CompareError(f"{right.doc_id} là bản đầu tiên, không có bản nào trước để so sánh.", 422)
            left = chain[k - 1]
        else:
            left = at(from_date)
    if left.doc_id == right.doc_id:
        raise CompareError(f"Hai mốc ngày cùng rơi vào một bản ({left.doc_id}): không có gì để so sánh.", 422)
    return left.doc_id, right.doc_id


# ------------------------------------------------------------------ nối DB: chạy, lưu, giải thích, ghi nhận


def _purge_expired(db: Session) -> None:
    db.execute(delete(CompareRun).where(CompareRun.expires_at < datetime.now(UTC)))


def _audit(db: Session, p: Principal, event: str, detail: dict) -> None:
    db.add(AuditLog(user_id=p.employee_id, event=event, detail={"actor": p.email, **detail}))


UPLOAD_ID = "@upload"  # thay cho mã văn bản của một bên là tệp tải lên (cột compare_runs.left_doc_id/right_doc_id)


@dataclass
class Upload:
    """Tệp người dùng tải lên để so sánh. `classified`: người dùng khai tệp thuộc diện Mật. Hệ thống KHÔNG tự biết nhãn
    Mật của tệp ngoài kho, nên mặc định coi là Mật (an toàn): chỉ model chạy trên máy được giải thích tệp đó."""

    data: bytes
    filename: str
    classified: bool = True


Source = str | Upload  # mã văn bản trong kho hoặc tệp tải lên


def _clean_name(name: str) -> str:
    """Tên tệp để hiển thị: bỏ đường dẫn và ký tự điều khiển, tối đa 120 ký tự."""
    base = re.split(r"[\\/]", name or "")[-1]
    return re.sub(r"[\x00-\x1f\x7f]", "", base).strip()[:120] or "tệp không tên"


def side_from_upload(up: Upload, which: str) -> Side:
    """Đọc tệp bằng docio rồi tách Điều. Từ chối tệp mà việc so sánh sẽ cho kết quả sai lặng lẽ (theo dõi thay đổi...)."""
    name = _clean_name(up.filename)
    where = f"Tệp {which} ({name})"
    try:
        doc = docio_read(up.data, up.filename)
    except DocioError as e:
        hint = " Hãy dùng công cụ OCR để lấy văn bản từ tệp scan rồi lưu thành .docx hoặc .md." if e.code == "needs_ocr" else ""
        raise CompareError(f"{where}: {e.message}{hint}", 413 if e.code == "too_large" else 422) from e
    if blocked := doc.report.blocking("compare"):
        what = "; ".join(f"{f.label} ({f.count})" for f in blocked)
        raise CompareError(f"{where} có phần chưa hỗ trợ so sánh nên kết quả sẽ sai: {what}. "
                           "Hãy chấp nhận hoặc từ chối hết thay đổi trong Word rồi lưu lại.", 422)
    units = parse_blocks(doc)
    if not units:
        raise CompareError(f"{where}: không đọc được nội dung nào để so sánh.", 422)
    warnings = [f"{where}: {f.label} ({f.count} chỗ{', ' + f.where if f.where else ''})." for f in doc.report.warnings("compare")]
    warnings += [f"{where}: {n}" for n in doc.report.notes]
    return Side(UPLOAD_ID, None, name, None, None, None, up.classified, units, upload=True, warnings=warnings)


def _upload_audit(up: Upload) -> dict:
    """Dấu vết của tệp mà KHÔNG chứa tên hay nội dung: kích thước, đuôi và mã băm ngắn."""
    ext = "." + up.filename.rsplit(".", 1)[-1].lower()[:8] if "." in up.filename else ""
    return {"bytes": len(up.data), "ext": ext, "sha": hashlib.sha256(up.data).hexdigest()[:12]}


def compare_sources(db: Session, p: Principal, left: Source, right: Source, *,
                    llm: LLMClient | None = None, explain: bool = False,
                    allow_classified_text: bool = True) -> dict:
    """So sánh hai bên, mỗi bên là văn bản trong kho (theo quyền của `p`) hoặc tệp tải lên. `explain=True` giải thích
    luôn (mặc định không: giao diện giải thích từng mục theo yêu cầu để khỏi chờ lâu). `allow_classified_text=False`
    cho đường chat (MCP): không nhận văn bản Mật và không nhận tệp tải lên."""
    if isinstance(left, str) and left == right:
        raise CompareError("Hãy chọn hai văn bản khác nhau.", 422)
    # kiểm quyền CẢ HAI bản trong kho trước khi làm gì (kể cả trước khi đọc tệp tốn CPU)
    docs = {k: get_visible(db, p, v) for k, v in (("left", left), ("right", right)) if isinstance(v, str)}
    if not allow_classified_text and (
            "Mat" in [d.classification for d in docs.values()] or any(isinstance(v, Upload) for v in (left, right))):
        raise CompareError(CLASSIFIED_NO_CHAT, 403)
    sides = {}
    for k, v, name in (("left", left, "bên trái"), ("right", right, "bên phải")):
        sides[k] = load_side(db, docs[k]) if k in docs else side_from_upload(v, name)
    left_side, right_side = sides["left"], sides["right"]
    result = compare_sides(left_side, right_side)

    who = SimpleNamespace(id=p.employee_id or 0, department=p.department)
    if explain:
        llm = llm or ex.get_compare_llm()
        if (left_side.classified or right_side.classified) and ex.is_cloud(llm):
            result["explain_status"] = "skipped_classified"
            result["review_reasons"].append("Văn bản Mật không được gửi tới model cloud nên không có lời giải thích.")
            result["needs_review"] = True
        else:
            explain_all(result, llm, right_side.title, lambda u: record_usage(db, who, llm.model, u, purpose="compare"))

    now = datetime.now(UTC)
    run_id = uuid.uuid4().hex
    result["id"] = run_id
    left_id, right_id = left_side.doc_id, right_side.doc_id
    _purge_expired(db)
    db.add(CompareRun(id=run_id, user_id=p.employee_id or 0, left_doc_id=left_id, right_doc_id=right_id,
                      result=result, created_at=now, expires_at=now + timedelta(days=settings.compare_ttl_days)))
    detail = {
        "left": left_id, "right": right_id, "counts": result["counts"], "paired": result["paired_ratio"],
        "classified": left_side.classified or right_side.classified, "explain": result["explain_status"],
        "review": len(result["review_reasons"]), "model": result["model"], "latency_ms": result["latency_ms"],
    }
    uploads = {k: _upload_audit(v) for k, v in (("left", left), ("right", right)) if isinstance(v, Upload)}
    if uploads:
        detail["uploads"] = uploads
    _audit(db, p, "compare_run", detail)
    db.commit()
    return result


def compare_documents(db: Session, p: Principal, left_id: str, right_id: str, *,
                      llm: LLMClient | None = None, explain: bool = False,
                      allow_classified_text: bool = True) -> dict:
    """So sánh hai văn bản trong kho theo quyền của `p` (xem `compare_sources`)."""
    return compare_sources(db, p, left_id, right_id, llm=llm, explain=explain,
                           allow_classified_text=allow_classified_text)


def get_run(db: Session, p: Principal, run_id: str) -> CompareRun:
    """Lần so sánh của CHÍNH người dùng, và họ vẫn còn xem được cả hai bản. Không thì 404 như không có."""
    run = db.get(CompareRun, run_id)
    now = datetime.now(UTC)
    if run is None or run.user_id != (p.employee_id or 0) or run.expires_at < now:
        raise CompareError("Không tìm thấy kết quả so sánh (có thể đã hết hạn). Hãy so sánh lại.", 404)
    for doc_id in (run.left_doc_id, run.right_doc_id):
        if doc_id != UPLOAD_ID:  # bên là tệp tải lên: không có văn bản trong kho để kiểm quyền
            get_visible(db, p, doc_id)
    return run


def explain_run_change(db: Session, p: Principal, run_id: str, index: int, *, llm: LLMClient | None = None) -> dict:
    """Giải thích MỘT thay đổi của lần so sánh đã lưu, ghi kết quả vào bản lưu. Trả dict thay đổi đó."""
    run = get_run(db, p, run_id)
    result = copy.deepcopy(run.result)  # bản sao: sửa tại chỗ rồi gán lại thì SQLAlchemy mới thấy JSON đã đổi
    d = next((c for c in result["changes"] if c["index"] == index), None)
    if d is None or d["loai"] not in (SUA, THEM, BO):
        raise CompareError("Thay đổi này không cần giải thích (nội dung không đổi).", 422)
    llm = llm or ex.get_compare_llm()
    if (result["left"]["classified"] or result["right"]["classified"]) and ex.is_cloud(llm):
        raise CompareError("Văn bản Mật không được gửi tới model cloud nên không giải thích được. "
                           "Hãy dùng model chạy trên máy (COMPARE_LLM=local).", 403)
    who = SimpleNamespace(id=p.employee_id or 0, department=p.department)
    e, why, usage = explain_change(llm, change_from_dict(d), result["right"]["title"])
    record_usage(db, who, llm.model, usage, purpose="compare")
    if e:
        d["giai_thich"] = {"tom_tat": e.tom_tat, "doi_tuong_anh_huong": e.doi_tuong_anh_huong,
                           "vi_sao_quan_trong": e.vi_sao_quan_trong}
        result["explain_status"], result["model"] = "ok", llm.model
        run.result = result  # gán lại cả dict để SQLAlchemy thấy JSON đã đổi
    _audit(db, p, "compare_explain", {"run": run_id, "index": index, "ok": e is not None, "model": llm.model})
    db.commit()
    if not e:
        raise CompareError(why, 502)
    return d


def audit_export(db: Session, p: Principal, run: CompareRun) -> None:
    _audit(db, p, "compare_export", {"run": run.id, "left": run.left_doc_id, "right": run.right_doc_id})
    db.commit()


def suggestions(db: Session, p: Principal, today: date | None = None) -> dict:
    """Danh sách văn bản xem được và các cặp (bản cũ, bản mới) gợi ý theo chuỗi `supersedes`."""
    from app.rag.library_service import list_library

    lib = list_library(db, p, today=today or date.today())
    by_id = {d.doc_id: d for d in lib.items}
    pairs = [(by_id[d.supersedes], d) for d in lib.items if d.supersedes and d.supersedes in by_id]
    return {"documents": lib.items, "pairs": pairs}


def startup() -> None:
    """Tạo bảng compare_runs. Chạy nền để DB tắt không chặn API."""
    from app.db import engine

    try:
        CompareRun.__table__.create(bind=engine, checkfirst=True)
    except Exception:  # noqa: BLE001
        log.exception("Không tạo được bảng compare_runs")
