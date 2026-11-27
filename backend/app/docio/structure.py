"""Tách văn bản thành các Điều (đơn vị so sánh) (ADR-007 mục 8, bước (d)). Thuần code.

Hai nguồn, MỘT kiểu `Unit`:
- từ **khối** (`parse_blocks`): tệp upload đọc bằng docio (docx, md, pdf);
- từ **chunk** (`app/compare/structure.parse_units`): văn bản đã nạp vào kho. Phần này vẫn ở app/compare vì nó biết
  dạng chunk của kho (tiền tố ngữ cảnh, phần gối đầu); nó dùng lại `build_units` ở đây.

Nhờ cùng một `Unit` (và cùng `normalize_text`), một bản trong kho so được với một bản upload.

Mỗi Điều là một đơn vị; phần không thuộc Điều nào gom thành "Phần mở đầu"; văn bản không đánh số Điều thì mỗi heading là
một đơn vị. Cách dựng đường dẫn heading giống `chunk_markdown`: heading cấp 1 (tên văn bản) không nằm trong đường dẫn.

Nhận ra Điều: heading nào cũng được nếu khớp `Điều N`; ngoài ra một ĐOẠN thường là một dòng ngắn bắt đầu bằng `Điều N.`
(có dấu chấm, hai chấm hoặc gạch sau số) cũng được tính là tiêu đề Điều, vì văn bản Word hành chính thường chỉ in đậm
chứ không dùng style Heading. Câu tham chiếu ("Điều 4 của Quy chế này quy định...") không có dấu sau số nên không bị nhận.
"""

import re
import unicodedata
from dataclasses import dataclass

from app.docio.model import Block, Document

DIEU = re.compile(r"^Điều\s+(\d+)\s*[.:\-–]?\s*(.*)$", re.IGNORECASE)
_DIEU_LINE = re.compile(r"^Điều\s+\d+\s*[.:\-–]\s*\S", re.IGNORECASE)
_CHUONG_LINE = re.compile(r"^Chương\s+(?:[IVXLCDM]+|\d+)\b\s*[.:\-–]?", re.IGNORECASE)
_EMPHASIS = re.compile(r"(\*\*|__|\*|_(?=\S))")
MO_DAU = "mo-dau"
MAX_TITLE_LINE = 150  # dòng dài hơn thế là câu văn, không phải tiêu đề
# Kiểu đặc biệt của khối md (mã, trích dẫn, kẻ ngang): không bao giờ là tiêu đề. Đoạn thường của md có style None, của docx
# có style "Normal" (hoặc tên style khác): cả hai đều có thể là tiêu đề Điều gõ tay.
SPECIAL_STYLES = frozenset({"code", "quote", "hr"})
BOLD_LEVEL = 7  # dòng in đậm trọn vẹn trong Markdown: heading thấp nhất (giống chunk_markdown)


@dataclass(frozen=True)
class Unit:
    key: str  # "dieu:3" | "muc:<tiêu đề chuẩn hoá>" | "mo-dau"
    label: str  # "Điều 3. Số ngày nghỉ phép năm": hiện cho người dùng
    so: int | None  # số Điều, None nếu không phải Điều
    title: str  # tiêu đề không kèm "Điều 3."
    path: str  # "Chương II. NGHỈ PHÉP NĂM > Điều 3. ..."
    text: str  # đã chuẩn hoá (xem normalize_text), các đoạn cách nhau bằng "\n"
    ordinal: int  # thứ tự xuất hiện trong văn bản


def normalize_text(s: str) -> str:
    """Bỏ khác biệt chỉ về hình thức: Unicode NFC, in đậm/nghiêng Markdown, khoảng trắng, dấu cách thừa.

    Giữ nguyên chữ hoa/thường, dấu câu và con số: chúng có thể là thay đổi thật."""
    s = unicodedata.normalize("NFC", s).replace(" ", " ")
    s = _EMPHASIS.sub("", s)
    lines = [" ".join(line.split()) for line in s.splitlines()]
    return "\n".join(line for line in lines if line)


def norm_title(s: str) -> str:
    """Tiêu đề để so khớp: chữ thường, bỏ dấu câu, gom khoảng trắng (giữ dấu tiếng Việt)."""
    s = unicodedata.normalize("NFC", s).lower()
    s = re.sub(r"[^\w\s]|_", " ", s)
    return " ".join(s.split())


def dieu_of(section: str) -> tuple[int, str] | None:
    last = section.split(" > ")[-1].strip()
    m = DIEU.match(last)
    return (int(m.group(1)), m.group(2).strip()) if m else None


def build_units(groups: list[tuple[str, str]]) -> list[Unit]:
    """groups = [(đường dẫn heading, nội dung)] theo thứ tự đọc (các nhóm liền nhau cùng đường dẫn đã được gộp)."""
    has_dieu = any(dieu_of(s) for s, _ in groups)
    units: dict[str, dict] = {}
    order: list[str] = []

    def add(key: str, **kw):
        if key not in units:
            units[key] = {"texts": [], **kw}
            order.append(key)
        units[key]["texts"].append(kw["text"])

    for section, text in groups:
        d = dieu_of(section)
        if d:
            so, title = d
            add(f"dieu:{so}", label=f"Điều {so}. {title}".strip(". "), so=so, title=title, path=section, text=text)
        elif has_dieu or not section.strip():
            add(MO_DAU, label="Phần mở đầu", so=None, title="Phần mở đầu", path="", text=text)
        else:
            title = section.split(" > ")[-1].strip()
            add(f"muc:{norm_title(title)}", label=title, so=None, title=title, path=section, text=text)

    out = []
    for i, key in enumerate(order):
        u = units[key]
        out.append(Unit(key=key, label=u["label"], so=u["so"], title=u["title"], path=u["path"],
                        text=normalize_text("\n\n".join(u["texts"])), ordinal=i))
    return [u for u in out if u.text or u.key != MO_DAU]


# ------------------------------------------------------------------ từ khối


def _lines_with_bold(b: Block) -> list[tuple[str, bool]]:
    """Từng dòng của một đoạn kèm "cả dòng in đậm?" (dòng chỉ có khoảng trắng không tính là có chữ)."""
    out: list[tuple[str, bool]] = []
    cur, all_bold, any_text = "", True, False
    for r in b.runs:
        for i, part in enumerate(r.text.split("\n")):
            if i:
                out.append((cur, all_bold and any_text))
                cur, all_bold, any_text = "", True, False
            if part.strip():
                any_text, all_bold = True, all_bold and r.bold
            cur += part
    out.append((cur, all_bold and any_text))
    return out


def _heading_of(b: Block) -> tuple[int, str] | None:
    """(cấp, tiêu đề) nếu khối mở một mục mới, không thì None."""
    if b.kind == "heading":
        return (b.level or 1, b.text.strip())
    if b.kind != "paragraph" or b.style in SPECIAL_STYLES or "\n" in b.text:
        return None
    t = b.text.strip()
    if not t or len(t) > MAX_TITLE_LINE:
        return None
    if _DIEU_LINE.match(t):
        return (3, t)  # cùng cấp `###` như văn bản Markdown của kho
    if _CHUONG_LINE.match(t):
        return (2, t)
    return None


def _cell_text(cell: list[Block]) -> str:
    return " ".join(x.text for b in cell for x in b.walk() if x.text)


def table_lines(b: Block) -> list[str]:
    rows = b.rows or []
    width = max((len(r) for r in rows), default=0)
    if not width:
        return []
    lines = []
    for i, r in enumerate(rows):
        lines.append("| " + " | ".join(_cell_text(c) for c in r) + " |")
        if i == 0:
            lines.append("|" + "---|" * width)
    return lines


def block_lines(b: Block) -> list[str]:
    """Các dòng chữ của một khối KHÔNG phải heading, theo đúng dạng chunk của kho: mục danh sách giữ ký hiệu đầu dòng,
    trích dẫn giữ "> ", bảng thành dòng `| a | b |`. Khối chỉ trang trí (kẻ ngang) không có dòng nào."""
    if b.kind == "table":
        return table_lines(b)
    if b.style == "hr":
        return []
    if b.style == "code":
        return b.text.splitlines()
    if b.style == "quote":
        return ["> " + b.text]
    if b.kind == "list_item":
        return [f"{b.marker} {b.text}".strip()]
    return b.text.splitlines()


def parse_blocks(doc: "Document | list[Block]", *, bold_headings: bool | None = None) -> list[Unit]:
    """Khối -> các Điều. `bold_headings`: dòng in đậm trọn vẹn là heading thấp nhất (đúng với Markdown của kho, nơi
    FAQ dùng `**H1. ...**` làm tiêu đề; sai với Word, nơi in đậm chỉ để nhấn mạnh). Mặc định: bật khi nguồn là md."""
    blocks = doc.blocks if isinstance(doc, Document) else doc
    if bold_headings is None:
        bold_headings = isinstance(doc, Document) and doc.source == "md"

    groups: list[tuple[str, str]] = []
    path: list[tuple[int, str]] = []
    section = ""
    lines: list[str] = []

    def flush() -> None:
        if any(x.strip() for x in lines):
            groups.append((section, "\n".join(lines)))
        lines.clear()

    def open_section(level: int, title: str) -> None:
        nonlocal path, section
        flush()
        path = [(lv, t) for lv, t in path if lv < level] + [(level, title)]
        section = " > ".join(t for lv, t in path if lv > 1)

    for b in blocks:
        h = _heading_of(b)
        if h:
            open_section(*h)
        elif bold_headings and b.kind == "paragraph" and b.style not in SPECIAL_STYLES and b.runs:
            # Markdown của kho: dòng in đậm trọn vẹn là heading thấp nhất, xét TỪNG DÒNG (như chunk_markdown), vì
            # tiêu đề và câu trả lời của FAQ nằm liền nhau trong một khối
            for text, is_bold in _lines_with_bold(b):
                if is_bold and len(text.strip()) <= MAX_TITLE_LINE:
                    open_section(BOLD_LEVEL, text.strip())
                else:
                    lines.append(text)
        else:
            lines += block_lines(b)
    flush()
    return build_units(groups)
