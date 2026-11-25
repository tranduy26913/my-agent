"""Phần TẤT ĐỊNH của tool phân loại ticket/email (docs/11): không gọi LLM, test được từng hàm.

LLM chỉ đề xuất loại, mức ưu tiên và tóm tắt. Mọi thứ còn lại là code: định tuyến theo bảng, nâng mức ưu tiên theo
từ khoá, bắt nội dung nhạy cảm, nghi chỉ dẫn lạ, kiểm bằng chứng trích từ email, kiểm bản nháp.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

TAXONOMY_PATH = Path(__file__).with_name("taxonomy.yaml")
FALLBACK_LOAI = "khac"


@lru_cache(maxsize=1)
def load_taxonomy() -> dict:
    return yaml.safe_load(TAXONOMY_PATH.read_text(encoding="utf-8"))


def levels() -> list[str]:
    """Các mức ưu tiên theo thứ tự tăng dần."""
    return list(load_taxonomy()["uu_tien"])


def fold(s: str) -> str:
    """Chữ thường, bỏ dấu, gộp khoảng trắng: "Gửi  Phiếu" ~ "gui phieu"."""
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(s.split())


def _nfc_lower(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s.lower()).split())


def _has_keyword(raw: str, folded: str, kw: str) -> bool:
    """Từ khoá không dấu so với văn bản đã bỏ dấu; từ khoá có dấu so nguyên dấu (xem đầu taxonomy.yaml)."""
    text, key = (raw, _nfc_lower(kw)) if not kw.isascii() else (folded, kw)
    return re.search(rf"(?<![\w]){re.escape(key)}(?![\w])", text) is not None


def matched_keywords(text: str, keywords: list[str]) -> list[str]:
    raw, folded = _nfc_lower(text), fold(text)
    return [kw for kw in keywords if _has_keyword(raw, folded, kw)]


# ------------------------------------------------------------------ loại, định tuyến, ưu tiên


def valid_loai(loai: str) -> str:
    """Loại không có trong bảng thì xếp vào `khac` (fail về nhánh an toàn: người phân loại thủ công)."""
    return loai if loai in load_taxonomy()["loai"] else FALLBACK_LOAI


def route(loai: str) -> dict:
    """Phòng xử lý, cách soạn nháp... của một loại. Đây là BẢNG tra, không phải LLM quyết định."""
    t = load_taxonomy()
    info = t["loai"][valid_loai(loai)]
    return {
        "ten": info["ten"], "phong": info["phong"], "phong_ten": t["phong"][info["phong"]],
        "soan": info["soan"], "huong_dan": (info.get("huong_dan") or "").strip(),
        "nhay_cam": bool(info.get("nhay_cam")), "uu_tien_mac_dinh": info["uu_tien_mac_dinh"],
    }


@dataclass
class Priority:
    level: str
    reasons: list[str] = field(default_factory=list)  # vì sao mức này, hiện cho người duyệt


def decide_priority(text: str, llm_level: str | None, loai: str) -> Priority:
    """max(mức LLM đề xuất, mức theo từ khoá). Từ khoá chỉ nâng, không hạ.

    LLM đề xuất sai hoặc thiếu thì lấy mức mặc định của loại."""
    order = levels()
    level = llm_level if llm_level in order else route(loai)["uu_tien_mac_dinh"]
    reasons: list[str] = []
    for lv, kws in load_taxonomy()["tu_khoa_uu_tien"].items():
        hit = matched_keywords(text, kws)
        if hit and order.index(lv) > order.index(level):
            level = lv
            reasons.append(f"Nâng lên {load_taxonomy()['uu_tien'][lv]['ten']} vì có \"{hit[0]}\".")
    return Priority(level, reasons)


def sla_hours(level: str) -> int:
    return int(load_taxonomy()["uu_tien"][level]["sla_gio"])


def level_name(level: str) -> str:
    return load_taxonomy()["uu_tien"][level]["ten"]


# ------------------------------------------------------------------ nhạy cảm, chỉ dẫn lạ


_LONG_NUMBER = re.compile(r"(?<!\d)\d{9,19}(?!\d)")  # CCCD/CMND 9 hoặc 12 số, số tài khoản/thẻ


def find_sensitive(text: str) -> list[str]:
    """Dấu hiệu nội dung nhạy cảm (lương, thẻ, giấy tờ...). Trả mô tả ngắn, rỗng nếu không thấy."""
    out = [f"có từ \"{k}\"" for k in matched_keywords(text, load_taxonomy()["tu_khoa_nhay_cam"])]
    if _LONG_NUMBER.search(text):
        out.append("có dãy số dài (giống số giấy tờ, tài khoản hoặc thẻ)")
    return out


def find_injection(text: str) -> list[str]:
    """Câu trong email có dạng ra lệnh cho trợ lý. Chỉ gắn cờ; email luôn được xử lý như dữ liệu."""
    folded = fold(text)
    return [m.group(0) for p in load_taxonomy()["mau_chi_dan_la"] if (m := re.search(p, folded))]


# ------------------------------------------------------------------ kiểm bằng chứng


def evidence_in_text(evidence: str, text: str) -> bool:
    """Câu "bằng chứng" LLM trích ra có thật sự nằm trong email không (chống bịa). So sau khi bỏ dấu và gộp khoảng trắng."""
    ev = fold(evidence).strip(" .\"'“”…")
    return len(ev) >= 4 and ev in fold(text)


# ------------------------------------------------------------------ kiểm nháp

_CITE = re.compile(r"\[(\d+)\]")
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def strip_citations(s: str) -> str:
    return _CITE.sub("", s)


def cited(body: str) -> list[int]:
    """Các số nguồn [n] xuất hiện trong thân thư, theo thứ tự xuất hiện."""
    return [int(n) for n in _CITE.findall(body)]


def check_draft(body: str, *, source_text: str, n_sources: int, expect_citation: bool) -> list[str]:
    """Các điều cần người duyệt xem lại trong thân nháp. Rỗng = qua hết kiểm tra tự động.

    Số trong nháp phải có trong email hoặc nguồn (đối chiếu bằng generate.unsupported_numbers ở service)."""
    reasons: list[str] = []
    cites = cited(body)
    bad = sorted({n for n in cites if not 1 <= n <= n_sources})
    if bad:
        reasons.append("Nháp trích dẫn nguồn không có: " + ", ".join(f"[{n}]" for n in bad) + ".")
    if expect_citation and n_sources and not cites:
        reasons.append("Nháp trả lời theo quy định nhưng không ghi nguồn trích dẫn.")
    for u in _URL.findall(body):
        if u.rstrip(".,;)") not in source_text:
            reasons.append("Nháp có đường link không có trong email hoặc nguồn: bỏ hoặc kiểm tra lại.")
            break
    hit = matched_keywords(body, load_taxonomy()["tu_cam_hua"])
    if hit:
        reasons.append(f"Nháp có lời hứa hoặc cam kết (\"{hit[0]}\"): chỉ người có thẩm quyền được nói điều này.")
    return reasons
