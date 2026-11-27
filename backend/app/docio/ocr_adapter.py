"""Nối `read_pdf(ocr=...)` với dịch vụ OCR dùng chung (ADR-005). Tách riêng để phần còn lại của `docio` không phụ thuộc OCR.

    doc = read_pdf(data, ocr=ocr_via_service())

Mỗi trang scan được đổi thành PNG rồi đi qua `app.ocr.service.recognize` (engine mặc định hoặc engine chọn). Lỗi OCR
(`OcrError`: engine tắt, ảnh quá lớn...) được truyền ra nguyên vẹn để tool đổi thành mã HTTP như các tool OCR khác.
"""

from app.docio.pdf import OcrFn, image_to_text_via


def ocr_via_service(engine: str | None = None, layout: str | None = None) -> OcrFn:
    from app.ocr.service import recognize

    def run(png: bytes) -> str:
        result = recognize(png, engine=engine, layout=layout, max_pages=1)
        return "\n".join(p.text for p in result.pages)

    return image_to_text_via(run)
