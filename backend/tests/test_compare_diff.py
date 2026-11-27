"""Phần TÌM thay đổi của tool So sánh phiên bản (docs/12): tách Điều, ghép cặp, diff, mức độ. Thuần code: không DB,
không LLM. Dữ liệu thật là cặp CTA-QC-002 -> CTA-QC-003; ngoài ra có bộ đo precision/recall trên bản biến thể tự tạo
với 10 thay đổi đã biết (docs/09 mục "Đo chất lượng").
"""

from pathlib import Path

from app.compare import diff
from app.compare.structure import normalize_text, parse_units
from app.rag.chunking import chunk_markdown
from app.rag.kb_service import _strip_frontmatter

KB = Path(__file__).resolve().parents[2] / "data" / "knowledge"


def units_of(md: str, doc_id: str = ""):
    chunks = chunk_markdown(_strip_frontmatter(md).strip())
    return parse_units([(c.section, c.content) for c in chunks], doc_id)


def real(name: str) -> str:
    return (KB / name).read_text(encoding="utf-8")


QC2 = "CTA-QC-002-quy-che-nghi-phep-2024.md"
QC3 = "CTA-QC-003-quy-che-nghi-phep-2026.md"


def by_label(changes, prefix):
    [c] = [c for c in changes if c.label.startswith(prefix)]
    return c


# ------------------------------------------------------------------ cấu trúc


def test_tach_dieu_va_gom_phan_mo_dau():
    us = units_of(real(QC3))
    assert [u.key for u in us][:3] == ["mo-dau", "dieu:1", "dieu:2"]
    assert us[-1].key == "dieu:10" and us[-1].label == "Điều 10. Hiệu lực"
    assert "Chương" in us[3].path  # đường dẫn heading được giữ


def test_bo_dong_tien_to_ngu_canh_cua_chunk():
    md = "# V\n\n### Điều 1. Một\nNội dung một."
    chunks = chunk_markdown(md)
    rows = [(c.section, f"[X-1 · V · {c.section}]\n{c.content}") for c in chunks]
    [u] = parse_units(rows, "X-1")
    assert u.text == "Nội dung một." and "[X-1" not in u.text


def test_noi_chunk_cung_dieu_va_bo_phan_goi_dau():
    tail = "Quy định này áp dụng cho mọi nhân viên của công ty và có hiệu lực ngay."
    a = "Câu mở đầu rất dài. " + tail
    b = tail + " Câu cuối của Điều."
    [u] = parse_units([("Điều 1. X", a), ("Điều 1. X", b)])
    assert u.text.count("có hiệu lực ngay") == 1 and u.text.endswith("Câu cuối của Điều.")


def test_chuan_hoa_bo_khac_biet_hinh_thuc_nhung_giu_con_so():
    assert normalize_text("Nghỉ **14 ngày**   phép  năm") == "Nghỉ 14 ngày phép năm"
    assert normalize_text("14 ngày") != normalize_text("15 ngày")


def test_van_ban_khong_co_dieu_so_theo_heading():
    us = units_of("# FAQ\n\n**H1. Lương trả ngày nào?**\nNgày 5.\n\n**H2. Phép tồn?**\nĐến 30/6.")
    assert [u.title for u in us] == ["H1. Lương trả ngày nào?", "H2. Phép tồn?"]
    assert all(u.so is None for u in us)


# ------------------------------------------------------------------ cặp thật QC-002 -> QC-003


def test_cap_that_ghep_dung_tung_dieu():
    ch = diff.compare_units(units_of(real(QC2)), units_of(real(QC3)))
    got = {(c.trai.label if c.trai else None, c.phai.label if c.phai else None) for c in ch}
    assert ("Điều 2. Số ngày nghỉ phép năm", "Điều 3. Số ngày nghỉ phép năm") in got  # đổi số, cùng tiêu đề
    assert ("Điều 3. Phép tồn", "Điều 4. Phép tồn và tạm ứng phép") in got  # đổi số và tên
    assert ("Điều 4. Thủ tục xin nghỉ", "Điều 5. Thủ tục đăng ký và phê duyệt nghỉ phép năm") in got
    assert ("Điều 5. Nghỉ việc riêng có hưởng lương", "Điều 6. Nghỉ việc riêng có hưởng lương") in got
    assert ("Điều 6. Nghỉ không hưởng lương", "Điều 8. Nghỉ không hưởng lương") in got
    assert ("Điều 1. Phạm vi áp dụng", "Điều 1. Phạm vi điều chỉnh, đối tượng áp dụng") in got
    assert diff.counts(ch) == {"them": 4, "bo": 0, "sua": 7, "di_chuyen": 0, "giu_nguyen": 0}
    them = sorted(c.phai.label for c in ch if c.loai == diff.THEM)
    assert [t.split(".")[0] for t in them] == ["Điều 10", "Điều 2", "Điều 7", "Điều 9"]


def test_cap_that_bat_dung_cac_con_so_da_doi():
    ch = diff.compare_units(units_of(real(QC2)), units_of(real(QC3)))
    assert ("12 ngày", "14 ngày") in by_label(ch, "Điều 3.").so_thay_doi
    ton = by_label(ch, "Điều 4. Phép tồn").so_thay_doi
    assert ("03 ngày", "05 ngày") in ton and ("31/3", "30/6") in ton  # "30/6" là MỘT con số, không vỡ đôi
    assert ("15 ngày", "30 ngày") in by_label(ch, "Điều 8.").so_thay_doi
    # số thứ tự khoản ("1.", "2.") không phải con số của nội dung
    # và "khoản 2" là tham chiếu chứ không phải con số quy định
    assert not {x for c in ch for pair in c.so_thay_doi for x in pair} & {"1", "2", "3", "4"}


def test_muc_do_do_code_tinh_co_ly_do():
    ch = diff.compare_units(units_of(real(QC2)), units_of(real(QC3)))
    phep = by_label(ch, "Điều 3.")
    assert phep.muc_do == diff.CAO and "Đổi con số" in phep.ly_do_muc_do[0]
    assert by_label(ch, "Điều 2. Nguyên tắc").muc_do == diff.CAO and "Thêm mới" in by_label(ch, "Điều 2. Nguyên tắc").ly_do_muc_do[0]
    # phần mở đầu luôn đổi số hiệu, ngày: không được báo "cao"
    mo = by_label(ch, "Phần mở đầu")
    assert mo.muc_do == diff.TRUNG_BINH and "thường đổi" in mo.ly_do_muc_do[0]


def test_diff_tung_tu_danh_dau_dung_cho_doi():
    ch = diff.compare_units(units_of(real(QC2)), units_of(real(QC3)))
    [ln] = [ln for ln in by_label(ch, "Điều 3.").lines if ln.kieu == "sua" and ln.khoan == "Khoản 1"]
    deleted = [s.text for s in ln.segments if s.op == "delete"]
    inserted = [s.text for s in ln.segments if s.op == "insert"]
    assert deleted == ["12"] and inserted == ["14"]
    # ghép lại các đoạn equal+delete ra đúng câu cũ, equal+insert ra đúng câu mới
    assert "".join(s.text for s in ln.segments if s.op != "insert") == ln.truoc
    assert "".join(s.text for s in ln.segments if s.op != "delete") == ln.sau


def test_hai_van_ban_khong_lien_quan_ti_le_ghep_thap():
    ch = diff.compare_units(units_of(real(QC3)), units_of(real("CTA-QC-004-quy-che-luong-thuong.md")))
    assert diff.paired_ratio(ch) < 0.3


def test_so_sanh_voi_chinh_no_la_giu_nguyen_het():
    us = units_of(real(QC3))
    ch = diff.compare_units(us, us)
    assert {c.loai for c in ch} == {diff.GIU_NGUYEN} and all(c.muc_do == diff.THAP for c in ch)


# ------------------------------------------------------------------ đo precision/recall trên bản biến thể


def _block(md: str, n: int) -> tuple[str, str, str]:
    """(trước, khối Điều n, sau): khối kéo dài tới heading kế tiếp (Điều hoặc Chương) hoặc hết văn bản."""
    a = md.index(f"### Điều {n}.")
    nxt = [i for i in (md.find("\n### ", a + 1), md.find("\n## ", a + 1)) if i != -1]
    b = min(nxt) + 1 if nxt else len(md)
    return md[:a], md[a:b], md[b:]


def mutate(md: str) -> tuple[str, dict[str, str]]:
    """QC-003 với 10 thay đổi đã biết. Trả (văn bản mới, {key đơn vị: loại phải bắt được}). Mọi Điều còn lại phải
    giữ nguyên: báo thêm Điều nào khác là báo thừa (precision), bỏ sót là thiếu (recall)."""
    def sub(old: str, new: str) -> None:
        nonlocal md
        assert md.count(old) == 1, old
        md = md.replace(old, new)

    sub("được nghỉ **14 ngày** phép năm", "được nghỉ **16 ngày** phép năm")  # 1. đổi số ngày phép (Điều 3)
    sub("trước ít nhất **05 ngày làm việc**", "trước ít nhất **07 ngày làm việc**")  # 2. đổi thời hạn đăng ký (Điều 5)
    sub("trong vòng 01 ngày làm việc. Quá thời hạn", "trong vòng 02 ngày làm việc. Quá thời hạn")  # 3. thời hạn phản hồi (Điều 5)
    sub("3. Nghỉ ốm từ ngày thứ 03 liên tiếp trở đi phải có giấy chứng nhận nghỉ việc hưởng bảo hiểm xã hội.\n", "")  # 4. xoá khoản (Điều 7)
    sub("tối đa **30 ngày/năm**", "tối đa **20 ngày/năm**")  # 5. đổi giới hạn (Điều 8)
    before, _, after = _block(md, 9)  # 6. xoá cả Điều 9
    md = before + after
    md = md.rstrip() + (  # 7. thêm Điều mới ở cuối
        "\n\n### Điều 11. Điều khoản chuyển tiếp\n"
        "Đơn nghỉ đã đăng ký trước ngày 01/01/2026 vẫn được giải quyết theo quy định cũ.\n")
    sub("### Điều 10. Hiệu lực", "### Điều 10. Hiệu lực thi hành")  # 8. đổi tên Điều, nội dung giữ nguyên
    before, b1, rest = _block(md, 1)  # 9. đổi thứ tự: Điều 2 đứng trước Điều 1, nội dung và số Điều không đổi
    _, b2, after = _block(rest, 2)  # Điều 2 nằm ngay sau Điều 1
    md = before + b2 + b1 + after
    sub("Số ngày phép năm chưa sử dụng", "Số  ngày  phép **năm** chưa sử dụng")  # 10. CHỈ đổi định dạng (Điều 4): không phải thay đổi
    return md, {
        "dieu:3": diff.SUA, "dieu:5": diff.SUA, "dieu:7": diff.SUA, "dieu:8": diff.SUA,
        "dieu:9": diff.BO, "dieu:11": diff.THEM, "dieu:10": diff.DI_CHUYEN,
    }


def test_do_precision_recall_tren_ban_bien_the_10_thay_doi():
    base_md = real(QC3)
    new_md, want = mutate(base_md)
    ch = diff.compare_units(units_of(base_md), units_of(new_md))
    got = {(c.phai or c.trai).key: c.loai for c in ch if c.loai != diff.GIU_NGUYEN}
    # Điều 1 và Điều 2 đổi chỗ cho nhau: chương trình báo MỘT trong hai là đã đổi chỗ (cái còn lại nằm trong dãy
    # tăng dài nhất), đó là cách duy nhất diễn đạt đúng vì thứ tự tương đối chỉ có hai trạng thái.
    moved = {k for k in ("dieu:1", "dieu:2") if got.get(k) == diff.DI_CHUYEN}
    assert len(moved) == 1, got
    got = {k: v for k, v in got.items() if k not in moved}
    tp = {k for k in got if want.get(k) == got[k]}
    precision, recall = len(tp) / len(got), len(tp) / len(want)
    assert precision == 1.0 and recall == 1.0, f"thừa {set(got) - set(want)}, thiếu {set(want) - tp}"
    assert "dieu:4" not in got  # định dạng và khoảng trắng không phải thay đổi
    nums = {n for c in ch for n in c.so_thay_doi}
    assert {("14 ngày", "16 ngày"), ("05 ngày", "07 ngày"), ("30 ngày", "20 ngày")} <= nums
    assert ("01 ngày", "02 ngày") in nums
