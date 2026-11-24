import Link from "next/link";
import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { getTopic, getTopics } from "@/lib/content";
import { QuestionList } from "@/components/QuestionList";

type Props = { params: Promise<{ topic: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return getTopics().map((t) => ({ topic: t.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const t = getTopic((await params).topic);
  return { title: t ? `${t.title} · Luyện phỏng vấn` : "Không tìm thấy" };
}

export default async function TopicPage({ params }: Props) {
  const t = getTopic((await params).topic);
  if (!t) notFound();
  const all = getTopics();
  const idx = all.findIndex((x) => x.slug === t.slug);
  const prev = all[idx - 1];
  const next = all[idx + 1];

  return (
    <>
      <nav className="crumbs">
        <Link href="/">← Tất cả chủ đề</Link>
      </nav>
      <h1 className="topic-title">{t.title}</h1>
      <p className="topic-desc">{t.description}</p>
      <QuestionList slug={t.slug} questions={t.questions} />
      <nav className="pager">
        {prev ? <Link href={`/${prev.slug}/`}>← {prev.title}</Link> : <span />}
        {next ? <Link href={`/${next.slug}/`}>{next.title} →</Link> : <span />}
      </nav>
    </>
  );
}
