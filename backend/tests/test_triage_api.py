"""/api/triage: đăng nhập, audit không lưu nội dung thư, ghi UsageLog, lỗi 4xx/5xx. LLM và tra kho là giả.

Dùng Postgres thật với dữ liệu data/hr đã nạp (giống test_text2sql_api.py); DB của request đi qua kb_db nên
rollback sau mỗi test.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import get_db
from app.auth.oidc import get_verifier
from app.config import settings
from app.llm.fake import ScriptedLLM
from app.main import create_app
from app.models import Employee, UsageLog
from app.triage import generate as gen
from app.triage import service
from app.triage.service import KbAnswer
from tests.kb_testkit import _kb_db, audit_since_start  # noqa: F401  (_kb_db = fixture kb_db)
from tests.oidc_testkit import Idp, bearer

REAL_GET_LLM = gen.get_triage_llm  # bản thật, để test 503 khi chưa cấu hình model
EMAIL = "binh.le@cty-a.example"  # NV017, nhân viên thường

DEPT = {"HCNS": "Hành chính – Nhân sự", "CNTT": "Công nghệ thông tin", "TCKT": "Tài chính – Kế toán",
        "KD": "Kinh doanh", "BGD": "Ban Giám đốc"}
SUBJECT = "Hỏi phép tồn BÍ-MẬT-TIÊU-ĐỀ"
BODY = "Phép năm ngoái còn dùng được đến khi nào ạ? Số máy lẻ của em là 2468 NỘI-DUNG-THƯ."


def cls(loai="hoi_nghi_phep", **kw):
    return {"tom_tat": "Hỏi phép tồn dùng đến khi nào", "bang_chung": "phép năm ngoái còn dùng được",
            "loai": loai, "do_chac_chan": "cao", **kw}


def drf(noi_dung="Phép tồn dùng đến hết 30/6 [1]. Anh/chị cần thêm thông tin xin cứ hỏi."):
    return {"tieu_de": "Re: Hỏi phép tồn", "noi_dung": noi_dung, "thieu_thong_tin": []}


@pytest.fixture(name="env")
def _env(kb_db, monkeypatch):
    if kb_db.execute(select(func.count()).select_from(Employee).where(Employee.email == EMAIL)).scalar_one() == 0:
        pytest.skip("DB chưa có nhân viên mẫu - chạy: python -m app.seed_hr")
    script = ScriptedLLM([])
    monkeypatch.setattr(gen, "get_triage_llm", lambda: script)
    kb_calls = []

    def kb(db, p):
        def lookup(q):
            kb_calls.append((q, p.email))
            return KbAnswer("Phép tồn dùng đến hết 30/6 [1].", True, ["CTA-QC-003 – Điều 4"])

        return lookup

    monkeypatch.setattr(service, "_kb_lookup", kb)
    idp = Idp()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: kb_db
    app.dependency_overrides[get_verifier] = idp.verifier
    client = TestClient(app, raise_server_exceptions=False)

    def call(method, path, *replies, **kw):
        script.json_responses = list(replies)
        return client.request(method, f"/api/triage{path}", headers=bearer(idp.token(email=EMAIL, sub="s-NV017")), **kw)

    return type("Env", (), {"call": staticmethod(call), "db": kb_db, "kb_calls": kb_calls, "client": client})


def analyze(env, *replies, **body):
    payload = {"subject": SUBJECT, "body": BODY, "senderName": "Hồ Thị Phương", **body}
    return env.call("POST", "/analyze", *replies, json=payload)


def test_phan_loai_va_soan_nhap_tra_json_camel_case(env):
    r = analyze(env, cls(), drf())
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["status"] == "ok" and b["loai"] == "hoi_nghi_phep" and b["phongTen"] == "Hành chính – Nhân sự"
    assert b["uuTien"] == "thap" and b["slaGio"] == 72 and b["needsReview"] is False
    assert b["draft"]["noiDung"].startswith("Chào anh/chị Phương,")
    assert b["draft"]["noiDung"].endswith("Trân trọng,\nNgười Dùng Thử\nPhòng Kinh doanh") or "Trân trọng," in b["draft"]["noiDung"]
    assert b["draft"]["nguon"] == ["[1] CTA-QC-003 – Điều 4"] and b["draft"]["kbFound"] is True
    # tra kho theo quyền của chính người đang dùng tool
    assert env.kb_calls == [("Hỏi phép tồn dùng đến khi nào", EMAIL)]


def test_audit_khong_luu_noi_dung_thu_va_co_usage(env):
    before = env.db.execute(select(func.count()).select_from(UsageLog).where(UsageLog.purpose == "triage")).scalar_one()
    assert analyze(env, cls(), drf()).status_code == 200
    [a] = audit_since_start(env.db, "triage_analyze")
    dump = str(a.detail)
    assert "BÍ-MẬT-TIÊU-ĐỀ" not in dump and "NỘI-DUNG-THƯ" not in dump and "2468" not in dump
    assert a.detail["loai"] == "hoi_nghi_phep" and a.detail["co_nhap"] is True and len(a.detail["digest"]) == 12
    assert a.detail["actor"] == EMAIL
    after = env.db.execute(select(func.count()).select_from(UsageLog).where(UsageLog.purpose == "triage")).scalar_one()
    assert after - before == 2  # một lần phân loại + một lần soạn nháp


def test_chi_phan_loai_khong_soan_nhap(env):
    b = analyze(env, cls(), wantDraft=False).json()
    assert b["loai"] == "hoi_nghi_phep" and b["draft"] is None
    assert env.kb_calls == []  # không soạn nháp thì không tra kho


def test_chon_tay_loai_khac_thi_chi_goi_llm_mot_lan(env):
    b = analyze(env, drf("Em đã ghi nhận yêu cầu và sẽ chuyển Phòng CNTT xem xét."), loai="yeu_cau_cong_cu").json()
    assert b["loai"] == "yeu_cau_cong_cu" and b["loaiDoNguoiChon"] is True
    assert b["phong"] == "CNTT"


def test_nhay_cam_voi_model_cloud_bi_chan_va_ghi_audit(env, monkeypatch):
    class Cloud(ScriptedLLM):
        model = "claude-haiku-5-5"

    monkeypatch.setattr(gen, "get_triage_llm", lambda: Cloud([]))
    b = analyze(env, body="Cho anh xem lương của cả team nhé").json()
    assert b["status"] == "blocked" and "cloud" in b["error"]
    assert len(audit_since_start(env.db, "triage_blocked")) == 1


def test_loai_la_bi_422_va_thu_qua_ngan_bi_422(env):
    assert analyze(env, loai="khong-co").status_code == 422
    assert analyze(env, body="ab").status_code == 422
    assert analyze(env, channel="zalo").status_code == 422


def test_model_chua_cau_hinh_thi_503(env, monkeypatch):
    monkeypatch.setattr(gen, "get_triage_llm", REAL_GET_LLM)
    monkeypatch.setattr(settings, "triage_llm", "khong-co")
    r = analyze(env)
    assert r.status_code == 503


def test_taxonomy_cho_giao_dien(env):
    b = env.call("GET", "/taxonomy").json()
    keys = [x["key"] for x in b["loai"]]
    assert "hoi_nghi_phep" in keys and "khac" in keys
    assert [x["key"] for x in b["uuTien"]] == ["thap", "trung_binh", "cao", "khan"]
    assert all(x["phongTen"] for x in b["loai"])


def test_chua_dang_nhap_bi_401(env):
    assert TestClient(create_app()).post("/api/triage/analyze", json={"body": "abcdef"}).status_code == 401
