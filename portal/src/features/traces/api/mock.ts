import type { SpanItem, TraceDetail, TraceSummary, TracesApi } from "../types";

function at(minutesAgo: number, plusMs = 0): string {
  return new Date(Date.now() - minutesAgo * 60_000 + plusMs).toISOString();
}

const T1 = "95f2bbb4c5d297c742a810e8d11fb432";
const T2 = "4bf92f3577b34da6a3ce929d0e0e4736";

const SPANS: Record<string, SpanItem[]> = {
  [T1]: [
    { spanId: "a1", parentId: null, name: "knowledge-mcp · ask_knowledge", service: "knowledge-mcp", startTs: at(3), durationMs: 9420, status: "ok", userEmail: "lan.nguyen@cty-a.example", attrs: { "mcp.tool": "ask_knowledge", "librechat.conversation_id": "c-81" } },
    { spanId: "a2", parentId: "a1", name: "rag.ask", service: "knowledge-mcp", startTs: at(3, 5), durationMs: 9400, status: "ok", userEmail: "lan.nguyen@cty-a.example", attrs: { found: true, citations: 2, withheld: 1 } },
    { spanId: "a3", parentId: "a2", name: "rag.retrieve", service: "knowledge-mcp", startTs: at(3, 10), durationMs: 380, status: "ok", userEmail: "lan.nguyen@cty-a.example", attrs: { top_k: 8, hits: 8, secret_hits: 1, chunk_ids: [412, 413, 88, 90, 91, 15, 16, 230] } },
    { spanId: "a4", parentId: "a2", name: "llm.call", service: "knowledge-mcp", startTs: at(3, 400), durationMs: 8990, status: "ok", userEmail: "lan.nguyen@cty-a.example", attrs: { "gen_ai.request.model": "qwen3-4b", "gen_ai.usage.input_tokens": 3120, "gen_ai.usage.output_tokens": 410 } },
    { spanId: "a5", parentId: null, name: "erp-mcp · project_overview", service: "erp-mcp", startTs: at(3, 9800), durationMs: 42, status: "ok", userEmail: "lan.nguyen@cty-a.example", attrs: { event: "project_view", project: "DA-2026-07" } },
  ],
  [T2]: [
    { spanId: "b1", parentId: "f0", name: "POST /api/data/ask", service: "backend", startTs: at(20), durationMs: 15200, status: "error", userEmail: "huy.do@cty-a.example", attrs: { "http.response.status_code": 504 } },
    { spanId: "b2", parentId: "b1", name: "llm.call", service: "backend", startTs: at(20, 20), durationMs: 15000, status: "error", userEmail: "huy.do@cty-a.example", attrs: { "gen_ai.request.model": "qwen3-4b", "error.type": "ReadTimeout" } },
  ],
};

function summary(id: string): TraceSummary {
  const spans = SPANS[id];
  const start = Math.min(...spans.map((s) => Date.parse(s.startTs)));
  const end = Math.max(...spans.map((s) => Date.parse(s.startTs) + s.durationMs));
  return {
    traceId: id, startTs: new Date(start).toISOString(), durationMs: end - start, spans: spans.length,
    errors: spans.filter((s) => s.status === "error").length, root: spans[0].name,
    services: [...new Set(spans.map((s) => s.service))].sort(), userEmail: spans[0].userEmail,
  };
}

/** Dữ liệu giả để dựng giao diện khi chưa nối backend. */
export function createMockTracesApi(): TracesApi {
  return {
    async list(q) {
      const items = Object.keys(SPANS)
        .map(summary)
        .filter((t) => (!q.onlyErrors || t.errors > 0) && (!q.service || t.services.includes(q.service)))
        .filter((t) => !q.user.trim() || (t.userEmail ?? "").includes(q.user.trim()));
      return { items, nextCursor: null };
    },
    async get(traceId): Promise<TraceDetail> {
      const spans = SPANS[traceId];
      if (!spans) throw new Error("Không có trace này (có thể đã hết hạn lưu hoặc chưa ghi xong)");
      return {
        traceId,
        spans,
        audit: traceId === T1
          ? [{ id: 901, ts: at(3, 9400), event: "rag_ask", actor: "lan.nguyen@cty-a.example", label: "Tra cứu quy chế", summary: "tìm thấy", highlight: null, detail: { found: true, model: "local:qwen3-4b", latency_ms: 9400 }, traceId }]
          : [],
      };
    },
  };
}
