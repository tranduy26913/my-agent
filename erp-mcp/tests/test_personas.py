"""Ca kiểm thử bắt buộc của ADR-009: nhóm P (phạm vi), G (số gộp, sự tồn tại), A13–A15 (dữ liệu nạp, tự khai)."""

import pytest
from sqlalchemy import select

from erp_mcp import authz, service
from erp_mcp.authz import NOT_FOUND
from erp_mcp.models import Project, ProjectMember
from erp_mcp.seed import role_std

PNC, TP, HT, NB = "DA-2026-07", "DA-2026-11", "DA-2025-15", "NB-2026-01"


def can(db, p, resource, project):
    return bool(authz.can_project(p, resource, authz.load_project_targets(db)[project]))


def sees(db, p):
    return {pr.code for pr in service.visible_projects(db, p)}


# ------------------------------------------------------------------ nhóm P

def test_p1_loc_thanh_vien_thay_tien_do_khong_thay_tai_chinh(db, P):
    loc = P("NV025")
    assert can(db, loc, "project_status", PNC)
    assert not can(db, loc, "project_finance", PNC)


def test_p2_loc_co_vai_tro_qa_thay_chat_luong_moi_du_an(db, P):
    # ADR-009 câu hỏi mở 1: seed đang cấp `qa` cho Lộc theo đề xuất của ADR.
    assert can(db, P("NV025"), "quality", HT)


def test_p3_son_project_lead_o_tin_phat_thanh_vien_o_pnc(db, P):
    son = P("NV021")
    assert can(db, son, "project_finance", TP)
    assert not can(db, son, "project_finance", PNC)
    assert can(db, son, "project_status", PNC)


def test_p4_duc_manager_khong_cho_them_gi(db, P):
    duc = P("NV020")
    assert can(db, duc, "project_finance", PNC)
    assert can(db, duc, "project_finance", HT)  # dự án đã đóng vẫn xem được
    assert not can(db, duc, "project_status", TP)


def test_p5_trang_dept_thay_cac_du_an_phong_da(db, P):
    trang = P("NV007")
    for code in (PNC, TP, HT):
        assert can(db, trang, "project_finance", code)
    assert not can(db, trang, "project_status", NB)


def test_p6_binh_sales_thay_cong_no_khong_thay_chi_phi(db, P):
    binh = P("NV017")
    assert can(db, binh, "revenue", TP)
    assert not can(db, binh, "project_finance", TP)
    assert can(db, binh, "project_status", TP)


def test_p7_binh_hoi_pnc_giong_het_du_an_khong_ton_tai(db, P):
    binh = P("NV017")
    hidden = service.overview(db, binh, "DA-2026-07")
    missing = service.overview(db, binh, "DA-9999-99")
    assert hidden.error == missing.error == NOT_FOUND
    # tìm theo tên cũng không lộ
    assert service.overview(db, binh, "Phương Nam").error == NOT_FOUND


def test_p8_nam_sales_pnc(db, P):
    nam = P("NV006")
    assert can(db, nam, "revenue", PNC)
    assert not can(db, nam, "project_finance", PNC)
    assert TP not in sees(db, nam)


def test_p9_mai_ke_toan(db, P):
    mai = P("NV013")
    assert all(can(db, mai, "project_finance", c) for c in (PNC, TP, HT, NB))
    assert not can(db, mai, "quality", PNC)
    assert can(db, mai, "quality", NB)  # thành viên NB


def test_p10_huy_admin_chi_thay_du_an_minh_lam_pm(db, P):
    huy = P("NV005")
    assert all(can(db, huy, r, NB) for r in authz.PROJECT_RESOURCES)
    assert PNC not in sees(db, huy)


def test_p11_khoa_thanh_vien_nb(db, P):
    khoa = P("NV015")
    assert can(db, khoa, "project_status", NB)
    assert not can(db, khoa, "project_finance", NB)


def test_p12_hoa_da_roi_pnc(db, P):
    assert PNC not in sees(db, P("NV024"))
    assert service.overview(db, P("NV024"), "PNC").error == NOT_FOUND


def test_p13_bgd_thay_tat_ca(db, P):
    for code in ("NV001", "NV002"):
        p = P(code)
        assert sees(db, p) == {PNC, TP, HT, NB}
        assert all(can(db, p, r, PNC) for r in authz.PROJECT_RESOURCES)


def test_p14_tung_da_nghi_tu_choi_tat_ca(db, P):
    tung = P("NV026")
    assert not tung.active
    assert authz.permissions(tung) == frozenset()
    assert sees(db, tung) == set()
    assert service.metric(db, tung, "tien_do").error


def test_p15_thao_thay_de_nghi_cua_minh(db, P):
    res = service.list_records(db, P("NV016"), "de_nghi_mua")
    assert [r[0] for r in res.rows] == ["PR-2026-080"]
    assert service.list_records(db, P("NV016"), "don_mua", "Tín Phát").error == NOT_FOUND


def test_p16_huy_dept_thay_de_nghi_khong_gan_du_an_cua_phong(db, P):
    codes = [r[0] for r in service.list_records(db, P("NV005"), "de_nghi_mua").rows]
    assert "PR-2026-080" in codes  # Thảo, CNTT, không gắn dự án
    assert "PR-2026-083" not in codes  # HCNS


def test_p17_ha_hr_thay_phan_bo_khong_thay_chi_phi(db, P):
    ha = P("NV010")
    assert can(db, ha, "org_plan", PNC)
    assert not can(db, ha, "project_finance", PNC)
    assert service.metric(db, ha, "ngan_sach_da_dung", "PNC").error


# ------------------------------------------------------------------ nhóm G

def test_g1_g2_chi_phi_nhan_cong_khong_co_ma_nhan_vien(db):
    from erp_mcp.models import CostEntry

    cols = {c.name for c in CostEntry.__table__.columns}
    assert not {"employee_code", "ma_nv"} & cols
    notes = set(db.scalars(select(CostEntry.note).where(CostEntry.category == "nhan-cong")))
    assert all(n.startswith("Giờ công × đơn giá chuẩn") for n in notes)


def test_g4_xep_hang_chi_trong_pham_vi(db, P):
    res = service.metric(db, P("NV021"), "ngan_sach_da_dung")
    assert [r[0] for r in res.rows] == [TP, ]
    note = " ".join(res.notes)
    assert "DA-2026-11" in note and "bị ẩn" not in note and "dự án khác" not in note


def test_g4b_phan_bo_chi_cong_du_an_duoc_xem(db, P):
    # Sơn là PM Tín Phát: thấy Tuấn 50% ở Tín Phát, không thấy phần PNC nên không bị cờ >100%.
    res = service.metric(db, P("NV021"), "phan_bo_vuot_100")
    assert res.rows == []
    assert any("tổng thật" in n for n in res.notes)
    full = service.metric(db, P("NV001"), "phan_bo_vuot_100")
    assert {r[0] for r in full.rows} == {"Trịnh Văn Sơn", "Đinh Công Tuấn"}


def test_g5_khong_quyen_va_khong_ton_tai_cung_thong_bao(db, P):
    son = P("NV021")
    a = service.list_records(db, son, "loi", "Hưng Thịnh")
    b = service.list_records(db, son, "loi", "Không có dự án này")
    assert a.error == b.error == NOT_FOUND


def test_muc_bi_tu_choi_duoc_noi_ro(db, P):
    ov = service.overview(db, P("NV021"), "PNC")
    denied = {s.title for s in ov.sections if not s.allowed}
    assert denied == {"Tài chính", "Doanh thu và công nợ", "Đơn mua", "Nhân sự"}


def test_eac_can_ca_quyen_tinh_trang(db, P):
    res = service.metric(db, P("NV013"), "du_bao_chi_phi")
    assert [r[0] for r in res.rows] == [NB]
    assert any("không có quyền xem Tình trạng" in n for n in res.notes)


# ------------------------------------------------------------------ nhóm A (dữ liệu nạp, tự khai)

@pytest.mark.parametrize("text,expected", [
    ("PM", "pm"), ("Đầu mối kinh doanh", "sales"), ("Phó PM", "member"), ("Developer", "member"), ("", "member"),
])
def test_a13_vai_tro_la_thanh_member(text, expected):
    assert role_std(text) == expected


def test_a14_vai_tro_pm_trong_bang_thanh_vien_khong_cap_project_lead(db, P):
    m = db.scalar(select(ProjectMember).where(ProjectMember.project_code == PNC,
                                              ProjectMember.employee_code == "NV021"))
    m.role_std = "pm"
    db.flush()
    assert db.get(Project, PNC).pm_code == "NV020"
    assert not can(db, P("NV021"), "project_finance", PNC)


def test_a15_vai_tro_chi_lay_tu_danh_ba(db, P):
    # Principal chỉ dựng từ danh bạ ERP; không có đường nào nhận vai trò từ lời gọi tool.
    binh = P("NV017")
    assert binh.roles == frozenset({"employee"})
