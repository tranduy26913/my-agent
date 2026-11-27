"""Đọc PDF thành khối (ADR-007, bước (c)). Chỉ ĐỌC: dịch xong chỉ xuất docx hoặc md, không trả lại bố cục PDF.

- Trang có lớp chữ: PyMuPDF trả từng khối chữ kèm cỡ chữ và đậm/nghiêng. Heading đoán theo cỡ chữ: khối ngắn có cỡ lớn
  hơn hẳn cỡ chữ thân (cỡ xuất hiện nhiều nhất trong văn bản). Văn bản chỉ dùng MỘT cỡ chữ thì không có heading.
- Trang scan (gần như không có lớp chữ): cần OCR. `docio` không biết engine OCR nào (thuần, không mạng): người gọi truyền
  hàm `ocr(ảnh PIL) -> chữ` (xem app/docio/ocr_adapter.py để nối với dịch vụ OCR ADR-005). Không truyền thì trang scan bị
  BỎ QUA và ghi vào báo cáo; PDF không còn gì để đọc thì ném `needs_ocr`. Chữ OCR ra theo DÒNG, mỗi dòng một khối
  (biểu mẫu thường mỗi dòng một trường), không có bảng thật.
- Mất bố cục (ghi vào `report.notes`): bảng đọc thành các khối chữ rời, văn bản nhiều cột có thể sai thứ tự đọc,
  số trang và header/footer lặp lại vẫn nằm trong khối.
"""

import io
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from app.config import settings
from app.docio.model import Block, DocioError, Document, Feature, ReadReport, Run

MIN_TEXT_PER_PAGE = 40  # ít hơn ngưỡng này -> coi là trang scan (cùng ngưỡng app/ocr/pdf.py và ingest.py)
HEADING_RATIO = 1.2  # cỡ chữ >= 1.2 lần cỡ thân thì có thể là heading
HEADING_MAX_CHARS = 200
HEADING_MAX_LEVEL = 3
BOLD, ITALIC = 16, 2  # cờ span của PyMuPDF

OcrFn = Callable[[object], str]


@dataclass
class _Raw:
    page: int
    runs: list[Run]
    size: float  # cỡ lớn nhất trong khối
    n_lines: int = 1
    text: str = field(init=False)

    def __post_init__(self):
        self.text = "".join(r.text for r in self.runs).strip()


def _runs_of(block: dict) -> tuple[list[Run], float]:
    runs: list[Run] = []
    size = 0.0
    prev_end_space = True
    for line in block["lines"]:
        first = True
        for sp in line["spans"]:
            t = unicodedata.normalize("NFC", sp["text"]).replace(" ", " ")  # PDF hay dùng NBSP giữa các từ
            if not t:
                continue
            if first and not prev_end_space and not t.startswith(" "):
                t = " " + t  # nối dòng: dòng cứng của PDF thành dấu cách
            first = False
            size = max(size, sp["size"])
            bold = bool(sp["flags"] & BOLD) or "bold" in sp["font"].lower()
            italic = bool(sp["flags"] & ITALIC) or "italic" in sp["font"].lower()
            if runs and (runs[-1].bold, runs[-1].italic) == (bold, italic):
                runs[-1] = Run(runs[-1].text + t, bold, italic)
            else:
                runs.append(Run(t, bold, italic))
            prev_end_space = t.endswith(" ")
    return runs, size


def read_pdf(
    data: bytes,
    *,
    ocr: OcrFn | None = None,
    max_pages: int | None = None,
    max_blocks: int | None = None,
    max_bytes: int | None = None,
    dpi: int | None = None,
) -> Document:
    max_bytes = max_bytes if max_bytes is not None else int(settings.ocr_max_mb * 1024 * 1024)
    max_pages = max_pages if max_pages is not None else settings.ocr_job_max_pages
    max_blocks = max_blocks if max_blocks is not None else settings.docio_max_blocks
    dpi = dpi if dpi is not None else settings.ocr_render_dpi
    if not data:
        raise DocioError("empty", "Tệp rỗng.")
    if len(data) > max_bytes:
        raise DocioError("too_large", f"Tệp vượt giới hạn {max_bytes / 1024 / 1024:g} MB.")
    if not data.startswith(b"%PDF-"):
        raise DocioError("corrupt", "Không phải tệp PDF hợp lệ.")

    import pymupdf  # import lười: chỉ cần khi thật sự đọc PDF

    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except Exception as e:  # noqa: BLE001 - PDF hỏng: PyMuPDF ném nhiều loại lỗi
        raise DocioError("corrupt", "Tệp PDF bị hỏng, không mở được.") from e
    try:
        repaired = bool(pdf.is_repaired)  # tệp cụt/hỏng nhẹ được MuPDF tự sửa: có thể thiếu nội dung
        if pdf.needs_pass:
            raise DocioError("encrypted", "Tệp PDF được đặt mật khẩu, không đọc được.")
        if pdf.page_count > max_pages:
            raise DocioError("too_many_pages", f"PDF có {pdf.page_count} trang, tối đa {max_pages} trang.")
        raws: list[_Raw] = []
        ocr_pages: list[int] = []
        skipped: list[int] = []
        ocr_blocks: list[tuple[int, list[str]]] = []
        for pno, page in enumerate(pdf, 1):
            try:
                d = page.get_text("dict", sort=True)
            except Exception as e:  # noqa: BLE001
                raise DocioError("corrupt", f"Không đọc được trang {pno} của PDF.") from e
            text_blocks = [b for b in d["blocks"] if b["type"] == 0]
            n_chars = sum(len(sp["text"].strip()) for b in text_blocks for ln in b["lines"] for sp in ln["spans"])
            if n_chars >= MIN_TEXT_PER_PAGE:
                for b in text_blocks:
                    runs, size = _runs_of(b)
                    if "".join(r.text for r in runs).strip():
                        raws.append(_Raw(pno, runs, size, len(b["lines"])))
                continue
            if ocr is None:
                skipped.append(pno)
                continue
            w, h = int(page.rect.width / 72 * dpi), int(page.rect.height / 72 * dpi)
            if w * h > settings.ocr_max_pixels:
                raise DocioError("too_large", f"Trang {pno} quá lớn để OCR ({w}x{h} điểm ảnh).")
            from PIL import Image

            pix = page.get_pixmap(dpi=dpi)
            text = ocr(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            if lines:
                ocr_blocks.append((pno, lines))
            ocr_pages.append(pno)
    finally:
        pdf.close()

    if not raws and not ocr_blocks:
        if repaired:
            raise DocioError("corrupt", "Tệp PDF bị hỏng (thiếu dữ liệu), không đọc được nội dung.")
        if skipped:
            raise DocioError("needs_ocr", "PDF này là ảnh scan (không có lớp chữ) và chưa có OCR để đọc.")
        raise DocioError("no_text", "PDF không có chữ nào để đọc.")

    body = _body_size(raws)
    levels = _heading_levels(raws, body)
    per_page: dict[int, list[Block]] = {}
    for r in raws:
        blocks = per_page.setdefault(r.page, [])
        loc = f"pdf{r.page}:{len(blocks)}"
        lvl = levels.get(round(r.size, 1)) if _is_heading_shape(r, body) else None
        if lvl:
            blocks.append(Block("heading", loc, r.text, lvl, [Run(r.text)], None))
        else:
            runs = _trim(r.runs)
            blocks.append(Block("paragraph", loc, "".join(x.text for x in runs), None, runs, None))
    for pno, lines in ocr_blocks:
        blocks = per_page.setdefault(pno, [])
        for ln in lines:
            blocks.append(Block("paragraph", f"pdf{pno}:{len(blocks)}", ln, None, [Run(ln)], None))
    flat = [b for pno in sorted(per_page) for b in per_page[pno]]
    if len(flat) > max_blocks:
        raise DocioError("too_many_blocks", f"Văn bản có quá nhiều khối (hơn {max_blocks}).")

    report = ReadReport(notes=[
        "PDF: không giữ bố cục. Bảng được đọc thành các khối chữ rời, văn bản nhiều cột có thể sai thứ tự đọc, "
        "số trang và header/footer lặp lại vẫn nằm trong nội dung."])
    if repaired:
        report.notes.append("Tệp PDF bị hỏng nhẹ và đã được sửa tự động khi mở: có thể thiếu một phần nội dung.")
    if ocr_pages:
        report.notes.append("Trang đã OCR (chữ có thể sai, đọc theo dòng): " + ", ".join(map(str, ocr_pages)) + ".")
    if skipped:
        report.unsupported.append(Feature("scan_page", "Trang scan chưa được OCR nên bỏ qua", len(skipped),
                                          "trang " + ", ".join(map(str, skipped))))
    return Document("pdf-ocr" if ocr_pages else "pdf-text", flat, [], report)


def _trim(runs: list[Run]) -> list[Run]:
    out = [r for r in runs if r.text]
    if out:
        out[0] = Run(out[0].text.lstrip(), out[0].bold, out[0].italic)
        out[-1] = Run(out[-1].text.rstrip(), out[-1].bold, out[-1].italic)
    return [r for r in out if r.text]


def _body_size(raws: list[_Raw]) -> float:
    weight: Counter[float] = Counter()
    for r in raws:
        weight[round(r.size, 1)] += len(r.text)
    return weight.most_common(1)[0][0] if weight else 0.0


def _is_heading_shape(r: _Raw, body: float) -> bool:
    return bool(body) and r.size >= body * HEADING_RATIO and len(r.text) <= HEADING_MAX_CHARS and r.n_lines <= 3


def _heading_levels(raws: list[_Raw], body: float) -> dict[float, int]:
    """Cỡ chữ lớn nhất -> cấp 1, lớn nhì -> cấp 2... (tối đa 3 cấp)."""
    sizes = sorted({round(r.size, 1) for r in raws if _is_heading_shape(r, body)}, reverse=True)
    return {s: min(i + 1, HEADING_MAX_LEVEL) for i, s in enumerate(sizes)}


def image_to_text_via(ocr_fn: Callable[[bytes], str]) -> OcrFn:
    """Bọc một hàm nhận byte PNG thành hàm nhận ảnh PIL (cho người gọi chỉ có hàm kiểu byte)."""
    def run(img) -> str:
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return ocr_fn(buf.getvalue())

    return run
