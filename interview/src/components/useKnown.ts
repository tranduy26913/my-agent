"use client";
import { useCallback, useEffect, useState } from "react";

const key = (slug: string) => `known:${slug}`;

function read(slug: string): string[] {
  try {
    const v = localStorage.getItem(key(slug));
    return v ? (JSON.parse(v) as string[]) : [];
  } catch {
    return [];
  }
}

function write(slug: string, ids: string[]) {
  try {
    if (ids.length) localStorage.setItem(key(slug), JSON.stringify(ids));
    else localStorage.removeItem(key(slug));
  } catch {
    // trình duyệt chặn storage: vẫn chạy, chỉ không nhớ tiến độ
  }
}

// Danh sách id câu "đã thuộc" của một chủ đề, lưu ở localStorage.
export function useKnown(slug: string) {
  const [known, setKnown] = useState<Set<string>>(new Set());

  useEffect(() => {
    setKnown(new Set(read(slug)));
  }, [slug]);

  const toggle = useCallback(
    (id: string) => {
      setKnown((prev) => {
        const next = new Set(prev);
        if (next.has(id)) next.delete(id);
        else next.add(id);
        write(slug, [...next]);
        return next;
      });
    },
    [slug],
  );

  const reset = useCallback(() => {
    setKnown(new Set());
    write(slug, []);
  }, [slug]);

  return { known, toggle, reset };
}
