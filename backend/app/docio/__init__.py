"""docio: đọc và ghi văn bản theo khối có cấu trúc (ADR-007). Thuần code, không DB/LLM/mạng.

Bước (a): đọc docx. Bước (b): ghi ngược vào docx gốc kèm thẻ giữ chỗ định dạng. Bước (c): đọc md và PDF, xuất md.
`structure` (tách Điều) làm ở bước sau.
"""

from app.docio.md import parse_inline, read_md, render_inline, to_markdown
from app.docio.model import Block, DocioError, Document, Feature, ReadReport, Run
from app.docio.pdf import read_pdf
from app.docio.read import find_paragraph, read_docx
from app.docio.reader import read
from app.docio.write import Seg, apply, apply_blocks, from_tagged, to_tagged, unsafe_paragraphs, unsafe_reason

__all__ = ["Block", "DocioError", "Document", "Feature", "ReadReport", "Run", "Seg", "apply", "apply_blocks",
           "find_paragraph", "from_tagged", "parse_inline", "read", "read_docx", "read_md", "read_pdf",
           "render_inline", "to_markdown", "to_tagged", "unsafe_paragraphs", "unsafe_reason"]
