"""Đo bố cục KHÔNG vòng vo (docs/18 mục 11.3): so PDF gốc với PDF do Microsoft Word dựng lại từ docx ghi ra.

    powershell -File app/convert/render_word.ps1 -Dir ..\\data\\eval\\nd30-out\\path1-e2     # docx -> pdf bằng Word
    python -m app.ocr.eval_render --dirs path1-docio,path1-pdf2docx,path1-e2

Không dùng luật của bộ dựng để chấm bộ dựng: chỉ so CHỮ và TOẠ ĐỘ mà Word thực sự đặt ra.

| Chỉ số | Ý nghĩa |
|---|---|
| Dòng giữ nguyên | % dòng gốc (>= 5 ký tự) có một dòng y hệt chữ trong bản Word: ngắt dòng, cỡ chữ, lề, thụt đều phải đúng |
| Lệch ngang (mm) | với dòng giữ nguyên mà chữ chỉ xuất hiện MỘT lần ở cả hai bên: |x0 gốc - x0 Word|, trung vị và p90. Đo căn lề, thụt dòng, cột |
| Phần đầu lệch (mm) | như trên nhưng chỉ các dòng của trang 1 nằm trên dòng "Kính gửi"/tên loại: đo bảng hai cột |
| Số trang | bằng nhau hay không |
"""

import argparse
import difflib
import statistics
import sys
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path

import pymupdf

SRC_DIR = Path("../data/eval/nd30")
OUT_DIR = Path("../data/eval/nd30-out")
REPORT_DIR = Path("../data/eval/reports")
GAP_SPACE = 0.18
MM = 25.4 / 72


def _norm(t: str) -> str:
    return " ".join(unicodedata.normalize("NFC", t.replace(" ", " ")).split())


def page_lines(path: Path) -> tuple[int, list[tuple[int, str, float, float]]]:
    """(số trang, [(trang, chữ, x0, y0)]) với dấu cách chèn theo khe như bộ dựng và đáp án."""
    doc = pymupdf.open(path)
    out = []
    for pno, page in enumerate(doc):
        for b in page.get_text("rawdict")["blocks"]:
            if b["type"] != 0:
                continue
            for ln in b["lines"]:
                chars, prev = [], None
                for sp in ln["spans"]:
                    for ch in sp["chars"]:
                        if (prev is not None and ch["c"].strip() and prev["c"].strip()
                                and ch["bbox"][0] - prev["bbox"][2] > GAP_SPACE * sp["size"]):
                            chars.append(" ")
                        chars.append(ch["c"])
                        prev = ch
                text = _norm("".join(chars))
                vis = [ch for sp in ln["spans"] for ch in sp["chars"] if ch["c"].strip()]
                if text and vis:
                    out.append((pno, text, vis[0]["bbox"][0], ln["bbox"][1]))
    n = doc.page_count
    doc.close()
    return n, out


def compare(orig: Path, rend: Path) -> dict:
    n_o, lo = page_lines(orig)
    n_r, lr = page_lines(rend)
    lo = [l for l in lo if len(l[1]) >= 5 and not l[1].isdigit()]
    lr = [l for l in lr if len(l[1]) >= 5 and not l[1].isdigit()]
    co, cr = Counter(l[1] for l in lo), Counter(l[1] for l in lr)
    kept = sum((co & cr).values())
    uniq = {t for t in co if co[t] == 1 and cr.get(t) == 1}
    pos_r = {l[1]: l for l in lr if l[1] in uniq}
    dx = [abs(l[2] - pos_r[l[1]][2]) * MM for l in lo if l[1] in uniq]
    # phần đầu: trang 1, phía trên dòng thân đầu tiên (Kính gửi / tên loại / "Căn cứ") - lấy 1/3 trên của trang 1
    head = [l for l in lo if l[0] == 0 and l[3] < 260 and l[1] in uniq]
    hdx = [abs(l[2] - pos_r[l[1]][2]) * MM for l in head]
    return {
        "pages": (n_o, n_r),
        "kept": kept / max(1, len(lo)),
        "dx_med": statistics.median(dx) if dx else None,
        "dx_p90": sorted(dx)[int(0.9 * (len(dx) - 1))] if dx else None,
        "head_dx": statistics.median(hdx) if hdx else None,
        "head_n": (len(hdx), sum(1 for l in lo if l[0] == 0 and l[3] < 260)),
    }


def compare_scan(orig: Path, rend: Path, page: int = 0, min_ratio: float = 0.9) -> dict:
    """Đường 2: chữ do OCR đọc nên có lỗi -> dòng "giữ nguyên" khi giống >= 90% (difflib) một dòng của bản Word.
    Chỉ so TRANG `page` của bản gốc (bản scan giả mới đo trang 1)."""
    _, lo = page_lines(orig)
    _, lr = page_lines(rend)
    lo = [l for l in lo if l[0] == page and len(l[1]) >= 5 and not l[1].isdigit()]
    lr = [l for l in lr if len(l[1]) >= 5 and not l[1].isdigit()]
    used: set[int] = set()
    dx, hdx, kept = [], [], 0
    for l in lo:
        best, best_r = None, 0.0
        for j, r in enumerate(lr):
            if j in used or abs(len(r[1]) - len(l[1])) > 0.2 * len(l[1]) + 2:
                continue
            ratio = difflib.SequenceMatcher(None, l[1], r[1]).ratio()
            if ratio > best_r:
                best, best_r = j, ratio
        if best is not None and best_r >= min_ratio:
            used.add(best)
            kept += 1
            d = abs(l[2] - lr[best][2]) * MM
            dx.append(d)
            if l[3] < 260:
                hdx.append(d)
    return {
        "pages": (1, None),
        "kept": kept / max(1, len(lo)),
        "dx_med": statistics.median(dx) if dx else None,
        "dx_p90": sorted(dx)[int(0.9 * (len(dx) - 1))] if dx else None,
        "head_dx": statistics.median(hdx) if hdx else None,
    }


def main_scan(dirs: list[str], levels: list[str]) -> int:
    names = sorted(p.stem for p in SRC_DIR.glob("*.pdf"))

    def f(x, nd=1):
        return "–" if x is None else f"{x:.{nd}f}"

    out = [f"# Bố cục bản scan (trang 1) đo bằng bản Word dựng lại ({date.today()})", "",
           "`python -m app.ocr.eval_render --scan`. Dòng giữ nguyên: giống >= 90% một dòng của bản Word (chữ OCR có lỗi).", "",
           "| Văn bản | Mức | " + " | ".join(f"{d}: giữ dòng / lệch ngang TV mm" for d in dirs) + " |",
           "|---|---|" + "---|" * len(dirs)]
    agg: dict = {(d, lv): [] for d in dirs for lv in levels}
    for n in names:
        for lv in levels:
            cells = []
            for d in dirs:
                rend = OUT_DIR / d / f"{n}-{lv}.pdf"
                if not rend.exists():
                    cells.append("–")
                    continue
                m = compare_scan(SRC_DIR / f"{n}.pdf", rend)
                agg[(d, lv)].append(m)
                cells.append(f"{m['kept'] * 100:.0f}% / {f(m['dx_med'])}")
            out.append(f"| {n} | {lv} | " + " | ".join(cells) + " |")
    out += ["", "## Tổng", "", "| Bộ chuyển | Mức | Trang | Dòng giữ nguyên TB | Lệch ngang TV (mm) | Phần đầu lệch TV (mm) |",
            "|---|---|---|---|---|---|"]
    for (d, lv), ms in agg.items():
        if not ms:
            continue
        dxs = [m["dx_med"] for m in ms if m["dx_med"] is not None]
        hds = [m["head_dx"] for m in ms if m["head_dx"] is not None]
        out.append(f"| {d} | {lv} | {len(ms)} | {sum(m['kept'] for m in ms) / len(ms) * 100:.0f}% | "
                   f"{f(statistics.median(dxs) if dxs else None)} | {f(statistics.median(hds) if hds else None)} |")
    text = "\n".join(out) + "\n"
    (REPORT_DIR / f"render-scan-{date.today()}.md").write_text(text, "utf-8")
    print(text)
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", default="")
    ap.add_argument("--scan", action="store_true", help="đường 2: so trang 1 bản gốc với <văn bản>-<mức>.pdf")
    ap.add_argument("--levels", default="sach,vua,xau")
    args = ap.parse_args()
    if args.scan:
        return main_scan([d for d in (args.dirs or "path2,path2-e4").split(",") if d], args.levels.split(","))
    args.dirs = args.dirs or "path1-docio,path1-pdf2docx,path1-e2"
    dirs = [d for d in args.dirs.split(",") if d]
    names = sorted(p.stem for p in SRC_DIR.glob("*.pdf"))

    def f(x, nd=1):
        return "–" if x is None else f"{x:.{nd}f}"

    out = [f"# Bố cục đo bằng bản Word dựng lại ({date.today()})", "",
           "`python -m app.ocr.eval_render`. Bản Word: `app/convert/render_word.ps1` (Word 2007, COM).", "",
           "| Văn bản | Bộ chuyển | Trang gốc/Word | Dòng giữ nguyên | Lệch ngang TV/p90 (mm) | Phần đầu lệch TV (mm) |",
           "|---|---|---|---|---|---|"]
    agg = {d: [] for d in dirs}
    for n in names:
        for d in dirs:
            rend = OUT_DIR / d / f"{n}.pdf"
            if not rend.exists():
                out.append(f"| {n} | {d} | chưa có bản Word | | | |")
                continue
            m = compare(SRC_DIR / f"{n}.pdf", rend)
            agg[d].append(m)
            out.append(f"| {n} | {d} | {m['pages'][0]}/{m['pages'][1]} | {m['kept'] * 100:.0f}% | "
                       f"{f(m['dx_med'])}/{f(m['dx_p90'])} | {f(m['head_dx'])} |")
    out += ["", "## Tổng", "", "| Bộ chuyển | Văn bản | Số trang khớp | Dòng giữ nguyên TB | Lệch ngang TV (mm) | Phần đầu lệch TV (mm) |",
            "|---|---|---|---|---|---|"]
    for d, ms in agg.items():
        if not ms:
            continue
        dxs = [m["dx_med"] for m in ms if m["dx_med"] is not None]
        hds = [m["head_dx"] for m in ms if m["head_dx"] is not None]
        out.append(f"| {d} | {len(ms)} | {sum(m['pages'][0] == m['pages'][1] for m in ms)}/{len(ms)} | "
                   f"{sum(m['kept'] for m in ms) / len(ms) * 100:.0f}% | "
                   f"{f(statistics.median(dxs) if dxs else None)} | {f(statistics.median(hds) if hds else None)} |")
    text = "\n".join(out) + "\n"
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / f"render-{date.today()}.md").write_text(text, "utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
