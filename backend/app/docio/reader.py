"""`read(data, filename)`: chọn bộ đọc theo NỘI DUNG tệp (ADR-007 mục 5), đuôi chỉ để quyết định khi nội dung là chữ thường.

    %PDF-            -> read_pdf
    đuôi .md/.txt/.markdown -> read_md  (chữ thường không có chữ ký nhận dạng)
    còn lại          -> read_docx  (limits.check_docx nói rõ nếu là .doc, RTF, xlsx, odt, zip hỏng...)
"""

from app.docio.md import read_md
from app.docio.model import Document
from app.docio.pdf import OcrFn, read_pdf
from app.docio.read import read_docx

TEXT_EXTS = (".md", ".txt", ".markdown")


def read(data: bytes, filename: str = "", *, ocr: OcrFn | None = None) -> Document:
    if data.startswith(b"%PDF-"):
        return read_pdf(data, ocr=ocr)
    if filename.lower().endswith(TEXT_EXTS):
        return read_md(data)
    return read_docx(data)
