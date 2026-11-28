"""Đọc đậm/nghiêng từ ảnh (app/convert/ink_style.py, docs/18 mục 13): ảnh tổng hợp, không cần phông hay OCR."""

import numpy as np

from app.convert.ink_style import Calibration, Ink, line_flags, line_italic, measure


def _word(stem: int, slant: float = 0.0, n_stems: int = 5, h: int = 40) -> np.ndarray:
    """Chữ giả: n_stems nét đứng dày `stem` px, nghiêng `slant` (tan), nền trắng."""
    img = np.full((h + 8, n_stems * 14 + 30), 255, np.uint8)
    for k in range(n_stems):
        for y in range(h):
            x0 = 8 + k * 14 + int(round(slant * (h / 2 - y)))
            img[4 + y, x0:x0 + stem] = 20
    return img


def test_bold_has_more_ink_and_longer_runs_than_regular():
    reg, bold = measure(_word(3), (0, 0, 100, 48)), measure(_word(5), (0, 0, 100, 48))
    assert reg and bold and bold.mass > reg.mass * 1.4 and bold.run > reg.run * 1.4


def test_italic_found_from_slanted_stems_only():
    up, it = measure(_word(3), (0, 0, 100, 48)), measure(_word(3, slant=0.25), (0, 0, 100, 48))
    assert not line_italic([up])
    assert line_italic([it])


def _fake(mass_ratio: float, run_ratio: float = None) -> Ink:
    return Ink(mass=mass_ratio * 1000, dark=100, w=50, h=20, run=(run_ratio or mass_ratio) * 3, shear=0.0, gain=1.0)


def _cal() -> Calibration:
    return Calibration(iref=100, base_mass=1000 / (50 * 10 * 100), base_run=3)


def test_lone_marginal_bold_word_is_dropped_but_a_bold_run_kept():
    words = [("Quyet", _fake(1.0)), ("dinh", _fake(1.2)), ("cua", _fake(1.0)), ("Chinh", _fake(1.2)), ("phu", _fake(1.2))]
    flags = line_flags(words, 10, _cal())
    assert [b for b, _ in flags] == [False, False, False, True, True]


def test_short_words_follow_the_previous_word():
    words = [("Dieu", _fake(1.4)), ("1.", None), ("Pham", _fake(1.4)), ("vi", None), ("chung", _fake(1.0))]
    assert [b for b, _ in line_flags(words, 10, _cal())] == [True, True, True, True, False]


def test_mostly_bold_line_is_all_bold():
    words = [("CONG", _fake(1.4)), ("HOA", _fake(1.4)), ("XA", _fake(1.4)), ("HOI", _fake(1.4)), (",", None)]
    assert all(b for b, _ in line_flags(words, 10, _cal()))
