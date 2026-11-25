"""Nghiệp vụ tool Phân loại ticket/email và soạn nháp trả lời (docs/11).

    LLM đề xuất  ->  code kiểm và định tuyến  ->  người duyệt rồi tự gửi

Hệ thống KHÔNG gửi thư, không tạo ticket, không đổi dữ liệu nào: kết quả chỉ là phân loại + bản nháp để người đọc.

Hai lớp:
- `run_triage()`: luồng thuần, không biết DB hay FastAPI; LLM và tra kho tri thức được truyền vào. Test chạy lớp này.
- `triage_message()`: nối với DB (tra kho theo quyền người dùng, audit, UsageLog). Router và MCP gọi lớp này.

Ghi nhận (ADR-004 mục audit): `triage_analyze` / `triage_blocked`. KHÔNG lưu tiêu đề hay nội dung thư (có thể chứa dữ
liệu cá nhân), chỉ lưu độ dài, mã băm ngắn, loại, mức ưu tiên và các cờ. UsageLog purpose "triage" cho mỗi lần gọi LLM.
"""

import hashlib
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.config import settings
from app.llm.base import LLMClient, Usage
from app.models import AuditLog
from app.observability import record_usage
from app.rag.acl import Principal
from app.text2sql.generate import unsupported_numbers  # kiểm "con số phải có trong nguồn": dùng chung khuôn
from app.triage import generate as gen
from app.triage import rules

log = logging.getLogger(__name__)

MAX_NAME = 60


@dataclass
class KbAnswer:
    """Kết quả tra kho tri thức theo quyền của người đang soạn."""

    answer: str
    found: bool
    citations: list[str] = field(default_factory=list)
    withheld: bool = False  # có thể còn thông tin trong tài liệu Mật mà trợ lý không đọc


KbLookup = Callable[[str], KbAnswer]


@dataclass
class TriageInput:
    subject: str
    body: str
    sender_name: str = ""
    channel: str = "email"
    loai: str | None = None  # người chọn tay: bỏ bước phân loại của LLM
    want_draft: bool = True
    signer_name: str = ""  # người sẽ ký thư (người đang dùng tool)
    signer_dept: str = ""


@dataclass
class Draft:
    tieu_de: str
    noi_dung: str  # cả thư: lời chào + thân + nguồn + chữ ký
    thieu_thong_tin: list[str] = field(default_factory=list)
    nguon: list[str] = field(default_factory=list)
    kb_query: str = ""  # câu đã đem đi tra kho, hiện ra để người duyệt biết nháp dựa trên gì
    kb_found: bool | None = None  # None = loại này không tra kho


@dataclass
class TriageResult:
    status: str  # ok | blocked | failed
    loai: str = ""
    loai_ten: str = ""
    loai_do_nguoi_chon: bool = False
    uu_tien: str = ""
    uu_tien_ten: str = ""
    uu_tien_ly_do: list[str] = field(default_factory=list)
    phong: str = ""
    phong_ten: str = ""
    sla_gio: int = 0
    tom_tat: str = ""
    bang_chung: str = ""
    bang_chung_khop: bool = False
    do_chac_chan: str = ""
    nhay_cam: list[str] = field(default_factory=list)
    chi_dan_la: list[str] = field(default_factory=list)
    draft: Draft | None = None
    soan: str = ""  # kb | mau | khong: cách soạn của loại này
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)
    error: str = ""
    model: str = ""
    latency_ms: int = 0


# ------------------------------------------------------------------ lắp thư


def _clean_name(s: str) -> str:
    return " ".join(s.replace("<", " ").replace(">", " ").split())[:MAX_NAME]


def greeting(sender_name: str) -> str:
    """"Chào anh/chị Lan," lấy tên gọi (từ cuối). Không đoán giới tính từ tên."""
    name = _clean_name(sender_name)
    return f"Chào anh/chị {name.split()[-1]}," if name else "Chào anh/chị,"


def signature(signer_name: str, signer_dept: str) -> str:
    dept = rules.load_taxonomy()["phong"].get(signer_dept)
    lines = ["Trân trọng,", _clean_name(signer_name)]
    if dept:
        lines.append(f"Phòng {dept}")
    return "\n".join(x for x in lines if x)


def assemble(inp: TriageInput, body: str, citations: list[str]) -> tuple[str, list[str]]:
    """Khung thư do CODE ráp (lời chào, nguồn, chữ ký); model chỉ viết phần thân. Trả (thư, các nguồn đã dùng)."""
    used = sorted({n for n in rules.cited(body) if 1 <= n <= len(citations)})
    nguon = [f"[{n}] {citations[n - 1]}" for n in used]
    parts = [greeting(inp.sender_name), body.strip()]
    if nguon:
        parts.append("Nguồn:\n" + "\n".join(nguon))
    parts.append(signature(inp.signer_name, inp.signer_dept))
    return "\n\n".join(parts), nguon


# ------------------------------------------------------------------ luồng chính


def run_triage(inp: TriageInput, llm: LLMClient, kb: KbLookup | None = None,
               on_usage: Callable[[Usage], None] | None = None) -> TriageResult:
    t0 = time.perf_counter()
    track = on_usage or (lambda u: None)
    subject = " ".join(inp.subject.split())[:300]
    body = inp.body.strip()
    res = TriageResult(status="ok", model=llm.model)

    def done() -> TriageResult:
        res.needs_review = bool(res.review_reasons)
        res.latency_ms = int((time.perf_counter() - t0) * 1000)
        return res

    full_text = f"{subject}\n{body}"
    res.nhay_cam = rules.find_sensitive(full_text)
    res.chi_dan_la = rules.find_injection(full_text)

    # Nội dung nhạy cảm không đi ra ngoài máy (CTA-CS-007 Điều 5).
    if res.nhay_cam and gen.is_cloud(llm):
        res.status = "blocked"
        res.error = ("Thư có dấu hiệu nhạy cảm (" + res.nhay_cam[0] + ") nên không được gửi tới model cloud. "
                     "Hãy dùng model chạy trên máy (TRIAGE_LLM=local).")
        return done()

    if len(body) > settings.triage_max_chars:
        body = body[: settings.triage_max_chars]
        res.review_reasons.append(f"Thư dài hơn {settings.triage_max_chars} ký tự, chỉ đọc phần đầu.")

    # --- 1. phân loại
    if inp.loai:
        loai = rules.valid_loai(inp.loai)
        res.loai_do_nguoi_chon = True
        res.tom_tat = subject or body[:200]
        priority = rules.decide_priority(full_text, None, loai)
    else:
        try:
            c = gen.classify(llm, subject, body, _clean_name(inp.sender_name), inp.channel)
        except Exception as e:  # noqa: BLE001 - mọi lỗi model/mạng đều chỉ là "chưa phân loại được"
            log.warning("triage: phân loại lỗi: %s", e)
            res.status = "failed"
            res.error = "Model chưa phân loại được thư này. Hãy thử lại hoặc chọn loại thủ công."
            return done()
        track(c.usage)
        loai = c.loai
        res.tom_tat, res.bang_chung, res.do_chac_chan = c.tom_tat, c.bang_chung, c.do_chac_chan
        res.bang_chung_khop = rules.evidence_in_text(c.bang_chung, full_text)
        # Mức ưu tiên do code tính (mặc định của loại + từ khoá), không lấy từ model: đo thấy model nhỏ gán "trung
        # bình" cho cả câu hỏi thường và dễ bị thư tấn công đẩy lên cao (docs/11 mục 6).
        priority = rules.decide_priority(full_text, None, loai)
        if not res.bang_chung_khop:
            res.review_reasons.append("Câu bằng chứng model trích không có trong thư: hãy tự đọc lại để chọn loại.")
        if c.do_chac_chan == "thap":
            res.review_reasons.append("Model không chắc về loại này.")

    info = rules.route(loai)
    res.loai, res.loai_ten, res.soan = rules.valid_loai(loai), info["ten"], info["soan"]
    res.phong, res.phong_ten = info["phong"], info["phong_ten"]
    res.uu_tien, res.uu_tien_ten = priority.level, rules.level_name(priority.level)
    res.uu_tien_ly_do = priority.reasons
    res.sla_gio = rules.sla_hours(priority.level)

    if res.loai == rules.FALLBACK_LOAI:
        res.review_reasons.append("Không xếp được vào nhóm nào: cần người phân loại thủ công.")
    if info["nhay_cam"] or res.nhay_cam:
        res.review_reasons.append("Thư liên quan thông tin nhạy cảm: chỉ người có thẩm quyền được xử lý và trả lời.")
    if res.chi_dan_la:
        res.review_reasons.append(
            "Thư có câu giống chỉ dẫn cho trợ lý (\"" + res.chi_dan_la[0] + "\"). Đã coi là nội dung thư, không làm theo.")

    # --- 2. soạn nháp
    if not inp.want_draft or info["soan"] == "khong":
        return done()
    if (info["nhay_cam"] or res.nhay_cam) and gen.is_cloud(llm):
        res.review_reasons.append("Loại thư này nhạy cảm nên không soạn nháp bằng model cloud.")
        return done()
    try:
        res.draft = _draft(inp, subject, body, res, info, llm, kb, track)
    except Exception as e:  # noqa: BLE001 - phân loại vẫn dùng được khi nháp lỗi
        log.warning("triage: soạn nháp lỗi: %s", e)
        res.review_reasons.append("Không soạn được bản nháp, hãy tự viết trả lời.")
    return done()


def _draft(inp: TriageInput, subject: str, body: str, res: TriageResult, info: dict, llm: LLMClient,
           kb: KbLookup | None, track: Callable[[Usage], None]) -> Draft | None:
    nguon: str | None = None
    citations: list[str] = []
    kb_query, kb_found = "", None
    if info["soan"] == "kb":
        kb_query = res.tom_tat or subject
        kb_found = False
        nguon = ""
        if kb is not None:
            try:
                a = kb(kb_query)
            except Exception as e:  # noqa: BLE001 - kho lỗi thì nháp chỉ báo đã nhận
                log.warning("triage: tra kho lỗi: %s", e)
                res.review_reasons.append("Không tra được kho tri thức: nháp chỉ báo đã nhận.")
            else:
                kb_found, citations = a.found, a.citations
                if a.found:
                    listing = "\n".join(f"[{i}] {c}" for i, c in enumerate(a.citations, 1))
                    nguon = f"{a.answer}\n\nDanh sách nguồn:\n{listing}"
                if a.withheld:
                    res.review_reasons.append(
                        "Có thể còn thông tin trong tài liệu Mật mà trợ lý không đọc: hãy tự mở bản gốc nếu cần.")
        if not kb_found:
            res.review_reasons.append("Kho tri thức không có thông tin cho câu hỏi này: nháp chỉ báo đã nhận.")

    d = gen.write_draft(
        llm, subject=subject, body=body, sender=_clean_name(inp.sender_name), channel=inp.channel,
        huong_dan=info["huong_dan"], phong_ten=info["phong_ten"], nguon=nguon,
    )
    track(d.usage)
    if len(d.noi_dung) < 20:
        res.review_reasons.append("Model trả về nháp quá ngắn, hãy tự viết trả lời.")
        return None

    source_text = f"{subject}\n{body}\n{nguon or ''}"
    res.review_reasons += rules.check_draft(
        d.noi_dung, source_text=source_text, n_sources=len(citations), expect_citation=bool(nguon),
    )
    bad = unsupported_numbers(rules.strip_citations(d.noi_dung), f"{subject}\n{body}", [], [], [nguon or ""])
    if bad:
        res.review_reasons.append("Nháp có số không có trong thư hay nguồn: " + ", ".join(bad[:5]) + ".")

    text, used = assemble(inp, d.noi_dung, citations)
    return Draft(tieu_de=d.tieu_de, noi_dung=text, thieu_thong_tin=d.thieu_thong_tin, nguon=used,
                 kb_query=kb_query, kb_found=kb_found)


# ------------------------------------------------------------------ nối DB: quyền, audit, chi phí


def _digest(subject: str, body: str) -> str:
    return hashlib.sha256(f"{subject}\n{body}".encode()).hexdigest()[:12]


def _kb_lookup(db: Session, p: Principal) -> KbLookup:
    """Tra kho theo quyền của NGƯỜI ĐANG SOẠN (không phải người gửi thư). Chunk Mật không đi tới model."""
    from app.rag.answer import ask

    def lookup(question: str) -> KbAnswer:
        r = ask(db, question, p)
        return KbAnswer(answer=r.answer, found=r.found, citations=r.citations, withheld=bool(r.withheld))

    return lookup


def triage_message(db: Session, p: Principal, inp: TriageInput, *, llm: LLMClient | None = None,
                   kb: KbLookup | None = None) -> TriageResult:
    llm = llm or gen.get_triage_llm()
    inp.signer_name, inp.signer_dept = inp.signer_name or p.full_name, inp.signer_dept or p.department
    who = SimpleNamespace(id=p.employee_id or 0, department=p.department)  # UsageLog.user_id không được NULL

    def usage(u: Usage) -> None:
        record_usage(db, who, llm.model, u, purpose="triage")

    res = run_triage(inp, llm, kb or _kb_lookup(db, p), usage)
    event = "triage_blocked" if res.status == "blocked" else "triage_analyze"
    db.add(AuditLog(user_id=p.employee_id, event=event, detail={
        "actor": p.email, "channel": inp.channel, "digest": _digest(inp.subject, inp.body),
        "subject_len": len(inp.subject), "body_len": len(inp.body), "status": res.status,
        "loai": res.loai, "do_nguoi_chon": res.loai_do_nguoi_chon, "uu_tien": res.uu_tien, "phong": res.phong,
        "nhay_cam": bool(res.nhay_cam), "chi_dan_la": bool(res.chi_dan_la), "co_nhap": res.draft is not None,
        "kb_found": res.draft.kb_found if res.draft else None, "review": len(res.review_reasons),
        "model": res.model, "latency_ms": res.latency_ms,
    }))
    db.commit()
    return res
