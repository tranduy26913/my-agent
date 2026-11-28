"""Chấm việc đọc ĐẬM/NGHIÊNG từ ảnh (docs/18 mục 13), không cần OCR bằng model.

    python -m app.ocr.eval_style                                 # 14 văn bản x 3 mức, trang 1
    python -m app.ocr.eval_style --levels xau --bold 1.2         # thử ngưỡng

Mỗi từ Tesseract trên ảnh đã khử nghiêng được ghép với từ của PDF gốc (tâm từ Tesseract nằm trong hộp từ gốc), lấy
nhãn đậm/nghiêng của PDF làm đáp án. Chạy đúng đường của `from_scan` (vùng PP-DocLayoutV3 -> dòng -> mốc trang ->
`line_flags`), chỉ thay chữ OCR bằng chữ Tesseract (cùng từ nên căn 1-1).

Chạy xong ghi báo cáo vào data/eval/reports/style-<ngày>.md.
"""

import argparse
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

from app.convert import from_scan, ink_style

SRC_DIR = Path("../data/eval/nd30")
REPORT_DIR = Path("../data/eval/reports")
GAP = 0.18  # cùng ngưỡng với fakescan


def gt_words(page: pymupdf.Page) -> list[tuple[tuple[float, float, float, float], bool, bool, float, str]]:
    """Từ của trang PDF: (hộp pt, đậm, nghiêng, cỡ, chữ). Tách từ ở khoảng trắng và ở khe rộng giữa hai ký tự."""
    out = []
    for b in page.get_text("rawdict", sort=False)["blocks"]:
        if b["type"] != 0:
            continue
        for ln in b["lines"]:
            for sp in ln["spans"]:
                flags, low = sp.get("flags", 0), sp.get("font", "").lower()
                bold = bool(flags & 16) or "bold" in low
                ital = bool(flags & 2) or "italic" in low or "oblique" in low
                cur: list = []
                prev = None

                def flush() -> None:
                    if cur:
                        out.append(((min(c["bbox"][0] for c in cur), min(c["bbox"][1] for c in cur),
                                     max(c["bbox"][2] for c in cur), max(c["bbox"][3] for c in cur)),
                                    bold, ital, sp["size"], "".join(c["c"] for c in cur)))

                for ch in sp["chars"]:
                    gap = prev is not None and ch["bbox"][0] - prev["bbox"][2] > GAP * sp["size"]
                    if not ch["c"].strip() or gap:
                        flush()
                        cur = []
                    if ch["c"].strip():
                        cur.append(ch)
                    prev = ch
                flush()
    return out


def tesseract_words(img: Image.Image, cache: Path) -> list:
    if cache.exists():
        return [(tuple(b), t, tuple(k)) for b, t, k in json.loads(cache.read_text("utf-8"))]
    words = from_scan.word_boxes(img)
    cache.write_text(json.dumps(words, ensure_ascii=False), "utf-8")
    return words


def eval_page(doc: str, lv: str) -> list[dict] | None:
    pdf = SRC_DIR / f"{doc}.pdf"
    d = from_scan.E4_DIR / doc / lv
    png, lay = d / "p001.png", from_scan.LAYOUT_DIR / doc / lv / "p001.json"
    if not (png.exists() and lay.exists() and pdf.exists()):
        return None
    img = Image.open(png)
    dpi = json.loads((d / "p001.json").read_text())["dpi"]
    words = tesseract_words(img, d / "p001.tess.json")
    regs, plans = from_scan.plan_page(img, json.loads(lay.read_text("utf-8"))["regions"], dpi, words)
    gray = np.asarray(img.convert("L"))
    inks, cal = from_scan._word_inks(gray, plans, dpi)
    truth = gt_words(pymupdf.open(pdf)[0])
    s = dpi / 72
    rows = []
    for pl in plans:
        size_px = pl.size * dpi / 72
        for _, text, ws in pl.boxes:
            flags = from_scan._styles_for_line(text, ws, inks, size_px, cal)
            for w, (b, i) in zip(ws, flags):
                cx, cy = (w[0][0] + w[0][2]) / 2, (w[0][1] + w[0][3]) / 2
                hit = [t for t in truth if t[0][0] * s <= cx <= t[0][2] * s and t[0][1] * s <= cy <= t[0][3] * s]
                if not hit:
                    continue
                t = min(hit, key=lambda t: (t[0][2] - t[0][0]) * (t[0][3] - t[0][1]))
                n = sum(c.isalnum() for c in w[1])
                if n:
                    rows.append({"doc": doc, "lv": lv, "n": n, "gb": t[1], "gi": t[2], "pb": b, "pi": i, "size": t[3]})
    return rows


def prf(rows: list[dict], g: str, p: str, weight: bool) -> tuple[float, float, float]:
    w = (lambda r: r["n"]) if weight else (lambda r: 1)
    tp = sum(w(r) for r in rows if r[g] and r[p])
    fn = sum(w(r) for r in rows if r[g] and not r[p])
    fp = sum(w(r) for r in rows if not r[g] and r[p])
    rec, pre = tp / max(1, tp + fn), tp / max(1, tp + fp)
    return rec, pre, 2 * rec * pre / max(1e-9, rec + pre)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--levels", default="sach,vua,xau")
    ap.add_argument("--only", default="")
    ap.add_argument("--bold", type=float, help="ngưỡng đậm (mặc định theo ink_style)")
    ap.add_argument("--shear", type=float)
    ap.add_argument("--gain", type=float)
    ap.add_argument("--tag", default="")
    args = ap.parse_args(argv)
    if args.bold is not None:
        ink_style.BOLD_THRESHOLD = args.bold
    if args.shear is not None:
        ink_style.ITALIC_SHEAR = args.shear
    if args.gain is not None:
        ink_style.ITALIC_GAIN = args.gain

    docs = sorted(p.name for p in from_scan.E4_DIR.iterdir() if p.is_dir())
    if args.only:
        docs = [d for d in docs if d in set(args.only.split(","))]
    all_rows: list[dict] = []
    for doc in docs:
        for lv in args.levels.split(","):
            rows = eval_page(doc, lv)
            if rows:
                all_rows += rows
                print(f"{doc} {lv}: {len(rows)} từ", flush=True)

    out = ["# Đọc đậm/nghiêng từ ảnh: chấm theo từ (trang 1)", "",
           f"Ngày đo: {date.today()}. Tạo bởi `python -m app.ocr.eval_style`. Ngưỡng: đậm {ink_style.BOLD_THRESHOLD}, "
           f"góc cắt {ink_style.ITALIC_SHEAR}, độ nét {ink_style.ITALIC_GAIN}.", "",
           "Từ: từ Tesseract ghép được với một từ của PDF gốc. Theo ký tự: mỗi từ tính bằng số chữ của nó.", "",
           "| Mức | Số từ | % từ đậm (đáp án) | Đậm recall | Đậm precision | Đậm F1 | % từ nghiêng | Nghiêng recall | Nghiêng precision | Nghiêng F1 |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for weight, label in ((False, "từ"), (True, "ký tự")):
        for lv in [*args.levels.split(","), "tất cả"]:
            rs = all_rows if lv == "tất cả" else [r for r in all_rows if r["lv"] == lv]
            if not rs:
                continue
            br, bp, bf = prf(rs, "gb", "pb", weight)
            ir, ip, i_f = prf(rs, "gi", "pi", weight)
            out.append(f"| {lv} ({label}) | {len(rs)} | {sum(r['gb'] for r in rs) / len(rs):.0%} | {br:.1%} | {bp:.1%} | {bf:.3f} | "
                       f"{sum(r['gi'] for r in rs) / len(rs):.0%} | {ir:.1%} | {ip:.1%} | {i_f:.3f} |")

    out += ["", "## Theo văn bản (tính theo ký tự, mọi mức)", "",
            "| Văn bản | Số từ | % đậm | Đậm R / P | % nghiêng | Nghiêng R / P |", "|---|---|---|---|---|---|"]
    by = defaultdict(list)
    for r in all_rows:
        by[r["doc"]].append(r)
    for doc, rs in sorted(by.items()):
        br, bp, _ = prf(rs, "gb", "pb", True)
        ir, ip, _ = prf(rs, "gi", "pi", True)
        out.append(f"| {doc} | {len(rs)} | {sum(r['gb'] for r in rs) / len(rs):.0%} | {br:.0%} / {bp:.0%} | "
                   f"{sum(r['gi'] for r in rs) / len(rs):.0%} | {ir:.0%} / {ip:.0%} |")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    rp = REPORT_DIR / f"style-{date.today()}{('-' + args.tag) if args.tag else ''}.md"
    rp.write_text("\n".join(out) + "\n", "utf-8")
    print("\n".join(out[:16]))
    print(f"\nBáo cáo: {rp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
