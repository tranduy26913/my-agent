"""Router /api/compare: tool So sánh phiên bản văn bản cho /tools/so-sanh (docs/12).

Mọi nhân viên đang làm việc dùng được (get_principal), nhưng chỉ so sánh được các bản CHÍNH họ xem được (ADR-001),
phải xem được cả hai. Router chỉ nhận request, gọi app.compare.service, đổi sang JSON camelCase.
Phần tìm thay đổi do code; model chỉ giải thích, và chỉ khi người dùng bấm (mỗi lần một thay đổi) để khỏi chờ lâu.
"""

import re
from datetime import UTC, date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import Field, model_validator
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_principal
from app.api.kb import CamelModel
from app.compare import explain as ex
from app.compare import service
from app.compare.export import build_docx
from app.compare.service import CompareError, Upload
from app.config import settings
from app.rag.acl import Principal

router = APIRouter(tags=["compare"])

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class CompareIn(CamelModel):
    # Cách 1: chọn hai bản. Cách 2: nêu văn bản (mã, số hiệu hoặc tên) kèm mốc ngày, hệ thống tìm bản có hiệu lực.
    left_doc_id: str | None = Field(default=None, max_length=64)
    right_doc_id: str | None = Field(default=None, max_length=64)
    document: str | None = Field(default=None, max_length=200)
    from_date: date | None = None
    to_date: date | None = None
    explain: bool = False

    @model_validator(mode="after")
    def _one_way(self):
        by_pair = bool(self.left_doc_id and self.right_doc_id)
        by_name = bool(self.document and self.document.strip())
        if by_pair == by_name:
            raise ValueError("Nêu hai văn bản (leftDocId, rightDocId) hoặc một văn bản kèm mốc ngày (document), không cả hai")
        return self


class ExplainIn(CamelModel):
    index: int = Field(ge=0)


class VersionOut(CamelModel):
    doc_id: str
    so_hieu: str | None
    title: str
    version: str | None
    effective_from: str | None
    effective_to: str | None
    classified: bool
    n_units: int
    upload: bool = False  # tệp người dùng tải lên (doc_id = "@upload"), không phải văn bản trong kho


class SegmentOut(CamelModel):
    op: Literal["equal", "insert", "delete"]
    text: str


class LineOut(CamelModel):
    kieu: Literal["giu", "sua", "them", "bo"]
    khoan: str | None
    truoc: str
    sau: str
    segments: list[SegmentOut]


class NumberChangeOut(CamelModel):
    truoc: str
    sau: str


class ExplainOut(CamelModel):
    tom_tat: str
    doi_tuong_anh_huong: list[str]
    vi_sao_quan_trong: str


class ChangeOut(CamelModel):
    index: int
    loai: Literal["them", "bo", "sua", "di_chuyen", "giu_nguyen"]
    label: str
    label_trai: str | None
    label_phai: str | None
    doi_so: bool
    doi_ten: bool
    doi_cho: bool
    do_giong: float
    muc_do: Literal["cao", "trung_binh", "thap"]
    ly_do_muc_do: list[str]
    so_thay_doi: list[NumberChangeOut]
    lines: list[LineOut]
    giai_thich: ExplainOut | None


class CountsOut(CamelModel):
    them: int
    bo: int
    sua: int
    di_chuyen: int
    giu_nguyen: int


class CompareOut(CamelModel):
    id: str
    left: VersionOut
    right: VersionOut
    counts: CountsOut
    paired_ratio: float
    changes: list[ChangeOut]
    explain_status: str  # off | ok | skipped_classified
    needs_review: bool
    review_reasons: list[str]
    model: str
    latency_ms: int


class DocOut(CamelModel):
    doc_id: str
    so_hieu: str | None
    title: str
    doc_type: str | None
    version: str | None
    effective_from: date | None
    effective_to: date | None
    status: str
    classified: bool


class PairOut(CamelModel):
    left_doc_id: str
    right_doc_id: str
    left_title: str
    right_title: str


class SuggestionsOut(CamelModel):
    documents: list[DocOut]
    pairs: list[PairOut]


def _fail(e: CompareError) -> HTTPException:
    return HTTPException(e.status_code, e.message)


@router.get("/documents", response_model=SuggestionsOut)
def documents(p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> SuggestionsOut:
    """Văn bản người dùng xem được, và các cặp bản cũ → bản mới gợi ý theo chuỗi thay thế."""
    s = service.suggestions(db, p)
    return SuggestionsOut(
        documents=[DocOut(doc_id=d.doc_id, so_hieu=d.so_hieu, title=d.title, doc_type=d.doc_type, version=d.version,
                          effective_from=d.effective_from, effective_to=d.effective_to, status=d.status,
                          classified=d.classified) for d in s["documents"]],
        pairs=[PairOut(left_doc_id=a.doc_id, right_doc_id=b.doc_id, left_title=a.title, right_title=b.title)
               for a, b in s["pairs"]],
    )


# `def` thường: DB và (khi explain=true) LLM đều đồng bộ, FastAPI chạy trong thread pool.
@router.post("", response_model=CompareOut)
def compare(body: CompareIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    try:
        if body.document:
            left_id, right_id = service.resolve_versions(db, p, body.document, body.from_date, body.to_date)
        else:
            left_id, right_id = body.left_doc_id, body.right_doc_id
        return service.compare_documents(db, p, left_id, right_id, explain=body.explain)
    except CompareError as e:
        raise _fail(e) from e
    except ex.LlmUnavailable as e:
        raise HTTPException(503, f"Công cụ giải thích chưa được bật: {e}") from e


def _read_upload(f: UploadFile) -> bytes:
    """Đọc tệp theo khối và dừng ngay khi vượt giới hạn (không nạp cả tệp rồi mới kiểm)."""
    limit = int(settings.ocr_max_mb * 1024 * 1024)
    chunks, n = [], 0
    while chunk := f.file.read(1024 * 1024):
        n += len(chunk)
        if n > limit:
            raise HTTPException(413, f"Tệp vượt giới hạn {settings.ocr_max_mb:g} MB.")
        chunks.append(chunk)
    return b"".join(chunks)


def _source(file: UploadFile | None, doc_id: str | None, side: str, classified: bool) -> service.Source:
    """Một bên: tệp tải lên HOẶC mã văn bản trong kho, đúng một trong hai."""
    has_file = file is not None and bool(file.filename)  # trình duyệt gửi phần rỗng khi chưa chọn tệp
    has_doc = bool(doc_id and doc_id.strip())
    if has_file == has_doc:
        raise HTTPException(422, f"Bên {side}: chọn đúng một trong hai, tệp tải lên hoặc văn bản trong kho.")
    if has_file:
        assert file is not None
        return Upload(_read_upload(file), file.filename or "", classified)
    return (doc_id or "").strip()


@router.post("/files", response_model=CompareOut)
def compare_files(
    left_file: UploadFile | None = File(default=None, alias="leftFile"),
    right_file: UploadFile | None = File(default=None, alias="rightFile"),
    left_doc_id: str | None = Form(default=None, max_length=64, alias="leftDocId"),
    right_doc_id: str | None = Form(default=None, max_length=64, alias="rightDocId"),
    classified: bool = Form(default=True),
    explain: bool = Form(default=False),
    p: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> dict:
    """So sánh khi ít nhất một bên là TỆP tải lên (docx, md, txt, pdf có lớp chữ). Mỗi bên là tệp hoặc văn bản trong
    kho. `classified`: tệp tải lên thuộc diện Mật (mặc định có, vì hệ thống không tự biết): khi đó model cloud không được
    giải thích tệp. Tệp không lưu lại; kết quả (gồm trích đoạn tệp) lưu tạm như `/api/compare`."""
    left = _source(left_file, left_doc_id, "trái", classified)
    right = _source(right_file, right_doc_id, "phải", classified)
    if not any(isinstance(x, Upload) for x in (left, right)):
        raise HTTPException(422, "Cần ít nhất một tệp tải lên; so sánh hai văn bản trong kho dùng POST /api/compare.")
    try:
        return service.compare_sources(db, p, left, right, explain=explain)
    except CompareError as e:
        raise _fail(e) from e
    except ex.LlmUnavailable as e:
        raise HTTPException(503, f"Công cụ giải thích chưa được bật: {e}") from e


@router.post("/{run_id}/explain", response_model=ChangeOut)
def explain_one(run_id: str, body: ExplainIn, p: Principal = Depends(get_principal),
                db: Session = Depends(get_db)) -> dict:
    """Nhờ model giải thích MỘT thay đổi của lần so sánh đã có. Mất vài giây với model chạy trên máy."""
    try:
        return service.explain_run_change(db, p, run_id, body.index)
    except CompareError as e:
        raise _fail(e) from e
    except ex.LlmUnavailable as e:
        raise HTTPException(503, f"Công cụ giải thích chưa được bật: {e}") from e


@router.get("/{run_id}/export.docx")
def export_docx(run_id: str, p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> Response:
    try:
        run = service.get_run(db, p, run_id)
    except CompareError as e:
        raise _fail(e) from e
    data = build_docx(run.result, datetime.now(UTC).astimezone().strftime("%d/%m/%Y"))
    service.audit_export(db, p, run)
    name = re.sub(r"[^A-Za-z0-9._-]", "-", f"so-sanh-{run.left_doc_id}-{run.right_doc_id}") + ".docx"
    return Response(data, media_type=DOCX, headers={"Content-Disposition": f'attachment; filename="{name}"'})
