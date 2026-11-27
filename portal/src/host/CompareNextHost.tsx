"use client";

import { useMemo } from "react";
import { ComparePage, createHttpCompareApi, createMockCompareApi } from "@/features/compare";

/**
 * ADAPTER cho trang So sánh phiên bản văn bản: có NEXT_PUBLIC_KB_API_URL (bật backend thật, cùng công tắc với Tra cứu)
 * thì gọi /api/compare qua BFF; bỏ trống thì dùng dữ liệu giả để làm giao diện.
 */
export function CompareNextHost() {
  const api = useMemo(
    () => (process.env.NEXT_PUBLIC_KB_API_URL ? createHttpCompareApi({ baseUrl: "/api/compare" }) : createMockCompareApi()),
    [],
  );
  return <ComparePage api={api} />;
}
