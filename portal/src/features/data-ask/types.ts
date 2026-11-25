/**
 * Hợp đồng của trang Hỏi dữ liệu với backend (POST /api/data/ask, GET /api/data/catalog; backend/app/api/text2sql.py).
 * JSON camelCase. Ai xem được dữ liệu của ai do Postgres RLS quyết định theo người đang đăng nhập (ADR-008),
 * không theo bất cứ thứ gì client gửi lên.
 */
export interface DataAskRequest {
  question: string;
}

export type DataAnswerStatus = "ok" | "clarify" | "denied" | "failed";
export type Cell = string | number | boolean | null;

export interface DataAnswer {
  status: DataAnswerStatus;
  question: string;
  /** Câu báo phạm vi do backend dựng, ví dụ "Kết quả chỉ gồm dữ liệu của chính bạn". Luôn phải hiện. */
  scopeNote: string;
  /** Câu SQL đã chạy (đã qua kiểm tra, có LIMIT). Rỗng khi hỏi lại hoặc thất bại trước khi chạy. */
  sql: string;
  columns: string[];
  rows: Cell[][];
  /** true = còn dòng sau giới hạn 500 */
  truncated: boolean;
  /** Những điều trợ lý đã tự giả định khi câu hỏi chưa rõ (ví dụ "hiểu là năm 2026") */
  assumptions: string[];
  /** Tóm tắt 1 đến 3 câu. Rỗng khi tóm tắt có số không khớp kết quả (đã bị ẩn). */
  summary: string;
  needsReview: boolean;
  reviewReasons: string[];
  clarifyQuestion: string;
  error: string;
  attempts: number;
  model: string;
  latencyMs: number;
}

export interface CatalogColumn {
  name: string;
  description: string;
}

export interface CatalogView {
  name: string;
  description: string;
  columns: CatalogColumn[];
}

export interface DataCatalog {
  scopeNote: string;
  canAsk: boolean;
  views: CatalogView[];
  /** Câu gợi ý theo phạm vi của người đăng nhập */
  suggestions: string[];
}

export interface DataAskApi {
  ask(req: DataAskRequest): Promise<DataAnswer>;
  catalog(): Promise<DataCatalog>;
}
