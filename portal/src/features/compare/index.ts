/** API công khai của mô-đun So sánh phiên bản văn bản. Ứng dụng chủ chỉ import từ file này. */
export { ComparePage } from "./components/ComparePage";
export { createHttpCompareApi } from "./api/http";
export { createMockCompareApi } from "./api/mock";
export type * from "./types";
