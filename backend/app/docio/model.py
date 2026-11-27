"""Mô hình khối của `docio` (ADR-007 mục 2). Thuần dữ liệu: không DB, không LLM, không mạng.

Một văn bản đọc ra là danh sách Block theo thứ tự đọc. Mỗi Block có `loc`, khoá định vị ổn định để ghi ngược vào đúng
đoạn của tệp gốc (không tìm theo nội dung):

    loc  := gốc ("/" bước)*
    gốc  := "body:" N | "hdr" S ":" N | "ftr" S ":" N     docx. N = thứ tự trong các đoạn/bảng cùng cấp của vùng đó,
                                                          S = thứ tự section
          | "md:" N                                       Markdown. N = thứ tự khối cấp cao nhất (không tính dòng trống)
          | "pdf" P ":" N                                 PDF. P = số trang (từ 1), N = thứ tự khối trong trang
    bước := "r" R "/c" C ":" N                             hàng R, ô C (ô vật lý, không tính gộp ô), con thứ N của ô

    "body:12"            đoạn hoặc bảng thứ 12 của thân văn bản
    "body:5/r1/c0:2"     con thứ 2 của ô (hàng 1, cột 0) trong bảng "body:5"
    "hdr0:1"             đoạn thứ 1 của header section 0
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

# Tool nào phải TỪ CHỐI khi gặp tính năng này (ADR-007 mục 3). Tool không có tên ở đây thì chỉ cảnh báo.
ALL_TOOLS = frozenset({"translate", "check", "compare"})
BLOCKS_FOR: dict[str, frozenset[str]] = {
    "track_changes": ALL_TOOLS,  # chữ đọc ra sai lặng lẽ
    "text_box": frozenset({"translate", "check"}),  # chữ nằm ngoài luồng đoạn nên bị bỏ sót
    "math": frozenset({"translate"}),  # dịch hỏng công thức
}


@dataclass(frozen=True)
class Run:
    """Một đoạn chữ cùng định dạng trực tiếp. `bold`... chỉ phản ánh định dạng gắn thẳng vào run, không tính style."""

    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    link: str | None = None
    # Vân tay của rPr gốc (font, cỡ, màu...), không so sánh: để biết hai run có cùng định dạng hay không khi ghi ngược.
    key: str = field(default="", compare=False, repr=False)


@dataclass
class Block:
    kind: str  # heading | paragraph | list_item | table
    loc: str
    text: str = ""  # chữ thuần; rỗng với table
    level: int | None = None  # heading: 1..9; list_item: cấp lồng 1..
    runs: list[Run] = field(default_factory=list)
    style: str | None = None  # tên style của docx, vd "Heading 2"
    rows: list[list[list["Block"]]] | None = None  # chỉ với table: hàng -> ô -> các khối trong ô
    marker: str = ""  # md: ký hiệu đầu dòng của list_item ("-", "1."), tách khỏi `text`; docx không dùng

    def walk(self) -> Iterator["Block"]:
        """Mọi đoạn (không phải bảng) theo thứ tự đọc, kể cả đoạn trong ô của bảng, kể cả bảng lồng."""
        if self.kind != "table":
            yield self
            return
        for row in self.rows or []:
            for cell in row:
                for b in cell:
                    yield from b.walk()


def iter_blocks(blocks: list["Block"]) -> Iterator["Block"]:
    """Mọi khối kể cả bảng và các khối trong ô, theo thứ tự đọc."""
    for b in blocks:
        yield b
        for row in b.rows or []:
            for cell in row:
                yield from iter_blocks(cell)


@dataclass(frozen=True)
class Feature:
    """Một tính năng của tệp mà `docio` không đọc/ghi được đầy đủ. Tool tự quyết xử lý (qua `blocks_for`)."""

    code: str  # track_changes | text_box | math | field | content_control | footnote | comment | ...
    label: str  # câu đọc được cho người dùng
    count: int
    where: str = ""  # "thân văn bản", "header"...


@dataclass
class ReadReport:
    unsupported: list[Feature] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # điều đã làm hoặc mất, vd "PDF: mất bố cục"

    def blocking(self, tool: str) -> list[Feature]:
        """Các tính năng buộc `tool` từ chối tệp. Rỗng = tool được đọc, kèm cảnh báo từ `warnings`."""
        return [f for f in self.unsupported if tool in BLOCKS_FOR.get(f.code, frozenset())]

    def warnings(self, tool: str) -> list[Feature]:
        return [f for f in self.unsupported if tool not in BLOCKS_FOR.get(f.code, frozenset())]


@dataclass
class Document:
    source: str  # docx | md | pdf-text | pdf-ocr
    blocks: list[Block] = field(default_factory=list)  # thân văn bản
    header_footer: list[Block] = field(default_factory=list)  # header rồi footer của từng section
    report: ReadReport = field(default_factory=ReadReport)

    def find(self, loc: str) -> "Block":
        """Khối ứng với `loc` (md, pdf; docx cũng được nhưng ghi docx dùng write.apply). DocioError nếu không có."""
        for b in iter_blocks(self.blocks + self.header_footer):
            if b.loc == loc:
                return b
        raise DocioError("bad_loc", f"Không tìm thấy vị trí {loc!r} trong văn bản")

    def walk(self, *, header_footer: bool = False) -> Iterator[Block]:
        """Mọi đoạn thân văn bản theo thứ tự đọc (và header/footer nếu được yêu cầu)."""
        for b in self.blocks:
            yield from b.walk()
        if header_footer:
            for b in self.header_footer:
                yield from b.walk()


class DocioError(Exception):
    """Tệp không đọc được hoặc bị từ chối. `code` để tool/router chọn mã HTTP; `message` đọc được cho người dùng."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message
