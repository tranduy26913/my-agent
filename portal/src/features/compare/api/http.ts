import type { Change, CompareApi, CompareRequest, CompareResult, FilesRequest, Suggestions, UploadSource } from "../types";

/** So sánh là code tất định nên nhanh. Giải thích gọi model chạy trên máy nên chờ lâu hơn. */
const COMPARE_TIMEOUT_MS = 60_000;
const EXPLAIN_TIMEOUT_MS = 180_000;
/** Tải tệp lên (tới vài chục MB) rồi đọc và so sánh. */
const UPLOAD_TIMEOUT_MS = 180_000;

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

async function send(url: string, init: RequestInit, timeoutMs: number): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(url, { ...init, credentials: "same-origin", signal: AbortSignal.timeout(timeoutMs) });
  } catch (e) {
    if (e instanceof DOMException && e.name === "TimeoutError") {
      throw new Error("Máy chủ phản hồi quá lâu. Hãy thử lại.");
    }
    throw new Error("Mất kết nối mạng");
  }
  if (!res.ok) throw new Error(errorMessage(await res.text(), res.status));
  return res;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

function filesForm(req: FilesRequest): FormData {
  const form = new FormData();
  const put = (side: "left" | "right", src: UploadSource) => {
    if ("file" in src) form.set(`${side}File`, src.file, src.file.name);
    else form.set(`${side}DocId`, src.docId);
  };
  put("left", req.left);
  put("right", req.right);
  form.set("classified", String(req.classified));
  return form;
}

/** Bản cài gọi REST thật. `baseUrl` là gốc nhóm compare, ví dụ "/api/compare" (đi qua BFF của portal). */
export function createHttpCompareApi({ baseUrl }: { baseUrl: string }): CompareApi {
  const base = baseUrl.replace(/\/$/, "");
  return {
    suggestions: async () => (await send(`${base}/documents`, { method: "GET" }, COMPARE_TIMEOUT_MS)).json() as Promise<Suggestions>,
    compare: async (req: CompareRequest) => (await send(base, json(req), COMPARE_TIMEOUT_MS)).json() as Promise<CompareResult>,
    // Không đặt Content-Type: trình duyệt tự thêm ranh giới (boundary) cho multipart.
    compareFiles: async (req: FilesRequest) =>
      (await send(`${base}/files`, { method: "POST", body: filesForm(req) }, UPLOAD_TIMEOUT_MS)).json() as Promise<CompareResult>,
    explain: async (runId, index) =>
      (await send(`${base}/${encodeURIComponent(runId)}/explain`, json({ index }), EXPLAIN_TIMEOUT_MS)).json() as Promise<Change>,
    exportDocx: async (runId) =>
      (await send(`${base}/${encodeURIComponent(runId)}/export.docx`, { method: "GET" }, COMPARE_TIMEOUT_MS)).blob(),
  };
}
