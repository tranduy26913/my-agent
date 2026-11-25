import type { DataAnswer, DataAskApi, DataCatalog } from "../types";

const base = {
  scopeNote: "Kết quả chỉ gồm dữ liệu của toàn công ty (không tính người đã nghỉ việc).",
  truncated: false,
  assumptions: [] as string[],
  needsReview: false,
  reviewReasons: [] as string[],
  clarifyQuestion: "",
  error: "",
  attempts: 1,
  model: "mock",
};

/** Dữ liệu giả để làm giao diện khi chưa có backend. Ba ca: có bảng, hỏi lại, thất bại. */
export function createMockDataAskApi(delayMs = 1200): DataAskApi {
  return {
    async catalog(): Promise<DataCatalog> {
      return {
        scopeNote: base.scopeNote,
        canAsk: true,
        suggestions: ["Phòng nào đã dùng nhiều ngày phép nhất năm nay?", "Có bao nhiêu đơn nghỉ đang chờ duyệt?", "Lương trung bình phòng KD?"],
        views: [
          { name: "so_du_phep", description: "Số dư phép năm của từng nhân viên theo từng năm.", columns: [{ name: "con_lai", description: "Số ngày phép còn lại." }] },
        ],
      };
    },
    async ask({ question }): Promise<DataAnswer> {
      await new Promise((r) => setTimeout(r, delayMs));
      if (/lương/i.test(question)) {
        return { ...base, status: "clarify", question, sql: "", columns: [], rows: [], summary: "", latencyMs: delayMs, clarifyQuestion: "Công cụ này không có dữ liệu lương. Bạn có thể hỏi về số dư phép hoặc đơn nghỉ." };
      }
      if (/lỗi/i.test(question)) {
        return { ...base, status: "failed", question, sql: "", columns: [], rows: [], summary: "", latencyMs: delayMs, attempts: 3, error: "Hàm pg_sleep() không được phép." };
      }
      return {
        ...base,
        status: "ok",
        question,
        sql: "SELECT nv.phong_ban, SUM(p.da_su_dung) AS tong_da_dung FROM so_du_phep AS p JOIN nhan_vien AS nv ON nv.ma_nv = p.ma_nv WHERE p.nam = 2026 GROUP BY nv.phong_ban ORDER BY tong_da_dung DESC LIMIT 501",
        columns: ["phong_ban", "tong_da_dung"],
        rows: [["DA", 52.5], ["KD", 38], ["TCKT", 21], ["HCNS", 19.5], ["CNTT", 17], ["BGD", 14]],
        assumptions: ["Hiểu \"năm nay\" là năm 2026."],
        summary: "Phòng DA dùng nhiều ngày phép nhất với 52,5 ngày, tiếp theo là KD với 38 ngày.",
        latencyMs: delayMs,
      };
    },
  };
}
