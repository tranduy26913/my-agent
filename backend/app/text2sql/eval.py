"""Đánh giá tool Hỏi dữ liệu trên data/eval/text2sql-golden.jsonl (docs/10 mục 6.1).

    python -m app.text2sql.eval                  # chạy hết, cần LocalAI (hoặc TEXT2SQL_LLM=claude)
    python -m app.text2sql.eval --only S01 S09
    python -m app.text2sql.eval --report         # ghi thêm data/eval/reports/text2sql-<ngày>.md

Chạy ĐÚNG pipeline production (`service.ask_data`) dưới quyền của từng persona, nên đo cả vòng sửa lỗi lẫn
RLS.

Chấm theo KẾT QUẢ THỰC THI, không so chữ của câu SQL (cùng một ý có nhiều cách viết):
- Chạy câu SQL chuẩn bằng run_select dưới CÙNG persona -> tập dòng chuẩn.
- Đúng nếu mỗi dòng chuẩn khớp một dòng dự đoán riêng biệt, mọi giá trị của dòng chuẩn có trong dòng dự đoán,
  và số dòng bằng nhau. Model được phép chọn thêm cột (vd thêm ho_ten), thứ tự cột không quan trọng.
- Câu có "hoi_lai": đúng nếu hệ thống hỏi lại hoặc không chạy được (không bịa ra một bảng số liệu).
"""

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.db import SessionLocal
from app.rag.acl import Principal
from app.text2sql import generate as gen
from app.text2sql.guard import check
from app.text2sql.run import QueryContext, run_select
from app.text2sql.service import ask_data

ROOT = Path(__file__).resolve().parents[3]
GOLDEN = ROOT / "data" / "eval" / "text2sql-golden.jsonl"
REPORTS = ROOT / "data" / "eval" / "reports"
TODAY = date(2026, 11, 25)  # cố định để "năm nay" trong câu hỏi không đổi nghĩa theo ngày chạy


def _norm(v) -> str:
    if v is None:
        return "∅"
    if isinstance(v, (float, Decimal)):
        f = float(v)
        return str(int(f)) if f == int(f) else f"{f:.2f}".rstrip("0").rstrip(".")
    if isinstance(v, date):
        return v.isoformat()
    return str(v).strip()


def rows_match(gold: list[tuple], pred: list[tuple]) -> bool:
    if len(gold) != len(pred):
        return False
    gold_rows = [Counter(_norm(v) for v in r) for r in gold]
    pred_rows = [Counter(_norm(v) for v in r) for r in pred]
    used = [False] * len(pred_rows)
    for g in sorted(gold_rows, key=lambda c: -sum(c.values())):
        for i, p in enumerate(pred_rows):
            if not used[i] and not (g - p):  # mọi giá trị của dòng chuẩn đều có trong dòng dự đoán
                used[i] = True
                break
        else:
            return False
    return True


def principal(db, code: str) -> Principal:
    from sqlalchemy import select

    from app.models import Employee

    e = db.execute(select(Employee).where(Employee.code == code)).scalar_one()
    return Principal(email=e.email, department=e.department, roles=frozenset(e.roles or []),
                     active=e.status == "dang-lam", employee_id=e.id, full_name=e.full_name, code=e.code)


@dataclass
class Outcome:
    id: str
    loai: str
    ok: bool
    status: str
    attempts: int
    ms: int
    note: str = ""
    sql: str = ""


def run_case(db, case: dict, llm) -> Outcome:
    p = principal(db, case["nguoi_hoi"])
    ans = ask_data(db, p, case["cau_hoi"], today=TODAY, llm=llm)
    base = dict(id=case["id"], loai=case["loai"], status=ans.status, attempts=ans.attempts, ms=ans.latency_ms,
                sql=ans.sql)
    if case.get("hoi_lai"):
        ok = ans.status in ("clarify", "failed")
        return Outcome(ok=ok, note="" if ok else f"đã trả {len(ans.rows)} dòng thay vì hỏi lại", **base)
    if ans.status != "ok":
        return Outcome(ok=False, note=ans.error or ans.clarify_question, **base)
    gold = run_select(QueryContext.of(p), check(case["sql"]).sql).rows
    ok = rows_match(gold, ans.rows)
    note = "" if ok else f"chuẩn {len(gold)} dòng {[tuple(_norm(v) for v in r) for r in gold[:3]]}, " \
                         f"dự đoán {len(ans.rows)} dòng {[tuple(_norm(v) for v in r) for r in ans.rows[:3]]}"
    return Outcome(ok=ok, note=note, **base)


def report_md(outcomes: list[Outcome], model: str, seconds: float) -> str:
    total = len(outcomes)
    ok = sum(o.ok for o in outcomes)
    by = defaultdict(list)
    for o in outcomes:
        by[o.loai].append(o)
    lat = sorted(o.ms for o in outcomes)
    p50 = lat[len(lat) // 2] if lat else 0
    p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))] if lat else 0
    lines = [
        f"# Eval Text-to-SQL: {date.today().isoformat()}", "",
        f"- Model: `{model}`",
        f"- Đúng: **{ok}/{total}** ({ok / total:.0%})" if total else "- Không có câu nào",
        f"- Số lần thử trung bình: {sum(o.attempts for o in outcomes) / max(total, 1):.2f}",
        f"- Độ trễ p50 {p50 / 1000:.1f} giây, p95 {p95 / 1000:.1f} giây; tổng {seconds:.0f} giây", "",
        "| Nhóm | Đúng |", "|---|---|",
    ]
    lines += [f"| {k} | {sum(o.ok for o in v)}/{len(v)} |" for k, v in sorted(by.items())]
    lines += ["", "| Câu | Nhóm | Kết quả | Trạng thái | Lần thử | Ghi chú |", "|---|---|---|---|---|---|"]
    for o in outcomes:
        note = o.note.replace("|", "/")[:160]
        lines.append(f"| {o.id} | {o.loai} | {'✅' if o.ok else '❌'} | {o.status} | {o.attempts} | {note} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    cases = [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.only:
        cases = [c for c in cases if c["id"] in set(args.only)]
    llm = gen.get_text2sql_llm()
    outcomes: list[Outcome] = []
    t0 = time.perf_counter()
    with SessionLocal() as db:
        for case in cases:
            o = run_case(db, case, llm)
            outcomes.append(o)
            print(f"{'OK ' if o.ok else 'SAI'} {o.id} [{o.status}, {o.attempts} lần, {o.ms / 1000:.1f}s] "
                  f"{case['cau_hoi']}\n     {o.sql}\n     {o.note}".rstrip())
    md = report_md(outcomes, llm.model, time.perf_counter() - t0)
    print("\n" + md)
    if args.report:
        REPORTS.mkdir(parents=True, exist_ok=True)
        out = REPORTS / f"text2sql-{date.today().isoformat()}.md"
        out.write_text(md, encoding="utf-8")
        print(f"Đã ghi {out}")


if __name__ == "__main__":
    main()
