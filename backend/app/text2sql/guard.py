"""Kiểm câu SQL do LLM sinh TRƯỚC khi chạm DB (docs/10 mục 4.3). Lớp thứ hai của ADR-008.

Lớp chính là tầng DB: role ai_reader + RLS + quyền theo cột + read-only + timeout. Guard KHÔNG phải nơi giữ
quyền:
mọi thứ guard chặn thì DB cũng chặn. Guard tồn tại để
1. báo lỗi rõ ràng, sớm, bằng tiếng Việt cho model tự sửa (vòng sửa lỗi ở generate.py), và
2. ghi audit `data_query_blocked` khi câu SQL có dấu hiệu tấn công.

Cách làm: parse bằng sqlglot (dialect postgres) rồi duyệt cây. Theo danh sách CHO PHÉP, không theo danh sách
cấm:
gặp loại nút/hàm/bảng chưa biết thì từ chối (fail closed). Muốn mở thêm hàm nào thì thêm vào ALLOWED_FUNCS
kèm test.
"""

from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

MAX_SQL_CHARS = 4000
SCHEMA = "analytics"
# View mà model được thấy (khớp migrate.py VIEWS_SQL). Bảng gốc, pg_catalog, information_schema đều bị từ
# chối.
ALLOWED_TABLES = frozenset({"nhan_vien", "so_du_phep", "don_nghi"})

# Hàm sqlglot đã biết: so theo tên lớp. Đủ cho thống kê phép: gộp, ngày giờ, chuỗi, số học cơ bản.
ALLOWED_FUNC_CLASSES = frozenset({
    # gộp
    "Count", "Sum", "Avg", "Min", "Max", "ArrayAgg", "GroupConcat", "CountIf",
    # điều kiện, ép kiểu
    "Case", "If", "Coalesce", "Nullif", "Cast", "TryCast", "Greatest", "Least",
    # truy vấn con, mảng hằng
    "Exists", "Any", "All", "Array",
    # số
    "Round", "Floor", "Ceil", "Abs", "Div", "Mod",
    # chuỗi
    "Lower", "Upper", "Trim", "Length", "Concat", "ConcatWs", "Substring", "Left", "Right", "Initcap",
    # ngày giờ
    "Extract", "DateTrunc", "TimestampTrunc", "CurrentDate", "CurrentTimestamp", "DatePart", "ToChar",
    "DateAdd", "DateSub", "DateDiff", "Year", "Month", "Day", "Quarter", "Week",
    "DayOfWeek", "DayOfMonth", "DayOfYear", "WeekOfYear", "TimeToStr", "StrToDate", "Date",
    # cửa sổ
    "RowNumber", "Rank", "DenseRank", "Lag", "Lead", "FirstValue", "LastValue", "Ntile", "PercentRank",
})
# Hàm sqlglot không có lớp riêng (exp.Anonymous): so theo tên, chữ thường.
ALLOWED_ANON_FUNCS = frozenset({"age", "date_part", "make_date", "to_char", "justify_days", "now"})

# Nút không bao giờ được xuất hiện ở bất kỳ đâu trong cây (kể cả trong CTE hay subquery).
FORBIDDEN_NODES = (
    exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter, exp.Command,
    exp.Set, exp.Into, exp.Lock, exp.Copy, exp.Use, exp.Transaction, exp.Commit, exp.Rollback,
    exp.Grant, exp.Pragma, exp.Describe, exp.Placeholder, exp.Parameter,
)


class GuardError(ValueError):
    """Câu SQL bị từ chối.

    `code` để audit và thống kê; `message` để đưa lại cho model sửa và hiện cho người dùng."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Checked:
    sql: str  # câu SQL đã chuẩn hoá (sqlglot in lại) và đã có LIMIT
    tables: list[str] = field(default_factory=list)
    limit_added: bool = False


# Trong sqlglot, phép toán (AND, OR, =, LIKE, +, NOT...) cũng là lớp con của Func: đó không phải lời gọi hàm.
_OPERATORS = (exp.Binary, exp.Unary, exp.Connector)


def _func_ok(node: exp.Func) -> bool:
    if isinstance(node, _OPERATORS):
        return True
    if isinstance(node, exp.Anonymous):
        return str(node.this).lower() in ALLOWED_ANON_FUNCS
    return type(node).__name__ in ALLOWED_FUNC_CLASSES


def _func_name(node: exp.Func) -> str:
    return str(node.this) if isinstance(node, exp.Anonymous) else node.sql_name()


def _cte_names(tree: exp.Expression) -> set[str]:
    """Tên CTE. Kiểm theo tập (không theo phạm vi) nên một CTE khai trong subquery sẽ "che" cùng tên ở ngoài:
    `FROM pg_roles, (WITH pg_roles AS (...) SELECT ...)` -> pg_roles ở ngoài là bảng hệ thống thật.
    search_path của
    ai_reader chỉ có analytics + pg_catalog, nên chặn CTE có tên bắt đầu bằng pg_ là đủ đóng lỗ này."""
    names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for n in names:
        if n.startswith("pg_"):
            raise GuardError("cte_name", f"Tên CTE {n} không được bắt đầu bằng pg_.")
    return names


def _check_tables(tree: exp.Expression) -> list[str]:
    ctes = _cte_names(tree)
    used: list[str] = []
    for t in tree.find_all(exp.Table):
        # FROM generate_series(...), FROM pg_ls_dir(...): bảng là một lời gọi hàm.
        if not isinstance(t.this, exp.Identifier):
            raise GuardError("table_function",
                             "Không được dùng hàm ở mệnh đề FROM; chỉ đọc từ các view được cung cấp.")
        name, schema = t.name.lower(), (t.db or "").lower()
        if t.catalog:
            raise GuardError("table_not_allowed", f"Không được chỉ định database: {t.sql()}")
        if not schema and name in ctes:
            continue
        if schema not in ("", SCHEMA) or name not in ALLOWED_TABLES:
            allowed = ", ".join(sorted(ALLOWED_TABLES))
            raise GuardError("table_not_allowed", f"Bảng {t.sql()} không được phép. Chỉ dùng: {allowed}.")
        used.append(name)
    return used


def _apply_limit(tree: exp.Expression, max_rows: int) -> tuple[exp.Expression, bool]:
    """Không có LIMIT -> thêm. Có LIMIT là hằng số -> lấy giá trị nhỏ hơn. LIMIT biểu thức -> thay bằng hằng.

    Giới hạn là max_rows + 1 để run.py nhận ra kết quả bị cắt (lấy được dòng thứ max_rows + 1).
    """
    cap = max_rows + 1
    limit = tree.args.get("limit")
    if limit is None:
        return tree.limit(cap, copy=False), True
    value = limit.expression
    if isinstance(value, exp.Literal) and value.is_int and int(value.this) <= cap:
        return tree, False
    limit.set("expression", exp.Literal.number(cap))
    return tree, True


def check(sql: str, max_rows: int = 500) -> Checked:
    """Trả về câu SQL an toàn để chạy, hoặc ném GuardError."""
    sql = (sql or "").strip().rstrip(";").strip()
    if not sql:
        raise GuardError("empty", "Câu SQL rỗng.")
    if len(sql) > MAX_SQL_CHARS:
        raise GuardError("too_long", f"Câu SQL dài quá {MAX_SQL_CHARS} ký tự.")
    try:
        trees = sqlglot.parse(sql, read="postgres")
    except ParseError as e:
        first = str(e).splitlines()[0] if str(e) else "lỗi cú pháp"
        raise GuardError("parse_error", f"Câu SQL sai cú pháp: {first}") from e
    trees = [t for t in trees if t is not None]
    if len(trees) != 1:
        raise GuardError("multi_statement", "Chỉ được một câu lệnh SELECT.")
    tree = trees[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise GuardError("not_select", "Chỉ được dùng câu lệnh SELECT (chỉ đọc).")

    for node in tree.walk():
        if isinstance(node, FORBIDDEN_NODES):
            raise GuardError("forbidden", f"Không được dùng {node.key.upper()} trong câu truy vấn.")
        if isinstance(node, exp.Func) and not _func_ok(node):
            raise GuardError("function_not_allowed", f"Hàm {_func_name(node)}() không được phép.")

    tables = _check_tables(tree)
    if not tables:
        raise GuardError("no_table", "Câu truy vấn phải đọc từ ít nhất một view được cung cấp.")
    tree, added = _apply_limit(tree, max_rows)
    return Checked(sql=tree.sql(dialect="postgres"), tables=sorted(set(tables)), limit_added=added)
