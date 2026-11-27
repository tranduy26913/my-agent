"""Ghi chữ ngược vào docx gốc (ADR-007 mục 4, bước (b)): sửa ĐÚNG đoạn theo `loc`, không dựng tệp mới.

Header, footer, bảng, style, quan hệ (hyperlink), phần không đụng tới đều giữ nguyên. Với đoạn được sửa, `w:pPr` (kiểu
đoạn, căn lề, đánh số) giữ nguyên; chỉ các run và hyperlink của đoạn được dựng lại.

Định dạng trong dòng đi qua thẻ giữ chỗ để model (hoặc người) chỉ thấy chữ:

    gốc:   Người lao động được nghỉ <r2>14 ngày</r2> phép năm, xem <r4>Điều 4</r4>
    dịch:  An employee gets <r2>14 days</r2> of annual leave, see <r4>Article 4</r4>

`<rN>` là run thứ N (từ 1) của đoạn gốc; khi ghi, run mới CHÉP `w:rPr` của run gốc đó (font, cỡ, màu, đậm...) nên không
mất định dạng. Chữ ngoài thẻ lấy định dạng của run "thường" đầu tiên. Run thường không cần thẻ: đoạn một run thì không
có thẻ nào. Mỗi thẻ phải xuất hiện đúng một lần (đổi thứ tự thì được), không lồng nhau; sai thì ném lỗi, KHÔNG sửa lặng lẽ.

Đoạn có thứ mà ghi lại sẽ làm mất (hình chèn trong dòng, trường tự động, chú thích, theo dõi thay đổi, ngắt trang...)
bị TỪ CHỐI (`unsafe_paragraph`): tool nên bỏ qua đoạn đó và báo người dùng. Tất cả chỉnh sửa được kiểm trước khi sửa
bất kỳ đoạn nào: có một lỗi thì không đoạn nào bị đổi (hàm không sửa `data`, chỉ trả tệp mới).
"""

import io
import re
from copy import deepcopy
from dataclasses import dataclass, replace

import docx
from docx.oxml.ns import qn
from docx.oxml.shared import OxmlElement
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml import etree

from app.docio.limits import check_docx
from app.docio.model import DocioError, Document, Run
from app.docio.read import find_paragraph
from app.docio.runs import Group, groups

_TOKEN = re.compile(r"(</?r\d+>)")
_TAG = re.compile(r"<(/?)r(\d+)>")
_ENTITY = re.compile(r"&(lt|gt|amp);")
_ENT = {"lt": "<", "gt": ">", "amp": "&"}
_XML_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")  # ký tự XML 1.0 không cho phép: bỏ đi
_STRIP_FROM_PLAIN = ("w:b", "w:bCs", "w:i", "w:iCs", "w:u", "w:rStyle")


@dataclass(frozen=True)
class Seg:
    text: str
    ref: int | None = None  # None: chữ ngoài thẻ; số: chỉ số (từ 0) của run gốc mà thẻ trỏ tới


# ------------------------------------------------------------------ thẻ giữ chỗ

def _is_plain(r: Run) -> bool:
    return not (r.bold or r.italic or r.underline or r.link)


def _base_index(runs: list[Run]) -> int | None:
    """Run "thường" làm gốc cho chữ ngoài thẻ: run thường đầu tiên; đoạn chỉ một run thì chính nó."""
    if len(runs) == 1:
        return 0
    return next((i for i, r in enumerate(runs) if _is_plain(r)), None)


def _tagged_flags(runs: list[Run]) -> list[bool]:
    """Run nào cần thẻ: mọi run KHÁC run gốc (khác đậm/nghiêng/gạch chân/liên kết hoặc khác rPr). Đoạn một run: không thẻ."""
    if len(runs) <= 1:
        return [False] * len(runs)
    base = _base_index(runs)
    if base is None:
        return [True] * len(runs)
    return [not (_is_plain(r) and r.key == runs[base].key) for r in runs]


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _unesc(s: str) -> str:
    return _XML_BAD.sub("", _ENTITY.sub(lambda m: _ENT[m.group(1)], s))  # lenient: "&" trần của model vẫn giữ nguyên


def to_tagged(runs: list[Run]) -> str:
    """Các run của một đoạn -> chuỗi có thẻ `<rN>` cho run cần giữ định dạng riêng."""
    flags = _tagged_flags(runs)
    return "".join(f"<r{i}>{_esc(r.text)}</r{i}>" if t else _esc(r.text)
                   for i, (r, t) in enumerate(zip(runs, flags, strict=True), 1))


def from_tagged(text: str, base_runs: list[Run]) -> list[Seg]:
    """Chuỗi có thẻ -> các đoạn chữ kèm run gốc tương ứng. Ném DocioError("bad_tags") nếu thẻ không khớp đoạn gốc."""
    expected = {i for i, t in enumerate(_tagged_flags(base_runs), 1) if t}
    segs: list[Seg] = []
    seen: set[int] = set()
    cur: int | None = None
    buf = ""

    def fail(msg: str):
        raise DocioError("bad_tags", msg)

    for tok in _TOKEN.split(text):
        m = _TAG.fullmatch(tok)
        if not m:
            if cur is not None:
                buf += tok
            elif tok:
                segs.append(Seg(_unesc(tok)))
            continue
        close, n = bool(m.group(1)), int(m.group(2))
        if not close:
            if cur is not None:
                fail(f"Thẻ <r{n}> nằm trong thẻ <r{cur}>: thẻ không được lồng nhau.")
            if n not in expected:
                fail(f"Thẻ <r{n}> không có trong đoạn gốc.")
            if n in seen:
                fail(f"Thẻ <r{n}> xuất hiện nhiều hơn một lần.")
            cur, buf = n, ""
        else:
            if cur != n:
                fail(f"Thẻ đóng </r{n}> không khớp thẻ mở." if cur is None else f"Thẻ <r{cur}> chưa đóng trước </r{n}>.")
            seen.add(n)
            segs.append(Seg(_unesc(buf), n - 1))
            cur = None
    if cur is not None:
        fail(f"Thẻ <r{cur}> không được đóng.")
    if expected - seen:
        fail("Thiếu thẻ " + ", ".join(f"<r{n}>" for n in sorted(expected - seen)) + " của đoạn gốc.")
    return segs


# ------------------------------------------------------------------ đoạn nào sửa được

_P_OK = {"pPr", "r", "hyperlink", "bookmarkStart", "bookmarkEnd", "proofErr", "permStart", "permEnd"}
_R_OK = {"rPr", "t", "tab", "br", "cr", "noBreakHyphen", "lastRenderedPageBreak"}
_WHY = {
    "ins": "theo dõi thay đổi", "del": "theo dõi thay đổi", "moveFrom": "theo dõi thay đổi", "moveTo": "theo dõi thay đổi",
    "sdt": "content control", "fldSimple": "trường tự động", "fldChar": "trường tự động", "instrText": "trường tự động",
    "drawing": "hình chèn trong dòng", "pict": "hình chèn trong dòng", "object": "đối tượng nhúng",
    "footnoteReference": "chú thích cuối trang", "endnoteReference": "chú thích cuối văn bản",
    "commentReference": "bình luận", "sym": "ký hiệu đặc biệt", "smartTag": "thẻ thông minh",
}


def unsafe_reason(p: Paragraph) -> str | None:
    """Lý do KHÔNG ghi lại đoạn này được (sẽ làm mất nội dung), hoặc None nếu an toàn."""
    def local(el) -> str:
        return etree.QName(el).localname

    for child in p._p:
        if not isinstance(child.tag, str):
            continue
        name = local(child)
        if name not in _P_OK:
            return f"đoạn có {_WHY.get(name, f'phần tử <{name}>')}"
        runs = [child] if name == "r" else (list(child) if name == "hyperlink" else [])
        for r in runs:
            if local(r) != "r":
                return f"liên kết có {_WHY.get(local(r), f'phần tử <{local(r)}>')}"
            for c in r:
                if not isinstance(c.tag, str):
                    continue
                cn = local(c)
                if cn not in _R_OK:
                    return f"đoạn có {_WHY.get(cn, f'phần tử <{cn}>')}"
                if cn == "br" and c.get(qn("w:type")) not in (None, "textWrapping"):
                    return "đoạn có ngắt trang hoặc ngắt cột"
    return None


def unsafe_paragraphs(data: bytes, locs: list[str]) -> dict[str, str]:
    """{loc: lý do} cho các đoạn không ghi lại được, để tool bỏ qua trước khi gọi `apply`."""
    py = _open(data)
    out: dict[str, str] = {}
    for loc in locs:
        item = find_paragraph(py, loc)
        why = "đây là bảng, không phải đoạn" if isinstance(item, Table) else unsafe_reason(item)
        if why:
            out[loc] = why
    return out


# ------------------------------------------------------------------ ghi

def _open(data: bytes, **limits):
    check_docx(data, **limits)
    try:
        return docx.Document(io.BytesIO(data))
    except Exception as e:  # noqa: BLE001 - tệp upload không tin cậy: python-docx ném đủ loại lỗi
        raise DocioError("corrupt", "Tệp .docx bị hỏng, không đọc được nội dung.") from e


def _rpr(group: Group):
    return group.elems[0].find(qn("w:rPr"))


def _plain_rpr(gs: list[Group]):
    """rPr cho chữ ngoài thẻ: của run gốc; không có run thường thì lấy run đầu và bỏ đậm/nghiêng/gạch chân/style."""
    base = _base_index([g.run for g in gs])
    if base is not None:
        r = _rpr(gs[base])
        return deepcopy(r) if r is not None else None
    r = _rpr(gs[0])
    if r is None:
        return None
    r = deepcopy(r)
    for tag in _STRIP_FROM_PLAIN:
        for el in r.findall(qn(tag)):
            r.remove(el)
    return r


def _new_run(text: str, rpr):
    r = OxmlElement("w:r")
    if rpr is not None:
        r.append(deepcopy(rpr))
    for part in re.split(r"(\n|\t)", text):
        if part == "\n":
            r.append(OxmlElement("w:br"))
        elif part == "\t":
            r.append(OxmlElement("w:tab"))
        elif part:
            t = OxmlElement("w:t")
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            t.text = part
            r.append(t)
    return r


def _rewrite(p: Paragraph, gs: list[Group], segs: list[Seg]) -> None:
    plain = _plain_rpr(gs)
    new = []
    for s in segs:
        if not s.text:
            continue
        g = gs[s.ref] if s.ref is not None else None
        run = _new_run(s.text, _rpr(g) if g is not None else plain)
        if g is not None and g.link_el is not None:
            link = deepcopy(g.link_el)  # giữ r:id / anchor, bỏ run cũ bên trong
            for c in list(link):
                link.remove(c)
            link.append(run)
            run = link
        new.append(run)
    el = p._p
    old = [c for c in el if c.tag in (qn("w:r"), qn("w:hyperlink"))]
    pos = el.index(old[0])
    for c in old:
        el.remove(c)
    for i, n in enumerate(new):
        el.insert(pos + i, n)


def apply(data: bytes, edits: dict[str, str], **limits) -> bytes:
    """Ghi `edits` ({loc: chữ có thẻ giữ chỗ}) vào docx `data`, trả docx mới. Không sửa gì nếu một chỉnh sửa lỗi."""
    py = _open(data, **limits)
    plan = []
    for loc, tagged in edits.items():
        try:
            item = find_paragraph(py, loc)
            if isinstance(item, Table):
                raise DocioError("not_paragraph", "Đây là bảng, không phải đoạn: hãy sửa từng đoạn trong ô.")
            if why := unsafe_reason(item):
                raise DocioError("unsafe_paragraph", f"Không sửa được vì {why}.")
            gs = groups(item)
            if not gs:
                raise DocioError("empty_paragraph", "Đoạn không có chữ để thay.")
            plan.append((item, gs, from_tagged(tagged, [g.run for g in gs])))
        except DocioError as e:
            raise DocioError(e.code, f"{loc}: {e.message}") from e
    for item, gs, segs in plan:
        _rewrite(item, gs, segs)
    out = io.BytesIO()
    py.save(out)
    return out.getvalue()


def apply_blocks(doc: Document, edits: dict[str, str]) -> Document:
    """Như `apply` nhưng cho Document đọc từ md hoặc PDF (không có tệp gốc để sửa tại chỗ): trả Document mới với chữ đã
    thay, giữ định dạng (đậm, nghiêng, liên kết) theo cùng luật thẻ `<rN>`. Dùng `to_markdown` để xuất kết quả.
    Kiểm hết trước khi sửa: một chỉnh sửa lỗi thì không khối nào đổi (và `doc` gốc không bao giờ bị sửa)."""
    out = deepcopy(doc)
    plan = []
    for loc, tagged in edits.items():
        try:
            b = out.find(loc)
            if b.kind == "table":
                raise DocioError("not_paragraph", "Đây là bảng, không phải đoạn: hãy sửa từng đoạn trong ô.")
            if not b.runs:
                raise DocioError("empty_paragraph", "Khối không có chữ để thay.")
            plan.append((b, from_tagged(tagged, b.runs)))
        except DocioError as e:
            raise DocioError(e.code, f"{loc}: {e.message}") from e
    for b, segs in plan:
        base = _base_index(b.runs)
        plain = b.runs[base] if base is not None else replace(b.runs[0], bold=False, italic=False, underline=False,
                                                              link=None)
        new: list[Run] = []
        for s in segs:
            if not s.text:
                continue
            src = b.runs[s.ref] if s.ref is not None else plain
            if new and (new[-1].bold, new[-1].italic, new[-1].underline, new[-1].link, new[-1].key) == (
                    src.bold, src.italic, src.underline, src.link, src.key):
                new[-1] = replace(new[-1], text=new[-1].text + s.text)
            else:
                new.append(replace(src, text=s.text))
        b.runs, b.text = new, "".join(r.text for r in new)
    return out
