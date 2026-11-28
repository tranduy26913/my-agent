"""Đo tool chuyển PDF/scan sang Word so với đáp án lấy từ lớp chữ PDF (docs/18 mục 7, bước 0: điểm mốc).

    python -m app.ocr.eval_convert --path 1                       # PDF có lớp chữ, cả văn bản
    python -m app.ocr.eval_convert --path 2 --pages 1             # scan giả, trang 1 mỗi văn bản, cả 3 mức
    python -m app.ocr.eval_convert --path 2 --levels sach --only 03-cv,19-qd

Bộ chuyển đổi được đo ở đây là HIỆN TRẠNG, chưa phải tool: `docio.read_pdf` (đường 2 thêm OCR qua
`app.ocr.service`, engine theo backend/.env) rồi ghi mỗi khối thành một đoạn bằng python-docx với mẫu mặc định. docio
chưa có hàm dựng docx mới (ADR-007 chỉ ghi ngược vào docx có sẵn), nên đây là cách gần nhất với "đang có gì".

Đo trên tệp docx GHI RA (đọc lại bằng python-docx), không đo trên khối trong bộ nhớ.

| Mức | Chỉ số |
|---|---|
| A chữ | CER (theo thứ tự), CER bỏ dấu, F1 theo từ không xét thứ tự. CER cao mà F1 cao: sai THỨ TỰ, không phải sai chữ |
| B cấu trúc | số đoạn so với số dòng và số khối của đáp án |
| C trang | khổ giấy đúng (so pt), có căn lề hay không (tỉ lệ đoạn có đặt alignment) |
| D kiểu chữ | đậm và nghiêng: recall và precision theo từ; font: tỉ lệ ký tự đúng họ font |
| NĐ30 | mỗi thành phần thể thức có trong đáp án trang: có nằm trong một đoạn RIÊNG không (không dính thành phần khác) |

Báo cáo: ../data/eval/reports/convert-<path>-<ngày>.md; docx ghi ra: ../data/eval/nd30-out/<path>/.
"""

import argparse
import io
import json
import re
import sys
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pymupdf

from app.ocr.eval import normalize, strip_accents

SRC_DIR = Path("../data/eval/nd30")
SCAN_DIR = Path("../data/eval/nd30-scan")
OUT_DIR = Path("../data/eval/nd30-out")
REPORT_DIR = Path("../data/eval/reports")

# Thành phần thể thức NĐ30/2020 nhận được bằng mẫu chữ (đủ cho đo; bước 4 mới nhận theo vị trí).
ND30 = {
    "quoc_hieu": re.compile(r"CỘNG H[OÒ][AÀ] XÃ HỘI CHỦ NGHĨA VIỆT NAM", re.I),
    "tieu_ngu": re.compile(r"Độc lập\s*[-–]\s*Tự do\s*[-–]\s*Hạnh phúc", re.I),
    "so_ky_hieu": re.compile(r"(^|\s)Số\s*:"),
    "ngay_thang": re.compile(r"ngày\s+\S+\s+tháng\s+\S+\s+năm\s+\d{4}"),
    "noi_nhan": re.compile(r"Nơi nhận\s*:"),
}


# ---------- khoảng cách sửa chuỗi: thuật toán bit song song Myers/Hyyrö, O(n·m/64) ----------

def levenshtein(a, b) -> int:
    """Levenshtein toàn cục. Dùng được cho chuỗi và danh sách từ. Văn bản 50 trang (~100 nghìn ký tự) chạy vài giây."""
    if len(a) < len(b):
        a, b = b, a
    m = len(b)
    if m == 0:
        return len(a)
    peq: dict = {}
    for i, c in enumerate(b):
        peq[c] = peq.get(c, 0) | (1 << i)
    full = (1 << m) - 1
    top = 1 << (m - 1)
    pv, mv, score = full, 0, m
    for c in a:
        eq = peq.get(c, 0)
        xv = eq | mv
        xh = ((((eq & pv) + pv) & full) ^ pv) | eq
        ph = (mv | ~(xh | pv)) & full
        mh = pv & xh
        if ph & top:
            score += 1
        elif mh & top:
            score -= 1
        ph = ((ph << 1) | 1) & full
        mh = (mh << 1) & full
        pv = (mh | ~(xv | ph)) & full
        mv = ph & xv
    return score


def cer(ref: str, hyp: str) -> float:
    ref, hyp = normalize(ref), normalize(hyp)
    return (levenshtein(ref, hyp) / len(ref)) if ref else float(bool(hyp))


def word_f1(ref: str, hyp: str) -> float:
    r, h = Counter(normalize(ref).split()), Counter(normalize(hyp).split())
    hit = sum((r & h).values())
    if not hit:
        return 0.0
    p, rc = hit / sum(h.values()), hit / sum(r.values())
    return 2 * p * rc / (p + rc)


# ---------- đáp án ----------

@dataclass
class Truth:
    text: str
    lines: int
    blocks: int
    bold_words: Counter
    italic_words: Counter
    font_chars: Counter  # họ font -> số ký tự
    page_pt: tuple[float, float]
    nd30: dict[str, str]  # thành phần -> dòng đáp án chứa nó


def _family(font: str) -> str:
    f = re.sub(r"[-,](Bold|Italic|BoldItalic|BoldMT|ItalicMT|BoldItalicMT|MT|PSMT|Regular).*$", "", font)
    f = re.sub(r"(PS)?MT$", "", f)
    return re.sub(r"[^a-z]", "", f.lower())


def load_truth(gt_dir: Path, pages: list[int]) -> Truth:
    texts, n_lines, n_blocks = [], 0, 0
    bold, italic, fonts = Counter(), Counter(), Counter()
    nd30: dict[str, str] = {}
    size = (0.0, 0.0)
    for p in pages:
        gt = json.loads((gt_dir / f"p{p:03d}.json").read_text("utf-8"))
        texts.append((gt_dir / f"p{p:03d}.txt").read_text("utf-8"))
        size = tuple(gt["page_size"])
        for b in gt["blocks"]:
            if b["type"] != "text":
                continue
            n_blocks += 1
            for ln in b["lines"]:
                n_lines += 1
                for name, rx in ND30.items():
                    if name not in nd30 and rx.search(ln["text"]):
                        nd30[name] = ln["text"]
                for s in ln["spans"]:
                    fonts[_family(s["font"])] += len(s["text"].strip())
                    if s["bold"]:
                        bold.update(normalize(s["text"]).split())
                    if s["italic"]:
                        italic.update(normalize(s["text"]).split())
    return Truth("\n\n".join(texts), n_lines, n_blocks, bold, italic, fonts, size, nd30)


# ---------- bộ chuyển đổi hiện trạng ----------

def blocks_to_docx(blocks) -> bytes:
    """Hiện trạng: mỗi khối một đoạn, heading -> Heading n, run giữ đậm/nghiêng; mẫu mặc định của python-docx."""
    import docx

    d = docx.Document()
    for b in blocks:
        if b.kind == "heading":
            d.add_heading(b.text, level=min(b.level or 1, 9))
            continue
        p = d.add_paragraph()
        for r in b.runs or []:
            run = p.add_run(r.text)
            run.bold, run.italic = r.bold or None, r.italic or None
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@dataclass
class Out:
    text: str
    paragraphs: list[str]  # đoạn và ô bảng theo THỨ TỰ trong tệp
    aligned: int
    bold_words: Counter
    italic_words: Counter
    font_chars: Counter
    page_pt: tuple[float, float]
    margins_mm: tuple[float, float, float, float]  # trên, dưới, trái, phải
    header_table: bool  # quốc hiệu nằm trong một hàng bảng có ô khác có chữ (phần đầu hai cột)
    tables: int
    text_boxes: int  # khung chữ đặt toạ độ (w:txbxContent): docx kiểu "giống hệt nhưng khó sửa"


def read_docx_out(data: bytes) -> Out:
    """Đọc docx ghi ra: đoạn và bảng theo đúng thứ tự trong thân văn bản (bảng lồng cũng đọc)."""
    import docx
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(io.BytesIO(data))
    default_font = d.styles["Normal"].font.name or ""
    paras: list[str] = []
    st = {"aligned": 0, "tables": 0, "header_table": False}
    bold, italic, fonts = Counter(), Counter(), Counter()

    def para(p: Paragraph) -> None:
        if not p.text.strip():
            return
        paras.append(p.text)
        st["aligned"] += p.alignment is not None
        for r in p.runs:
            font = r.font.name or p.style.font.name or default_font
            fonts[_family(font)] += len(r.text.strip())
            if r.bold or (r.bold is None and p.style.font.bold):
                bold.update(normalize(r.text).split())
            if r.italic or (r.italic is None and p.style.font.italic):
                italic.update(normalize(r.text).split())

    def container(el, parent) -> None:
        for child in el.iterchildren():
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "p":
                para(Paragraph(child, parent))
            elif tag == "tbl":
                st["tables"] += 1
                t = Table(child, parent)
                for row in t.rows:
                    texts, seen = [], set()
                    for c in row.cells:
                        if id(c._tc) in seen:  # ô gộp ngang được trả về nhiều lần
                            continue
                        seen.add(id(c._tc))
                        texts.append(c.text)
                        container(c._tc, c)
                    if any(ND30["quoc_hieu"].search(x) for x in texts) and sum(bool(x.strip()) for x in texts) >= 2:
                        st["header_table"] = True
            elif tag == "sdt":
                content = child.find(qn("w:sdtContent"))
                if content is not None:
                    container(content, parent)

    container(d.element.body, d)
    sec = d.sections[0]

    def mm(x) -> float:
        return round(x.mm, 1) if x is not None else -1.0

    n_tb = len(d.element.body.xpath(".//w:txbxContent"))
    return Out("\n\n".join(paras), paras, st["aligned"], bold, italic, fonts, (sec.page_width.pt, sec.page_height.pt),
               (mm(sec.top_margin), mm(sec.bottom_margin), mm(sec.left_margin), mm(sec.right_margin)),
               st["header_table"], st["tables"], n_tb)


# ---------- chấm ----------

@dataclass
class Row:
    name: str
    level: str
    pages: int
    seconds: float
    engine: str = ""
    m: dict = field(default_factory=dict)


def score(t: Truth, o: Out) -> dict:
    hit_bold = sum((t.bold_words & o.bold_words).values())
    hit_ital = sum((t.italic_words & o.italic_words).values())
    top_font = t.font_chars.most_common(1)[0][0] if t.font_chars else ""
    nd = {}
    for name, line in t.nd30.items():
        others = [rx for k, rx in ND30.items() if k != name]
        nd[name] = any(ND30[name].search(p) and not any(rx.search(p) for rx in others) for p in o.paragraphs)
    return {
        "cer": cer(t.text, o.text),
        "cer_khong_dau": cer(strip_accents(t.text), strip_accents(o.text)),
        "word_f1": word_f1(t.text, o.text),
        "doan": len(o.paragraphs),
        "dong_gt": t.lines,
        "khoi_gt": t.blocks,
        "kho_giay_dung": abs(o.page_pt[0] - t.page_pt[0]) < 3 and abs(o.page_pt[1] - t.page_pt[1]) < 3,
        "kho_giay": o.page_pt,
        "can_le": o.aligned / max(1, len(o.paragraphs)),
        "le_mm": o.margins_mm,
        "bang": o.tables,
        "khung_chu": o.text_boxes,
        "dau_2_cot": o.header_table if "quoc_hieu" in t.nd30 else None,
        "dam_recall": hit_bold / max(1, sum(t.bold_words.values())),
        "dam_precision": hit_bold / max(1, sum(o.bold_words.values())),
        "nghieng_recall": hit_ital / max(1, sum(t.italic_words.values())),
        "nghieng_precision": hit_ital / max(1, sum(o.italic_words.values())),
        "font_dung": o.font_chars.get(top_font, 0) / max(1, sum(o.font_chars.values())),
        "font_gt": top_font,
        "nd30": nd,
    }


def one_page_pdf(path: Path, page_no: int) -> bytes:
    src = pymupdf.open(path)
    out = pymupdf.open()
    out.insert_pdf(src, from_page=page_no - 1, to_page=page_no - 1)
    data = out.tobytes()
    src.close()
    out.close()
    return data


def pdf2docx_convert(pdf: Path) -> bytes:
    """E1: pdf2docx (MIT, dựng docx theo luật từ PyMuPDF). Chỉ dùng khi đo: chạy bằng `uv run --with pdf2docx`."""
    import logging
    import tempfile

    from pdf2docx import Converter

    logging.getLogger().setLevel(logging.WARNING)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.docx"
        cv = Converter(str(pdf))
        try:
            cv.convert(str(out))
        finally:
            cv.close()
        return out.read_bytes()


def run_path1(names: list[str], out_dir: Path, converter: str = "docio") -> list[Row]:
    from app.docio.pdf import read_pdf

    rows = []
    for name in names:
        pdf = SRC_DIR / f"{name}.pdf"
        n = pymupdf.open(pdf).page_count
        t0 = time.perf_counter()
        if converter == "pdf2docx":
            data = pdf2docx_convert(pdf)
        elif converter == "e2":
            from app.convert.docx_writer import convert_pdf

            data = convert_pdf(pdf.read_bytes())
        else:
            data = blocks_to_docx(read_pdf(pdf.read_bytes()).blocks)
        secs = time.perf_counter() - t0
        (out_dir / f"{name}.docx").write_bytes(data)
        t = load_truth(SCAN_DIR / name / "gt", list(range(1, n + 1)))
        rows.append(Row(name, "pdf", n, secs, converter, score(t, read_docx_out(data))))
        print(f"{name}: {n} trang, {secs:.1f}s, CER {rows[-1].m['cer']:.3f}", flush=True)
    return rows


def _ocr_fn(name: str, lv: str, page: int):
    """Hàm đọc chữ của vùng cho E4. `CONVERT_OCR=tesseract` dùng Tesseract thay model (chạy được khi không có server OCR,
    chữ kém hơn nên chỉ để SO SÁNH tương đối). `CONVERT_OCR_CACHE=<thư mục>` lưu chữ theo (văn bản, mức, trang, vùng) để
    thí nghiệm kiểu chữ chạy lại không phải gọi model."""
    import hashlib
    import os

    from app.convert import from_scan

    tess = os.environ.get("CONVERT_OCR") == "tesseract"

    def base(img):
        if not tess:
            return from_scan.vlm_text(img)
        from app.config import settings
        from app.ocr.engines.tesseract import _pytesseract

        return unicodedata.normalize("NFC", _pytesseract().image_to_string(img, lang=settings.ocr_lang))

    cache = os.environ.get("CONVERT_OCR_CACHE")
    if not cache:
        return base
    root = Path(cache) / ("tess" if tess else "vlm") / name / lv
    root.mkdir(parents=True, exist_ok=True)

    def fn(img):
        key = hashlib.sha1(img.convert("L").tobytes()).hexdigest()[:16]
        f = root / f"p{page:03d}-{key}.txt"
        if f.exists():
            return f.read_text("utf-8")
        text = base(img)
        f.write_text(text, "utf-8")
        return text

    return fn


def run_e4(names: list[str], levels: list[str], max_pages: int, out_dir: Path) -> list[Row]:
    """E4: ảnh đã khử nghiêng (from_scan deskew) + vùng PP-DocLayoutV3 (probe_layout) -> dạng trung gian -> bộ dựng E2."""
    from PIL import Image as PILImage

    from app.convert import docx_writer, from_scan, layout
    from app.ocr import eval_style

    rows = []
    for name in names:
        for lv in levels:
            pages, secs = [], 0.0
            n = 0
            for p in range(1, max_pages + 1):
                img_p = from_scan.E4_DIR / name / lv / f"p{p:03d}.png"
                lay_p = from_scan.LAYOUT_DIR / name / lv / f"p{p:03d}.json"
                if not (img_p.exists() and lay_p.exists()):
                    break
                meta = json.loads((from_scan.E4_DIR / name / lv / f"p{p:03d}.json").read_text())
                t0 = time.perf_counter()
                img = PILImage.open(img_p)
                pages.append(from_scan.read_page(img, json.loads(lay_p.read_text("utf-8"))["regions"], meta["dpi"], p - 1,
                                                 ocr=_ocr_fn(name, lv, p),
                                                 words=eval_style.tesseract_words(img, img_p.with_suffix(".tess.json"))))
                secs += time.perf_counter() - t0
                n += 1
            if not pages:
                continue
            t0 = time.perf_counter()
            data = docx_writer.write(layout.build(pages, scan=True))
            secs += time.perf_counter() - t0
            (out_dir / f"{name}-{lv}.docx").write_bytes(data)
            t = load_truth(SCAN_DIR / name / "gt", list(range(1, n + 1)))
            rows.append(Row(name, lv, n, secs, "layout+tesseract hộp+paddleocr_vl vùng", score(t, read_docx_out(data))))
            print(f"{name} {lv}: {n} trang, {secs:.0f}s, CER {rows[-1].m['cer']:.3f}, F1 {rows[-1].m['word_f1']:.3f}", flush=True)
    return rows


def run_path2(names: list[str], levels: list[str], max_pages: int, out_dir: Path) -> list[Row]:
    from app.docio.pdf import image_to_text_via, read_pdf
    from app.ocr.service import recognize

    used: list[str] = []

    def run(png: bytes) -> str:
        res = recognize(png, max_pages=1)
        used.append(res.engine)
        return "\n".join(p.text for p in res.pages)

    ocr = image_to_text_via(run)
    rows = []
    for name in names:
        for lv in levels:
            scan = SCAN_DIR / name / f"{lv}.pdf"
            n = min(max_pages, pymupdf.open(scan).page_count)
            blocks, secs = [], 0.0
            used.clear()
            for p in range(1, n + 1):
                t0 = time.perf_counter()
                blocks += read_pdf(one_page_pdf(scan, p), ocr=ocr).blocks
                secs += time.perf_counter() - t0
            data = blocks_to_docx(blocks)
            (out_dir / f"{name}-{lv}.docx").write_bytes(data)
            t = load_truth(SCAN_DIR / name / "gt", list(range(1, n + 1)))
            engine = ",".join(sorted(set(used)))
            rows.append(Row(name, lv, n, secs, engine, score(t, read_docx_out(data))))
            print(f"{name} {lv}: {n} trang, {secs:.0f}s, {engine}, CER {rows[-1].m['cer']:.3f}", flush=True)
    return rows


# ---------- báo cáo ----------

def _pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def render(rows: list[Row], title: str) -> str:
    out = [f"# {title}", "", f"Ngày đo: {date.today()}. Tạo bởi `python -m app.ocr.eval_convert`.", ""]
    out += ["| Văn bản | Mức | Trang | Giây | Engine | CER | CER bỏ dấu | F1 từ | Đoạn / dòng gt / khối gt | Khổ giấy | Lề mm (T/D/Tr/P) | Căn lề | Bảng / khung chữ | Đầu 2 cột | Đậm R/P | Nghiêng R/P | Font đúng |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        m = r.m
        out.append(
            f"| {r.name} | {r.level} | {r.pages} | {r.seconds:.0f} | {r.engine} | {m['cer']:.3f} | {m['cer_khong_dau']:.3f} | "
            f"{m['word_f1']:.3f} | {m['doan']} / {m['dong_gt']} / {m['khoi_gt']} | "
            f"{'đúng' if m['kho_giay_dung'] else 'sai %.0fx%.0f' % m['kho_giay']} | {'/'.join('%.0f' % x for x in m['le_mm'])} | "
            f"{_pct(m['can_le'])} | {m['bang']} / {m['khung_chu']} | "
            f"{'–' if m['dau_2_cot'] is None else ('✅' if m['dau_2_cot'] else '❌')} | "
            f"{_pct(m['dam_recall'])}/{_pct(m['dam_precision'])} | {_pct(m['nghieng_recall'])}/{_pct(m['nghieng_precision'])} | "
            f"{_pct(m['font_dung'])} ({m['font_gt']}) |")

    out += ["", "## Tổng theo mức", "",
            "| Mức | Số văn bản | CER trung bình | CER bỏ dấu | F1 từ | Đậm recall | Đậm precision | Nghiêng recall | Nghiêng precision | Font đúng | Khổ đúng | Đầu 2 cột thành bảng | Thành phần NĐ30 tách riêng |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for lv in dict.fromkeys(r.level for r in rows):
        rs = [r for r in rows if r.level == lv]
        avg = lambda k: sum(r.m[k] for r in rs) / len(rs)  # noqa: E731
        nd = [v for r in rs for v in r.m["nd30"].values()]
        hd = [r.m["dau_2_cot"] for r in rs if r.m["dau_2_cot"] is not None]
        out.append(f"| {lv} | {len(rs)} | {avg('cer'):.3f} | {avg('cer_khong_dau'):.3f} | {avg('word_f1'):.3f} | "
                   f"{_pct(avg('dam_recall'))} | {_pct(avg('dam_precision'))} | {_pct(avg('nghieng_recall'))} | "
                   f"{_pct(avg('nghieng_precision'))} | {_pct(avg('font_dung'))} | {sum(r.m['kho_giay_dung'] for r in rs)}/{len(rs)} | "
                   f"{sum(hd)}/{len(hd)} | {sum(nd)}/{len(nd)} |")

    out += ["", "## Thành phần NĐ30: có nằm trong đoạn riêng không", "",
            "| Văn bản | Mức | " + " | ".join(ND30) + " |", "|---|---|" + "---|" * len(ND30)]
    for r in rows:
        cells = ["–" if k not in r.m["nd30"] else ("✅" if r.m["nd30"][k] else "❌") for k in ND30]
        out.append(f"| {r.name} | {r.level} | " + " | ".join(cells) + " |")
    out += ["", "`–`: đáp án của các trang đã đo không có thành phần này."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--path", choices=["1", "2"], required=True)
    ap.add_argument("--levels", default="sach,vua,xau")
    ap.add_argument("--pages", type=int, default=1, help="đường 2: số trang đầu mỗi văn bản")
    ap.add_argument("--only", default="", help="tên văn bản, cách nhau bằng dấu phẩy (vd 03-cv,19-qd)")
    ap.add_argument("--tag", default="", help="hậu tố tên báo cáo")
    ap.add_argument("--converter", choices=["docio", "pdf2docx", "e2", "e4"], default="docio", help="đường 1: bộ chuyển đổi")
    args = ap.parse_args(argv)

    names = sorted(p.stem for p in SRC_DIR.glob("*.pdf") if (SCAN_DIR / p.stem / "gt").is_dir())
    if args.only:
        names = [n for n in names if n in set(args.only.split(","))]
    out_dir = OUT_DIR / (f"path{args.path}" + (f"-{args.converter}" if args.path == "1" or args.converter == "e4" else ""))
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.path == "1":
        rows = run_path1(names, out_dir, args.converter)
        title = {"pdf2docx": "E1 đường 1: PDF có lớp chữ → docx bằng pdf2docx",
                 "e2": "E2 đường 1: PDF có lớp chữ → docx bằng bộ dựng app.convert"}.get(
            args.converter, "Điểm mốc đường 1: PDF có lớp chữ → docx (read_pdf + ghi mỗi khối một đoạn)")
    else:
        levels = [x for x in args.levels.split(",") if x]
        rows = (run_e4 if args.converter == "e4" else run_path2)(names, levels, args.pages, out_dir)
        title = (f"E4 đường 2: scan giả → khử nghiêng + PP-DocLayoutV3 + OCR từng vùng → bộ dựng ({args.pages} trang đầu)"
                 if args.converter == "e4" else
                 f"Điểm mốc đường 2: scan giả → OCR hiện có → docx ({args.pages} trang đầu mỗi văn bản)")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    tag = args.tag or (args.converter if args.converter != "docio" else "")
    report = REPORT_DIR / f"convert-path{args.path}-{date.today()}{('-' + tag) if tag else ''}.md"
    report.write_text(render(rows, title), "utf-8")
    print(f"\nBáo cáo: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
