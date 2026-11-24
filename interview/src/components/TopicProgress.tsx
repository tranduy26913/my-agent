"use client";
import { useKnown } from "./useKnown";

export function TopicProgress({ slug, total }: { slug: string; total: number }) {
  const { known } = useKnown(slug);
  const pct = total ? Math.round((known.size / total) * 100) : 0;
  return (
    <div className="progress">
      <div className="progress-track">
        <div className="progress-bar" style={{ width: `${pct}%` }} />
      </div>
      <span className="progress-text">{known.size ? `Đã thuộc ${known.size}/${total}` : "Chưa bắt đầu"}</span>
    </div>
  );
}
