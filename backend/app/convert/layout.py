"""Bộ dựng (docs/18 mục 11.2, phần A và B): dạng trung gian -> cây bố cục. Code tất định, không model.

Chính sách lề: ĐO được thì giữ (đường 1 phải giữ đúng bản gốc); chỉ khi số đo vô lý mới dùng mặc định NĐ30.
Đường 2 (scan) sẽ làm tròn về khoảng NĐ30 vì số đo trên ảnh có nhiễu.

Các vùng của một văn bản hành chính:
- Phần đầu thể thức (trang đầu): hai cột (tên cơ quan, số ký hiệu, trích yếu | quốc hiệu, tiêu ngữ, địa danh-ngày)
  -> bảng 2 cột không viền, mỗi cột căn giữa quanh TRỤC của chính nó.
- Khối ký (sau "Nơi nhận:"): nơi nhận bên trái, chức vụ + chữ ký + con dấu + họ tên bên phải -> bảng 2 cột không viền.
- Bảng dữ liệu có kẻ (PyMuPDF find_tables) -> bảng có viền, ô gộp.
- Còn lại là thân: ghép dòng thành đoạn, suy căn lề, thụt dòng, khoảng cách từ toạ độ.
"""

import difflib
import re
import statistics
import unicodedata
from collections import Counter

from app.convert.model import (
    Cell,
    DocLayout,
    GridTable,
    Image,
    Line,
    PageIn,
    Para,
    Picture,
    Rule,
    Run,
    Section,
    Table,
)

PT_PER_MM = 72 / 25.4
ND30_DEFAULT_MM = (20.0, 20.0, 30.0, 15.0)  # trên, dưới, trái, phải
# Nới vùng chữ thêm vài pt: Word đo chữ hơi rộng hơn trình tạo PDF, dòng vừa khít sẽ bị đẩy chữ cuối xuống dòng
# (đo bằng app.ocr.eval_render, xem docs/18 mục 11.4).
WIDTH_SLACK = float(__import__("os").environ.get("CONVERT_WIDTH_SLACK", "8"))

ROLES = [
    ("chu_ky_so", re.compile(r"^(Người ký|Email|Cơ quan|Thời gian ký)\s*:")),
    ("quoc_hieu", re.compile(r"CỘNG H[OÒ][AÀ] XÃ HỘI CHỦ NGHĨA VIỆT NAM", re.I)),
    ("tieu_ngu", re.compile(r"^Độc lập\s*[-–]\s*Tự do\s*[-–]\s*Hạnh phúc", re.I)),
    ("so_ky_hieu", re.compile(r"^Số\s*:")),
    ("dia_danh_ngay", re.compile(r",\s*ngày\s+\S*\s*tháng")),
    ("trich_yeu", re.compile(r"^V/v\b")),
    ("noi_nhan", re.compile(r"^Nơi nhận\s*:")),
    ("ten_loai", re.compile(r"^(QUYẾT ĐỊNH|THÔNG BÁO|KẾ HOẠCH|TỜ TRÌNH|BÁO CÁO|CHỈ THỊ|NGHỊ QUYẾT|CÔNG ĐIỆN|"
                            r"GIẤY MỜI|BIÊN BẢN|QUY CHẾ|QUY ĐỊNH|HƯỚNG DẪN|CHƯƠNG TRÌNH|PHƯƠNG ÁN|ĐỀ ÁN)\b")),
]


# Nhận vai trò KHÔNG CẦN ĐÚNG DẤU (đường 2: OCR hay sai dấu chữ IN HOA, vd "CÔNG HOÀ", "CHÍNH PHÚ"): so trên chữ đã
# bỏ dấu, viết hoa. Quốc hiệu và tiêu ngữ là chữ cố định nên so độ giống với bản chuẩn.
CANON = {"quoc_hieu": "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "tieu_ngu": "Độc lập - Tự do - Hạnh phúc"}
ROLES_FOLD = [
    ("chu_ky_so", re.compile(r"^(NGUOI KY|EMAIL|CO QUAN|THOI GIAN KY)\s*:")),
    ("so_ky_hieu", re.compile(r"^S\S{0,2}\s*:\s*\S*\d")),  # "Sб: 7795/..." (OCR đọc sai chữ ố)
    ("dia_danh_ngay", re.compile(r",\s*NGAY\s+\S*\s*THANG")),
    ("trich_yeu", re.compile(r"^V/V\b")),
    ("noi_nhan", re.compile(r"^NOI NHAN\s*:")),
]


def fold(text: str) -> str:
    t = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[–—-]", "-", t.upper())
    return " ".join(t.split())


def role_of(text: str) -> str:
    t = text.strip()
    for name, rx in ROLES:
        if rx.search(t):
            return name
    f = fold(t)
    for name, canon in CANON.items():
        c = fold(canon)
        if abs(len(f) - len(c)) <= 6 and difflib.SequenceMatcher(None, f, c).ratio() >= 0.85:
            return name
    for name, rx in ROLES_FOLD:
        if rx.search(f):
            return name
    return ""


def _is_page_number(l: Line, h: float) -> bool:
    t = l.text.strip()
    return t.isdigit() and len(t) <= 3 and (l.y0 < 0.1 * h or l.y1 > 0.92 * h)


def _runs(lines: list[Line], sep: str = " ") -> list[Run]:
    """Ký tự -> run theo kiểu chữ. Dòng nối nhau bằng dấu cách; bỏ khoảng trắng đầu/cuối dòng."""
    out: list[Run] = []
    for k, l in enumerate(lines):
        chars = list(l.chars)
        while chars and not chars[0].c.strip():
            chars.pop(0)
        while chars and not chars[-1].c.strip():
            chars.pop()
        if k and chars and out:
            out[-1] = Run(out[-1].text + sep, out[-1].style)
        for ch in chars:
            if out and out[-1].style == ch.style:
                out[-1] = Run(out[-1].text + ch.c, ch.style)
            elif out and not ch.c.strip():
                out[-1] = Run(out[-1].text + ch.c, out[-1].style)  # khoảng trắng theo kiểu chữ trước nó
            else:
                out.append(Run(ch.c, ch.style))
    return out


# ---------- thống kê trang ----------

def _body_edges(lines: list[Line], width: float) -> tuple[float, float]:
    """Lề chữ trái (mép trái phổ biến nhất của dòng dài) và lề chữ phải (phân vị 90 của mép phải dòng dài)."""
    long = [l for l in lines if l.x1 - l.x0 > 0.5 * width]
    if len(long) < 3:
        long = lines
    if not long:
        return 0.15 * width, 0.9 * width
    # Mép trái: mép NHỎ NHẤT trong các mép hay gặp. Không lấy mép phổ biến nhất: văn bản nhiều đoạn ngắn thì dòng đầu
    # đoạn (thụt 1–1,27 cm) có thể nhiều hơn dòng tiếp nối (19-qd: 44 dòng ở 128 pt, 38 dòng ở 99 pt).
    counts = Counter(round(l.x0) for l in long)
    top = counts.most_common(1)[0][1]
    left = min(x for x, n in counts.items() if n >= 0.3 * top)
    rights = sorted(l.x1 for l in long)
    right = rights[min(len(rights) - 1, int(0.9 * len(rights)))]
    return float(left), float(right)


def _pitch(lines: list[Line]) -> float:
    """Bước dòng phổ biến (pt) giữa hai dòng liên tiếp cùng cỡ trong thân."""
    steps = [b.y0 - a.y0 for a, b in zip(lines, lines[1:])
             if a.page == b.page and abs(a.size - b.size) < 0.6 and 0.9 * a.size < b.y0 - a.y0 < 1.6 * a.size]
    return statistics.median(steps) if steps else 0.0


# ---------- vùng phần đầu và khối ký ----------

def _split_columns(lines: list[Line]) -> tuple[list[Line], list[Line], float] | None:
    """Chia một nhóm dòng thành hai cột bằng KHE DỌC không dòng nào cắt qua (XY-cut một lần)."""
    if len(lines) < 2:
        return None
    lo = min(l.x0 for l in lines)
    hi = max(l.x1 for l in lines)
    best = None
    for x in range(int(lo) + 1, int(hi)):
        if any(l.x0 < x < l.x1 for l in lines):
            continue
        left = [l for l in lines if l.x1 <= x]
        right = [l for l in lines if l.x0 >= x]
        if left and right:
            gap_lo = max(l.x1 for l in left)
            gap_hi = min(l.x0 for l in right)
            if best is None or gap_hi - gap_lo > best[2] - best[1]:
                best = (x, gap_lo, gap_hi)
    if best is None:
        return None
    s = (best[1] + best[2]) / 2
    return [l for l in lines if l.x1 <= s], [l for l in lines if l.x0 >= s], s


def find_header(lines: list[Line], height: float) -> tuple[list[Line], list[Line], float] | None:
    """Phần đầu thể thức ở đầu trang: các dòng từ trên xuống tới khi gặp dòng cắt qua khe hai cột hoặc khe dọc lớn."""
    top = sorted([l for l in lines if l.y0 < 0.4 * height and l.role != "chu_ky_so"], key=lambda l: (l.y0, l.x0))
    if len(top) < 2:
        return None
    # khe chia cột lấy từ hàng đầu tiên có hai dòng đứng cạnh nhau
    first = None
    for i, a in enumerate(top[:6]):
        for b in top[i + 1:8]:
            if min(a.y1, b.y1) - max(a.y0, b.y0) > 0.3 * min(a.y1 - a.y0, b.y1 - b.y0) and (a.x1 < b.x0 or b.x1 < a.x0):
                first = (a, b) if a.x0 < b.x0 else (b, a)
                break
        if first:
            break
    if not first:
        return None
    s = (first[0].x1 + first[1].x0) / 2
    group: list[Line] = []
    for l in top:
        if l.y0 < first[0].y0 - 2 * l.size:
            continue
        crosses = l.x0 < s < l.x1
        gap = l.y0 - max((g.y1 for g in group), default=l.y0)
        if crosses or gap > 1.6 * l.size:
            break
        group.append(l)
    cols = _split_columns(group)
    if not cols or not cols[0] or not cols[1]:
        return None
    return cols


def find_signature(lines: list[Line]) -> tuple[list[Line], list[Line], float, float] | None:
    """Khối ký: từ dòng "Nơi nhận:" xuống cuối trang; bên phải là chức vụ, họ tên (bắt đầu cao hơn một chút cũng được)."""
    nn = next((l for l in lines if l.role == "noi_nhan"), None)
    if nn is None:
        return None
    zone = [l for l in lines if l.page == nn.page and l.y0 >= nn.y0 - 1.5 * nn.size]
    zone.sort(key=lambda l: (l.y0, l.x0))
    left = [l for l in zone if l.x0 < nn.x0 + 3 * nn.size and l.y0 >= nn.y0 - 2]
    right = [l for l in zone if l not in left]
    if not right:
        return None
    # khe chia: giữa mép phải của các dòng bên trái CÙNG HÀNG với bên phải và mép trái bên phải
    r_lo, r_hi = min(l.y0 for l in right), max(l.y1 for l in right)
    beside = [l for l in left if l.y1 > r_lo and l.y0 < r_hi] or left
    s = (max(l.x1 for l in beside) + min(l.x0 for l in right)) / 2
    if s <= max(l.x1 for l in beside) or any(l.x0 < s < l.x1 for l in right):
        return None
    top = min(l.y0 for l in zone)
    return left, right, s, top


# ---------- ghép dòng thành đoạn ----------

def _align(lines: list[Line], L: float, R: float) -> str:
    size = statistics.median(l.size for l in lines)
    tol = 0.6 * size
    mid = (L + R) / 2
    if len(lines) >= 2:
        if all(l.x1 >= R - tol for l in lines[:-1]):
            return "justify"
        if all(abs(l.cx - mid) <= 1.5 * tol for l in lines):
            return "center"
        return "left"
    l = lines[0]
    if abs(l.cx - mid) <= 1.5 * tol and l.x0 > L + 1.5 * size:
        return "center"
    if l.x1 >= R - tol and l.x0 > L + 3 * size:
        return "right"
    if l.x1 >= R - tol:
        return "justify"
    return "left"


def _pitch_for(size: float, pitch: float) -> float | None:
    """Bước dòng của thân chỉ áp cho chữ cỡ gần cỡ thân; chữ nhỏ (ô chữ ký số, ghi chú) để giãn dòng đơn."""
    return pitch if pitch and size >= 0.75 * pitch / 1.15 else None


def _para(lines: list[Line], L: float, R: float, pitch: float, space_before: float) -> Para:
    align = _align(lines, L, R)
    left_ind = first_ind = 0.0
    if align in ("left", "justify"):
        if len(lines) >= 2:
            left_ind = lines[1].x0 - L
            first_ind = lines[0].x0 - lines[1].x0
        else:
            first_ind = lines[0].x0 - L
    left_ind = 0.0 if abs(left_ind) < 1.5 else left_ind
    first_ind = 0.0 if abs(first_ind) < 1.5 else first_ind
    steps = [b.y0 - a.y0 for a, b in zip(lines, lines[1:]) if a.page == b.page]
    lp = statistics.median(steps) if steps else _pitch_for(lines[0].size, pitch)
    p = Para(_runs(lines), align, left_indent=left_ind, first_indent=first_ind,
             space_before=max(0.0, round(space_before, 1)), line_pitch=lp)
    p.role = role_of(p.text)
    return p


def make_paras(lines: list[Line], L: float, R: float, pitch: float, prev_bottom: float | None) -> list[Para]:
    """Ghép dòng liên tiếp thành đoạn. Ngắt đoạn khi: khe dọc lớn, đổi kiểu chữ, dòng trước ngắn (đã hết đoạn),
    dòng này thụt vào so với dòng tiếp nối của đoạn. Đoạn được nối qua trang nếu dòng cuối trang trước chạm lề phải."""
    out: list[Para] = []
    cur: list[Line] = []
    gap_before = 0.0
    base_gap = max(0.0, pitch - statistics.median([l.y1 - l.y0 for l in lines])) if (pitch and lines) else 1.0
    for l in lines:
        if cur:
            p = cur[-1]
            size = l.size
            same_page = l.page == p.page
            gap = (l.y0 - p.y1) if same_page else 0.0
            cont_x = cur[1].x0 if len(cur) >= 2 else L
            new = (
                (l.group >= 0 and p.group >= 0 and l.group != p.group)
                or (same_page and gap > base_gap + 0.3 * size)
                or abs(l.size - p.size) > 0.6
                or l.bold != p.bold
                or p.x1 < R - 1.5 * size
                or l.x0 > cont_x + 0.5 * size
                or (len(cur) == 1 and l.x0 < cur[0].x0 - 0.5 * size and _align(cur, L, R) == "center")
                or role_of(l.text) in ("noi_nhan", "chu_ky_so")
            )
            if new:
                out.append(_para(cur, L, R, pitch, gap_before))
                gap_before = (gap - base_gap) if same_page else 0.0
                cur = []
        elif prev_bottom is not None and l.y0 > prev_bottom:
            gap_before = l.y0 - prev_bottom - base_gap
        cur.append(l)
    if cur:
        out.append(_para(cur, L, R, pitch, gap_before))
    return out


def _column_items(lines: list[Line], pics: list[Picture], x0: float, x1: float, top: float, pitch: float,
                  centre: bool = True, rules: list[Rule] = ()) -> list:
    """Nội dung một ô của bảng không viền: mỗi dòng một đoạn (giữ đúng chỗ xuống dòng của bản gốc), căn giữa nếu
    tâm dòng gần tâm ô, không thì căn trái với thụt bằng khoảng cách tới mép ô; ảnh chen theo vị trí dọc."""
    mid = (x0 + x1) / 2
    items: list = []
    prev = top
    for obj in sorted(list(lines) + list(pics) + list(rules), key=lambda o: o.bbox[1]):
        y0, y1 = obj.bbox[1], obj.bbox[3]
        sb = max(0.0, round(y0 - prev - 1.0, 1))
        if isinstance(obj, Rule):
            items.append(rule_para(obj, x0, x1, sb))
            prev = max(prev, y1)
            continue
        if isinstance(obj, Picture):
            items.append(Image(obj.png, obj.bbox[2] - obj.bbox[0], obj.bbox[3] - obj.bbox[1], "center", sb))
            prev = max(prev, y1)
            continue
        lp = _pitch_for(obj.size, pitch)
        if centre and abs(obj.cx - mid) <= max(3.0, 0.5 * obj.size):
            p = Para(_runs([obj]), "center", space_before=sb, line_pitch=lp)
        else:
            p = Para(_runs([obj]), "left", left_indent=max(0.0, obj.x0 - x0), space_before=sb, line_pitch=lp)
        p.role = role_of(p.text)
        items.append(p)
        prev = y1
    return items


def rule_para(r: Rule, x0: float, x1: float, space_before: float) -> Para:
    return Para([], "left", left_indent=max(0.0, r.bbox[0] - x0), right_indent=max(0.0, x1 - r.bbox[2]),
                space_before=space_before, rule=True, role="duong_ke")


def two_col_table(left: list[Line], right: list[Line], s: float, L: float, page_w: float, pitch: float,
                  role: str, pics: list[Picture] = (), centred_left: bool = True, rules: list[Rule] = ()) -> Table:
    """Bảng 2 cột không viền. Mỗi cột rộng sao cho TÂM cột trùng trục căn giữa của các dòng trong cột đó."""
    top = min(l.y0 for l in left + right)
    if centred_left:
        cl = statistics.median(l.cx for l in left)
        lx0 = min(2 * cl - s, min(l.x0 for l in left) - 1)
    else:
        lx0 = min(L, min(l.x0 for l in left))
    cr = statistics.median(l.cx for l in right if l.text.strip())
    rx1 = max(2 * cr - s, max(l.x1 for l in right) + 1)
    rx1 = min(rx1, page_w - 10)
    rl = [r for r in rules if (r.bbox[0] + r.bbox[2]) / 2 < s]
    rr = [r for r in rules if (r.bbox[0] + r.bbox[2]) / 2 >= s]
    cells = [
        Cell(_column_items(left, [], lx0, s, top, pitch, rules=rl), 0, 0),
        Cell(_column_items(right, list(pics), s, rx1, top, pitch, rules=rr), 0, 1),
    ]
    return Table([s - lx0, rx1 - s], 1, cells, borders=False, indent=lx0 - L, role=role)


def grid_table(t: GridTable, lines: list[Line], pitch: float, L: float) -> Table:
    cells = []
    for r, c, rs, cs in t.cells:
        x0, x1 = t.xs[c], t.xs[c + cs]
        y0, y1 = t.ys[r], t.ys[r + rs]
        inside = sorted([l for l in lines if x0 <= l.cx <= x1 and y0 <= (l.y0 + l.y1) / 2 <= y1], key=lambda l: (l.y0, l.x0))
        paras = make_paras(inside, x0 + 2, x1 - 2, pitch, None) if inside else []
        for p in paras:  # trong ô hẹp, thụt dòng đo được hay là nhiễu
            p.first_indent = 0.0 if p.align == "center" else min(p.first_indent, 0.0)
            p.left_indent = 0.0
            p.space_before = 0.0
        cells.append(Cell(paras, r, c, rs, cs))
    widths = [b - a for a, b in zip(t.xs, t.xs[1:])]
    return Table(widths, len(t.ys) - 1, cells, borders=True, indent=t.xs[0] - L)


# ---------- toàn văn bản ----------

# Kiểu chữ chuẩn NĐ30/2020 Phụ lục I cho các thành phần thể thức (đường 2: không đọc được đậm/nghiêng/cỡ từ ảnh)
CONVERT_TEMPLATE_BOLD = __import__("os").environ.get("CONVERT_TEMPLATE_BOLD") == "1"  # thí nghiệm: ép đậm theo khuôn như trước
ROLE_STYLE = {
    "quoc_hieu": dict(size=13.0, bold=True, italic=False),
    "tieu_ngu": dict(size=14.0, bold=True, italic=False),
    "so_ky_hieu": dict(size=13.0),
    "dia_danh_ngay": dict(size=14.0, bold=False, italic=True),
    "ten_loai": dict(size=14.0, bold=True, italic=False),
    "trich_yeu": dict(size=13.0, bold=False, italic=False),
    "noi_nhan": dict(size=12.0, bold=True, italic=True),
}


def _snap_size(size: float) -> float:
    """Cỡ chữ ước từ ảnh -> cỡ NĐ30 gần nhất (chữ nhỏ dưới 10 pt như ô chữ ký số, ghi chú: giữ nguyên)."""
    if size < 10:
        return size
    if size < 12.5:
        return 12.0
    if size < 13.5:
        return 13.0
    return 14.0


def _restyle(items: list) -> None:
    """Đường 2: áp cỡ NĐ30 cho mọi run, kiểu chuẩn cho thành phần thể thức, thay quốc hiệu/tiêu ngữ bằng chữ chuẩn."""
    from dataclasses import replace

    for it in items:
        if isinstance(it, Table):
            for c in it.cells:
                _restyle(c.items)
            if it.role == "dau_the_thuc":
                _style_agency(next((c for c in it.cells if c.col == 0), None))
            continue
        if not isinstance(it, Para) or it.rule:
            continue
        role = role_of(it.text)
        it.role = role or it.role
        for k, r in enumerate(it.runs):
            st = replace(r.style, size=_snap_size(r.style.size))
            if role in ROLE_STYLE:
                st = replace(st, **ROLE_STYLE[role])
            it.runs[k] = Run(r.text, st)
        if role in CANON and it.runs:
            it.runs = [Run(CANON[role], it.runs[0].style)]


def _iter_paras(items: list):
    for it in items:
        if isinstance(it, Table):
            for c in it.cells:
                yield from _iter_paras(c.items)
        elif isinstance(it, Para) and not it.rule:
            yield it


def _scan_body_size(items: list) -> None:
    """Đường 2: cỡ ước từ ảnh của đoạn MỘT dòng hay thấp (dải mực không có chữ cao/thấp). Đoạn thân (không phải thành
    phần thể thức, cỡ >= 11) kéo về cỡ thân phổ biến nhất của văn bản (tính theo số ký tự)."""
    from collections import Counter as _C
    from dataclasses import replace

    sizes: _C = _C()
    for p in _iter_paras(items):
        if p.role not in ROLE_STYLE and p.role not in ("ten_co_quan", "chu_ky_so"):
            for r in p.runs:
                sizes[r.style.size] += len(r.text)
    if not sizes:
        return
    body = sizes.most_common(1)[0][0]
    for p in _iter_paras(items):
        if p.role in ROLE_STYLE or p.role in ("ten_co_quan", "chu_ky_so", "trich_yeu_qd"):
            continue
        p.runs = [Run(r.text, replace(r.style, size=body)) if r.style.size >= 11 else r for r in p.runs]


def _scan_abstract(items: list) -> None:
    """NĐ30: trích yếu của quyết định, thông báo... (đoạn căn giữa ngay sau tên loại) in đậm, cỡ 14."""
    from dataclasses import replace

    prev = None
    for p in _iter_paras(items):
        if prev is not None and prev.role == "ten_loai" and p.align == "center" and not p.role:
            p.runs = [Run(r.text, replace(r.style, size=14.0, bold=True, italic=False)) for r in p.runs]
            p.role = "trich_yeu_qd"
        prev = p


def _style_agency(cell) -> None:
    """Tên cơ quan (cột trái phần đầu, chữ IN HOA, trước dòng "Số:"): NĐ30 - cơ quan chủ quản thường, cơ quan ban
    hành đậm, cỡ 13. Một dòng thì coi là cơ quan ban hành."""
    from dataclasses import replace

    if cell is None:
        return
    names = []
    for it in cell.items:
        if not isinstance(it, Para) or it.rule:
            continue
        if it.role == "so_ky_hieu":
            break
        t = it.text.strip()
        if t and t == t.upper() and any(ch.isalpha() for ch in t):
            names.append(it)
    for k, p in enumerate(names):
        # dòng cuối (cơ quan ban hành) luôn đậm; dòng trên (cơ quan chủ quản) thường, nhưng giữ đậm nếu ảnh cho thấy đậm
        # (nhiều văn bản UBND in cả hai dòng đậm)
        bold = k == len(names) - 1 or len(names) == 1 or (not CONVERT_TEMPLATE_BOLD and all(r.style.bold for r in p.runs))
        p.runs = [Run(r.text, replace(r.style, size=13.0, bold=bold, italic=False)) for r in p.runs]
        p.role = "ten_co_quan"


def build(pages: list[PageIn], scan: bool = False) -> DocLayout:
    """`scan=True` (đường 2): lề làm tròn về khoảng NĐ30, cỡ và kiểu chữ theo NĐ30 (mục 11.2), không nới vùng chữ."""
    notes: list[str] = []
    for pg in pages:
        for l in pg.lines:
            l.role = role_of(l.text)
    # số trang: bỏ, thay bằng trường PAGE trong header (NĐ30: giữa, phía trên, từ trang 2)
    has_numbers = False
    for pg in pages:
        keep = [l for l in pg.lines if not _is_page_number(l, pg.height)]
        has_numbers |= len(keep) < len(pg.lines)
        pg.lines = keep
    if has_numbers:
        notes.append("Số trang trong bản gốc được thay bằng trường số trang của Word (giữa, phía trên, bỏ trang đầu).")

    # section theo hướng trang
    groups: list[list[PageIn]] = []
    for pg in pages:
        if groups and (groups[-1][0].width > groups[-1][0].height) == (pg.width > pg.height):
            groups[-1].append(pg)
        else:
            groups.append([pg])

    sections = []
    header_done = False
    for gi, grp in enumerate(groups):
        all_lines = [l for pg in grp for l in pg.lines if l.role != "chu_ky_so"]
        W, H = grp[0].width, grp[0].height
        L, R = _body_edges(all_lines, W)
        body_sorted = sorted(all_lines, key=lambda l: (l.page, l.y0))
        pitch = _pitch(body_sorted)
        first_top = min((l.y0 for l in grp[0].lines), default=20 * PT_PER_MM)
        m_top = max(5.0, first_top / PT_PER_MM - 1.0)
        m_left, m_right = L / PT_PER_MM, (W - R - (0 if scan else WIDTH_SLACK)) / PT_PER_MM
        if scan:  # số đo trên ảnh có nhiễu: làm tròn về khoảng NĐ30 (trên 20-25, trái 30-35, phải 15-20 mm)
            m_top = min(max(m_top, 20.0), 25.0)
            m_left = min(max(m_left, 30.0), 35.0)
            m_right = min(max(m_right, 15.0), 20.0)
        if not (5 <= m_left <= 50 and 5 <= m_right <= 50):
            notes.append(f"Section {gi + 1}: lề đo được ({m_left:.0f}/{m_right:.0f} mm) vô lý, dùng mặc định NĐ30.")
            m_left, m_right = ND30_DEFAULT_MM[2], ND30_DEFAULT_MM[3]
            L, R = m_left * PT_PER_MM, W - m_right * PT_PER_MM
        sec = Section(W, H, (round(min(m_top, 30.0), 1), ND30_DEFAULT_MM[1], round(m_left, 1), round(m_right, 1)),
                      page_numbers=has_numbers)

        # các khối đặc biệt -> (trang, đỉnh, đáy, đối tượng); dòng thuộc khối đặc biệt bị loại khỏi thân
        special: list[tuple[int, float, float, object]] = []
        taken: set[int] = set()
        for pg in grp:
            lines = pg.lines
            if not header_done and pg.number == 0:
                hd = find_header(lines, pg.height)
                if hd:
                    lft, rgt, s = hd
                    h_top, h_bot = min(l.y0 for l in lft + rgt), max(l.y1 for l in lft + rgt)
                    h_rules = [r for r in pg.rules if h_top <= r.bbox[1] <= h_bot + 12]
                    special.append((pg.number, h_top, max([h_bot] + [r.bbox[3] for r in h_rules]),
                                    two_col_table(lft, rgt, s, L, W, pitch, "dau_the_thuc", rules=h_rules)))
                    taken |= {id(l) for l in lft + rgt}
                    pg.rules = [r for r in pg.rules if r not in h_rules]
                header_done = True
            core = [l for l in lines if l.role == "chu_ky_so"]
            sig_info = [l for l in lines if core and (l.role == "chu_ky_so" or (
                l.size < 9 and min(o.y0 for o in core) - 2 <= l.y0 <= max(o.y1 for o in core) + 2))]
            if sig_info:
                top, bot = min(l.y0 for l in sig_info), max(l.y1 for l in sig_info)
                seals = [p for p in pg.pictures if p.bbox[1] < bot and p.bbox[3] > top
                         and (p.bbox[0] + p.bbox[2]) / 2 < min(l.x0 for l in sig_info)]
                tx0 = min(l.x0 for l in sig_info)
                px0 = min([p.bbox[0] for p in seals] + [tx0])
                cells = [Cell([Image(p.png, p.bbox[2] - p.bbox[0], p.bbox[3] - p.bbox[1], "left") for p in seals], 0, 0),
                         Cell(_column_items(sig_info, [], tx0, max(l.x1 for l in sig_info) + 5, top, pitch, centre=False), 0, 1)]
                special.append((pg.number, top, max([bot] + [p.bbox[3] for p in seals]),
                                Table([max(1.0, tx0 - px0), max(l.x1 for l in sig_info) - tx0 + 10], 1, cells,
                                      borders=False, indent=px0 - L, role="chu_ky_so")))
                taken |= {id(l) for l in sig_info}
                pg.pictures = [p for p in pg.pictures if p not in seals]
            sg = find_signature([l for l in lines if id(l) not in taken])
            used_pics: set[int] = set()
            if sg:
                lft, rgt, s, top = sg
                pics = [p for p in pg.pictures if (p.bbox[0] + p.bbox[2]) / 2 >= s and p.bbox[3] > top]
                used_pics = {id(p) for p in pics}
                bottom = max([l.y1 for l in lft + rgt] + [p.bbox[3] for p in pics])
                special.append((pg.number, top, bottom,
                                two_col_table(lft, rgt, s, L, W, pitch, "khoi_ky", pics, centred_left=False)))
                taken |= {id(l) for l in lft + rgt}
            for t in pg.tables:
                inside = [l for l in lines if id(l) not in taken
                          and t.bbox[0] <= l.cx <= t.bbox[2] and t.bbox[1] <= (l.y0 + l.y1) / 2 <= t.bbox[3]]
                special.append((pg.number, t.bbox[1], t.bbox[3], grid_table(t, inside, pitch, L)))
                taken |= {id(l) for l in inside}
            for r in pg.rules:
                special.append((pg.number, r.bbox[1], r.bbox[3], rule_para(r, L, R, 0.0)))
            for p in pg.pictures:
                if id(p) not in used_pics:
                    special.append((pg.number, p.bbox[1], p.bbox[3],
                                    Image(p.png, p.bbox[2] - p.bbox[0], p.bbox[3] - p.bbox[1], "center")))

        # luồng: thân (đoạn) xen khối đặc biệt theo (trang, y)
        body = [l for pg in grp for l in pg.lines if id(l) not in taken]
        stream = sorted([(l.page, l.y0, l.y1, l) for l in body] + special, key=lambda t: (t[0], t[1]))
        run: list[Line] = []
        prev_bottom: float | None = None  # đáy khối trước, cùng trang với prev_page
        prev_page = -1
        for pno, y0, y1, obj in stream:
            if isinstance(obj, Line):
                run.append(obj)
                continue
            if run:
                sec.items.extend(make_paras(run, L, R, pitch, prev_bottom if run[0].page == prev_page else None))
                prev_bottom, prev_page = run[-1].y1, run[-1].page
                run = []
            if prev_bottom is not None and pno == prev_page and y0 > prev_bottom:
                obj.space_before = round(max(0.0, y0 - prev_bottom - 2.0), 1)
            sec.items.append(obj)
            prev_bottom, prev_page = y1, pno
        if run:
            sec.items.extend(make_paras(run, L, R, pitch, prev_bottom if run[0].page == prev_page else None))
        sections.append(sec)
    for pg in pages:
        notes.extend(pg.notes)
    if scan:
        for sec in sections:
            _restyle(sec.items)
            _scan_body_size(sec.items)
            _scan_abstract(sec.items)
        notes.append("Bản scan: lề làm tròn về khoảng NĐ30; cỡ chữ làm tròn về 12/13/14; kiểu chữ của các thành phần "
                     "thể thức theo NĐ30; quốc hiệu và tiêu ngữ thay bằng chữ chuẩn. Đậm/nghiêng ở phần thân đọc từ ảnh (độ dày nét, độ nghiêng nét), có thể sai ở ảnh mờ.")
    return DocLayout(sections, notes)
