"""Chấm E3 (docs/18 mục 11.3): vùng + thứ tự đọc của PP-DocLayoutV3 so với đáp án lấy từ lớp chữ PDF.

    python -m app.ocr.eval_layout          # đọc ../data/eval/nd30-layout (do ocr-engine/probe_layout.py ghi ra)

Đáp án chỉ có DÒNG chữ và hộp của chúng (không có nhãn vùng), nên chấm những gì đo được mà không tự chấm bài mình:

| Chỉ số | Cách tính |
|---|---|
| Phủ dòng | % dòng đáp án có TÂM nằm trong một vùng chữ (không tính image/seal/chart) -> vùng không bỏ sót chữ |
| Dòng nằm ở nhiều vùng | % dòng có tâm thuộc từ 2 vùng chữ trở lên -> vùng chồng nhau, đọc sẽ lặp chữ |
| Tách cột phần đầu | trang có cả quốc hiệu và số ký hiệu: hai dòng đó ở HAI vùng khác nhau; trang có cả số ký hiệu và địa danh-ngày: cũng khác vùng. Đây là điều kiện để dựng bảng hai cột |
| Thứ tự | quốc hiệu đứng trước tiêu ngữ; tiêu ngữ trước địa danh-ngày (cặp nào có trong trang mới chấm) |
| Ô chữ ký số, con dấu | nhãn của vùng chứa dòng "Người ký:" (để biết có tách được ô ký số ra khỏi thể thức không) |
"""

import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from app.ocr.eval_convert import ND30
from app.ocr.fakescan import to_image_box

SCAN_DIR = Path("../data/eval/nd30-scan")
LAYOUT_DIR = Path("../data/eval/nd30-layout")
REPORT_DIR = Path("../data/eval/reports")
NON_TEXT = {"image", "seal", "chart"}


def _inside(pt, box) -> bool:
    return box[0] <= pt[0] <= box[2] and box[1] <= pt[1] <= box[3]


def score_page(gt: dict, meta: dict, lay: dict) -> dict:
    regions = [r for r in lay["regions"] if r["label"] not in NON_TEXT]
    lines = []
    for b in gt["blocks"]:
        if b["type"] != "text":
            continue
        for ln in b["lines"]:
            x0, y0, x1, y1 = to_image_box(ln["bbox"], meta)
            lines.append((ln["text"], ((x0 + x1) / 2, (y0 + y1) / 2)))

    def owners(c) -> list[int]:
        return [r["order"] for r in regions if _inside(c, r["box"])]

    owner = {i: owners(c) for i, (_, c) in enumerate(lines)}
    covered = sum(bool(v) for v in owner.values())
    multi = sum(len(v) > 1 for v in owner.values())

    def find(name: str) -> int | None:
        for i, (t, _) in enumerate(lines):
            if ND30[name].search(t):
                return i
        return None

    idx = {k: find(k) for k in ND30}
    first = {k: (owner[i][0] if i is not None and owner[i] else None) for k, i in idx.items()}

    checks = {}
    for a, b in (("quoc_hieu", "so_ky_hieu"), ("so_ky_hieu", "ngay_thang")):
        if idx[a] is not None and idx[b] is not None:
            checks[f"tach_{a}_{b}"] = first[a] is not None and first[b] is not None and first[a] != first[b]
    for a, b in (("quoc_hieu", "tieu_ngu"), ("tieu_ngu", "ngay_thang")):
        if idx[a] is not None and idx[b] is not None:
            checks[f"thu_tu_{a}_{b}"] = first[a] is not None and first[b] is not None and first[a] <= first[b]

    sig = next((i for i, (t, _) in enumerate(lines) if t.startswith("Người ký")), None)
    sig_label = None
    if sig is not None:
        c = lines[sig][1]
        hit = [r for r in lay["regions"] if _inside(c, r["box"])]
        sig_label = hit[0]["label"] if hit else "(không vùng)"
    return {
        "lines": len(lines),
        "phu": covered / max(1, len(lines)),
        "nhieu_vung": multi / max(1, len(lines)),
        "checks": checks,
        "sig_label": sig_label,
        "labels": Counter(r["label"] for r in lay["regions"]),
        "ms": lay["ms"],
        "n": len(lay["regions"]),
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rows = []
    for jf in sorted(LAYOUT_DIR.glob("*/*/p*.json")):
        doc, lv, page = jf.parent.parent.name, jf.parent.name, jf.stem
        gt = json.loads((SCAN_DIR / doc / "gt" / f"{page}.json").read_text("utf-8"))
        meta = json.loads((SCAN_DIR / doc / lv / f"{page}.meta.json").read_text("utf-8"))
        rows.append((doc, lv, page, meta["angle_deg"], score_page(gt, meta, json.loads(jf.read_text("utf-8")))))

    out = [f"# E3: PP-DocLayoutV3 trên scan giả (trang 1)", "",
           f"Ngày đo: {date.today()}. `python -m app.ocr.eval_layout`; vùng do `ocr-engine/probe_layout.py` (CPU, 4 lõi).", "",
           "| Văn bản | Mức | Nghiêng | Vùng | ms | Phủ dòng | Dòng ở >1 vùng | Tách cột đầu | Thứ tự | Vùng của ô ký số |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for doc, lv, page, ang, m in rows:
        tach = [v for k, v in m["checks"].items() if k.startswith("tach")]
        tt = [v for k, v in m["checks"].items() if k.startswith("thu_tu")]
        out.append(f"| {doc} | {lv} | {ang:+.1f}° | {m['n']} | {m['ms']} | {m['phu'] * 100:.0f}% | "
                   f"{m['nhieu_vung'] * 100:.0f}% | {sum(tach)}/{len(tach)} | {sum(tt)}/{len(tt)} | {m['sig_label'] or '–'} |")

    out += ["", "## Tổng theo mức", "", "| Mức | Trang | Phủ dòng TB | Dòng ở >1 vùng TB | Tách cột đầu | Thứ tự đúng | ms TB |",
            "|---|---|---|---|---|---|---|"]
    for lv in ("sach", "vua", "xau"):
        rs = [m for _, l, _, _, m in rows if l == lv]
        if not rs:
            continue
        tach = [v for m in rs for k, v in m["checks"].items() if k.startswith("tach")]
        tt = [v for m in rs for k, v in m["checks"].items() if k.startswith("thu_tu")]
        out.append(f"| {lv} | {len(rs)} | {sum(m['phu'] for m in rs) / len(rs) * 100:.1f}% | "
                   f"{sum(m['nhieu_vung'] for m in rs) / len(rs) * 100:.1f}% | {sum(tach)}/{len(tach)} | {sum(tt)}/{len(tt)} | "
                   f"{sum(m['ms'] for m in rs) / len(rs):.0f} |")
    labels = sum((m["labels"] for *_, m in rows), Counter())
    out += ["", "Nhãn vùng gặp (mọi trang): " + ", ".join(f"{k} {v}" for k, v in labels.most_common())]
    text = "\n".join(out) + "\n"
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    rp = REPORT_DIR / f"layout-e3-{date.today()}.md"
    rp.write_text(text, "utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
