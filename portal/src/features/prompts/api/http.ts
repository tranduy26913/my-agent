import { apiJson } from "@/lib/http";
import type { PromptInput, PromptItem, PromptList, PromptQuery, PromptsApi } from "../types";

const JSON_HEADERS = { "content-type": "application/json" };

/** Bản cài gọi REST thật. `baseUrl` ví dụ "/api/prompts" (đi qua BFF của portal). */
export function createHttpPromptsApi({ baseUrl }: { baseUrl: string }): PromptsApi {
  const base = baseUrl.replace(/\/$/, "");
  return {
    list(query: PromptQuery) {
      const params = new URLSearchParams();
      if (query.q.trim()) params.set("q", query.q.trim());
      if (query.category) params.set("category", query.category);
      if (query.mine) params.set("mine", "true");
      if (query.page > 1) params.set("page", String(query.page));
      const qs = params.toString();
      return apiJson<PromptList>(`${base}${qs ? `?${qs}` : ""}`);
    },
    create(input: PromptInput) {
      return apiJson<PromptItem>(base, { method: "POST", headers: JSON_HEADERS, body: JSON.stringify(input) });
    },
    update(id: number, input: PromptInput) {
      return apiJson<PromptItem>(`${base}/${id}`, { method: "PUT", headers: JSON_HEADERS, body: JSON.stringify(input) });
    },
    remove(id: number) {
      return apiJson<void>(`${base}/${id}`, { method: "DELETE" });
    },
  };
}
