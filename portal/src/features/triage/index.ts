/** API công khai của mô-đun Phân loại ticket/email. Ứng dụng chủ chỉ import từ file này. */
export { TriagePage } from "./components/TriagePage";
export { createHttpTriageApi } from "./api/http";
export { createMockTriageApi } from "./api/mock";
export type * from "./types";
