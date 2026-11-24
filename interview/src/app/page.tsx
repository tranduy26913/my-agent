import Link from "next/link";
import { getTopics } from "@/lib/content";
import { TopicProgress } from "@/components/TopicProgress";

export default function Home() {
  const topics = getTopics();
  const groups = [...new Set(topics.map((t) => t.group))];
  const total = topics.reduce((s, t) => s + t.count, 0);

  return (
    <>
      <section className="hero">
        <h1>Bộ câu hỏi phỏng vấn</h1>
        <p>
          {topics.length} chủ đề · {total} câu hỏi, chia mức <b>Cơ bản</b>, <b>Trung bình</b>, <b>Nâng cao</b>. Tự
          trả lời thành tiếng trước, rồi mới mở đáp án.
        </p>
      </section>
      {groups.map((g) => (
        <section key={g} className="group">
          <h2>{g}</h2>
          <div className="grid">
            {topics
              .filter((t) => t.group === g)
              .map((t) => (
                <Link key={t.slug} href={`/${t.slug}/`} className="card">
                  <h3>{t.title}</h3>
                  <p>{t.description}</p>
                  <div className="card-meta">
                    <span>{t.count} câu</span>
                    <span className="lv lv-CB" title="Cơ bản">{t.levels.CB}</span>
                    <span className="lv lv-TB" title="Trung bình">{t.levels.TB}</span>
                    <span className="lv lv-NC" title="Nâng cao">{t.levels.NC}</span>
                  </div>
                  <TopicProgress slug={t.slug} total={t.count} />
                </Link>
              ))}
          </div>
        </section>
      ))}
    </>
  );
}
