"use client";

import { useMemo } from "react";
import { PromptsPage, createHttpPromptsApi } from "@/features/prompts";

/** ADAPTER cho Thư viện prompt (/api/prompts). Không có dữ liệu giả: quyền sửa/xoá do backend quyết định. */
export function PromptsNextHost() {
  const api = useMemo(() => createHttpPromptsApi({ baseUrl: "/api/prompts" }), []);
  return <PromptsPage api={api} />;
}
