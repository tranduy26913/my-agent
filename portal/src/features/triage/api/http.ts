import type { AnalyzeRequest, AnalyzeResult, Taxonomy, TriageApi } from "../types";

/** Model local phân loại rồi (có thể) tra kho và soạn nháp: hai lần gọi nối nhau, chờ lâu nhất 2 phút. */
const TIMEOUT_MS = 120_000;

/** FastAPI trả lỗi dạng {"detail": "..."} (hoặc mảng lỗi kiểm tra dữ liệu): bóc ra câu để hiện cho người dùng. */
function errorMessage(raw: string, status: number): string {
  try {
    const detail = (JSON.parse(raw) as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail)) {
      const msgs = detail.map((e) => (e as { msg?: string }).msg).filter(Boolean);
      if (msgs.length) return msgs.join("; ");
    }
  } catch {
    /* không phải JSON: dùng nguyên văn */
  }
  return raw || `Lỗi ${status}`;
}

async function request<T>(url: string, init: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, { ...init, credentials: "same-origin", signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch (e) {
    if (e instanceof DOMException && e.name === "TimeoutError") {
      throw new Error("Trợ lý phản hồi quá lâu. Hãy thử lại hoặc rút gọn nội dung thư.");
    }
    throw new Error("Mất kết nối mạng");
  }
  if (!res.ok) throw new Error(errorMessage(await res.text(), res.status));
  return (await res.json()) as T;
}

/** Bản cài gọi REST thật. `baseUrl` là gốc nhóm triage, ví dụ "/api/triage" (đi qua BFF của portal). */
export function createHttpTriageApi({ baseUrl }: { baseUrl: string }): TriageApi {
  const base = baseUrl.replace(/\/$/, "");
  return {
    analyze: (req: AnalyzeRequest) =>
      request<AnalyzeResult>(`${base}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(req),
      }),
    taxonomy: () => request<Taxonomy>(`${base}/taxonomy`, { method: "GET" }),
  };
}
