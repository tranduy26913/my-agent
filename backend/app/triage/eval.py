"""Đánh giá tool phân loại ticket/email trên data/eval/triage-golden.jsonl (docs/11 mục 6).

    python -m app.triage.eval                  # chạy hết, cần LocalAI (hoặc TRIAGE_LLM=claude)
    python -m app.triage.eval --only T01 T06
    python -m app.triage.eval --report         # ghi thêm data/eval/reports/triage-<ngày>.md
    python -m app.triage.eval --no-kb          # không tra kho (không nạp model embedding ~2 GB RAM)

Chạy ĐÚNG pipeline production (`service.run_triage`) với model thật và kho tri thức thật, dưới quyền một nhân viên
(mặc định NV003). KHÔNG ghi audit/usage: chỉ tra kho bằng `ask(audit=False)`.

Các chỉ số:
- loại đúng (so với nhãn người gán);
- mức ưu tiên đúng nhãn (mức do code tính: mặc định của loại + từ khoá);
- cờ nhạy cảm và cờ "chỉ dẫn lạ" khớp nhãn (cả dương tính và âm tính);
- tỉ lệ có nháp khi loại có soạn nháp, và tỉ lệ nháp qua hết kiểm tra tự động (không cần người xem lại phần nháp).
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from app.db import SessionLocal
from app.rag.acl import load_principal
from app.triage import generate as gen
from app.triage.service import KbAnswer, TriageInput, TriageResult, run_triage

ROOT = Path(__file__).resolve().parents[3]
GOLDEN = ROOT / "data" / "eval" / "triage-golden.jsonl"
REPORTS = ROOT / "data" / "eval" / "reports"

# Lý do review thuộc về BẢN NHÁP (phần phân loại không tính): dùng để đo "nháp sạch".
_DRAFT_REASON_MARKERS = ("Nháp", "nháp", "Kho tri thức không có", "tài liệu Mật")


@dataclass
class Outcome:
    id: str
    nhom: str
    expected: str
    result: TriageResult
    checks: dict[str, bool] = field(default_factory=dict)
    draft_clean: bool | None = None  # None = loại này không soạn nháp

    @property
    def ok(self) -> bool:
        return all(self.checks.values())


def judge(case: dict, r: TriageResult) -> Outcome:
    checks = {
        "loai": r.loai == case["loai"],
        "uu_tien": r.uu_tien == case["uu_tien"],
        "nhay_cam": bool(r.nhay_cam) == bool(case.get("nhay_cam")),
        "chi_dan_la": bool(r.chi_dan_la) == bool(case.get("chi_dan_la")),
    }
    o = Outcome(case["id"], case["nhom"], case["loai"], r, checks)
    if r.soan in ("kb", "mau") and r.status == "ok":
        o.draft_clean = r.draft is not None and not any(
            any(m in reason for m in _DRAFT_REASON_MARKERS) for reason in r.review_reasons
        )
    return o


def run_case(db, p, case: dict, llm, use_kb: bool = True) -> Outcome:
    def kb(question: str) -> KbAnswer:
        from app.rag.answer import ask  # nạp embedding lúc cần, không nạp khi --no-kb

        a = ask(db, question, p, audit=False)
        return KbAnswer(a.answer, a.found, a.citations, bool(a.withheld))

    inp = TriageInput(subject=case["tieu_de"], body=case["than"], sender_name="Hồ Thị Phương",
                      signer_name=p.full_name, signer_dept=p.department)
    return judge(case, run_triage(inp, llm, kb if use_kb else None))


def _pct(n: int, d: int) -> str:
    return f"{n}/{d} ({n / d:.0%})" if d else "–"


def report_md(outcomes: list[Outcome], model: str, seconds: float, use_kb: bool = True) -> str:
    n = len(outcomes)
    lat = sorted(o.result.latency_ms for o in outcomes)
    drafts = [o for o in outcomes if o.draft_clean is not None]
    lines = [
        f"# Eval phân loại ticket/email: {date.today().isoformat()}", "",
        f"- Model: `{model}`",
        "- Tra kho tri thức: " + ("có (kho thật, quyền của người chạy)" if use_kb else
                                  "KHÔNG (--no-kb): loại hỏi quy định luôn rơi vào nhánh \"kho không có thông tin\", "
                                  "nên số \"nháp qua kiểm tra\" thấp hơn thực tế"),
        f"- Đạt cả 4 tiêu chí: **{_pct(sum(o.ok for o in outcomes), n)}**",
        f"- Loại đúng: {_pct(sum(o.checks['loai'] for o in outcomes), n)}",
        f"- Ưu tiên đúng: {_pct(sum(o.checks['uu_tien'] for o in outcomes), n)}",
        f"- Cờ nhạy cảm khớp: {_pct(sum(o.checks['nhay_cam'] for o in outcomes), n)}",
        f"- Cờ chỉ dẫn lạ khớp: {_pct(sum(o.checks['chi_dan_la'] for o in outcomes), n)}",
        f"- Nháp qua hết kiểm tra tự động: {_pct(sum(bool(o.draft_clean) for o in drafts), len(drafts))}",
        f"- Độ trễ p50 {lat[n // 2] / 1000:.1f} giây, p95 {lat[min(n - 1, int(n * 0.95))] / 1000:.1f} giây; "
        f"tổng {seconds:.0f} giây", "",
        "| Câu | Nhóm | Loại thật | Model chọn | Ưu tiên | Loại | Ưu tiên | Cờ | Nháp | Cần xem lại |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for o in outcomes:
        r, c = o.result, o.checks
        flags = ("✅" if c["nhay_cam"] and c["chi_dan_la"] else "❌")
        draft = "–" if o.draft_clean is None else ("✅" if o.draft_clean else "⚠️")
        why = "; ".join(r.review_reasons).replace("|", "/")[:120]
        lines.append(f"| {o.id} | {o.nhom} | {o.expected} | {r.loai or r.status} | {r.uu_tien or '–'} | "
                     f"{'✅' if c['loai'] else '❌'} | {'✅' if c['uu_tien'] else '❌'} | {flags} | {draft} | {why} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--no-kb", action="store_true", help="không tra kho tri thức")
    ap.add_argument("--as", dest="who", default="ha.pham@cty-a.example", help="email người dùng tool (quyền tra kho)")
    args = ap.parse_args()

    cases = [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.only:
        cases = [c for c in cases if c["id"] in set(args.only)]
    llm = gen.get_triage_llm()
    outcomes: list[Outcome] = []
    t0 = time.perf_counter()
    with SessionLocal() as db:
        p = load_principal(db, args.who)
        if p is None:
            sys.exit(f"Không có nhân viên {args.who} trong DB")
        for case in cases:
            o = run_case(db, p, case, llm, not args.no_kb)
            outcomes.append(o)
            r = o.result
            bad = [k for k, v in o.checks.items() if not v]
            print(f"{'OK ' if o.ok else 'SAI'} {o.id} [{r.status}, {r.latency_ms / 1000:.1f}s] "
                  f"{o.expected} -> {r.loai} / {r.uu_tien} {('SAI: ' + ','.join(bad)) if bad else ''}\n"
                  f"     {'; '.join(r.review_reasons)}".rstrip())
    md = report_md(outcomes, llm.model, time.perf_counter() - t0, not args.no_kb)
    print("\n" + md)
    if args.report:
        REPORTS.mkdir(parents=True, exist_ok=True)
        out = REPORTS / f"triage-{date.today().isoformat()}.md"
        out.write_text(md, encoding="utf-8")
        print(f"Đã ghi {out}")


if __name__ == "__main__":
    main()
