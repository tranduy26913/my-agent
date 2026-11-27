"""Tìm thay đổi giữa hai phiên bản văn bản: HOÀN TOÀN TẤT ĐỊNH, không LLM (docs/09 mục 5, bước 4 và 5).

    ghép cặp các Điều  ->  phân loại (thêm/bỏ/sửa/di chuyển/giữ nguyên)  ->  diff từng dòng và từng từ
    ->  mức độ do CODE tính từ nội dung thay đổi

Mức độ không do LLM quyết (khác bản đầu của docs/09): model 4B gán mức theo văn phong chứ không theo hệ quả. Mức
được tính từ những gì đổi: con số, từ mang tính bắt buộc hay giới hạn, thêm/bỏ cả Điều. Lý do luôn kèm theo.
"""

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import TYPE_CHECKING

from app.compare.structure import Unit, norm_title

if TYPE_CHECKING:
    from app.compare.explain import Explanation

THEM, BO, SUA, DI_CHUYEN, GIU_NGUYEN = "them", "bo", "sua", "di_chuyen", "giu_nguyen"
CAO, TRUNG_BINH, THAP = "cao", "trung_binh", "thap"
LEVEL_RANK = {CAO: 0, TRUNG_BINH: 1, THAP: 2}

# Ngưỡng ghép cặp (đã thử trên QC-002 -> QC-003; xem tests/test_compare_diff.py)
SAME_NUMBER_TITLE = 0.5  # cùng số Điều: tiêu đề chứa nhau từ ngần này thì coi là cùng một Điều
SAME_NUMBER_CONTENT = 0.3  # ... hoặc nội dung giống ngần này
PAIR_SCORE = 0.45  # ghép theo điểm tổng hợp
PAIR_MIN_CONTENT = 0.15  # chỉ giống tiêu đề (từ chung chung như "nghỉ") là chưa đủ
LINE_PAIR = 0.45  # hai dòng được coi là cùng một khoản đã sửa

# Con số là MỘT từ (30/6, 0,5, 1.234) để "30/6" -> "31/3" ra một thay đổi chứ không vỡ thành hai
_NUMBER = r"\d+(?:[.,/]\d+)*"
_TOKEN = re.compile(rf"{_NUMBER}|\s+|\w+|[^\w\s]", re.UNICODE)
_NUM = re.compile(_NUMBER)
# Từ đơn vị đi liền con số. Chỉ nhận danh sách này: "01 của", "03 liên" không phải đơn vị
UNITS = frozenset("ngày tháng năm giờ phút tuần quý lần người đợt kỳ đồng vnđ usd triệu nghìn tỷ bậc".split())
_UNIT = re.compile(r"^(?:\s*(%)|\s+([^\W\d_]+))", re.UNICODE)
_REF = re.compile(r"(?:khoản|điểm|điều|chương|mục|phụ lục)\s+$", re.IGNORECASE)  # "khoản 2": tham chiếu, không phải con số
_MARKER = re.compile(r"^\s*\d+\.(?=\s|$)")  # số thứ tự khoản "1." ở đầu dòng: không phải con số của nội dung
_KHOAN = re.compile(r"^(\d+)\.\s")
# Từ mang tính bắt buộc, cấm, giới hạn, thời hạn: đổi chúng thường là đổi nghĩa vụ
MODAL = ("phải", "không được", "bắt buộc", "tối đa", "tối thiểu", "ít nhất", "cấm", "nghiêm cấm", "được phép",
         "trước", "sau", "quá", "không quá", "chỉ")


# ------------------------------------------------------------------ kiểu dữ liệu


@dataclass
class Segment:
    op: str  # equal | insert | delete
    text: str


@dataclass
class Line:
    kieu: str  # giu | sua | them | bo
    khoan: str | None
    truoc: str
    sau: str
    segments: list[Segment] = field(default_factory=list)  # chỉ có khi kieu == sua


@dataclass
class Change:
    index: int  # thứ tự đọc
    loai: str
    trai: Unit | None
    phai: Unit | None
    doi_so: bool = False
    doi_ten: bool = False
    doi_cho: bool = False
    do_giong: float = 0.0
    lines: list[Line] = field(default_factory=list)
    so_thay_doi: list[tuple[str, str]] = field(default_factory=list)  # (trước, sau) ví dụ ("12 ngày", "14 ngày")
    muc_do: str = THAP
    ly_do_muc_do: list[str] = field(default_factory=list)
    giai_thich: "Explanation | None" = None  # do LLM viết sau, đã qua kiểm số (explain.py)

    @property
    def label(self) -> str:
        u = self.phai or self.trai
        return u.label if u else ""


# ------------------------------------------------------------------ độ giống


def _words(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if not t.isspace()]


def similarity(a: str, b: str) -> float:
    """Dice trên cặp từ liền nhau: 0..1, tính O(n), đủ để ghép Điều/dòng mà không cần embedding."""
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return 0.0
    if len(wa) < 2 or len(wb) < 2:
        sa, sb = set(wa), set(wb)
        return len(sa & sb) / len(sa | sb)
    ga = {(wa[i], wa[i + 1]) for i in range(len(wa) - 1)}
    gb = {(wb[i], wb[i + 1]) for i in range(len(wb) - 1)}
    return 2 * len(ga & gb) / (len(ga) + len(gb))


def title_containment(a: str, b: str) -> float:
    """Tỉ lệ từ của tiêu đề ngắn hơn nằm trong tiêu đề dài hơn: "Phép tồn" nằm trọn trong "Phép tồn và tạm ứng phép"."""
    sa, sb = set(norm_title(a).split()), set(norm_title(b).split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


# ------------------------------------------------------------------ ghép cặp Điều


def match_units(left: list[Unit], right: list[Unit]) -> list[tuple[Unit | None, Unit | None]]:
    """Ghép các Điều của hai bản. Thứ tự ưu tiên: cùng tiêu đề -> cùng số Điều -> giống nhất còn lại."""
    pairs: dict[str, str] = {}  # key trái -> key phải
    used_r: set[str] = set()
    by_key_r = {u.key: u for u in right}

    def take(lu: Unit, ru: Unit) -> None:
        pairs[lu.key] = ru.key
        used_r.add(ru.key)

    # A. cùng tiêu đề (kể cả khi đổi số Điều)
    for lu in left:
        nt = norm_title(lu.title)
        if not nt or lu.key == "mo-dau":
            continue
        cands = [r for r in right if r.key not in used_r and norm_title(r.title) == nt]
        if cands:
            take(lu, min(cands, key=lambda r: (r.so != lu.so, abs(r.ordinal - lu.ordinal))))

    # B. cùng số Điều, tiêu đề hoặc nội dung còn giống nhau
    for lu in left:
        if lu.key in pairs or lu.so is None:
            continue
        ru = by_key_r.get(lu.key)
        if ru and ru.key not in used_r and (
            title_containment(lu.title, ru.title) >= SAME_NUMBER_TITLE
            or similarity(lu.text, ru.text) >= SAME_NUMBER_CONTENT
        ):
            take(lu, ru)

    # C. phần còn lại: ghép tham lam theo điểm cao nhất (Điều bị đánh số lại hoặc chuyển chỗ)
    cands = []
    for lu in left:
        if lu.key in pairs:
            continue
        for ru in right:
            if ru.key in used_r:
                continue
            content = similarity(lu.text, ru.text)
            score = 0.4 * title_containment(lu.title, ru.title) + 0.6 * content
            if score >= PAIR_SCORE and content >= PAIR_MIN_CONTENT:
                cands.append((score, lu, ru))
    for _, lu, ru in sorted(cands, key=lambda c: -c[0]):
        if lu.key not in pairs and ru.key not in used_r:
            take(lu, ru)

    right_by_key = {u.key: u for u in right}
    out: list[tuple[Unit | None, Unit | None]] = [(lu, right_by_key[pairs[lu.key]] if lu.key in pairs else None)
                                                  for lu in left]
    out += [(None, ru) for ru in right if ru.key not in used_r]
    return out


def _lis_members(seq: list[int]) -> set[int]:
    """Vị trí các phần tử thuộc một dãy con tăng dài nhất: phần tử ngoài dãy này là phần tử đã đổi chỗ."""
    n = len(seq)
    best = [1] * n
    prev = [-1] * n
    for i in range(n):
        for j in range(i):
            if seq[j] < seq[i] and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    if not n:
        return set()
    i = max(range(n), key=lambda k: best[k])
    keep = set()
    while i != -1:
        keep.add(i)
        i = prev[i]
    return keep


# ------------------------------------------------------------------ diff dòng và từ


def word_diff(a: str, b: str) -> list[Segment]:
    ta, tb = _TOKEN.findall(a), _TOKEN.findall(b)
    segs: list[Segment] = []

    def push(op: str, toks: list[str]) -> None:
        if not toks:
            return
        text = "".join(toks)
        if segs and segs[-1].op == op:
            segs[-1].text += text
        else:
            segs.append(Segment(op, text))

    for tag, i1, i2, j1, j2 in SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        if tag == "equal":
            push("equal", ta[i1:i2])
        else:
            push("delete", ta[i1:i2])
            push("insert", tb[j1:j2])
    return segs


def _khoan(line: str) -> str | None:
    m = _KHOAN.match(line)
    return f"Khoản {m.group(1)}" if m else None


def _align_block(a_lines: list[str], b_lines: list[str]) -> list[tuple[str | None, str | None]]:
    """Một khối dòng bị thay: ghép từng dòng cũ với dòng mới giống nhất, giữ nguyên thứ tự."""
    out: list[tuple[str | None, str | None]] = []
    j0 = 0
    for a in a_lines:
        best, best_j = 0.0, -1
        for j in range(j0, len(b_lines)):
            s = similarity(a, b_lines[j])
            if s > best:
                best, best_j = s, j
        if best >= LINE_PAIR:
            out += [(None, b_lines[k]) for k in range(j0, best_j)]  # dòng mới chen vào trước
            out.append((a, b_lines[best_j]))
            j0 = best_j + 1
        else:
            out.append((a, None))
    out += [(None, b_lines[k]) for k in range(j0, len(b_lines))]
    return out


def diff_lines(a: str, b: str) -> list[Line]:
    la, lb = a.splitlines(), b.splitlines()
    out: list[Line] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, la, lb, autojunk=False).get_opcodes():
        if tag == "equal":
            out += [Line("giu", _khoan(x), x, x) for x in la[i1:i2]]
            continue
        for x, y in _align_block(la[i1:i2], lb[j1:j2]):
            if x is not None and y is not None:
                out.append(Line("sua", _khoan(y) or _khoan(x), x, y, word_diff(x, y)))
            elif x is not None:
                out.append(Line("bo", _khoan(x), x, ""))
            else:
                out.append(Line("them", _khoan(y or ""), "", y or ""))
    return out


# ------------------------------------------------------------------ số và mức độ


def _unit(rest: str) -> str:
    m = _UNIT.match(rest)
    if not m:
        return ""
    if m.group(1):
        return "%"
    return m.group(2) if m.group(2).lower() in UNITS else ""


def _phrases(text: str, tail: str = "", line_start: bool = False) -> list[str]:
    """Mỗi con số trong `text` kèm từ đơn vị liền sau ("14 ngày"). Số đứng cuối đoạn thì lấy từ ở `tail`.
    `line_start`: `text` mở đầu một dòng, nên "2." ở đầu là số thứ tự khoản và bị bỏ qua."""
    if line_start:
        m = _MARKER.match(text)
        text = text[m.end():] if m else text
    out = []
    for m in _NUM.finditer(text):
        if _REF.search(text[:m.start()]):
            continue
        rest = text[m.end():]
        u = _unit(rest if rest.strip() else tail)
        out.append(f"{m.group(0)} {u}".rstrip() if u != "%" else f"{m.group(0)}%")
    return out


def number_changes(lines: list[Line]) -> list[tuple[str, str]]:
    """Các con số đổi giữa hai bản, kèm từ đơn vị liền sau: [("12 ngày", "14 ngày")]. Số mới thêm hoặc bị bỏ
    đi một mình thì bên còn lại là chuỗi rỗng."""
    out: list[tuple[str, str]] = []

    def pair(old: list[str], new: list[str]) -> None:
        for i in range(max(len(old), len(new))):
            out.append((old[i] if i < len(old) else "", new[i] if i < len(new) else ""))

    for ln in lines:
        if ln.kieu == "sua":
            segs = ln.segments
            for i, s in enumerate(segs):
                if s.op == "delete":
                    nxt = segs[i + 1] if i + 1 < len(segs) and segs[i + 1].op == "insert" else None
                    after = i + (2 if nxt else 1)
                    tail = segs[after].text if after < len(segs) and segs[after].op == "equal" else ""
                    pair(_phrases(s.text, tail, i == 0), _phrases(nxt.text, tail, i == 0) if nxt else [])
                elif s.op == "insert" and (i == 0 or segs[i - 1].op != "delete"):
                    tail = segs[i + 1].text if i + 1 < len(segs) and segs[i + 1].op == "equal" else ""
                    pair([], _phrases(s.text, tail, i == 0))
        elif ln.kieu == "bo":
            pair(_phrases(ln.truoc, line_start=True), [])
        elif ln.kieu == "them":
            pair([], _phrases(ln.sau, line_start=True))
    return out


def _modal_changes(lines: list[Line]) -> list[str]:
    found = []
    for ln in lines:
        if ln.kieu != "sua":
            continue
        changed = " ".join(s.text for s in ln.segments if s.op != "equal").lower()
        found += [w for w in MODAL if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", changed)]
    return sorted(set(found))


def _changed_words(lines: list[Line]) -> int:
    n = 0
    for ln in lines:
        if ln.kieu == "sua":
            n += sum(len(_words(s.text)) for s in ln.segments if s.op != "equal")
        elif ln.kieu in ("them", "bo"):
            n += len(_words(ln.truoc or ln.sau))
    return n


def rate(ch: Change) -> None:
    """Gán muc_do và lý do. Quy tắc nằm hết ở đây để đọc là hiểu và test được."""
    why: list[str] = []
    if ch.loai in (THEM, BO):
        u = ch.phai or ch.trai
        verb = "Thêm mới" if ch.loai == THEM else "Bỏ hẳn"
        ch.muc_do, why = CAO, [f"{verb} cả {u.label if u else 'một mục'}"]
    elif ch.loai == SUA:
        nums = ch.so_thay_doi
        modal = _modal_changes(ch.lines)
        words = _changed_words(ch.lines)
        if nums:
            ch.muc_do = CAO
            why.append("Đổi con số: " + "; ".join(f"{a or '(không có)'} → {b or '(bỏ)'}" for a, b in nums[:4]))
        if modal:
            ch.muc_do = CAO
            why.append("Đổi từ chỉ nghĩa vụ hoặc giới hạn: " + ", ".join(modal))
        if ch.muc_do != CAO:
            ch.muc_do = TRUNG_BINH if words >= 5 else THAP
            why.append(f"Sửa {words} từ, không đổi con số" if words else "Sửa nhỏ")
    else:  # di chuyển hoặc giữ nguyên
        ch.muc_do = THAP
        why.append("Nội dung không đổi, chỉ đổi số hoặc vị trí" if ch.loai == DI_CHUYEN else "Không đổi")
    if ch.loai == SUA and (ch.phai or ch.trai).key == "mo-dau" and ch.muc_do == CAO:
        # Số hiệu, ngày ban hành, "thay thế văn bản..." đổi ở MỌI bản mới: không phải thay đổi về nội dung quy định
        ch.muc_do = TRUNG_BINH
        why = ["Phần mở đầu (số hiệu, ngày ban hành) thường đổi theo mỗi bản"] + why
    ch.ly_do_muc_do = why


# ------------------------------------------------------------------ luồng chính


def compare_units(left: list[Unit], right: list[Unit]) -> list[Change]:
    """Mọi thay đổi theo thứ tự đọc (bản phải trước; mục bị bỏ chen vào sau mục đứng trước nó ở bản trái).
    Mục giữ nguyên cũng được trả về (loai = giu_nguyen) để người dùng thấy đã đối chiếu."""
    pairs = match_units(left, right)

    # vị trí tương đối: các cặp không nằm trong dãy tăng dài nhất là đã đổi chỗ
    paired = [(lu, ru) for lu, ru in pairs if lu and ru]
    keep = _lis_members([ru.ordinal for lu, ru in sorted(paired, key=lambda p: p[0].ordinal)])
    moved = {lu.key for i, (lu, _) in enumerate(sorted(paired, key=lambda p: p[0].ordinal)) if i not in keep}

    changes: list[tuple[float, Change]] = []
    for lu, ru in pairs:
        if lu and ru:
            doi_so = lu.so != ru.so
            doi_ten = norm_title(lu.title) != norm_title(ru.title)
            doi_cho = lu.key in moved
            ch = Change(0, GIU_NGUYEN, lu, ru, doi_so, doi_ten, doi_cho, round(similarity(lu.text, ru.text), 3))
            if lu.text == ru.text:
                ch.loai = DI_CHUYEN if (doi_so or doi_ten or doi_cho) else GIU_NGUYEN
                ch.lines = [Line("giu", _khoan(x), x, x) for x in ru.text.splitlines()]
            else:
                ch.loai = SUA
                ch.lines = diff_lines(lu.text, ru.text)
                ch.so_thay_doi = number_changes(ch.lines)
            pos = float(ru.ordinal)
        elif ru:
            ch = Change(0, THEM, None, ru, lines=[Line("them", _khoan(x), "", x) for x in ru.text.splitlines()])
            pos = float(ru.ordinal)
        else:
            assert lu is not None
            ch = Change(0, BO, lu, None, lines=[Line("bo", _khoan(x), x, "") for x in lu.text.splitlines()])
            before = [r for p, r in pairs if p and r and p.ordinal < lu.ordinal]
            pos = (max(r.ordinal for r in before) + 0.5) if before else -0.5
        rate(ch)
        changes.append((pos, ch))

    out = [c for _, c in sorted(changes, key=lambda t: t[0])]
    for i, c in enumerate(out):
        c.index = i
    return out


def counts(changes: list[Change]) -> dict[str, int]:
    c = {k: 0 for k in (THEM, BO, SUA, DI_CHUYEN, GIU_NGUYEN)}
    for ch in changes:
        c[ch.loai] += 1
    return c


def paired_ratio(changes: list[Change]) -> float:
    """Tỉ lệ Điều của bản ngắn hơn đã ghép được. Thấp nghĩa là hai văn bản không phải hai phiên bản của nhau."""
    both = sum(1 for c in changes if c.trai and c.phai)
    n_left = sum(1 for c in changes if c.trai)
    n_right = sum(1 for c in changes if c.phai)
    smaller = min(n_left, n_right)
    return both / smaller if smaller else 0.0
