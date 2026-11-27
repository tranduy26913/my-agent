/** API công khai của mô-đun Trace (ADR-011). Ứng dụng chủ chỉ import từ file này. */
export { TracesPage } from "./components/TracesPage";
export { createHttpTracesApi } from "./api/http";
export { createMockTracesApi } from "./api/mock";
export type * from "./types";
