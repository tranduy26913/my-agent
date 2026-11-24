/**
 * Hợp đồng của trang Thư viện prompt với backend (/api/prompts, backend/app/api/prompts.py). JSON camelCase.
 * Mọi nhân viên xem và thêm được; sửa/xoá do người tạo hoặc admin (backend quyết định qua `canManage`).
 */

export interface PromptItem {
  id: number;
  title: string;
  description: string;
  /** Có thể chứa biến dạng {{ten_bien}} */
  body: string;
  category: string;
  /** Mẫu chuẩn do quản trị duyệt */
  official: boolean;
  authorName: string;
  mine: boolean;
  canManage: boolean;
  createdAt: string;
}

export interface PromptList {
  items: PromptItem[];
  total: number;
  page: number;
  pageSize: number;
  categories: string[];
  isAdmin: boolean;
}

export interface PromptQuery {
  q: string;
  category: string; // "" = tất cả
  mine: boolean;
  /** Bắt đầu từ 1 */
  page: number;
}

export interface PromptInput {
  title: string;
  description: string;
  body: string;
  category: string;
  /** Chỉ admin có tác dụng */
  official?: boolean;
}

export interface PromptsApi {
  list(query: PromptQuery): Promise<PromptList>;
  create(input: PromptInput): Promise<PromptItem>;
  update(id: number, input: PromptInput): Promise<PromptItem>;
  remove(id: number): Promise<void>;
}
