import type { DataAnswer, DataAskApi, DataAskRequest, DataCatalog } from "../types";

/** Model local sinh SQL rồi tóm tắt, có thể sửa lỗi tới 3 lần: chờ lâu nhất 2,5 phút rồi báo lỗi. */
const TIMEOUT_MS = 150_000;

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
      throw new Error("Trợ lý phản hồi quá lâu. Hãy thử lại hoặc hỏi ngắn gọn hơn.");
    }
    throw new Error("Mất kết nối mạng");
  }
  if (!res.ok) throw new Error(errorMessage(await res.text(), res.status));
  return (await res.json()) as T;
}

/** Bản cài gọi REST thật. `baseUrl` là gốc nhóm data, ví dụ "/api/data" (đi qua BFF của portal). */
export function createHttpDataAskApi({ baseUrl }: { baseUrl: string }): DataAskApi {
  const base = baseUrl.replace(/\/$/, "");
  return {
    ask: (req: DataAskRequest) =>
      request<DataAnswer>(`${base}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(req),
      }),
    catalog: () => request<DataCatalog>(`${base}/catalog`, { method: "GET" }),
  };
}
