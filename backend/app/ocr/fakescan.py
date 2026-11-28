"""Tạo bản scan GIẢ từ PDF có lớp chữ, kèm đáp án lấy từ chính lớp chữ đó (docs/18 mục 7).

    python -m app.ocr.fakescan                                   # mọi PDF trong ../data/eval/nd30, mọi mức
    python -m app.ocr.fakescan --levels sach --pages 2           # chỉ mức "sach", 2 trang đầu mỗi tệp
    python -m app.ocr.fakescan --src ../data/eval/nd30 --out ../data/eval/nd30-scan --seed 7

Đầu ra, mỗi tệp gốc một thư mục <out>/<tên tệp>/:
    <mức>.pdf          PDF chỉ có ảnh (không có lớp chữ): đầu vào đường 2 dạng PDF scan
    <mức>/p001.jpg     ảnh từng trang: đầu vào đường 2 dạng ảnh
    gt/p001.json       ĐÁP ÁN của trang, toạ độ tính bằng pt của PDF (gốc trên-trái, chưa xoay): khối, dòng,
                       span (chữ, cỡ, đậm, nghiêng), ảnh. Đổi sang px của một ảnh: to_image_box()
    gt/p001.txt        chữ thuần của trang theo thứ tự khối của PDF (đáp án mức A, đo CER)
    <mức>/p001.meta.json  dpi, góc xoay và các thông số làm giả của ảnh đó
    manifest.json      danh sách trang và tham số

Đáp án bố cục (gt/*.json) lấy từ PDF, nên thứ tự khối là thứ tự trong tệp PDF, KHÔNG phải lúc nào cũng là
thứ tự đọc của người (bảng hai cột phần đầu thể thức có thể ra trái rồi phải). Đây là giới hạn của bộ đo, ghi
vào báo cáo khi so thứ tự đọc.

Lỗi giả KHÔNG thay được scan thật: không có giấy cong, bóng tay, mực nhoè, dấu đỏ in đè lên chữ.

Chạy tất định: cùng --seed thì ra cùng ảnh (mỗi trang có hạt giống riêng từ tên tệp, số trang, mức).
"""

import argparse
import hashlib
import io
import json
import math
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image, ImageFilter

SRC_DIR = Path("../data/eval/nd30")
OUT_DIR = Path("../data/eval/nd30-scan")


@dataclass(frozen=True)
class Level:
    """Một mức làm giả. Mỗi khoảng (lo, hi) được bốc ngẫu nhiên theo trang."""

    name: str
    dpi: int
    angle: tuple[float, float]  # độ nghiêng tuyệt đối, dấu ngẫu nhiên
    contrast: tuple[float, float]  # 1 = giữ nguyên; < 1 là mực nhạt, nền xám
    paper: tuple[int, int]  # độ sáng nền giấy (255 = trắng)
    noise: tuple[float, float]  # độ lệch chuẩn nhiễu Gauss (0..255)
    blur: tuple[float, float]  # bán kính làm mờ (px ở dpi của mức)
    shade: tuple[float, float]  # độ tối thêm ở một mép (0 = không), giả máy scan đèn không đều
    specks: tuple[int, int]  # số đốm bẩn trên trang
    jpeg: tuple[int, int]  # chất lượng JPEG


LEVELS = {
    # Máy scan văn phòng chỉnh tốt: thẳng gần như tuyệt đối, sạch.
    "sach": Level("sach", 300, (0.0, 0.6), (0.92, 1.0), (245, 252), (1, 3), (0.0, 0.4), (0.0, 0.03), (0, 20), (75, 85)),
    # Scan nhanh, máy cũ, tệp nén nhỏ để gửi email: lệch rõ, mực nhạt, mép tối.
    "vua": Level("vua", 200, (0.8, 2.0), (0.75, 0.88), (225, 240), (6, 11), (0.5, 0.9), (0.05, 0.12), (40, 120), (60, 72)),
    # Bản photo nhiều đời rồi scan: nghiêng nhiều, nhoè, nhiễu dày.
    "xau": Level("xau", 150, (2.0, 3.5), (0.6, 0.75), (205, 225), (12, 18), (0.9, 1.4), (0.12, 0.22), (150, 400), (45, 58)),
}


def _rng(seed: int, *parts: str) -> np.random.Generator:
    h = hashlib.sha256("|".join([str(seed), *parts]).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def _clean(text: str) -> str:
    # Giống read_pdf (ADR-007): U+00A0 thành dấu cách, chuẩn hoá NFC.
    return unicodedata.normalize("NFC", text.replace(" ", " "))


def _span_style(span: dict) -> dict:
    font = span.get("font", "")
    flags = span.get("flags", 0)
    low = font.lower()
    return {
        "size": round(span.get("size", 0.0), 1),
        "bold": bool(flags & 16) or "bold" in low,
        "italic": bool(flags & 2) or "italic" in low or "oblique" in low,
        "font": font,
    }


GAP_SPACE = 0.18  # cùng ngưỡng app/convert/from_pdf.py


def _dict_with_gap_spaces(page: pymupdf.Page) -> dict:
    """get_text("dict") nhưng chèn dấu cách vào span khi PDF đặt chữ cách nhau bằng TOẠ ĐỘ mà không có ký tự cách
    (thấy ở PDF Sở Công Thương Khánh Hoà: "Kếhoạch" nhìn thì có khoảng trắng). Đọc theo ký tự (rawdict)."""
    raw = page.get_text("rawdict", sort=False)
    for b in raw["blocks"]:
        if b["type"] != 0:
            continue
        for ln in b["lines"]:
            prev = None
            for sp in ln["spans"]:
                out = []
                for ch in sp["chars"]:
                    if (prev is not None and ch["c"].strip() and prev["c"].strip()
                            and ch["bbox"][0] - prev["bbox"][2] > GAP_SPACE * sp["size"]):
                        out.append(" ")
                    out.append(ch["c"])
                    prev = ch
                sp["text"] = "".join(out)
    return raw


def ground_truth(page: pymupdf.Page) -> tuple[dict, str]:
    """Khối, dòng, span của trang (toạ độ pt, chưa xoay) và chữ thuần."""

    def box(b) -> list[float]:
        return [round(v, 1) for v in b]

    blocks, plain = [], []
    for b in _dict_with_gap_spaces(page)["blocks"]:
        if b["type"] == 1:  # ảnh trong PDF: con dấu, chữ ký, logo
            blocks.append({"type": "image", "bbox": box(b["bbox"])})
            continue
        lines = []
        for ln in b["lines"]:
            # Chữ của dòng lấy từ MỌI span: có PDF (vd Sở Công Thương Khánh Hoà) để dấu cách thành span riêng chỉ có
            # khoảng trắng; bỏ span đó thì các từ dính liền. Danh sách span (để chấm kiểu chữ) thì bỏ span trắng.
            text = _clean("".join(s["text"] for s in ln["spans"])).strip()
            spans = [{"text": _clean(s["text"]), **_span_style(s)} for s in ln["spans"] if s["text"].strip()]
            if text:
                lines.append({"bbox": box(ln["bbox"]), "text": text, "spans": spans})
        if lines:
            blocks.append({"type": "text", "bbox": box(b["bbox"]), "lines": lines})
            plain.append("\n".join(ln["text"] for ln in lines))
    gt = {"units": "pt", "page_size": [round(page.rect.width, 1), round(page.rect.height, 1)], "blocks": blocks}
    return gt, "\n\n".join(plain) + "\n"


def degrade(gray: np.ndarray, lv: Level, rng: np.random.Generator) -> tuple[Image.Image, dict]:
    """Làm giả lỗi scan trên ảnh xám (uint8). Trả ảnh và thông số đã dùng."""

    def pick(rng_pair):
        lo, hi = rng_pair
        return float(rng.uniform(lo, hi))

    h, w = gray.shape
    img = gray.astype(np.float32) / 255.0

    # 1. Mực nhạt và nền giấy: chữ (0) lên xám, nền (1) xuống màu giấy.
    contrast, paper = pick(lv.contrast), pick(lv.paper) / 255.0
    ink = 1.0 - contrast
    img = ink + img * (paper - ink)

    # 2. Đèn không đều: tối dần về một mép ngẫu nhiên.
    shade = pick(lv.shade)
    if shade > 0:
        side = int(rng.integers(4))
        ramp = np.linspace(1.0, 0.0, w if side < 2 else h, dtype=np.float32) ** 2
        if side % 2:
            ramp = ramp[::-1]
        img *= 1.0 - shade * (ramp[None, :] if side < 2 else ramp[:, None])

    # 3. Đốm bẩn.
    n_specks = int(rng.integers(lv.specks[0], lv.specks[1] + 1))
    ys, xs = rng.integers(0, h, n_specks), rng.integers(0, w, n_specks)
    rs = rng.integers(1, max(2, lv.dpi // 100) + 1, n_specks)
    for y, x, r in zip(ys, xs, rs):
        img[max(0, y - r) : y + r, max(0, x - r) : x + r] *= rng.uniform(0.2, 0.7)

    # 4. Nhiễu.
    sigma = pick(lv.noise) / 255.0
    img += rng.normal(0.0, sigma, img.shape).astype(np.float32)
    out = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "L")

    # 5. Mờ.
    blur = pick(lv.blur)
    if blur > 0.05:
        out = out.filter(ImageFilter.GaussianBlur(blur))

    # 6. Nghiêng (giữ khổ ảnh, phần lộ ra tô màu giấy). Góc dương = xoay ngược chiều kim đồng hồ (PIL).
    angle = pick(lv.angle) * (1 if rng.random() < 0.5 else -1)
    out = out.rotate(angle, resample=Image.BICUBIC, expand=False, fillcolor=int(paper * 255))

    return out, {
        "angle_deg": round(angle, 3),
        "contrast": round(contrast, 3),
        "paper": round(paper * 255),
        "shade": round(shade, 3),
        "specks": n_specks,
        "noise_sigma": round(sigma * 255, 2),
        "blur_px": round(blur, 2),
    }


def to_image_box(b: list[float], meta: dict) -> list[float]:
    """Hộp đáp án (pt) -> hộp bao trục thẳng (px) trên ảnh làm giả có meta này (dpi, angle_deg, width, height)."""
    s = meta["dpi"] / 72
    return rotate_box([v * s for v in b], meta["angle_deg"], meta["width"], meta["height"])


def rotate_box(b: list[float], angle_deg: float, w: int, h: int) -> list[float]:
    """Hộp bao (trục thẳng) của hộp b (px) sau khi ảnh w x h xoay angle_deg quanh tâm như PIL.rotate."""
    a = math.radians(angle_deg)
    cx, cy = w / 2, h / 2
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for x, y in ((b[0], b[1]), (b[2], b[1]), (b[0], b[3]), (b[2], b[3])):
        dx, dy = x - cx, y - cy
        # Trục y của ảnh hướng xuống, nên xoay ngược chiều kim đồng hồ trên màn hình là ma trận này.
        pts.append((cx + dx * ca + dy * sa, cy - dx * sa + dy * ca))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)]


def process(pdf: Path, out_root: Path, levels: list[Level], seed: int, max_pages: int | None) -> dict:
    doc = pymupdf.open(pdf)
    out = out_root / pdf.stem
    (out / "gt").mkdir(parents=True, exist_ok=True)
    n = doc.page_count if max_pages is None else min(max_pages, doc.page_count)
    entry = {"source": pdf.name, "pages": n, "levels": {}}

    for lv in levels:
        (out / lv.name).mkdir(exist_ok=True)
        scan_pdf = pymupdf.open()
        angles = []
        for i in range(n):
            page = doc[i]
            pix = page.get_pixmap(dpi=lv.dpi, colorspace=pymupdf.csGRAY, alpha=False)
            gray = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)

            if lv is levels[0]:
                gt, plain = ground_truth(page)
                (out / "gt" / f"p{i + 1:03d}.json").write_text(json.dumps(gt, ensure_ascii=False, indent=1), "utf-8")
                (out / "gt" / f"p{i + 1:03d}.txt").write_text(plain, "utf-8")

            img, params = degrade(gray, lv, _rng(seed, pdf.name, str(i), lv.name))
            buf = io.BytesIO()
            q = int(_rng(seed, pdf.name, str(i), lv.name, "jpeg").integers(lv.jpeg[0], lv.jpeg[1] + 1))
            img.save(buf, "JPEG", quality=q, dpi=(lv.dpi, lv.dpi))
            data = buf.getvalue()
            (out / lv.name / f"p{i + 1:03d}.jpg").write_bytes(data)

            params.update({"dpi": lv.dpi, "jpeg_quality": q, "width": img.width, "height": img.height})
            (out / lv.name / f"p{i + 1:03d}.meta.json").write_text(json.dumps(params, indent=1), "utf-8")
            angles.append(params["angle_deg"])

            sp = scan_pdf.new_page(width=page.rect.width, height=page.rect.height)
            sp.insert_image(sp.rect, stream=data)

        scan_pdf.set_metadata({"producer": "app.ocr.fakescan", "title": f"{pdf.stem} ({lv.name})"})
        scan_pdf.save(out / f"{lv.name}.pdf", deflate=True)
        scan_pdf.close()
        entry["levels"][lv.name] = {"dpi": lv.dpi, "angles": angles}

    doc.close()
    (out / "manifest.json").write_text(json.dumps({**entry, "seed": seed}, ensure_ascii=False, indent=1), "utf-8")
    return entry


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", type=Path, default=SRC_DIR)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    ap.add_argument("--levels", default=",".join(LEVELS), help="các mức, cách nhau bằng dấu phẩy: " + ", ".join(LEVELS))
    ap.add_argument("--pages", type=int, default=None, help="tối đa số trang mỗi tệp")
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args(argv)

    try:
        levels = [LEVELS[x.strip()] for x in args.levels.split(",") if x.strip()]
    except KeyError as e:
        ap.error(f"không có mức {e}")
    pdfs = sorted(args.src.glob("*.pdf"))
    if not pdfs:
        ap.error(f"không có PDF nào trong {args.src}")

    for pdf in pdfs:
        doc = pymupdf.open(pdf)
        if not any(p.get_text().strip() for p in doc):
            print(f"bỏ qua {pdf.name}: không có lớp chữ để làm đáp án")
            continue
        doc.close()
        e = process(pdf, args.out, levels, args.seed, args.pages)
        angles = "; ".join(f"{k} {min(v['angles']):+.1f}..{max(v['angles']):+.1f}°" for k, v in e["levels"].items())
        print(f"{pdf.name}: {e['pages']} trang | {angles}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
