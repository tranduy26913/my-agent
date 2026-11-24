"use client";
import { useMemo, useState } from "react";
import type { Level, Question } from "@/lib/content";
import { useKnown } from "./useKnown";

const LABEL: Record<Level, string> = { CB: "Cơ bản", TB: "Trung bình", NC: "Nâng cao" };
const FILTERS: (Level | "ALL")[] = ["ALL", "CB", "TB", "NC"];

// Bỏ thẻ HTML và dấu tiếng Việt để tìm "dependency injection" hay "giao dien" đều khớp.
const normalize = (s: string) =>
  s
    .replace(/<[^>]+>/g, " ")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/g, "d");

export function QuestionList({ slug, questions }: { slug: string; questions: Question[] }) {
  const { known, toggle, reset } = useKnown(slug);
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [level, setLevel] = useState<Level | "ALL">("ALL");
  const [query, setQuery] = useState("");
  const [hideKnown, setHideKnown] = useState(false);

  const index = useMemo(
    () => new Map(questions.map((q, i) => [q.id, { n: i + 1, text: normalize(q.questionHtml + " " + q.answerHtml) }])),
    [questions],
  );

  const visible = useMemo(() => {
    const words = normalize(query).split(/\s+/).filter(Boolean);
    return questions.filter(
      (q) =>
        (level === "ALL" || q.level === level) &&
        (!hideKnown || !known.has(q.id)) &&
        words.every((w) => index.get(q.id)!.text.includes(w)),
    );
  }, [questions, level, hideKnown, known, query, index]);

  const flip = (id: string) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  // Nhảy tới một câu chưa thuộc bất kỳ, đóng hết đáp án để tự trả lời trước.
  const random = () => {
    const pool = visible.filter((q) => !known.has(q.id));
    const from = pool.length ? pool : visible;
    const pick = from[Math.floor(Math.random() * from.length)];
    if (!pick) return;
    setOpen(new Set());
    const el = document.getElementById(pick.id);
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
    el?.classList.add("flash");
    setTimeout(() => el?.classList.remove("flash"), 1600);
  };

  return (
    <>
      <div className="toolbar">
        <input
          className="search"
          type="search"
          placeholder="Tìm trong câu hỏi và đáp án…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div className="toolbar-row">
          <div className="seg" role="group" aria-label="Lọc theo mức">
            {FILTERS.map((l) => (
              <button key={l} className={level === l ? "active" : ""} aria-pressed={level === l} onClick={() => setLevel(l)}>
                {l === "ALL" ? "Tất cả" : LABEL[l]}
              </button>
            ))}
          </div>
          <div className="actions">
            <button onClick={() => setOpen(new Set(visible.map((q) => q.id)))}>Mở tất cả</button>
            <button onClick={() => setOpen(new Set())}>Thu gọn</button>
            <button onClick={random}>Câu ngẫu nhiên</button>
          </div>
        </div>
        <div className="status">
          <span>
            Hiển thị {visible.length}/{questions.length} · Đã thuộc {known.size}
          </span>
          <label className="check">
            <input type="checkbox" checked={hideKnown} onChange={(e) => setHideKnown(e.target.checked)} />
            Ẩn câu đã thuộc
          </label>
          {known.size > 0 && (
            <button className="link" onClick={() => confirm("Xóa đánh dấu đã thuộc của chủ đề này?") && reset()}>
              Đặt lại tiến độ
            </button>
          )}
        </div>
      </div>

      <ol className="qlist">
        {visible.map((q) => {
          const isOpen = open.has(q.id);
          return (
            <li key={q.id} id={q.id} className={`q${known.has(q.id) ? " known" : ""}`}>
              <div className="q-head">
                <span className="q-num">{index.get(q.id)!.n}</span>
                <div className="q-body">
                  <span className={`lv lv-${q.level}`}>{LABEL[q.level]}</span>
                  <h3 dangerouslySetInnerHTML={{ __html: q.questionHtml }} />
                </div>
              </div>
              <div className="q-actions">
                <button
                  className="primary"
                  aria-expanded={isOpen}
                  aria-controls={`${q.id}-a`}
                  onClick={() => flip(q.id)}
                >
                  {isOpen ? "Ẩn đáp án" : "Xem đáp án"}
                  <span className={`chev${isOpen ? " up" : ""}`} aria-hidden>
                    ▾
                  </span>
                </button>
                <label className="check">
                  <input type="checkbox" checked={known.has(q.id)} onChange={() => toggle(q.id)} />
                  Đã thuộc
                </label>
              </div>
              {isOpen && (
                <div id={`${q.id}-a`} className="answer" dangerouslySetInnerHTML={{ __html: q.answerHtml }} />
              )}
            </li>
          );
        })}
      </ol>
      {visible.length === 0 && <p className="empty">Không có câu nào khớp bộ lọc.</p>}
    </>
  );
}
