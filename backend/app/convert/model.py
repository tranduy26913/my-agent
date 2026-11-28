"""Hai tầng dữ liệu của bộ dựng (docs/18 mục 11.2).

1. DẠNG TRUNG GIAN, chung cho đường 1 (PDF có chữ) và đường 2 (scan): trang = dòng có toạ độ (pt, gốc trên-trái),
   mỗi ký tự mang kiểu chữ; ảnh; bảng (lưới ô). Đường 2 sẽ sinh ra đúng dạng này từ vùng bố cục + OCR.
2. CÂY BỐ CỤC, đầu ra của bộ dựng, đầu vào của bộ ghi docx: section (khổ, lề) chứa đoạn, bảng, ảnh.
"""

from dataclasses import dataclass, field


# ---------- 1. dạng trung gian ----------

@dataclass(frozen=True)
class Style:
    font: str = "Times New Roman"
    size: float = 14.0
    bold: bool = False
    italic: bool = False
    underline: bool = False


@dataclass
class Char:
    c: str
    x0: float
    x1: float
    style: Style


@dataclass
class Line:
    bbox: tuple[float, float, float, float]
    chars: list[Char]
    page: int = 0
    role: str = ""  # vai trò NĐ30 nếu nhận được (quoc_hieu, tieu_ngu, so_ky_hieu, ...)
    group: int = -1  # đường 2: số vùng bố cục chứa dòng; hai dòng khác vùng không bao giờ chung một đoạn

    @property
    def text(self) -> str:
        return "".join(ch.c for ch in self.chars)

    @property
    def x0(self) -> float:
        """Mép trái của chữ NHÌN THẤY (dòng có thể mở đầu bằng dấu cách dùng để thụt lề)."""
        vis = [ch for ch in self.chars if ch.c.strip()]
        return vis[0].x0 if vis else self.bbox[0]

    @property
    def y0(self) -> float:
        return self.bbox[1]

    @property
    def x1(self) -> float:
        vis = [ch for ch in self.chars if ch.c.strip()]
        return vis[-1].x1 if vis else self.bbox[2]

    @property
    def y1(self) -> float:
        return self.bbox[3]

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def size(self) -> float:
        sizes = [ch.style.size for ch in self.chars if ch.c.strip()]
        return max(sizes) if sizes else 12.0

    @property
    def bold(self) -> bool:
        vis = [ch for ch in self.chars if ch.c.strip()]
        return bool(vis) and sum(ch.style.bold for ch in vis) * 2 > len(vis)


@dataclass
class Picture:
    bbox: tuple[float, float, float, float]
    png: bytes  # đã ghép (nhiều ảnh chồng nhau như con dấu + chữ ký thành một)
    page: int = 0


@dataclass
class GridTable:
    bbox: tuple[float, float, float, float]
    xs: list[float]  # mép cột
    ys: list[float]  # mép hàng
    cells: list[tuple[int, int, int, int]]  # (hàng, cột, số hàng gộp, số cột gộp)
    page: int = 0


@dataclass
class Rule:
    """Đường kẻ ngang vẽ bằng nét (dưới tên cơ quan, tiêu ngữ, trích yếu theo NĐ30)."""
    bbox: tuple[float, float, float, float]
    page: int = 0


@dataclass
class PageIn:
    width: float
    height: float
    lines: list[Line] = field(default_factory=list)
    pictures: list[Picture] = field(default_factory=list)
    tables: list[GridTable] = field(default_factory=list)
    number: int = 0
    rules: list[Rule] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # điều bộ đọc đã sửa hoặc bỏ (vd dòng OCR bịa chữ Hán)


# ---------- 2. cây bố cục ----------

@dataclass
class Run:
    text: str
    style: Style


@dataclass
class Para:
    runs: list[Run]
    align: str = "left"  # left | center | right | justify
    left_indent: float = 0.0  # pt
    right_indent: float = 0.0  # pt
    first_indent: float = 0.0  # pt, so với left_indent (âm = treo)
    space_before: float = 0.0  # pt
    line_pitch: float | None = None  # pt, giãn dòng "chính xác"; None = đơn
    role: str = ""
    tabs: list[float] = field(default_factory=list)  # vị trí tab (pt, tính từ lề trái)
    rule: bool = False  # đoạn rỗng chỉ để vẽ đường kẻ ngang (viền dưới) dài từ left_indent tới right_indent

    @property
    def text(self) -> str:
        return "".join(r.text for r in self.runs)


@dataclass
class Image:
    png: bytes
    width: float  # pt
    height: float
    align: str = "center"
    space_before: float = 0.0


@dataclass
class Cell:
    items: list = field(default_factory=list)  # Para | Image
    row: int = 0
    col: int = 0
    rowspan: int = 1
    colspan: int = 1


@dataclass
class Table:
    widths: list[float]  # pt mỗi cột
    n_rows: int
    cells: list[Cell]
    borders: bool = True
    indent: float = 0.0  # pt so với lề trái (âm: lấn ra lề)
    role: str = ""  # "dau_the_thuc" | "khoi_ky" | "" (bảng dữ liệu)
    space_before: float = 0.0


@dataclass
class Section:
    width: float  # pt
    height: float
    margins_mm: tuple[float, float, float, float]  # trên, dưới, trái, phải
    items: list = field(default_factory=list)  # Para | Table | Image
    page_numbers: bool = False  # số trang ở giữa phía trên, bỏ trang đầu (NĐ30)


@dataclass
class DocLayout:
    sections: list[Section]
    notes: list[str] = field(default_factory=list)  # điều đã làm hoặc bỏ, hiện cho người duyệt
