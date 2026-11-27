"""Dữ liệu giả lập khớp văn bản và có đủ ca bẫy (docs/13 mục 4.4)."""

from sqlalchemy import func, select

from erp_mcp import service
from erp_mcp.models import CostEntry, Project, PurchaseOrder
from erp_mcp.seed import seed, summary


def test_pnc_khop_ho_so_da_011(db):
    pnc = db.get(Project, "DA-2026-07")
    assert pnc.contract_value == 4_850_000_000 and pnc.budget == 3_200_000_000
    assert pnc.sponsor_code == "NV007" and pnc.pm_code == "NV020"


def test_seed_chay_lai_ra_cung_so(db):
    before = summary(db)
    assert seed(db) == before


def test_po_huy_khong_tinh_la_qua_han(db, P):
    res = service.metric(db, P("NV001"), "don_mua_qua_han")
    codes = [r[0] for r in res.rows]
    assert "PO-2026-052" in codes and "PO-2026-055" not in codes


def test_co_but_toan_am_va_duoc_cong_tru(db):
    assert db.scalar(select(func.count()).where(CostEntry.amount < 0)) == 1


def test_moc_tre_noi_ro_moc_goc_va_ke_hoach(db, P):
    res = service.metric(db, P("NV001"), "moc_tre", "PNC")
    m4 = next(r for r in res.rows if r[1] == "M4")
    assert str(m4[3]) == "2026-11-15" and str(m4[4]) == "2026-11-28" and m4[7] == "+13 ngày"


def test_po_ngoai_te_quy_doi_vnd(db):
    po = db.get(PurchaseOrder, "PO-2026-063")
    assert po.currency == "USD" and po.amount_vnd == 18_000 * 25_400


def test_tin_phat_eac_vuot_ngan_sach(db, P):
    res = service.metric(db, P("NV001"), "du_bao_chi_phi", "Tín Phát")
    assert res.rows[0][-1] == "149%"
