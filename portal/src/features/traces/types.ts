/**
 * Hợp đồng của trang Trace với backend (GET /api/admin/traces, backend/app/api/admin.py, ADR-011). JSON camelCase.
 * Chỉ admin gọi được. Span chỉ có số đo (model, token, độ trễ, id chunk, số dòng), không có nội dung câu hỏi hay kết
 * quả. Dòng audit đi kèm đã qua cùng bộ lọc danh sách trắng với trang Nhật ký.
 */

/** Một dòng Nhật ký cùng trace. Cùng dạng với AuditItem của mô-đun Nhật ký (mô-đun không import lẫn nhau). */
export interface TraceAuditItem {
  id: number;
  ts: string;
  event: string;
  actor: string;
  label: string;
  summary: string;
  highlight: "alert" | "warn" | null;
  detail: Record<string, unknown>;
  traceId?: string | null;
}

export interface TraceSummary {
  traceId: string;
  /** ISO 8601 */
  startTs: string;
  durationMs: number;
  spans: number;
  errors: number;
  /** Nhãn bước gốc: "knowledge-mcp · ask_knowledge" hoặc "POST /api/kb/ask" */
  root: string;
  services: string[];
  userEmail: string | null;
}

export interface TraceQuery {
  /** Một phần email người gọi */
  user: string;
  /** "" = mọi dịch vụ */
  service: string;
  onlyErrors: boolean;
}

export interface TraceList {
  items: TraceSummary[];
  /** Truyền lại làm `cursor` để lấy trang cũ hơn; null = hết */
  nextCursor: string | null;
}

export interface SpanItem {
  spanId: string;
  parentId: string | null;
  name: string;
  service: string;
  startTs: string;
  durationMs: number;
  status: "ok" | "error";
  userEmail: string | null;
  attrs: Record<string, unknown>;
}

export interface TraceDetail {
  traceId: string;
  spans: SpanItem[];
  audit: TraceAuditItem[];
}

export interface TracesApi {
  list(query: TraceQuery, cursor?: string | null): Promise<TraceList>;
  get(traceId: string): Promise<TraceDetail>;
}
