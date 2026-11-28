"""Đường 2: ảnh scan -> dạng trung gian (docs/18 mục 11.2), để dùng CHUNG bộ dựng `layout.build` với đường 1.

    python -m app.convert.from_scan deskew --levels sach,vua,xau --pages 1    # bước 1: khử nghiêng, ghi PNG
    (container) python /work/probe_layout.py --scan /eval/nd30-e4 --ext png --out /eval/nd30-e4-layout   # bước 2
    python -m app.ocr.eval_convert --path 2 --converter e4                   # bước 3: dựng docx và chấm

Mỗi nguồn làm đúng việc nó giỏi:
- PP-DocLayoutV3 (E3): VÙNG + loại vùng + THỨ TỰ ĐỌC.
- Tesseract `image_to_data`: chỉ lấy HỘP TỪNG DÒNG (toạ độ); chữ của Tesseract kém nên không dùng.
- PaddleOCR-VL: CHỮ của từng vùng (cắt vùng rồi đọc), không có toạ độ.
Ghép: chữ của vùng chia vào các dòng của vùng theo tỉ lệ số ký tự (bằng số dòng thì ghép 1-1).

Đậm/nghiêng: đọc từ ảnh bằng `ink_style` (docs/18 mục 13), từ Tesseract nào thì OCR từ đó đi theo.
Giới hạn bản thí nghiệm: bảng đọc như
đoạn chữ (chưa dùng "Table Recognition:"); đường kẻ vẽ bằng nét chưa dò.
"""

import argparse
import difflib
import io
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import httpx
import numpy as np
from PIL import Image as PILImage

from app.config import settings
from app.convert.ink_style import Calibration, Ink, line_flags, measure
from app.convert.model import Char, Line, PageIn, Picture, Style

SCAN_DIR = Path("../data/eval/nd30-scan")
E4_DIR = Path("../data/eval/nd30-e4")
LAYOUT_DIR = Path("../data/eval/nd30-e4-layout")
PICTURE_LABELS = {"image", "seal", "chart"}
BOLD_LABELS = {"doc_title", "paragraph_title"}
# Nguồn hộp dòng: "bands" (hình chiếu điểm mực) hoặc "tesseract" (hộp dòng của Tesseract). Thí nghiệm ở docs/18 mục 11.6.
SCAN_LINES = __import__("os").environ.get("CONVERT_SCAN_LINES", "tesseract")
# Đọc đậm/nghiêng từ ảnh (docs/18 mục 13): "0" để tắt, quay về kiểu theo loại vùng và khuôn NĐ30.
INK_STYLE = __import__("os").environ.get("CONVERT_INK_STYLE", "1") != "0"


# ---------- khử nghiêng ----------

def estimate_skew(gray: np.ndarray, max_deg: float = 5.0, step: float = 0.1) -> float:
    """Góc nghiêng (độ, dương = ảnh đã bị xoay ngược chiều kim đồng hồ) bằng cách tìm góc làm hình chiếu ngang
    của điểm mực "nhọn" nhất (các dòng chữ thẳng hàng thì tổng theo hàng dao động mạnh nhất)."""
    small = PILImage.fromarray(gray)
    scale = 1000 / max(small.size)
    small = small.resize((int(small.width * scale), int(small.height * scale)))
    ink = (np.asarray(small) < 128).astype(np.uint8) * 255
    img = PILImage.fromarray(ink)
    best, best_score = 0.0, -1.0
    for a in np.arange(-max_deg, max_deg + step / 2, step):
        rot = np.asarray(img.rotate(-a, resample=PILImage.NEAREST, fillcolor=0), dtype=np.float32)
        prof = rot.sum(axis=1)
        score = float(((prof[1:] - prof[:-1]) ** 2).sum())
        if score > best_score:
            best, best_score = float(a), score
    return round(best, 2)


def deskew(img: PILImage.Image) -> tuple[PILImage.Image, float]:
    gray = img.convert("L")
    angle = estimate_skew(np.asarray(gray))
    if abs(angle) < 0.05:
        return gray, 0.0
    bg = int(np.percentile(np.asarray(gray), 90))  # màu giấy để tô phần lộ ra
    return gray.rotate(-angle, resample=PILImage.BICUBIC, expand=False, fillcolor=bg), angle


# ---------- hộp dòng (Tesseract) ----------

def word_boxes(img: PILImage.Image) -> list[tuple[tuple[int, int, int, int], str, tuple]]:
    """Hộp TỪNG TỪ của Tesseract kèm khoá dòng (block, par, line). Gán từ (không phải dòng) vào vùng: Tesseract hay
    gộp hai cột cùng hàng (tên cơ quan | quốc hiệu) thành một dòng cắt qua khe giữa hai cột."""
    from app.ocr.engines.tesseract import _pytesseract

    pt = _pytesseract()
    d = pt.image_to_data(img, lang=settings.ocr_lang, output_type=pt.Output.DICT)
    out = []
    for i, t in enumerate(d["text"]):
        if t.strip() and float(d["conf"][i]) > 0:
            out.append(((d["left"][i], d["top"][i], d["left"][i] + d["width"][i], d["top"][i] + d["height"][i]), t,
                        (d["block_num"][i], d["par_num"][i], d["line_num"][i])))
    return out


def _lines_of(words: list) -> list[tuple[tuple[int, int, int, int], str, list]]:
    """Từ (đã thuộc một vùng) -> dòng (hộp, chữ, các từ Tesseract): theo khoá dòng của Tesseract, rồi gộp các mẩu cùng
    hàng (trùng dọc > 50%)."""
    groups: dict[tuple, list] = {}
    for w in words:
        groups.setdefault(w[2], []).append(w)
    lines = []
    for ws in groups.values():
        ws.sort(key=lambda w: w[0][0])
        b = (min(w[0][0] for w in ws), min(w[0][1] for w in ws), max(w[0][2] for w in ws), max(w[0][3] for w in ws))
        lines.append([b, " ".join(w[1] for w in ws), ws])
    lines.sort(key=lambda l: (l[0][1], l[0][0]))
    merged: list = []
    for b, t, ws in lines:
        if merged:
            pb = merged[-1][0]
            ov = min(pb[3], b[3]) - max(pb[1], b[1])
            if ov > 0.5 * min(pb[3] - pb[1], b[3] - b[1]):
                merged[-1] = [(min(pb[0], b[0]), min(pb[1], b[1]), max(pb[2], b[2]), max(pb[3], b[3])),
                              merged[-1][1] + " " + t, sorted(merged[-1][2] + ws, key=lambda w: w[0][0])]
                continue
        merged.append([b, t, ws])
    return [(tuple(b), t, ws) for b, t, ws in merged]


def text_bands(gray: np.ndarray, box: tuple) -> list[tuple[int, int, int, int]]:
    """Dòng chữ trong một vùng bằng HÌNH CHIẾU NGANG của điểm mực (ảnh đã khử nghiêng nên dòng là dải ngang).
    Không phụ thuộc OCR: ở 150 dpi Tesseract có thể gộp hai dòng thật vào một hộp. Dải mỏng sát trên (dấu tiếng Việt
    tách khỏi chữ) được gộp vào dải dưới nó."""
    from app.ocr.preprocess import otsu_threshold

    x0, y0, x1, y1 = (int(v) for v in box)
    crop = gray[max(0, y0):y1, max(0, x0):x1]
    if crop.size == 0:
        return []
    ink = crop < min(otsu_threshold(crop), 200)
    rows = ink.sum(axis=1)
    on = rows > max(2, 0.01 * crop.shape[1])
    bands, start = [], None
    for i, v in enumerate(list(on) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            bands.append([start, i])
            start = None
    if not bands:
        return []
    med = sorted(b[1] - b[0] for b in bands)[len(bands) // 2]
    merged: list[list[int]] = []
    for b in bands:
        # dải mỏng ngay trên dải sau (dấu) hoặc dải cách dải trước một khe rất nhỏ: gộp
        if merged and (b[0] - merged[-1][1] <= max(1, 0.15 * med) or merged[-1][1] - merged[-1][0] < 0.45 * med):
            merged[-1][1] = b[1]
        else:
            merged.append(b)
    out = []
    for a, b in merged:
        if b - a < 0.35 * med:
            continue  # vệt bẩn, gạch chân
        cols = np.where(ink[a:b].any(axis=0))[0]
        if cols.size:
            out.append((x0 + int(cols[0]), y0 + a, x0 + int(cols[-1]) + 1, y0 + b))
    return out


# ---------- chữ (PaddleOCR-VL) ----------

def vlm_text(img: PILImage.Image, prompt: str = "OCR:") -> str:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    r = httpx.post(f"{settings.ocr_paddlevl_url.rstrip('/')}/ocr", files={"file": ("v.png", buf.getvalue(), "image/png")},
                   data={"prompt": prompt}, timeout=settings.ocr_paddlevl_timeout)
    r.raise_for_status()
    return unicodedata.normalize("NFC", r.json()["text"])


# ---------- làm sạch chữ OCR (văn bản tiếng Việt) ----------

# Chữ Kirin/Hy Lạp trông giống chữ Latinh mà model hay trả nhầm (vd "Sб: 7795" thay cho "Số: 7795")
HOMOGLYPH = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T", "Х": "X",
    "ο": "o", "Ο": "O", "α": "a", "ν": "v", "Ι": "I",
})
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
LATEX = [(re.compile(r"\\[()\[\]]"), ""), (re.compile(r"[\^_]\{([^}]*)\}"), r"\1"), (re.compile(r"\$"), "")]


def clean_ocr_text(text: str) -> tuple[str, int]:
    """Trả (chữ đã sạch, số dòng bị bỏ). Văn bản tiếng Việt không có chữ Hán/Nhật/Hàn: dòng có các chữ đó là model BỊA
    (thấy ở vùng quốc huy: "中华人民共和国国徽"), bỏ cả dòng và báo cho người duyệt."""
    out, dropped = [], 0
    for line in text.splitlines():
        if CJK.search(line):
            dropped += 1
            continue
        for rx, rep in LATEX:
            line = rx.sub(rep, line)
        out.append(line.translate(HOMOGLYPH))
    return unicodedata.normalize("NFC", "\n".join(out)), dropped


# ---------- ghép ----------

def _area(b) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _inter(a, b) -> float:
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def clean_regions(regions: list[dict]) -> list[dict]:
    """Bỏ vùng LỒNG rồi vùng TRÙNG (thứ tự quan trọng: trên ảnh xấu model hay trả thêm vùng rộng ôm cả hai cột phần
    đầu; nếu lọc trùng trước thì vùng rộng "thắng" vùng quốc hiệu và hai cột bị gộp).
    1. Vùng chữ chứa >= 2 vùng chữ nhỏ hơn: bỏ vùng lớn. Chứa đúng 1: bỏ vùng nhỏ.
    2. Hai vùng chữ còn lại trùng nhau > 50% (IoU): giữ vùng điểm cao."""
    text = [r for r in regions if r["label"] not in PICTURE_LABELS]
    drop: set[int] = set()
    for a in text:
        inner = [b for b in text if b is not a and _area(b["box"]) < 0.9 * _area(a["box"])
                 and _inter(a["box"], b["box"]) > 0.8 * _area(b["box"])]
        if len(inner) >= 2:
            drop.add(id(a))
    for a in text:
        if id(a) in drop:
            continue
        inner = [b for b in text if b is not a and id(b) not in drop and _area(b["box"]) < 0.9 * _area(a["box"])
                 and _inter(a["box"], b["box"]) > 0.8 * _area(b["box"])]
        if len(inner) == 1:
            drop.add(id(inner[0]))
    rest = [r for r in text if id(r) not in drop]
    for i, a in enumerate(rest):
        for b in rest[i + 1:]:
            inter = _inter(a["box"], b["box"])
            union = _area(a["box"]) + _area(b["box"]) - inter
            if union and inter / union > 0.5:
                drop.add(id(b) if a["score"] >= b["score"] else id(a))
    return [r for r in regions if id(r) not in drop]


def _fold_word(w: str) -> str:
    """Từ để so: bỏ dấu, chữ thường, bỏ dấu câu (Tesseract sai dấu tiếng Việt nhiều nhưng ít sai chữ cái)."""
    w = unicodedata.normalize("NFD", w.replace("đ", "d").replace("Đ", "D"))
    w = "".join(c for c in w if unicodedata.category(c) != "Mn").lower()
    return "".join(c for c in w if c.isalnum())


def _word_sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def align_words(vw: list[str], tw: list[str]) -> list[int | None]:
    """Căn chuỗi từ OCR (vw) với chuỗi từ Tesseract (tw) theo thứ tự (Needleman-Wunsch).
    Trả, với mỗi từ OCR, chỉ số từ Tesseract khớp (hoặc None)."""
    fv, ft = [_fold_word(w) for w in vw], [_fold_word(w) for w in tw]
    n, m = len(vw), len(tw)
    GAP = -0.4
    score = [[0.0] * (m + 1) for _ in range(n + 1)]
    move = [[0] * (m + 1) for _ in range(n + 1)]  # 1 = khớp chéo, 2 = bỏ từ OCR, 3 = bỏ từ Tesseract
    for i in range(1, n + 1):
        score[i][0], move[i][0] = i * GAP, 2
    for j in range(1, m + 1):
        score[0][j], move[0][j] = j * GAP, 3
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            sim = _word_sim(fv[i - 1], ft[j - 1])
            diag = score[i - 1][j - 1] + (sim if sim >= 0.5 else sim - 1.0)
            up, left = score[i - 1][j] + GAP, score[i][j - 1] + GAP
            best = max(diag, up, left)
            score[i][j] = best
            move[i][j] = 1 if best == diag else (2 if best == up else 3)
    out: list[int | None] = [None] * n
    i, j = n, m
    while i > 0 or j > 0:
        mv = move[i][j]
        if mv == 1:
            if _word_sim(fv[i - 1], ft[j - 1]) >= 0.5:
                out[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif mv == 2:
            i -= 1
        else:
            j -= 1
    return out


def _split_proportional(words: list[str], boxes: list[tuple]) -> list[str]:
    weights = [max(1, len(b[1])) for b in boxes]
    total_w, total_c = sum(weights), sum(len(w) + 1 for w in words)
    out, wi, acc = [], 0, 0
    for k, _ in enumerate(weights):
        target = total_c * sum(weights[:k + 1]) / total_w
        cur = []
        while wi < len(words) and (acc + len(words[wi]) / 2 <= target or k == len(weights) - 1):
            cur.append(words[wi])
            acc += len(words[wi]) + 1
            wi += 1
        out.append(" ".join(cur))
    return out


def _split_by_lines(text: str, boxes: list[tuple]) -> list[str]:
    """Chữ OCR của một vùng -> chữ từng dòng (hộp dòng của Tesseract).

    Căn TỪNG TỪ OCR với từ Tesseract (so không dấu): từ OCR đi theo dòng của từ Tesseract nó khớp; từ không khớp đi
    theo từ đứng trước nó (đầu vùng thì theo từ sau). Khớp được dưới 30% số từ (Tesseract đọc quá kém) thì chia theo
    tỉ lệ ký tự như cũ. Chữ luôn là chữ của OCR; Tesseract chỉ cho biết chữ nào nằm ở dòng nào."""
    vl = [l.strip() for l in text.splitlines() if l.strip()]
    if len(vl) == len(boxes):
        return vl  # OCR tự xuống dòng đúng như ảnh (hay gặp ở khối ngắn: phần đầu, tên loại): tin nó
    vw = text.split()
    if not vw:
        return [""] * len(boxes)
    tw, tline = [], []
    for k, b in enumerate(boxes):
        for w in b[1].split():
            tw.append(w)
            tline.append(k)
    if not tw:
        return _split_proportional(vw, boxes)
    match = align_words(vw, tw)
    if sum(m is not None for m in match) < 0.3 * len(vw):
        return _split_proportional(vw, boxes)
    line_of: list[int | None] = [tline[m] if m is not None else None for m in match]
    first = next(l for l in line_of if l is not None)
    prev = first
    for i, l in enumerate(line_of):
        if l is None:
            line_of[i] = prev
        else:
            # không cho dòng đi lùi (khớp nhầm một từ lặp lại ở dòng trên)
            prev = max(prev, l)
            line_of[i] = prev
    out = [[] for _ in boxes]
    for w, l in zip(vw, line_of):
        out[l].append(w)
    return [" ".join(ws) for ws in out]


def _size_pt(h_px: float, dpi: float) -> float:
    """Cỡ chữ ước từ chiều cao hộp dòng (gồm dấu tiếng Việt và chân chữ): pt ~ cao / 1,25."""
    return round(h_px * 72 / dpi / 1.25 * 2) / 2


# Hệ số đổi chiều cao -> cỡ chữ, HIỆU CHỈNH bằng đáp án (docs/18 mục 11.6, 12 văn bản x 3 mức):
# dải mực (hình chiếu) cao ~0,91-0,93 x cỡ chữ ở 200-300 dpi (1,1 ở 150 dpi vì nhoè); bước dòng ~1,16-1,26 x cỡ.
# Hộp dòng Tesseract (chỉ dùng khi không tách được dải) cao hơn, ~1,25 x cỡ.
BAND_H, BAND_STEP, TESS_H = 0.92, 1.18, 1.25


def _region_size(boxes: list, dpi: float, from_bands: bool = True) -> float:
    """Cỡ chữ của CẢ VÙNG: từ chiều cao dòng; nhiều dòng thì lấy thêm bước dòng nếu hai số đo gần nhau."""
    to_pt = 72 / dpi
    hs = sorted(b[0][3] - b[0][1] for b in boxes)
    by_height = hs[len(hs) // 2] * to_pt / (BAND_H if from_bands else TESS_H)
    size = by_height
    tops = sorted(b[0][1] for b in boxes)
    steps = [b - a for a, b in zip(tops, tops[1:]) if b - a > 0]
    if steps:
        by_step = sorted(steps)[len(steps) // 2] * to_pt / BAND_STEP
        if abs(by_step - by_height) <= 0.15 * by_height:  # vùng có hai dòng cách xa nhau thì bước dòng vô nghĩa
            size = (by_step + by_height) / 2
    return min(max(round(size * 2) / 2, 8.0), 16.0)


def _mkline(bbox_px, text: str, dpi: float, bold: bool, page: int, size: float, group: int,
            flags: list[tuple[bool, bool]] | None = None) -> Line:
    """`flags`: (đậm, nghiêng) của TỪNG TỪ trong `text` (theo thứ tự `text.split()`), từ ảnh. Không có thì cả dòng
    theo `bold`. Dấu cách mang kiểu của từ đứng trước."""
    s = 72 / dpi
    x0, y0, x1, y1 = (v * s for v in bbox_px)
    n = max(1, len(text))
    w = (x1 - x0) / n
    per_char: list[Style] = []
    wi, prev = -1, Style(size=size, bold=bold)
    in_word = False
    for c in text:
        if c.strip():
            if not in_word:
                wi += 1
                in_word = True
            if flags and wi < len(flags):
                prev = Style(size=size, bold=flags[wi][0], italic=flags[wi][1])
            else:
                prev = Style(size=size, bold=bold)
        else:
            in_word = False
        per_char.append(prev)
    chars = [Char(c, x0 + i * w, x0 + (i + 1) * w, per_char[i]) for i, c in enumerate(text)]
    return Line((x0, y0, x1, y1), chars, page, group=group)


@dataclass
class RegionPlan:
    """Việc cần làm cho một vùng chữ: các dòng (hộp px, chữ Tesseract, từ Tesseract) và cỡ chữ."""

    k: int
    region: dict
    boxes: list
    from_bands: bool
    size: float = 0.0


def plan_page(img: PILImage.Image, regions: list[dict], dpi: float, words: list | None = None,
              ) -> tuple[list[dict], list[RegionPlan]]:
    """Phần không cần OCR của `read_page`: lọc vùng, gán từ Tesseract cho vùng, dựng dòng và cỡ chữ.
    `words` (kết quả `word_boxes`) cho phép dùng lại Tesseract đã chạy."""
    gray = np.asarray(img.convert("L"))
    regs = clean_regions(sorted(regions, key=lambda r: r["order"]))
    if words is None:
        words = word_boxes(img)
    owner: dict[int, int] = {}
    for i, (b, _, _) in enumerate(words):
        c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        inside = [k for k, r in enumerate(regs) if r["label"] not in PICTURE_LABELS
                  and r["box"][0] <= c[0] <= r["box"][2] and r["box"][1] <= c[1] <= r["box"][3]]
        if inside:
            owner[i] = min(inside, key=lambda k: _area(regs[k]["box"]))
    plans = []
    for k, r in enumerate(regs):
        if r["label"] in PICTURE_LABELS:
            continue
        mine = [words[i] for i, o in owner.items() if o == k]
        bands = text_bands(gray, r["box"]) if SCAN_LINES == "bands" else []
        if bands:
            # toạ độ dòng từ hình chiếu; Tesseract chỉ cho biết từ nào thuộc dòng nào (theo tâm dọc của từ)
            per = [[] for _ in bands]
            for w in sorted(mine, key=lambda w: w[0][0]):
                cy = (w[0][1] + w[0][3]) / 2
                j = min(range(len(bands)), key=lambda j: 0 if bands[j][1] <= cy <= bands[j][3]
                        else min(abs(cy - bands[j][1]), abs(cy - bands[j][3])))
                per[j].append(w)
            boxes = [(b, " ".join(w[1] for w in ws), ws) for b, ws in zip(bands, per)]
            from_bands = True
        else:
            boxes, from_bands = _lines_of(mine), False
        size = _region_size(boxes, dpi, from_bands=from_bands) if boxes else 0.0
        plans.append(RegionPlan(k, r, boxes, from_bands, size))
    return regs, plans


def _word_inks(gray: np.ndarray, plans: list[RegionPlan], dpi: float):
    """Số đo mực của mọi từ Tesseract trong các vùng, và mốc của trang."""
    inks: dict[int, Ink | None] = {}
    items = []
    for pl in plans:
        size_px = pl.size * dpi / 72
        for _, _, ws in pl.boxes:
            for w in ws:
                ink = inks[id(w)] = measure(gray, w[0])
                if ink is not None:
                    items.append((ink, size_px, sum(c.isalnum() for c in w[1])))
    return inks, Calibration.fit(items)


def _styles_for_line(text: str, ws: list, inks: dict, size_px: float, cal) -> list[tuple[bool, bool]]:
    """(đậm, nghiêng) cho từng từ OCR của dòng: từ OCR đi theo từ Tesseract nó khớp (căn không dấu), từ không khớp
    nhận kiểu của từ liền trước."""
    vw = text.split()
    tw = [w[1] for w in ws]
    if not vw or not tw:
        return [(False, False)] * len(vw)
    match = align_words(vw, tw)
    paired = [(t, inks.get(id(ws[m])) if m is not None else None) for t, m in zip(vw, match)]
    return line_flags(paired, size_px, cal)


def read_page(img: PILImage.Image, regions: list[dict], dpi: float, page: int = 0,
              ocr=vlm_text, styles: bool | None = None, words: list | None = None) -> PageIn:
    """`styles`: đọc đậm/nghiêng từ ảnh (mặc định theo `CONVERT_INK_STYLE`, bật)."""
    use_ink = INK_STYLE if styles is None else styles
    W, H = img.width * 72 / dpi, img.height * 72 / dpi
    pg = PageIn(W, H, number=page)
    gray = np.asarray(img.convert("L"))
    regs, plans = plan_page(img, regions, dpi, words)
    for r in regs:
        if r["label"] in PICTURE_LABELS:
            x0, y0, x1, y1 = (int(v) for v in r["box"])
            crop = img.crop((x0, y0, x1, y1)).convert("RGBA")
            buf = io.BytesIO()
            crop.save(buf, "PNG")
            pg.pictures.append(Picture(tuple(v * 72 / dpi for v in (x0, y0, x1, y1)), buf.getvalue(), page))

    # 1. OCR từng vùng (chậm nhất: gọi model)
    done: list[tuple[RegionPlan, str]] = []
    for pl in plans:
        r = pl.region
        x0, y0, x1, y1 = (int(v) for v in r["box"])
        pad = 6
        text = ocr(img.crop((max(0, x0 - pad), max(0, y0 - pad), min(img.width, x1 + pad), min(img.height, y1 + pad))))
        text, dropped = clean_ocr_text(text)
        if dropped:
            pg.notes.append(f"Trang {page + 1}: bỏ {dropped} dòng OCR có chữ Hán/Nhật/Hàn (model đọc bịa), vùng {r['label']}.")
        if not text.strip():
            continue
        if not pl.boxes:
            # Tesseract không thấy chữ nào trong vùng: chỉ tự chia dòng nếu vùng không chồng vùng chữ khác (tránh lặp chữ)
            if any(j != pl.k and _inter(r["box"], o["box"]) > 0.3 * _area(r["box"]) for j, o in enumerate(regs)
                   if o["label"] not in PICTURE_LABELS):
                continue
            vl = [l for l in text.splitlines() if l.strip()]
            hh = (y1 - y0) / max(1, len(vl))
            pl.boxes = [((x0, y0 + j * hh, x1, y0 + (j + 1) * hh), l, []) for j, l in enumerate(vl)]
            pl.from_bands = False
            pl.size = _region_size(pl.boxes, dpi, from_bands=False)
        done.append((pl, text))

    # 2. mực: mốc của trang rồi (đậm, nghiêng) từng từ
    inks, cal = _word_inks(gray, [pl for pl, _ in done], dpi) if use_ink else ({}, None)

    # 3. dòng
    for pl, text in done:
        bold = pl.region["label"] in BOLD_LABELS
        size_px = pl.size * dpi / 72
        for (b, _, ws), t in zip(pl.boxes, _split_by_lines(text, pl.boxes)):
            if not t.strip():
                continue
            flags = _styles_for_line(t, ws, inks, size_px, cal) if cal is not None and ws else None
            if flags and bold:
                flags = [(True, i) for _, i in flags]  # vùng tiêu đề (doc_title, paragraph_title): luôn đậm
            pg.lines.append(_mkline(b, t, dpi, bold, page, pl.size, pl.k, flags))
    return pg


# ---------- bước 1 của thí nghiệm: khử nghiêng ----------

def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["deskew"])
    ap.add_argument("--levels", default="sach,vua,xau")
    ap.add_argument("--pages", type=int, default=1)
    args = ap.parse_args(argv)
    for doc in sorted(p for p in SCAN_DIR.iterdir() if p.is_dir()):
        for lv in args.levels.split(","):
            for i in range(1, args.pages + 1):
                src = doc / lv / f"p{i:03d}.jpg"
                if not src.exists():
                    continue
                im = PILImage.open(src)
                dpi = float(im.info.get("dpi", (300, 300))[0])
                fixed, angle = deskew(im)
                out = E4_DIR / doc.name / lv
                out.mkdir(parents=True, exist_ok=True)
                fixed.save(out / f"p{i:03d}.png", dpi=(dpi, dpi))
                true = json.loads((doc / lv / f"p{i:03d}.meta.json").read_text())["angle_deg"]
                (out / f"p{i:03d}.json").write_text(json.dumps({"dpi": dpi, "angle_est": angle, "angle_true": true}))
                print(f"{doc.name} {lv} p{i}: ước {angle:+.2f}°, thật {true:+.2f}°, sai {abs(angle - true):.2f}°", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
