"""Router /api/triage: tool Phân loại ticket/email và soạn nháp trả lời cho /tools/phan-loai (docs/11).

Mọi nhân viên đang làm việc dùng được (get_principal). Nháp tra kho tri thức theo quyền của CHÍNH người đang dùng
tool, không phải người gửi thư. Router chỉ nhận request, gọi app.triage.service, đổi sang JSON camelCase.
Hệ thống không gửi thư và không tạo ticket: kết quả chỉ để người đọc, sửa rồi tự gửi.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_principal
from app.api.kb import CamelModel
from app.rag.acl import Principal
from app.triage import generate as gen
from app.triage import rules
from app.triage.service import TriageInput, TriageResult, triage_message

router = APIRouter(tags=["triage"])

_MAX_BODY = 20_000  # nhận rộng hơn mức đọc (config.triage_max_chars) để báo "chỉ đọc phần đầu" thay vì từ chối


class AnalyzeIn(CamelModel):
    subject: str = Field(default="", max_length=300)
    body: str = Field(min_length=5, max_length=_MAX_BODY)
    sender_name: str = Field(default="", max_length=100)
    channel: str = Field(default="email", pattern="^(email|ticket)$")
    # Người chọn tay thì bỏ bước phân loại của LLM (dùng cho "Soạn lại theo loại khác").
    loai: str | None = Field(default=None, max_length=40)
    want_draft: bool = True


class DraftOut(CamelModel):
    tieu_de: str
    noi_dung: str
    thieu_thong_tin: list[str]
    nguon: list[str]
    kb_query: str
    kb_found: bool | None


class AnalyzeOut(CamelModel):
    status: str  # ok | blocked | failed
    loai: str
    loai_ten: str
    loai_do_nguoi_chon: bool
    uu_tien: str
    uu_tien_ten: str
    uu_tien_ly_do: list[str]
    phong: str
    phong_ten: str
    sla_gio: int
    tom_tat: str
    bang_chung: str
    bang_chung_khop: bool
    do_chac_chan: str
    nhay_cam: list[str]
    chi_dan_la: list[str]
    soan: str
    draft: DraftOut | None
    needs_review: bool
    review_reasons: list[str]
    error: str
    model: str
    latency_ms: int


class LoaiOut(CamelModel):
    key: str
    ten: str
    mo_ta: str
    phong: str
    phong_ten: str
    soan: str


class LevelOut(CamelModel):
    key: str
    ten: str
    sla_gio: int


class TaxonomyOut(CamelModel):
    loai: list[LoaiOut]
    uu_tien: list[LevelOut]


def to_out(r: TriageResult) -> AnalyzeOut:
    d = r.draft
    return AnalyzeOut(
        status=r.status, loai=r.loai, loai_ten=r.loai_ten, loai_do_nguoi_chon=r.loai_do_nguoi_chon,
        uu_tien=r.uu_tien, uu_tien_ten=r.uu_tien_ten, uu_tien_ly_do=r.uu_tien_ly_do, phong=r.phong,
        phong_ten=r.phong_ten, sla_gio=r.sla_gio, tom_tat=r.tom_tat, bang_chung=r.bang_chung,
        bang_chung_khop=r.bang_chung_khop, do_chac_chan=r.do_chac_chan, nhay_cam=r.nhay_cam,
        chi_dan_la=r.chi_dan_la, soan=r.soan,
        draft=DraftOut(tieu_de=d.tieu_de, noi_dung=d.noi_dung, thieu_thong_tin=d.thieu_thong_tin, nguon=d.nguon,
                       kb_query=d.kb_query, kb_found=d.kb_found) if d else None,
        needs_review=r.needs_review, review_reasons=r.review_reasons, error=r.error, model=r.model,
        latency_ms=r.latency_ms,
    )


@router.get("/taxonomy", response_model=TaxonomyOut)
def taxonomy(_: Principal = Depends(get_principal)) -> TaxonomyOut:
    t = rules.load_taxonomy()
    return TaxonomyOut(
        loai=[LoaiOut(key=k, ten=v["ten"], mo_ta=v["mo_ta"], phong=v["phong"], phong_ten=t["phong"][v["phong"]],
                      soan=v["soan"]) for k, v in t["loai"].items()],
        uu_tien=[LevelOut(key=k, ten=v["ten"], sla_gio=v["sla_gio"]) for k, v in t["uu_tien"].items()],
    )


# `def` thường: gọi LLM và DB đều đồng bộ, FastAPI chạy trong thread pool.
@router.post("/analyze", response_model=AnalyzeOut)
def analyze(body: AnalyzeIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> AnalyzeOut:
    if body.loai is not None and body.loai not in rules.load_taxonomy()["loai"]:
        raise HTTPException(422, f"Loại không có trong bảng phân loại: {body.loai}")
    inp = TriageInput(
        subject=body.subject, body=body.body, sender_name=body.sender_name, channel=body.channel, loai=body.loai,
        want_draft=body.want_draft,
    )
    try:
        return to_out(triage_message(db, p, inp))
    except gen.LlmUnavailable as e:
        raise HTTPException(503, f"Công cụ phân loại chưa được bật: {e}") from e
