"""Nhóm run của một đoạn: dùng chung cho đọc (read.py) và ghi (write.py) để hai bên LUÔN thấy cùng một danh sách run.

Word hay chẻ một câu thành nhiều run (kiểm chính tả, lịch sử sửa) dù định dạng giống hệt. Các run liền kề được gộp
thành một nhóm khi: cùng đậm/nghiêng/gạch chân, cùng liên kết (cùng MỘT phần tử `w:hyperlink`) và cùng `w:rPr`
(font, cỡ, màu... : so bằng dạng chuẩn hoá của rPr). Nhờ vậy ghi ngược chép được đúng rPr của nhóm.
"""

import hashlib
from dataclasses import dataclass, field

from docx.enum.text import WD_UNDERLINE
from docx.text.hyperlink import Hyperlink
from docx.text.paragraph import Paragraph
from lxml import etree

from app.docio.model import Run


def rpr_key(r_el) -> str:
    """Vân tay ngắn của `w:rPr` (chuẩn hoá c14n). Rỗng nếu run không có định dạng riêng."""
    rpr = r_el.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}rPr")
    if rpr is None or len(rpr) == 0:
        return ""
    return hashlib.md5(etree.tostring(rpr, method="c14n"), usedforsecurity=False).hexdigest()[:10]


@dataclass
class Group:
    run: Run
    elems: list = field(default_factory=list)  # các phần tử `w:r` đã gộp, theo thứ tự
    link_el: object = None  # phần tử `w:hyperlink` chứa nhóm (None nếu không phải liên kết)


def groups(p: Paragraph) -> list[Group]:
    out: list[Group] = []

    def add(r, link: str | None, link_el) -> None:
        text = r.text
        if not text:
            return
        u = r.underline
        cur = Run(text, bool(r.bold), bool(r.italic), u not in (None, False, WD_UNDERLINE.NONE), link, rpr_key(r._r))
        if out:
            last = out[-1]
            same = (last.run.bold, last.run.italic, last.run.underline, last.run.link, last.run.key) == (
                cur.bold, cur.italic, cur.underline, cur.link, cur.key) and last.link_el is link_el
            if same:
                last.run = Run(last.run.text + text, cur.bold, cur.italic, cur.underline, cur.link, cur.key)
                last.elems.append(r._r)
                return
        out.append(Group(cur, [r._r], link_el))

    for item in p.iter_inner_content():
        if isinstance(item, Hyperlink):
            link = item.url or (f"#{item.fragment}" if item.fragment else None)
            for r in item.runs:
                add(r, link, item._hyperlink)
        else:
            add(item, None, None)
    return out
