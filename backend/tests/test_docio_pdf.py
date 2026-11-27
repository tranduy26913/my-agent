"""docio bước (c): đọc PDF có lớp chữ và PDF scan qua OCR được truyền vào (ADR-007, ca 9). PDF dựng bằng PyMuPDF trong test."""

import os
from pathlib import Path

import pymupdf
import pytest

from app.config import settings
from app.docio import DocioError, read, read_pdf, to_markdown

ROOT = Path(__file__).resolve().parents[2]
BODY = "The employee works for twelve months and is entitled to annual leave under this policy."


def make_pdf(pages: list[list[tuple[str, float, str]]], **save) -> bytes:
    """pages = [[(chữ, cỡ, font)]]; font: helv thường, hebo đậm, heit nghiêng. Mỗi mục là một dòng riêng cách nhau 40 pt."""
    doc = pymupdf.open()
    for items in pages:
        page = doc.new_page()
        y = 72
        for text, size, font in items:
            page.insert_text((72, y), text, fontsize=size, fontname=font)
            y += 40
    out = doc.tobytes(**save)
    doc.close()
    return out


def err(fn, *a, **kw) -> DocioError:
    with pytest.raises(DocioError) as e:
        fn(*a, **kw)
    return e.value


# ------------------------------------------------------------------ có lớp chữ


def test_heading_theo_co_chu_dam_nghieng_va_vi_tri_khoi():
    data = make_pdf([[("ANNUAL LEAVE POLICY", 24, "helv"), ("Article 3. Leave days", 16, "helv"),
                      (BODY, 11, "helv"), ("A bold sentence in the middle of the policy text.", 11, "hebo"),
                      ("An italic remark closes the page for the reader here.", 11, "heit")]])
    d = read_pdf(data)
    assert d.source == "pdf-text"
    assert [(b.kind, b.level, b.text) for b in d.blocks[:3]] == [
        ("heading", 1, "ANNUAL LEAVE POLICY"), ("heading", 2, "Article 3. Leave days"), ("paragraph", None, BODY)]
    assert [b.loc for b in d.blocks] == [f"pdf1:{i}" for i in range(len(d.blocks))]
    bold = next(b for b in d.blocks if "bold sentence" in b.text)
    assert bold.runs[0].bold and not bold.runs[0].italic
    assert next(b for b in d.blocks if "italic remark" in b.text).runs[0].italic
    assert any("không giữ bố cục" in n for n in d.report.notes)


def test_van_ban_mot_co_chu_khong_co_heading_va_nhieu_trang_giu_thu_tu():
    data = make_pdf([[("First page paragraph that is long enough to count as text.", 11, "helv")],
                     [("Second page paragraph that is also long enough to count here.", 11, "helv")]])
    d = read_pdf(data)
    assert [b.kind for b in d.blocks] == ["paragraph", "paragraph"]
    assert [(b.loc, b.text[:6]) for b in d.blocks] == [("pdf1:0", "First "), ("pdf2:0", "Second")]


def test_dong_cung_cua_pdf_trong_mot_khoi_duoc_noi_bang_dau_cach():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(72, 72, 300, 300), BODY + " " + BODY, fontsize=11)  # xuống dòng nhiều lần trong khung hẹp
    d = read_pdf(doc.tobytes())
    assert len(d.blocks) == 1 and d.blocks[0].text == BODY + " " + BODY
    assert "\n" not in d.blocks[0].text


@pytest.mark.skipif(not Path("C:/Windows/Fonts/arial.ttf").exists(), reason="cần font có dấu tiếng Việt")
def test_tieng_viet_co_dau_doc_dung():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), "Người lao động được nghỉ 14 ngày phép năm hưởng nguyên lương.", fontsize=11,
                     fontname="arial", fontfile="C:/Windows/Fonts/arial.ttf")
    d = read_pdf(doc.tobytes())
    assert d.blocks[0].text == "Người lao động được nghỉ 14 ngày phép năm hưởng nguyên lương."  # NBSP của PDF đã thành dấu cách


# ------------------------------------------------------------------ trang scan


def blank_page_pdf(n_text_pages: int = 0, n_blank: int = 1) -> bytes:
    items = [[(BODY, 11, "helv")] for _ in range(n_text_pages)]
    return make_pdf(items + [[] for _ in range(n_blank)])


def test_pdf_chi_co_anh_ma_khong_co_ocr_thi_bao_can_ocr():
    e = err(read_pdf, blank_page_pdf(0, 2))
    assert e.code == "needs_ocr" and "scan" in e.message


def test_pdf_lan_trang_chu_va_trang_scan_khong_ocr_thi_chi_doc_trang_chu_va_bao_trang_bo_qua():
    d = read_pdf(blank_page_pdf(1, 1))
    assert d.source == "pdf-text" and [b.loc for b in d.blocks] == ["pdf1:0"]
    [f] = d.report.unsupported
    assert (f.code, f.count, f.where) == ("scan_page", 1, "trang 2")


def test_ocr_duoc_goi_voi_anh_trang_scan_va_chu_ra_theo_dong():
    seen = []

    def fake_ocr(img):
        seen.append(img.size)
        return "Số: 18/2026/TB-SVT\n\nCỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\n  Độc lập - Tự do  \n"

    d = read_pdf(blank_page_pdf(1, 1), ocr=fake_ocr)
    assert d.source == "pdf-ocr" and len(seen) == 1 and min(seen[0]) > 1000  # ảnh render đủ độ phân giải
    assert [(b.loc, b.text) for b in d.blocks] == [
        ("pdf1:0", BODY), ("pdf2:0", "Số: 18/2026/TB-SVT"), ("pdf2:1", "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"),
        ("pdf2:2", "Độc lập - Tự do")]
    assert d.report.notes[-1] == "Trang đã OCR (chữ có thể sai, đọc theo dòng): 2." and d.report.unsupported == []


def test_ocr_khong_ra_chu_nao_thi_khong_co_gi_de_doc():
    assert err(read_pdf, blank_page_pdf(0, 1), ocr=lambda img: "  \n").code == "no_text"


def test_loi_cua_ocr_duoc_truyen_ra_nguyen_ven():
    def boom(img):
        raise RuntimeError("engine OCR tắt")

    with pytest.raises(RuntimeError, match="engine OCR tắt"):
        read_pdf(blank_page_pdf(0, 1), ocr=boom)


def test_trang_qua_lon_de_ocr_bi_tu_choi(monkeypatch):
    monkeypatch.setattr(settings, "ocr_max_pixels", 100)
    e = err(read_pdf, blank_page_pdf(0, 1), ocr=lambda img: "x")
    assert e.code == "too_large" and "Trang 1" in e.message


# ------------------------------------------------------------------ tệp xấu và giới hạn


def test_tep_khong_phai_pdf_hong_dat_mat_khau_qua_nhieu_trang():
    assert err(read_pdf, b"").code == "empty"
    assert err(read_pdf, b"PK\x03\x04 not a pdf").code == "corrupt"
    assert err(read_pdf, b"%PDF-1.7\n" + b"rac" * 100).code == "corrupt"
    good = make_pdf([[(BODY, 11, "helv")]])
    assert err(read_pdf, good[: len(good) // 2]).code == "corrupt"  # cắt cụt: MuPDF sửa thành trang trống, không được nhầm là scan
    locked = make_pdf([[(BODY, 11, "helv")]], encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="bi-mat", owner_pw="x")
    assert err(read_pdf, locked).code == "encrypted"
    assert err(read_pdf, make_pdf([[(BODY, 11, "helv")]] * 3), max_pages=2).code == "too_many_pages"
    assert err(read_pdf, good, max_bytes=100).code == "too_large"
    assert err(read_pdf, make_pdf([[(BODY, 11, "helv")] * 5]), max_blocks=2).code == "too_many_blocks"


def test_read_chon_bo_doc_pdf_theo_chu_ky_ke_ca_khi_duoi_sai():
    data = make_pdf([[(BODY, 11, "helv")]])
    assert read(data, "tai-lieu.docx").source == "pdf-text"
    assert read(data, "a.pdf").blocks[0].text == BODY


def test_pdf_sang_markdown():
    out = to_markdown(read_pdf(make_pdf([[("POLICY TITLE", 24, "helv"), (BODY, 11, "helv")]])))
    assert out == f"# POLICY TITLE\n\n{BODY}\n"


# ------------------------------------------------------------------ tệp scan thật + engine OCR thật (chậm: chạy khi DOCIO_REAL_OCR=1)


SCANS = [ROOT / "data/scan/SVT-TB-018-dieu-chinh-gio-lam-viec.pdf", ROOT / "data/samples/mau-scan-3-trang.pdf"]


@pytest.mark.skipif(not all(p.exists() for p in SCANS), reason="không có tệp scan mẫu")
def test_pdf_scan_that_khong_co_ocr_thi_bao_can_ocr():
    for p in SCANS:
        assert err(read_pdf, p.read_bytes()).code == "needs_ocr"


@pytest.mark.skipif(os.environ.get("DOCIO_REAL_OCR") != "1" or not SCANS[0].exists(),
                    reason="chậm và cần engine OCR đang chạy: đặt DOCIO_REAL_OCR=1")
def test_pdf_scan_that_qua_dich_vu_ocr_that():
    from app.docio.ocr_adapter import ocr_via_service

    d = read_pdf(SCANS[0].read_bytes(), ocr=ocr_via_service())
    text = "\n".join(b.text for b in d.walk())
    assert d.source == "pdf-ocr" and "18/2026/TB-SVT" in text and len(d.blocks) > 10
