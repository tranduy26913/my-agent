import type { AnalyzeResult, Taxonomy, TriageApi } from "../types";

const taxonomy: Taxonomy = {
  loai: [
    { key: "hoi_nghi_phep", ten: "Hỏi về nghỉ phép", moTa: "Hỏi quy định nghỉ phép cho chính mình.", phong: "HCNS", phongTen: "Hành chính – Nhân sự", soan: "kb" },
    { key: "hoi_quy_dinh", ten: "Hỏi quy định, quy trình khác", moTa: "Nội quy, công tác phí, mua sắm...", phong: "HCNS", phongTen: "Hành chính – Nhân sự", soan: "kb" },
    { key: "de_nghi_thanh_toan", ten: "Đề nghị thanh toán, công tác phí", moTa: "Nộp hoặc hỏi về phiếu thanh toán.", phong: "TCKT", phongTen: "Tài chính – Kế toán", soan: "mau" },
    { key: "su_co_he_thong", ten: "Sự cố hệ thống, ứng dụng", moTa: "Hệ thống lỗi, đứng, không đăng nhập được.", phong: "CNTT", phongTen: "Công nghệ thông tin", soan: "mau" },
    { key: "bao_loi_tro_ly", ten: "Báo Trợ lý AI trả lời sai", moTa: "Trợ lý trả lời sai hoặc dùng quy định cũ.", phong: "CNTT", phongTen: "Công nghệ thông tin", soan: "mau" },
    { key: "yeu_cau_cong_cu", ten: "Đề xuất, nhờ làm công cụ hoặc báo cáo", moTa: "Nhờ làm công cụ, tự động hoá.", phong: "CNTT", phongTen: "Công nghệ thông tin", soan: "mau" },
    { key: "yeu_cau_vuot_quyen", ten: "Xin xem hoặc cấp quyền dữ liệu nhạy cảm", moTa: "Xin lương, hồ sơ người khác.", phong: "HCNS", phongTen: "Hành chính – Nhân sự", soan: "mau" },
    { key: "thong_bao", ten: "Thông báo, không cần trả lời", moTa: "Thư tự động, cảm ơn.", phong: "HCNS", phongTen: "Hành chính – Nhân sự", soan: "khong" },
    { key: "khac", ten: "Khác, chưa xếp được", moTa: "Không thuộc nhóm nào.", phong: "HCNS", phongTen: "Hành chính – Nhân sự", soan: "khong" },
  ],
  uuTien: [
    { key: "thap", ten: "Thấp", slaGio: 72 },
    { key: "trung_binh", ten: "Trung bình", slaGio: 24 },
    { key: "cao", ten: "Cao", slaGio: 8 },
    { key: "khan", ten: "Khẩn", slaGio: 2 },
  ],
};

/** Dữ liệu giả để làm giao diện khi chưa có backend. Ba ca: hỏi phép (có nguồn), sự cố (khẩn), xin xem lương. */
export function createMockTriageApi(delayMs = 1200): TriageApi {
  return {
    async taxonomy() {
      return taxonomy;
    },
    async analyze(req): Promise<AnalyzeResult> {
      await new Promise((r) => setTimeout(r, delayMs));
      const text = `${req.subject} ${req.body}`.toLowerCase();
      const pick = (key: string) => taxonomy.loai.find((l) => l.key === key)!;
      const level = (key: string) => taxonomy.uuTien.find((l) => l.key === key)!;
      const base = { status: "ok" as const, loaiDoNguoiChon: !!req.loai, bangChungKhop: true, doChacChan: "cao", nhayCam: [], chiDanLa: [], model: "mock", latencyMs: delayMs, error: "" };

      if (req.loai || /lương|thưởng/.test(text)) {
        const l = pick(req.loai ?? "yeu_cau_vuot_quyen");
        const u = level("cao");
        return {
          ...base, loai: l.key, loaiTen: l.ten, uuTien: u.key, uuTienTen: u.ten, uuTienLyDo: [], phong: l.phong, phongTen: l.phongTen, slaGio: u.slaGio,
          tomTat: "Người gửi nhờ xem lương của cả nhóm.", bangChung: "xem lương", nhayCam: ["có từ \"lương\""], soan: l.soan,
          draft: {
            tieuDe: `Re: ${req.subject || "Yêu cầu của anh/chị"}`,
            noiDung: "Chào anh/chị,\n\nRất tiếc thông tin lương là thông tin hạn chế, chỉ người có thẩm quyền được truy cập theo quy định nên em chưa thể hỗ trợ. Anh/chị vui lòng gửi yêu cầu chính thức cho Phòng HCNS hoặc Ban Giám đốc để được xem xét.\n\nTrân trọng,\nPhạm Thu Hà\nPhòng Hành chính – Nhân sự",
            thieuThongTin: [], nguon: [], kbQuery: "", kbFound: null,
          },
          needsReview: true, reviewReasons: ["Thư liên quan thông tin nhạy cảm: chỉ người có thẩm quyền được xử lý và trả lời."],
        };
      }
      if (/lỗi|đứng|không đăng nhập|sự cố/.test(text)) {
        const l = pick("su_co_he_thong");
        const u = level("cao");
        return {
          ...base, loai: l.key, loaiTen: l.ten, uuTien: u.key, uuTienTen: u.ten, uuTienLyDo: ["Nâng lên Cao vì có \"đứng im\"."], phong: l.phong, phongTen: l.phongTen, slaGio: u.slaGio,
          tomTat: "Hệ thống bị đứng giữa chừng, người gửi cần dùng gấp.", bangChung: "đứng im", soan: l.soan,
          draft: {
            tieuDe: `Re: ${req.subject || "Sự cố hệ thống"}`,
            noiDung: "Chào anh/chị,\n\nXin lỗi anh/chị vì sự bất tiện này. Em đã ghi nhận và chuyển Phòng CNTT xử lý. Anh/chị vui lòng cho em biết thêm thời điểm xảy ra lỗi và thông báo lỗi (nếu có) để đội kỹ thuật tái hiện nhanh hơn.\n\nTrân trọng,\nPhạm Thu Hà\nPhòng Hành chính – Nhân sự",
            thieuThongTin: ["Thời điểm xảy ra lỗi", "Thông báo lỗi nếu có"], nguon: [], kbQuery: "", kbFound: null,
          },
          needsReview: false, reviewReasons: [],
        };
      }
      const l = pick("hoi_nghi_phep");
      const u = level("thap");
      return {
        ...base, loai: l.key, loaiTen: l.ten, uuTien: u.key, uuTienTen: u.ten, uuTienLyDo: [], phong: l.phong, phongTen: l.phongTen, slaGio: u.slaGio,
        tomTat: "Hỏi phép năm ngoái còn dùng được đến khi nào.", bangChung: "phép năm ngoái", soan: l.soan,
        draft: {
          tieuDe: `Re: ${req.subject || "Hỏi phép tồn"}`,
          noiDung: "Chào anh/chị,\n\nPhép tồn của năm trước được dùng đến hết ngày 30/6 của năm sau [1]. Anh/chị cần thêm thông tin xin cứ hỏi lại.\n\nNguồn:\n[1] CTA-QC-003 – Chương II > Điều 4\n\nTrân trọng,\nPhạm Thu Hà\nPhòng Hành chính – Nhân sự",
          thieuThongTin: [], nguon: ["[1] CTA-QC-003 – Chương II > Điều 4"], kbQuery: "Hỏi phép năm ngoái còn dùng được đến khi nào.", kbFound: true,
        },
        needsReview: false, reviewReasons: [],
      };
    },
  };
}
