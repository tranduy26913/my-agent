"""Đường 1: PDF có lớp chữ -> dạng trung gian (docs/18 mục 11.2). Chỉ đọc, không suy bố cục.

Ba ca đã gặp ở bước 0 và E1 được xử lý ngay ở đây, trước khi tới bộ dựng:
1. Dấu cách là span riêng chỉ có khoảng trắng (PDF của Sở Công Thương Khánh Hoà): đọc theo KÝ TỰ (rawdict) nên giữ đủ.
2. Số văn bản và ngày điền lúc ký số là dòng riêng ĐÈ lên dòng "Số:     /VPCP-CĐS" để trống. pdf2docx bỏ các dòng
   này ("Ignore Line due to overlap"); ở đây chúng được GHÉP vào chỗ trống gần nhất của dòng bị đè.
3. Con dấu và chữ ký là nhiều ảnh chồng lên nhau (ảnh có kênh trong suốt): ghép thành MỘT ảnh theo đúng vị trí.
"""

import io
import re
import unicodedata

import pymupdf
from PIL import Image as PILImage

from app.convert.model import Char, GridTable, Line, PageIn, Picture, Rule, Style

BOLD, ITALIC = 16, 2
GAP_SPACE = 0.18  # khe giữa hai chữ > 0,18 cỡ chữ mà không có ký tự cách -> PDF đặt chữ bằng toạ độ, chèn dấu cách
FILL_MAX_CHARS = 12  # dòng "điền vào" chỉ là số, ngày, tháng: ngắn


def _style(span: dict) -> Style:
    font = span.get("font", "")
    low = font.lower()
    family = re.sub(r"[-,].*$", "", font)
    family = re.sub(r"(PS)?MT$", "", family)
    if "times" in low:
        family = "Times New Roman"
    elif "arial" in low:
        family = "Arial"
    return Style(
        font=family or "Times New Roman",
        size=round(span.get("size", 12.0) * 2) / 2,
        bold=bool(span["flags"] & BOLD) or "bold" in low,
        italic=bool(span["flags"] & ITALIC) or "italic" in low or "oblique" in low,
    )


def _clean(c: str) -> str:
    return " " if c == " " else unicodedata.normalize("NFC", c)


def _lines(page: pymupdf.Page, pno: int) -> list[Line]:
    out = []
    for b in page.get_text("rawdict", sort=False)["blocks"]:
        if b["type"] != 0:
            continue
        for ln in b["lines"]:
            chars: list[Char] = []
            for sp in ln["spans"]:
                st = _style(sp)
                for ch in sp["chars"]:
                    c = Char(_clean(ch["c"]), ch["bbox"][0], ch["bbox"][2], st)
                    if (chars and c.c.strip() and chars[-1].c.strip()
                            and c.x0 - chars[-1].x1 > GAP_SPACE * max(c.style.size, chars[-1].style.size)):
                        chars.append(Char(" ", chars[-1].x1, c.x0, chars[-1].style))
                    chars.append(c)
            if any(c.c.strip() for c in chars):
                out.append(Line(tuple(ln["bbox"]), chars, pno))
    return out


def _overlap_y(a: Line, b: Line) -> float:
    inter = min(a.y1, b.y1) - max(a.y0, b.y0)
    return inter / max(1e-6, min(a.y1 - a.y0, b.y1 - b.y0))


def merge_fillers(lines: list[Line]) -> list[Line]:
    """Ghép dòng ngắn đè lên khoảng trắng của dòng khác (số, ngày điền lúc ký số) vào dòng đó."""
    hosts = sorted(lines, key=lambda l: -len(l.text))
    used: set[int] = set()
    for f in sorted(lines, key=lambda l: l.x0):
        ft = f.text.strip()
        if id(f) in used or len(ft) > FILL_MAX_CHARS:
            continue
        for h in hosts:
            if h is f or id(h) in used or len(h.text.strip()) <= len(ft):
                continue
            if _overlap_y(f, h) < 0.5:
                continue
            if not (h.x0 <= f.cx <= h.x1):
                # điền SÁT SAU dòng chủ (vd năm "2026" sau "... năm "): nối vào cuối
                if 0 <= f.x0 - h.x1 <= 2 * h.size:
                    tail = list(h.chars)
                    while tail and not tail[-1].c.strip():
                        tail.pop()
                    sp = Char(" ", tail[-1].x1, tail[-1].x1, tail[-1].style)
                    h.chars = tail + [sp] + [c for c in f.chars if c.c.strip() or c is not f.chars[0]]
                    h.bbox = (h.bbox[0], min(h.y0, f.y0), max(h.bbox[2], f.bbox[2]), max(h.y1, f.y1))
                    used.add(id(f))
                    break
                continue
            # khoảng trắng >= 2 ký tự của dòng chủ, chọn khoảng có tâm gần tâm dòng điền nhất
            runs, i, cs = [], 0, h.chars
            while i < len(cs):
                if cs[i].c == " ":
                    j = i
                    while j < len(cs) and cs[j].c == " ":
                        j += 1
                    if j - i >= 2:
                        runs.append((i, j, (cs[i].x0 + cs[j - 1].x1) / 2))
                    i = j
                else:
                    i += 1
            if not runs:
                continue
            i, j, _ = min(runs, key=lambda r: abs(r[2] - f.cx))
            fill = list(f.chars)
            while fill and not fill[0].c.strip():
                fill.pop(0)
            while fill and not fill[-1].c.strip():
                fill.pop()
            nxt = cs[j].c if j < len(cs) else ""
            sp_l = Char(" ", cs[i].x0, cs[i].x0, cs[i].style)
            new = cs[:i] + [sp_l] + fill
            if nxt and nxt not in "/.,;)":
                new.append(Char(" ", fill[-1].x1, fill[-1].x1, cs[i].style))
            h.chars = new + cs[j:]
            h.bbox = (min(h.x0, f.x0), min(h.y0, f.y0), max(h.x1, f.x1), max(h.y1, f.y1))
            used.add(id(f))
            break
    return [l for l in lines if id(l) not in used]


def _page_without_text(data: bytes, pno: int) -> pymupdf.Page:
    """Bản sao trang đã XOÁ CHỮ (giữ ảnh và nét vẽ): để chụp ảnh nội tuyến mà không dính chữ in đè lên nó."""
    tmp = pymupdf.open(stream=data, filetype="pdf")
    page = tmp[pno]
    for b in page.get_text("dict")["blocks"]:
        if b["type"] == 0:
            page.add_redact_annot(b["bbox"])
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    return page


def _pictures(doc: pymupdf.Document, page: pymupdf.Page, pno: int, dpi: int = 150) -> list[Picture]:
    """Ảnh trên trang, các ảnh chồng nhau (con dấu + chữ ký) ghép thành một, giữ kênh trong suốt."""
    infos = [i for i in page.get_image_info(xrefs=True) if i["bbox"][2] - i["bbox"][0] > 4]
    groups: list[list[dict]] = []
    for info in infos:
        r = pymupdf.Rect(info["bbox"])
        for g in groups:
            if any(r.intersects(pymupdf.Rect(o["bbox"])) for o in g):
                g.append(info)
                break
        else:
            groups.append([info])
    out = []
    scale = dpi / 72
    clean = None
    for g in groups:
        u = pymupdf.Rect(g[0]["bbox"])
        for o in g[1:]:
            u |= pymupdf.Rect(o["bbox"])
        canvas = PILImage.new("RGBA", (max(1, int(u.width * scale)), max(1, int(u.height * scale))), (255, 255, 255, 0))
        for o in g:
            r = pymupdf.Rect(o["bbox"])
            try:
                if not o.get("xref"):
                    raise ValueError("ảnh nội tuyến")
                pix = pymupdf.Pixmap(doc, o["xref"])
                smask = doc.extract_image(o["xref"]).get("smask") or 0
                if smask:
                    pix = pymupdf.Pixmap(pix, pymupdf.Pixmap(doc, smask))
                if pix.n - pix.alpha not in (1, 3):
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                im = PILImage.open(io.BytesIO(pix.tobytes("png"))).convert("RGBA")
            except Exception:  # noqa: BLE001 - ảnh nội tuyến (không xref): chụp vùng đó trên bản trang đã xoá chữ
                if clean is None:
                    clean = _page_without_text(doc.tobytes(), pno)
                pix = clean.get_pixmap(clip=r, dpi=dpi)
                im = PILImage.open(io.BytesIO(pix.tobytes("png"))).convert("RGBA")
                # nền trắng -> trong suốt, để ghép chồng với ảnh khác (chữ ký trên con dấu) không che nhau
                px = im.load()
                for yy in range(im.height):
                    for xx in range(im.width):
                        r_, g_, b_, _ = px[xx, yy]
                        if r_ > 245 and g_ > 245 and b_ > 245:
                            px[xx, yy] = (255, 255, 255, 0)
            im = im.resize((max(1, int(r.width * scale)), max(1, int(r.height * scale))))
            canvas.alpha_composite(im, (int((r.x0 - u.x0) * scale), int((r.y0 - u.y0) * scale)))
        buf = io.BytesIO()
        canvas.save(buf, "PNG")
        out.append(Picture((u.x0, u.y0, u.x1, u.y1), buf.getvalue(), pno))
    return out


def _tables(page: pymupdf.Page, pno: int) -> list[GridTable]:
    """Bảng có đường kẻ (PyMuPDF find_tables). Ô gộp suy từ hộp ô: ô phủ bao nhiêu mép lưới thì gộp bấy nhiêu."""
    out = []
    try:
        found = page.find_tables().tables
    except Exception:  # noqa: BLE001
        return out
    for t in found:
        boxes = [c for c in t.cells if c]
        if t.row_count < 2 or t.col_count < 2 or not boxes:
            continue

        def edges(vals: list[float]) -> list[float]:
            res: list[float] = []
            for v in sorted(vals):
                if not res or v - res[-1] > 2:
                    res.append(v)
            return res

        xs = edges([b[0] for b in boxes] + [b[2] for b in boxes])
        ys = edges([b[1] for b in boxes] + [b[3] for b in boxes])

        def idx(es: list[float], v: float) -> int:
            return min(range(len(es)), key=lambda k: abs(es[k] - v))

        cells, seen = [], set()
        for b in boxes:
            r0, r1, c0, c1 = idx(ys, b[1]), idx(ys, b[3]), idx(xs, b[0]), idx(xs, b[2])
            if r1 <= r0 or c1 <= c0 or (r0, c0) in seen:
                continue
            seen.add((r0, c0))
            cells.append((r0, c0, r1 - r0, c1 - c0))
        out.append(GridTable(tuple(t.bbox), xs, ys, cells, pno))
    return out


def _rules(page: pymupdf.Page, pno: int, tables: list[GridTable]) -> list[Rule]:
    """Đường kẻ ngang vẽ bằng nét (không phải chữ "____"), bỏ những đường thuộc khung bảng."""
    out = []
    for d in page.get_drawings():
        r = d["rect"]
        if r.height > 2.0 or r.width < 15:
            continue
        if any(t.bbox[0] - 2 <= r.x0 and r.x1 <= t.bbox[2] + 2 and t.bbox[1] - 2 <= r.y0 <= t.bbox[3] + 2 for t in tables):
            continue
        out.append(Rule((r.x0, r.y0, r.x1, r.y1), pno))
    return out


def read(data: bytes) -> list[PageIn]:
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        pages = []
        for pno, page in enumerate(doc):
            lines = merge_fillers(_lines(page, pno))
            tables = _tables(page, pno)
            pages.append(PageIn(page.rect.width, page.rect.height, lines, _pictures(doc, page, pno), tables, pno,
                                _rules(page, pno, tables)))
        return pages
    finally:
        doc.close()
