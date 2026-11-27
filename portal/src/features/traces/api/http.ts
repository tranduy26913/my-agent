import { apiJson } from "@/lib/http";
import type { TraceDetail, TraceList, TraceQuery, TracesApi } from "../types";

const PAGE_SIZE = 50;

/** Bản cài gọi REST thật. `baseUrl` là gốc của nhóm admin, ví dụ "/api/admin" (đi qua BFF của portal). */
export function createHttpTracesApi({ baseUrl }: { baseUrl: string }): TracesApi {
  const base = baseUrl.replace(/\/$/, "");
  return {
    list(q: TraceQuery, cursor?: string | null): Promise<TraceList> {
      const params = new URLSearchParams({ limit: String(PAGE_SIZE) });
      if (q.user.trim()) params.set("user", q.user.trim());
      if (q.service) params.set("service", q.service);
      if (q.onlyErrors) params.set("onlyErrors", "true");
      if (cursor) params.set("before", cursor);
      return apiJson<TraceList>(`${base}/traces?${params}`);
    },
    get(traceId: string): Promise<TraceDetail> {
      return apiJson<TraceDetail>(`${base}/traces/${encodeURIComponent(traceId)}`);
    },
  };
}
