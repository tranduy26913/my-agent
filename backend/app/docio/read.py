"""Đọc docx thành khối (ADR-007, bước (a)). Dùng python-docx; lxml XPath ở chỗ python-docx không có API.

Việc làm: kiểm tệp (limits.py) -> đọc thân văn bản, bảng (lồng tới 3 cấp), header/footer -> phát hiện tính năng không đọc
được đầy đủ và ghi vào `ReadReport` (theo dõi thay đổi, hộp văn bản, công thức, trường, content control, footnote...).

Lưu ý có chủ ý:
- Chữ đang `w:ins`/`w:del` KHÔNG vào khối (giống python-docx) và được báo là `track_changes`: tool phải từ chối.
- Chữ trong hộp văn bản, content control (`w:sdt`) không vào khối, chỉ được báo.
- Số thứ tự và ký hiệu đầu dòng TỰ ĐỘNG của Word ("Điều 1." do danh sách đánh số sinh ra) không nằm trong chữ đọc ra:
  được báo `auto_numbering`. Văn bản hành chính gõ tay "Điều 1." thì không bị ảnh hưởng.
- `Run.bold`... chỉ là định dạng gắn thẳng vào run, không tính style.
"""

import io
import logging
import re
import zipfile
from dataclasses import dataclass

import docx
from docx.oxml import parse_xml
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph
from lxml import etree

from app.config import settings
from app.docio.limits import check_docx
from app.docio.model import Block, DocioError, Document, Feature, ReadReport, Run
from app.docio.runs import groups

log = logging.getLogger(__name__)
MAX_TABLE_DEPTH = 3
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_LOC = re.compile(r"^(body|hdr(\d+)|ftr(\d+)):(\d+)((?:/r\d+/c\d+:\d+)*)$")
_STEP = re.compile(r"/r(\d+)/c(\d+):(\d+)")
_NOT_NUMBERED = {"bullet", "none"}
_NOTE_PARTS = (("word/footnotes.xml", "footnote", "Chú thích cuối trang (footnote)"),
               ("word/endnotes.xml", "footnote", "Chú thích cuối văn bản (endnote)"),
               ("word/comments.xml", "comment", "Bình luận (comment)"))


@dataclass
class _Ctx:
    py: "docx.document.Document"
    max_blocks: int
    numbered: set[tuple[str, str]]  # (numId, ilvl) có kiểu đánh số thật (không phải gạch đầu dòng)
    n_blocks: int = 0
    auto_numbered: int = 0
    deep_tables: int = 0

    def tick(self) -> None:
        self.n_blocks += 1
        if self.n_blocks > self.max_blocks:
            raise DocioError("too_many_blocks", f"Văn bản có quá nhiều đoạn và bảng (hơn {self.max_blocks}).")


# ------------------------------------------------------------------ đoạn

def _runs(p: Paragraph) -> list[Run]:
    return [g.run for g in groups(p)]


def _numpr(p: Paragraph) -> tuple[str, int] | None:
    nodes = p._p.xpath("./w:pPr/w:numPr")
    if not nodes and p.style is not None:  # danh sách gắn qua style ("List Number"): chỉ xét một cấp, không theo basedOn
        nodes = p.style.element.xpath("./w:pPr/w:numPr")
    if not nodes:
        return None
    num_id = nodes[0].xpath("string(./w:numId/@w:val)")
    ilvl = nodes[0].xpath("string(./w:ilvl/@w:val)") or "0"
    return (num_id, int(ilvl)) if num_id and num_id != "0" else None


def _paragraph(p: Paragraph, loc: str, ctx: _Ctx) -> Block | None:
    runs = _runs(p)
    text = "".join(r.text for r in runs)
    if not text.strip():
        return None
    style = p.style.name if p.style is not None else None
    num = _numpr(p)
    if num and (num[0], str(num[1])) in ctx.numbered:
        ctx.auto_numbered += 1
    if style and (style.startswith("Heading") or style == "Title"):
        digits = re.search(r"\d+", style)
        return Block("heading", loc, text, int(digits.group()) if digits else 1, runs, style)
    if num or (style and style.startswith("List")):
        return Block("list_item", loc, text, (num[1] + 1) if num else 1, runs, style)
    return Block("paragraph", loc, text, None, runs, style)


# ------------------------------------------------------------------ bảng và vùng chứa

def _cells(table: Table, r: int) -> list[_Cell]:
    return [_Cell(tc, table) for tc in table._tbl.tr_lst[r].tc_lst]  # ô vật lý: gộp ô không nhân đôi


def _read_container(container, prefix: str, ctx: _Ctx, depth: int = 1) -> list[Block]:
    out: list[Block] = []
    for n, item in enumerate(container.iter_inner_content()):
        ctx.tick()
        loc = f"{prefix}:{n}"
        if isinstance(item, Table):
            if depth > MAX_TABLE_DEPTH:
                ctx.deep_tables += 1
                continue
            rows = [[_read_container(c, f"{loc}/r{r}/c{c_i}", ctx, depth + 1) for c_i, c in enumerate(_cells(item, r))]
                    for r in range(len(item._tbl.tr_lst))]
            out.append(Block("table", loc, rows=rows))
        else:
            b = _paragraph(item, loc, ctx)
            if b:
                out.append(b)
    return out


def find_paragraph(py: "docx.document.Document", loc: str) -> Paragraph | Table:
    """Đoạn hoặc bảng ứng với `loc` trong tệp đang mở. Đây là khoá ghi ngược của `write` (bước (b))."""
    m = _LOC.match(loc)
    if not m:
        raise DocioError("bad_loc", f"Định vị không hợp lệ: {loc!r}")
    root, hdr, ftr, n, steps = m.groups()
    try:
        if root == "body":
            container = py._body
        else:
            section = py.sections[int(hdr if hdr is not None else ftr)]
            container = section.header if hdr is not None else section.footer
        item = list(container.iter_inner_content())[int(n)]
        for r, c, k in _STEP.findall(steps):
            item = list(_Cell(item._tbl.tr_lst[int(r)].tc_lst[int(c)], item).iter_inner_content())[int(k)]
    except (IndexError, AttributeError) as e:
        raise DocioError("bad_loc", f"Không tìm thấy vị trí {loc!r} trong tệp") from e
    return item


# ------------------------------------------------------------------ phát hiện tính năng

def _numbered_formats(zf: zipfile.ZipFile) -> set[tuple[str, str]]:
    """{(numId, ilvl)} của các cấp danh sách có kiểu đánh số thật (decimal, roman...), không phải gạch đầu dòng."""
    if "word/numbering.xml" not in zf.namelist():
        return set()
    root = etree.fromstring(zf.read("word/numbering.xml"), parser=etree.XMLParser(resolve_entities=False))
    ns = {"w": W}
    abstract: dict[str, dict[str, str]] = {}
    for a in root.findall("w:abstractNum", ns):
        abstract[a.get(f"{{{W}}}abstractNumId")] = {
            lvl.get(f"{{{W}}}ilvl"): lvl.xpath("string(./w:numFmt/@w:val)", namespaces=ns) for lvl in a.findall("w:lvl", ns)}
    out: set[tuple[str, str]] = set()
    for num in root.findall("w:num", ns):
        levels = abstract.get(num.xpath("string(./w:abstractNumId/@w:val)", namespaces=ns), {})
        out |= {(num.get(f"{{{W}}}numId"), ilvl) for ilvl, fmt in levels.items() if fmt not in _NOT_NUMBERED}
    return out


def _count(root, xpath: str) -> int:
    return len(root.xpath(xpath))


def _detect(py: "docx.document.Document", zf: zipfile.ZipFile, ctx: _Ctx) -> list[Feature]:
    body = py.element
    feats: list[Feature] = []

    def add(code: str, label: str, n: int, where: str = "thân văn bản") -> None:
        if n:
            feats.append(Feature(code, label, n, where))

    add("track_changes", "Theo dõi thay đổi (chèn/xoá chưa chấp nhận): chữ đọc ra không phải bản cuối",
        _count(body, ".//w:ins | .//w:del | .//w:moveFrom | .//w:moveTo"))
    add("text_box", "Hộp văn bản: chữ trong hộp không được đọc",
        _count(body, ".//w:txbxContent[not(ancestor::*[local-name()='Fallback'])]"))
    add("math", "Công thức toán", _count(body, ".//m:oMath"))
    add("field", "Trường tự động (ngày, số trang, tham chiếu): chỉ đọc kết quả đã tính",
        _count(body, ".//w:fldSimple | .//w:fldChar[@w:fldCharType='begin']"))
    add("content_control", "Content control (khung nhập, mục lục dạng khối): chữ bên trong không được đọc",
        _count(body, ".//w:sdt[not(ancestor::w:sdt)]"))
    for part, code, label in _NOTE_PARTS:
        if part in zf.namelist():
            root = parse_xml(zf.read(part))  # parser của python-docx: không nạp thực thể ngoài, biết tiền tố w:
            n = len(etree.XPath("//w:footnote[not(@w:type)] | //w:endnote[not(@w:type)] | //w:comment",
                                namespaces={"w": W})(root))
            add(code, f"{label}: nội dung không được đọc", n, part.removeprefix("word/").removesuffix(".xml"))
    add("auto_numbering", "Số thứ tự tự động của Word (vd \"Điều 1.\" do danh sách sinh ra) không nằm trong chữ đọc ra",
        ctx.auto_numbered)
    add("deep_table", f"Bảng lồng sâu hơn {MAX_TABLE_DEPTH} cấp: nội dung chưa đọc", ctx.deep_tables)
    return feats


def _header_variants(py: "docx.document.Document") -> int:
    """Số header/footer của trang đầu hoặc trang chẵn có chữ (chưa được đọc ở bản này)."""
    even = py.settings.odd_and_even_pages_header_footer
    n = 0
    for s in py.sections:
        variants = []
        if s.different_first_page_header_footer:
            variants += [s.first_page_header, s.first_page_footer]
        if even:
            variants += [s.even_page_header, s.even_page_footer]
        n += sum(1 for v in variants if not v.is_linked_to_previous
                 and any(p.text.strip() for p in v.paragraphs))
    return n


# ------------------------------------------------------------------ điểm vào

def read_docx(data: bytes, *, max_blocks: int | None = None, **limits) -> Document:
    """docx -> Document. Ném DocioError nếu tệp bị từ chối (xem limits.check_docx) hoặc hỏng.
    `limits` chuyển cho check_docx (max_bytes, max_unzipped, max_entries, max_ratio) để test đặt ngưỡng nhỏ."""
    zf = check_docx(data, **limits)
    try:
        py = docx.Document(io.BytesIO(data))
        ctx = _Ctx(py, max_blocks if max_blocks is not None else settings.docio_max_blocks, _numbered_formats(zf))
        blocks = _read_container(py._body, "body", ctx)
        hf: list[Block] = []
        for s, sec in enumerate(py.sections):
            for kind, part in (("hdr", sec.header), ("ftr", sec.footer)):
                if not part.is_linked_to_previous:
                    hf += _read_container(part, f"{kind}{s}", ctx)
        report = ReadReport(unsupported=_detect(py, zf, ctx))
        n = _header_variants(py)
        if n:
            report.unsupported.append(Feature(
                "header_variants", "Header/footer của trang đầu hoặc trang chẵn có chữ: chưa được đọc", n, "header/footer"))
    except DocioError:
        raise
    except Exception as e:  # noqa: BLE001 - tệp upload không tin cậy: python-docx ném đủ loại lỗi (KeyError, AttributeError...)
        log.warning("docio: không đọc được docx: %s", type(e).__name__)
        raise DocioError("corrupt", "Tệp .docx bị hỏng, không đọc được nội dung.") from e
    return Document("docx", blocks, hf, report)
