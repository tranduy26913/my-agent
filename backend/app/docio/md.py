"""Markdown <-> khối (ADR-007, bước (c)). Chỉ phần Markdown mà văn bản của công ty dùng thật (đã kiểm với data/knowledge):
heading `#`, danh sách `-`/`1.` lồng bằng thụt lề, bảng GFM, trích dẫn `>`, khối mã, kẻ ngang, in đậm, in nghiêng, liên kết.

Quy tắc đọc (có chủ ý):
- Các dòng thường liền nhau (không có dòng trống) là MỘT khối nhưng GIỮ NGUYÊN từng dòng (`\n` trong `text`). Khác
  CommonMark (nơi xuống dòng đơn là dấu cách), vì văn bản của công ty viết mỗi dòng một mục ("**Dự án:** ...", "**H1. ...**")
  và kho chunk cũng giữ từng dòng: đo trên 14 tài liệu thấy gộp dòng làm lệch cấu trúc Điều/mục của 2 tài liệu.
  Hệ quả: Markdown ngắt dòng cứng 80 cột giữa câu thành `\n` giữa câu (vô hại với dịch, nhưng so sánh theo dòng sẽ nhạy
  với việc ngắt dòng lại). Mỗi mục danh sách, heading, hàng bảng là khối riêng.
- Ký hiệu đầu mục danh sách (`-`, `1.`) tách vào `Block.marker`, không nằm trong `text`: model dịch không phải thấy "1.".
- Frontmatter YAML đầu tệp bị bỏ (ghi vào `report.notes`). Ảnh `![alt](src)` và thẻ HTML giữ NGUYÊN VĂN như chữ thường
  (ảnh được báo `image` để tool biết).
- Gạch chân không có trong Markdown nên mất khi xuất (docx -> md); bảng lồng trong ô bị làm phẳng thành chữ;
  căn lề cột bảng mất. Ba điều này là mất mát khi xuất `to_markdown`, không phải khi đọc.

`parse_inline` và `render_inline` là cặp ngược nhau: đọc rồi xuất rồi đọc lại phải ra đúng các khối cũ (có test trên toàn
bộ kho Markdown).
"""

import re
from dataclasses import replace

from app.config import settings
from app.docio.model import Block, DocioError, Document, Feature, ReadReport, Run, iter_blocks

_FRONT = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.DOTALL)
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
_FENCE = re.compile(r"^(`{3,}|~{3,})(.*)$")
_HR = re.compile(r"^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_LIST = re.compile(r"^([ \t]*)([-*+]|\d{1,9}[.)])[ \t]+(.*)$")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r'\[((?:[^\[\]\\]|\\.)*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
_CODE_SPAN = re.compile(r"(`+)(.+?)\1", re.DOTALL)
_ESCAPABLE = "\\`*_[]()#+-.!|<>~"
_TAGISH = re.compile(r"^(#{1,6}[ \t]|>)")


# ------------------------------------------------------------------ inline: đọc

def _find_close(s: str, start: int, delim: str) -> int:
    """Vị trí đóng của `delim` kể từ `start`, hợp lệ khi ký tự liền trước không phải khoảng trắng và không bị thoát."""
    i = start
    while i < len(s):
        if s[i] == "\\":
            i += 2
            continue
        if s.startswith(delim, i) and i > start and not s[i - 1].isspace():
            after = s[i + len(delim)] if i + len(delim) < len(s) else ""
            if delim[0] == "_" and after.isalnum():  # snake_case: dấu _ giữa chữ không đóng nghiêng
                i += 1
                continue
            if delim[0] == "*" and len(delim) == 1 and after == "*":  # "*a**b**" : để ** xử lý
                i += 2
                continue
            return i
        i += 1
    return -1


def parse_inline(s: str) -> list[Run]:
    out: list[Run] = []

    def emit(text: str, bold: bool, italic: bool, link: str | None) -> None:
        if not text:
            return
        if out and (out[-1].bold, out[-1].italic, out[-1].link) == (bold, italic, link):
            out[-1] = replace(out[-1], text=out[-1].text + text)
        else:
            out.append(Run(text, bold, italic, False, link))

    def scan(s: str, bold: bool, italic: bool, link: str | None) -> None:
        pos, buf = 0, ""
        while pos < len(s):
            c = s[pos]
            if c == "\\" and pos + 1 < len(s) and s[pos + 1] in _ESCAPABLE:
                buf += s[pos + 1]
                pos += 2
                continue
            if c == "!" and (m := _IMAGE.match(s, pos)):
                buf += m.group(0)
                pos = m.end()
                continue
            if c == "`" and (m := _CODE_SPAN.match(s, pos)):
                buf += m.group(0)  # đoạn mã: giữ nguyên cả dấu `
                pos = m.end()
                continue
            if c == "[" and (m := _LINK.match(s, pos)):
                emit(buf, bold, italic, link)
                buf = ""
                scan(m.group(1), bold, italic, m.group(2))
                pos = m.end()
                continue
            for delim in ("***", "**", "__", "*", "_"):
                if not s.startswith(delim, pos):
                    continue
                inner_start = pos + len(delim)
                if inner_start >= len(s) or s[inner_start].isspace():
                    continue
                if delim[0] == "_" and pos > 0 and s[pos - 1].isalnum():
                    continue
                close = _find_close(s, inner_start, delim)
                if close == -1:
                    continue
                emit(buf, bold, italic, link)
                buf = ""
                scan(s[inner_start:close], bold or delim in ("***", "**", "__"), italic or delim in ("***", "*", "_"), link)
                pos = close + len(delim)
                break
            else:
                buf += c
                pos += 1
        emit(buf, bold, italic, link)

    scan(s, False, False, None)
    return out


# ------------------------------------------------------------------ inline: xuất

def _escape(text: str) -> str:
    out = []
    for i, c in enumerate(text):
        if c in "\\*[]`":
            out.append("\\" + c)
        elif c == "_" and (i == 0 or i == len(text) - 1 or not text[i - 1].isalnum() or not text[i + 1].isalnum()):
            out.append("\\_")
        else:
            out.append(c)
    return "".join(out)


def render_inline(runs: list[Run]) -> str:
    parts = []
    for r in runs:
        if not r.text:
            continue
        body = r.text
        lead, trail = body[: len(body) - len(body.lstrip())], body[len(body.rstrip()):]
        core = body.strip()
        text = _escape(core)
        if core:  # khoảng trắng phải nằm NGOÀI dấu in đậm/nghiêng thì Markdown mới nhận
            mark = "***" if r.bold and r.italic else "**" if r.bold else "*" if r.italic else ""
            text = f"{mark}{text}{mark}"
            if r.link:
                text = f"[{text}]({r.link})"
        parts.append(f"{lead}{text}{trail}")
    return "".join(parts)


# ------------------------------------------------------------------ đọc khối

def _cells(line: str) -> list[str]:
    s = line.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") and not s.endswith("\\|") else s
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def _block(kind: str, loc: str, text: str, level: int | None = None, style: str | None = None, marker: str = "") -> Block:
    text = text.strip()
    runs = parse_inline(text)
    return Block(kind, loc, "".join(r.text for r in runs), level, runs, style, None, marker)


def read_md(data: bytes, *, max_bytes: int | None = None, max_blocks: int | None = None) -> Document:
    max_bytes = max_bytes if max_bytes is not None else int(settings.ocr_max_mb * 1024 * 1024)
    max_blocks = max_blocks if max_blocks is not None else settings.docio_max_blocks
    if not data:
        raise DocioError("empty", "Tệp rỗng.")
    if len(data) > max_bytes:
        raise DocioError("too_large", f"Tệp vượt giới hạn {max_bytes / 1024 / 1024:g} MB.")
    if b"\x00" in data:
        raise DocioError("corrupt", "Không phải tệp văn bản (có byte nhị phân).")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise DocioError("corrupt", "Tệp văn bản phải mã hoá UTF-8.") from e
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    report = ReadReport()
    if m := _FRONT.match(text):
        text = text[m.end():]
        report.notes.append("Đã bỏ phần frontmatter (siêu dữ liệu YAML) ở đầu tệp.")

    lines = text.split("\n")
    blocks: list[Block] = []
    images = 0
    i = 0

    def loc() -> str:
        if len(blocks) >= max_blocks:
            raise DocioError("too_many_blocks", f"Văn bản có quá nhiều khối (hơn {max_blocks}).")
        return f"md:{len(blocks)}"

    def starts_block(line: str, nxt: str | None) -> bool:
        return bool(_HEADING.match(line) or _FENCE.match(line.strip()) or _HR.match(line) or _LIST.match(line)
                    or line.lstrip().startswith(">") or (line.lstrip().startswith("|") and nxt is not None
                                                          and _TABLE_SEP.match(nxt)))

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if m := _FENCE.match(line.strip()):
            fence = m.group(1)
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence[0] * len(fence)):
                body.append(lines[i])
                i += 1
            i += 1
            code = "\n".join(body)
            blocks.append(Block("paragraph", loc(), code, None, [Run(code)], "code"))
        elif m := _HEADING.match(line):
            blocks.append(_block("heading", loc(), m.group(2), len(m.group(1))))
            i += 1
        elif _HR.match(line):
            blocks.append(Block("paragraph", loc(), "", None, [], "hr"))
            i += 1
        elif line.lstrip().startswith("|") and i + 1 < len(lines) and _TABLE_SEP.match(lines[i + 1]):
            at = loc()
            rows_txt = [_cells(line)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows_txt.append(_cells(lines[i]))
                i += 1
            width = max(len(r) for r in rows_txt)
            rows = []
            for r, cells in enumerate(rows_txt):
                row = []
                for c in range(width):
                    t = cells[c] if c < len(cells) else ""
                    row.append([_block("paragraph", f"{at}/r{r}/c{c}:0", t)] if t else [])
                rows.append(row)
            blocks.append(Block("table", at, rows=rows))
        elif line.lstrip().startswith(">"):
            parts = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                parts.append(re.sub(r"^\s*>[ \t]?", "", lines[i]))
                i += 1
            blocks.append(_block("paragraph", loc(), "\n".join(p.strip() for p in parts), None, "quote"))
        elif m := _LIST.match(line):
            indent = len(m.group(1).replace("\t", "    "))
            text = m.group(3)
            at = loc()
            i += 1
            while i < len(lines) and lines[i].strip() and not starts_block(lines[i], lines[i + 1] if i + 1 < len(lines) else None):
                text += "\n" + lines[i].strip()  # dòng nối tiếp của mục (thụt vào, không phải mục mới)
                i += 1
            blocks.append(_block("list_item", at, text, indent // 2 + 1, None, m.group(2)))
        else:
            parts = []
            while i < len(lines) and lines[i].strip() and (not parts or not starts_block(lines[i], lines[i + 1] if i + 1 < len(lines) else None)):
                parts.append(lines[i].strip().removesuffix("\\").rstrip())  # "\" cuối dòng (ngắt cứng) cũng chỉ là xuống dòng
                i += 1
            blocks.append(_block("paragraph", loc(), "\n".join(parts)))
    images = sum(len(_IMAGE.findall(b.text)) for b in iter_blocks(blocks))
    if images:
        report.unsupported.append(Feature("image", "Ảnh trong Markdown: giữ nguyên dạng chữ ![..](..), không đọc ảnh", images))
    return Document("md", blocks, [], report)


# ------------------------------------------------------------------ xuất

def _cell_text(cell: list[Block]) -> str:
    parts = []
    for b in cell:
        if b.kind == "table":  # bảng lồng: làm phẳng thành chữ
            parts.append(" · ".join(x.text for x in b.walk() if x.text))
        else:
            parts.append(render_inline(b.runs) if b.runs else _escape(b.text))
    return "<br>".join(p for p in parts if p).replace("\n", "<br>").replace("|", "\\|")


def _render_block(b: Block) -> str:
    if b.kind == "table":
        rows = b.rows or []
        width = max((len(r) for r in rows), default=0)
        if not width:
            return ""
        lines = ["| " + " | ".join(_cell_text(c) for c in (rows[0] + [[]] * (width - len(rows[0])))) + " |",
                 "|" + "---|" * width]
        for r in rows[1:]:
            lines.append("| " + " | ".join(_cell_text(c) for c in (r + [[]] * (width - len(r)))) + " |")
        return "\n".join(lines)
    if b.style == "hr":
        return "---"
    if b.style == "code":
        fence = "```"
        while fence in b.text:
            fence += "`"
        return f"{fence}\n{b.text}\n{fence}"
    body = render_inline(b.runs) if b.runs else _escape(b.text)
    if b.kind == "heading":
        return "#" * max(1, min(b.level or 1, 6)) + " " + body.replace("\n", " ")
    if b.kind == "list_item":
        pad = "  " * max((b.level or 1) - 1, 0)
        marker = b.marker or "-"
        return f"{pad}{marker} " + body.replace("\n", "\n" + pad + " " * (len(marker) + 1))
    if b.style == "quote":
        return "> " + body.replace("\n", "\n> ")
    return ("\\" + body) if _TAGISH.match(body) else body


def to_markdown(doc: "Document | list[Block]") -> str:
    """Xuất khối ra Markdown (chỉ thân văn bản; header/footer của docx không được xuất). Mất mát đã nêu ở đầu file."""
    blocks = doc.blocks if isinstance(doc, Document) else doc
    out: list[str] = []
    prev: Block | None = None
    for b in blocks:
        text = _render_block(b)
        if not text and b.style != "hr":
            continue
        if prev is not None:
            out.append("\n" if prev.kind == "list_item" and b.kind == "list_item" else "\n\n")
        out.append(text)
        prev = b
    return "".join(out) + "\n"
