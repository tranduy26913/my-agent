"""Cây bố cục -> docx dạng LUỒNG CHẢY (docs/18 mục 1 và 11.2 phần C): đoạn thật, bảng thật, không text box đặt toạ độ.

Đây là hàm dựng docx MỚI mà ADR-007 chưa có (docio chỉ ghi ngược vào tệp có sẵn); quyết định chỗ đặt cuối cùng
(trong docio hay ở đây) ghi vào ADR-013.
"""

import io

import docx
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt

from app.convert.model import Cell, DocLayout, Image, Para, Section, Style, Table

ALIGN = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def _font(run, st: Style) -> None:
    run.font.name = st.font
    run.font.size = Pt(st.size)
    run.font.bold = st.bold or None
    run.font.italic = st.italic or None
    run.font.underline = st.underline or None
    rfonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    for k in ("w:eastAsia", "w:cs", "w:hAnsi", "w:ascii"):
        rfonts.set(qn(k), st.font)


def _para_format(p, para: Para) -> None:
    pf = p.paragraph_format
    p.alignment = ALIGN[para.align]
    pf.space_before = Pt(para.space_before)
    pf.space_after = Pt(0)
    if para.left_indent:
        pf.left_indent = Pt(para.left_indent)
    if para.right_indent:
        pf.right_indent = Pt(para.right_indent)
    if para.first_indent:
        pf.first_line_indent = Pt(para.first_indent)
    if para.line_pitch:
        # "Ít nhất" thay vì "chính xác": dòng có chữ IN HOA có dấu cao hơn bước dòng thì Word tự nới, không cắt dấu
        pf.line_spacing = Pt(para.line_pitch)
        pf.line_spacing_rule = WD_LINE_SPACING.AT_LEAST
    for t in para.tabs:
        pf.tab_stops.add_tab_stop(Pt(t))


def _rule(p, para: Para) -> None:
    """Đường kẻ ngang: đoạn rỗng cao 1pt có viền dưới, dài đúng bằng khoảng giữa hai lề thụt."""
    _para_format(p, para)
    pf = p.paragraph_format
    pf.line_spacing = Pt(1)
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pPr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "0"), ("w:color", "000000")):
        bottom.set(qn(k), v)
    bdr.append(bottom)
    # pBdr phải đứng trước w:shd, w:tabs, w:spacing, w:ind, w:jc trong pPr (thứ tự schema)
    anchor = None
    for tag in ("w:shd", "w:tabs", "w:suppressAutoHyphens", "w:spacing", "w:ind", "w:jc"):
        anchor = pPr.find(qn(tag))
        if anchor is not None:
            break
    if anchor is not None:
        anchor.addprevious(bdr)
    else:
        pPr.append(bdr)
    _font(p.add_run(""), Style(size=1))


def _write_para(p, para: Para) -> None:
    if para.rule:
        _rule(p, para)
        return
    _para_format(p, para)
    for r in para.runs:
        _font(p.add_run(r.text), r.style)


def _write_image(p, img: Image) -> None:
    p.alignment = ALIGN[img.align]
    p.paragraph_format.space_before = Pt(img.space_before)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(io.BytesIO(img.png), width=Pt(img.width), height=Pt(img.height))


TBLPR_ORDER = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize", "tblW",
               "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook"]


def _set_tblpr(tblPr, el) -> None:
    """Chèn hoặc thay phần tử con của w:tblPr ĐÚNG THỨ TỰ schema (Word 2007 sập nếu sai thứ tự)."""
    name = el.tag.rsplit("}", 1)[-1]
    for old in tblPr.findall(qn(f"w:{name}")):
        tblPr.remove(old)
    rank = TBLPR_ORDER.index(name)
    for i, child in enumerate(tblPr):
        cname = child.tag.rsplit("}", 1)[-1]
        if cname in TBLPR_ORDER and TBLPR_ORDER.index(cname) > rank:
            tblPr.insert(i, el)
            return
    tblPr.append(el)


def _no_borders(tbl) -> None:
    tblPr = tbl._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    _set_tblpr(tblPr, borders)


def _grid_borders(tbl) -> None:
    tblPr = tbl._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    _set_tblpr(tblPr, borders)


def _table_props(tbl, t: Table) -> None:
    tblPr = tbl._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    _set_tblpr(tblPr, layout)
    ind = OxmlElement("w:tblInd")
    ind.set(qn("w:w"), str(int(t.indent * 20)))
    ind.set(qn("w:type"), "dxa")
    _set_tblpr(tblPr, ind)
    # lề trong ô = 0 với bảng không viền (để chữ đúng chỗ); bảng dữ liệu giữ lề nhỏ
    mar = OxmlElement("w:tblCellMar")
    pad = 0 if not t.borders else 60
    for side in ("left", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(pad))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    _set_tblpr(tblPr, mar)


def _write_table(d, t: Table, after_para=None):
    n_cols = len(t.widths)
    tbl = d.add_table(rows=t.n_rows, cols=n_cols)
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl.autofit = False
    (_grid_borders if t.borders else _no_borders)(tbl)
    _table_props(tbl, t)
    for i, w in enumerate(t.widths):
        for cell in tbl.columns[i].cells:
            cell.width = Pt(w)
    grid = tbl._tbl.tblGrid
    for i, gc in enumerate(grid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(t.widths[i] * 20)))
    for c in t.cells:
        cell = tbl.cell(c.row, c.col)
        if c.rowspan > 1 or c.colspan > 1:
            cell = cell.merge(tbl.cell(c.row + c.rowspan - 1, c.col + c.colspan - 1))
        _fill_cell(cell, c)
    if t.space_before:
        # khoảng trước bảng: đặt vào đoạn đầu của mọi ô hàng đầu
        for c in t.cells:
            if c.row == 0:
                first = tbl.cell(0, c.col).paragraphs[0]
                first.paragraph_format.space_before = Pt(
                    (first.paragraph_format.space_before.pt if first.paragraph_format.space_before else 0) + t.space_before)
    return tbl


def _fill_cell(cell, c: Cell) -> None:
    first = True
    for it in c.items:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        if isinstance(it, Para):
            _write_para(p, it)
        elif isinstance(it, Image):
            _write_image(p, it)


def _page_number_header(section) -> None:
    section.different_first_page_header_footer = True
    p = section.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "2"
    r.append(t)
    fld.append(r)
    run._element.addnext(fld)
    _font(run, Style(size=14))


def _setup_section(sec_docx, s: Section) -> None:
    landscape = s.width > s.height
    sec_docx.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    sec_docx.page_width = Pt(s.width)
    sec_docx.page_height = Pt(s.height)
    top, bottom, left, right = s.margins_mm
    sec_docx.top_margin, sec_docx.bottom_margin = Mm(top), Mm(bottom)
    sec_docx.left_margin, sec_docx.right_margin = Mm(left), Mm(right)
    sec_docx.header_distance = Mm(10)
    if s.page_numbers:
        _page_number_header(sec_docx)


def write(layout: DocLayout) -> bytes:
    d = docx.Document()
    normal = d.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.space_before = Pt(0)

    from docx.enum.section import WD_SECTION

    for si, s in enumerate(layout.sections):
        sec_docx = d.sections[0] if si == 0 else d.add_section(WD_SECTION.NEW_PAGE)
        _setup_section(sec_docx, s)
        if si == 0:
            # tài liệu mới có sẵn một đoạn rỗng: dùng nó cho mục đầu nếu là đoạn, không thì bỏ
            body = d.element.body
            for p in list(body.findall(qn("w:p"))):
                if not p.xpath(".//w:t"):
                    body.remove(p)
        for it in s.items:
            if isinstance(it, Para):
                _write_para(d.add_paragraph(), it)
            elif isinstance(it, Image):
                _write_image(d.add_paragraph(), it)
            elif isinstance(it, Table):
                _write_table(d, it)
                # Word dính hai bảng liền nhau thành một: chèn đoạn rỗng tối thiểu sau bảng
                spacer = d.add_paragraph()
                spacer.paragraph_format.space_before = Pt(0)
                spacer.paragraph_format.line_spacing = Pt(1)
                spacer.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def convert_pdf(data: bytes) -> bytes:
    """Đường 1 trọn gói: PDF có lớp chữ -> docx."""
    from app.convert import from_pdf, layout

    return write(layout.build(from_pdf.read(data)))
