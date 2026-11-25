"use client";

import { useMemo } from "react";
import { DataAskPage, createHttpDataAskApi, createMockDataAskApi } from "@/features/data-ask";

/**
 * ADAPTER cho trang Hỏi dữ liệu: có NEXT_PUBLIC_KB_API_URL (bật backend thật, cùng công tắc với Tra cứu) thì gọi
 * /api/data qua BFF; bỏ trống thì dùng dữ liệu giả để làm giao diện.
 */
export function DataAskNextHost() {
  const api = useMemo(
    () => (process.env.NEXT_PUBLIC_KB_API_URL ? createHttpDataAskApi({ baseUrl: "/api/data" }) : createMockDataAskApi()),
    [],
  );
  return <DataAskPage api={api} />;
}
