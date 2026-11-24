export const CATEGORY_LABEL: Record<string, string> = {
  "viet-email": "Viết email",
  "hop-hanh-chinh": "Họp & hành chính",
  "phan-tich": "Phân tích",
  "lap-trinh": "Lập trình",
  "dich-thuat": "Dịch thuật",
  "nhan-su": "Nhân sự",
  khac: "Khác",
};

export const categoryLabel = (c: string) => CATEGORY_LABEL[c] ?? c;

/** Các biến {{ten_bien}} trong prompt, không trùng, theo thứ tự xuất hiện. */
export function variablesOf(body: string): string[] {
  return [...new Set([...body.matchAll(/\{\{\s*([^{}\s]+)\s*\}\}/g)].map((m) => m[1]))];
}
