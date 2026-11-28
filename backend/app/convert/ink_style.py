"""Đọc ĐẬM và NGHIÊNG của từng từ từ ảnh scan (docs/18 mục 13), chỉ dùng numpy.

Hai dấu hiệu trên ảnh xám của một từ:
- ĐẬM: nét dày hơn. Hai số đo, cả hai chuẩn hoá theo chính trang đó (trang scan mờ, nhạt, nhiễu vẫn so được):
    * khối mực = tổng (giấy - điểm ảnh) / (rộng x cỡ chữ x độ đậm mực chuẩn của trang). Làm mờ KHÔNG đổi tổng mực,
      nên số đo này đứng vững ở scan nhoè, nơi độ rộng nét đo bằng ngưỡng thì mất;
    * độ dài đoạn mực ngang trung bình (xấp xỉ bề dày nét đứng), chính xác ở scan sạch.
  Mỗi số chia cho trung vị của trang, rồi lấy trung bình: > ngưỡng (~1,17) là đậm.
- NGHIÊNG: góc cắt (shear) làm các nét đứng thẳng lại nhất. Chữ thẳng cho góc ~0, chữ nghiêng Times ~0,2-0,25 (tan).

Số đo chỉ có nghĩa so với các từ khác CÙNG TRANG, nên `Calibration` được khớp trên mọi từ của trang rồi mới phân loại.
"""

from dataclasses import dataclass

import numpy as np

SHEARS = np.round(np.arange(-0.1, 0.46, 0.05), 2)

# Ngưỡng hiệu chỉnh bằng đáp án (docs/18 mục 13): tỉ số so với trung vị của trang.
BOLD_THRESHOLD = 1.17
BOLD_ALONE = 1.30  # từ đậm đứng một mình giữa chữ thường
ITALIC_SHEAR = 0.15
ITALIC_GAIN = 1.01
RUN_KEEP = 0.75  # phần đoạn mực ngắn nhất dùng tính độ dày nét
MIN_RELIABLE_CHARS = 3  # từ ngắn hơn: số đo nhiễu, nhận kiểu từ từ bên cạnh


@dataclass
class Ink:
    mass: float  # tổng (giấy - điểm ảnh), đơn vị mức xám
    dark: float  # giấy - mực đậm nhất của từ
    w: int
    h: int
    run: float  # độ dài đoạn mực ngang trung bình (px)
    shear: float  # góc cắt làm nét đứng thẳng nhất
    gain: float  # độ nét của hình chiếu ở góc đó so với góc 0 (>1: có nghiêng thật)
    curve: np.ndarray | None = None  # độ nét theo từng góc cắt trong SHEARS (cộng được qua các từ của một dòng)


def measure(gray: np.ndarray, box: tuple) -> Ink | None:
    """Số đo của một từ (hộp px). None nếu hộp quá nhỏ hoặc không đủ tương phản."""
    H, W = gray.shape
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if y1 - y0 < 6 or x1 - x0 < 4:
        return None
    crop = gray[y0:y1, x0:x1].astype(np.float32)
    paper = float(np.percentile(crop, 85))
    ink_lv = float(np.percentile(crop, 1.5))
    dark = paper - ink_lv
    if dark < 30:
        return None
    dens = np.clip((paper - crop) / dark, 0.0, 1.0)
    # độ dài đoạn mực ngang: đếm theo từng hàng, vector hoá bằng diff trên mảng đệm 0
    th = (dens > 0.5).astype(np.int8)
    d = np.diff(np.pad(th, ((0, 0), (1, 1))), axis=1)
    starts, ends = np.nonzero(d == 1), np.nonzero(d == -1)
    run = 0.0
    if starts[1].size:
        lens = np.sort(ends[1] - starts[1])
        run = float(lens[:max(1, int(len(lens) * RUN_KEEP))].mean())  # bỏ các đoạn dài nhất: thanh ngang của chữ hoa
    shear, gain, curve = _shear(dens)
    return Ink(float(np.clip(paper - crop, 0, None).sum()), dark, x1 - x0, y1 - y0, run, shear, gain, curve)


def _shear(dens: np.ndarray) -> tuple[float, float, np.ndarray | None]:
    """Góc cắt làm hình chiếu dọc nét nhất, tính trên dải giữa của từ (bỏ dấu ở trên và chân chữ ở dưới)."""
    h, w = dens.shape
    band = dens[int(h * 0.3):int(h * 0.85)]
    hh = band.shape[0]
    if hh < 4:
        return 0.0, 1.0, None
    ys = (np.arange(hh) - hh / 2)[:, None]
    xs = np.arange(w)[None, :]
    scores = []
    for t in SHEARS:
        idx = xs - np.round(t * ys).astype(int)
        ok = (idx >= 0) & (idx < w)
        sh = np.take_along_axis(band, np.clip(idx, 0, w - 1), axis=1) * ok
        scores.append(float((sh.sum(axis=0) ** 2).sum()))
    best = int(np.argmax(scores))
    zero = scores[int(np.argmin(np.abs(SHEARS)))]
    return float(SHEARS[best]), scores[best] / max(zero, 1e-6), np.array(scores)


@dataclass
class Calibration:
    """Mốc của một trang: đậm mực chuẩn, khối mực và độ dài đoạn của chữ thường."""

    iref: float
    base_mass: float
    base_run: float

    @classmethod
    def fit(cls, items: list[tuple[Ink, float, int]]) -> "Calibration | None":
        """items: (số đo, cỡ chữ px, số ký tự thấy được). Chỉ lấy từ đủ dài (số đo của từ 1-2 chữ nhiễu)."""
        good = [(k, s) for k, s, n in items if n >= MIN_RELIABLE_CHARS and s > 0]
        if len(good) < 8:
            return None
        iref = float(np.percentile([k.dark for k, _ in good], 90))
        mass = [k.mass / (k.w * s * iref) for k, s in good]
        run = [k.run for k, _ in good if k.run > 0]
        if not run:
            return None
        return cls(iref, float(np.median(mass)), float(np.median(run)))

    def bold_score(self, ink: Ink, size_px: float) -> float:
        m = ink.mass / (ink.w * size_px * self.iref) / self.base_mass
        r = ink.run / self.base_run
        return (m + r) / 2


def line_italic(inks: list[Ink]) -> bool:
    """Cả dòng nghiêng không: cộng đường cong độ nét của mọi từ đo được rồi tìm góc cắt tốt nhất (từ ngắn như "Nội,"
    hay chữ số mỗi từ một mình không đủ nét đứng để ra góc đúng, cả dòng thì đủ)."""
    curves = [k.curve for k in inks if k.curve is not None]
    if not curves:
        return False
    tot = np.sum(curves, axis=0)
    best = int(np.argmax(tot))
    zero = float(tot[int(np.argmin(np.abs(SHEARS)))])
    return float(SHEARS[best]) >= ITALIC_SHEAR and float(tot[best]) / max(zero, 1e-6) >= ITALIC_GAIN


def line_flags(words: list[tuple[str, Ink | None]], size_px: float, cal: Calibration | None) -> list[tuple[bool, bool]]:
    """(đậm, nghiêng) cho từng từ của MỘT dòng.

    - Đậm: từ đứng RIÊNG (hai bên là chữ thường) phải vượt ngưỡng cao hơn (`BOLD_ALONE`); đoạn đậm từ hai từ liền
      nhau trở lên chỉ cần vượt `BOLD_THRESHOLD`. Số đo của từng từ nhiễu (đuôi phân phối của chữ thường ở scan xấu
      lên tới ~1,25) nhưng chữ đậm thật hầu như luôn thành cụm.
    - Từ ngắn hoặc không đo được nhận kiểu của từ đáng tin gần nhất (trước, rồi sau).
    - Nghiêng: quyết cho CẢ DÒNG bằng đường cong độ nét cộng qua các từ (nghiêng thường áp cho cả đoạn: "Căn cứ ...",
      nơi nhận, địa danh ngày tháng)."""
    n = len(words)
    if cal is None or n == 0:
        return [(False, False)] * n
    nch = [sum(c.isalnum() for c in t) for t, _ in words]
    ok = [i for i in range(n) if words[i][1] is not None and nch[i] >= MIN_RELIABLE_CHARS]
    if not ok:
        return [(False, False)] * n
    score = {i: cal.bold_score(words[i][1], size_px) for i in ok}
    bold = {i: score[i] > BOLD_THRESHOLD for i in ok}
    # từ đứng riêng: bỏ nếu không vượt ngưỡng cao
    for a, i in enumerate(ok):
        if bold[i] and not (a > 0 and bold[ok[a - 1]]) and not (a + 1 < len(ok) and bold[ok[a + 1]]):
            bold[i] = score[i] > BOLD_ALONE
    w_all = sum(nch[i] for i in ok)
    ital_line = line_italic([k for _, k in words if k is not None])
    # dòng gần như toàn đậm: đậm hết (các từ ngắn lẫn dấu câu cũng đậm theo)
    bold_line = sum(nch[i] for i in ok if bold[i]) >= 0.85 * w_all
    out = []
    for i in range(n):
        if bold_line:
            b = True
        elif i in bold:
            b = bold[i]
        else:
            near = [j for j in ok if j < i] or ok
            b = bold[near[-1] if near[0] < i else near[0]]
        out.append((b, ital_line))
    return out
