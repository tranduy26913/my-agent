"use client";

import { useMemo } from "react";
import { TriagePage, createHttpTriageApi, createMockTriageApi } from "@/features/triage";

/**
 * ADAPTER cho trang Phân loại ticket/email: có NEXT_PUBLIC_KB_API_URL (bật backend thật, cùng công tắc với Tra cứu)
 * thì gọi /api/triage qua BFF; bỏ trống thì dùng dữ liệu giả để làm giao diện.
 */
export function TriageNextHost() {
  const api = useMemo(
    () => (process.env.NEXT_PUBLIC_KB_API_URL ? createHttpTriageApi({ baseUrl: "/api/triage" }) : createMockTriageApi()),
    [],
  );
  return <TriagePage api={api} />;
}
