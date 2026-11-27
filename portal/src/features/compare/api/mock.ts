import type { Change, CompareApi, CompareResult, Suggestions, UploadSource } from "../types";

const suggestions: Suggestions = {
  documents: [
    { docId: "CTA-QC-002", soHieu: "12/2023/QĐ-CTA", title: "Quy chế nghỉ phép (bản 2024)", docType: "quy-che", version: "1", effectiveFrom: "2024-01-01", effectiveTo: "2026-01-01", status: "het-hieu-luc", classified: false },
    { docId: "CTA-QC-003", soHieu: "01/2026/QĐ-CTA", title: "Quy chế nghỉ phép (bản 2026)", docType: "quy-che", version: "2", effectiveFrom: "2026-01-01", effectiveTo: null, status: "hieu-luc", classified: false },
    { docId: "CTA-QC-004", soHieu: null, title: "Quy chế lương thưởng", docType: "quy-che", version: "1", effectiveFrom: "2025-01-01", effectiveTo: null, status: "hieu-luc", classified: true },
  ],
  pairs: [{ leftDocId: "CTA-QC-002", rightDocId: "CTA-QC-003", leftTitle: "Quy chế nghỉ phép (bản 2024)", rightTitle: "Quy chế nghỉ phép (bản 2026)" }],
};

const changes: Change[] = [
  {
    index: 2, loai: "sua", label: "Điều 3. Số ngày nghỉ phép năm", labelTrai: "Điều 2. Số ngày nghỉ phép năm", labelPhai: "Điều 3. Số ngày nghỉ phép năm",
    doiSo: true, doiTen: false, doiCho: false, doGiong: 0.7, mucDo: "cao", lyDoMucDo: ["Đổi con số: 12 ngày → 14 ngày"],
    soThayDoi: [{ truoc: "12 ngày", sau: "14 ngày" }],
    lines: [
      {
        kieu: "sua", khoan: "Khoản 1",
        truoc: "1. Người lao động làm việc đủ 12 tháng được nghỉ 12 ngày phép năm hưởng nguyên lương.",
        sau: "1. Người lao động làm việc đủ 12 tháng được nghỉ 14 ngày phép năm hưởng nguyên lương.",
        segments: [
          { op: "equal", text: "1. Người lao động làm việc đủ 12 tháng được nghỉ " },
          { op: "delete", text: "12" },
          { op: "insert", text: "14" },
          { op: "equal", text: " ngày phép năm hưởng nguyên lương." },
        ],
      },
      { kieu: "giu", khoan: "Khoản 2", truoc: "2. Cứ đủ 05 năm làm việc tại Công ty, số ngày phép năm được tăng thêm 01 ngày.", sau: "2. Cứ đủ 05 năm làm việc tại Công ty, số ngày phép năm được tăng thêm 01 ngày.", segments: [] },
    ],
    giaiThich: null,
  },
  {
    index: 5, loai: "them", label: "Điều 7. Nghỉ ốm", labelTrai: null, labelPhai: "Điều 7. Nghỉ ốm",
    doiSo: false, doiTen: false, doiCho: false, doGiong: 0, mucDo: "cao", lyDoMucDo: ["Thêm mới cả Điều 7. Nghỉ ốm"], soThayDoi: [],
    lines: [
      { kieu: "them", khoan: "Khoản 2", truoc: "", sau: "2. Mỗi năm người lao động được Công ty hỗ trợ 02 ngày nghỉ ốm hưởng nguyên lương không cần giấy xác nhận của cơ sở y tế.", segments: [] },
    ],
    giaiThich: null,
  },
  {
    index: 0, loai: "sua", label: "Phần mở đầu", labelTrai: "Phần mở đầu", labelPhai: "Phần mở đầu",
    doiSo: false, doiTen: false, doiCho: false, doGiong: 0.4, mucDo: "trung_binh",
    lyDoMucDo: ["Phần mở đầu (số hiệu, ngày ban hành) thường đổi theo mỗi bản"], soThayDoi: [{ truoc: "12/2023", sau: "01/2026" }],
    lines: [
      {
        kieu: "sua", khoan: null,
        truoc: "(Ban hành kèm theo Quyết định số 12/2023/QĐ-CTA ngày 15/12/2023)",
        sau: "(Ban hành kèm theo Quyết định số 01/2026/QĐ-CTA ngày 10/12/2025)",
        segments: [
          { op: "equal", text: "(Ban hành kèm theo Quyết định số " },
          { op: "delete", text: "12/2023" },
          { op: "insert", text: "01/2026" },
          { op: "equal", text: "/QĐ-CTA ngày " },
          { op: "delete", text: "15/12/2023" },
          { op: "insert", text: "10/12/2025" },
          { op: "equal", text: ")" },
        ],
      },
    ],
    giaiThich: null,
  },
  {
    index: 1, loai: "giu_nguyen", label: "Điều 6. Nghỉ việc riêng có hưởng lương", labelTrai: "Điều 6. Nghỉ việc riêng có hưởng lương", labelPhai: "Điều 6. Nghỉ việc riêng có hưởng lương",
    doiSo: false, doiTen: false, doiCho: false, doGiong: 1, mucDo: "thap", lyDoMucDo: ["Không đổi"], soThayDoi: [], lines: [], giaiThich: null,
  },
];

const result: CompareResult = {
  id: "mock-run",
  left: { docId: "CTA-QC-002", soHieu: "12/2023/QĐ-CTA", title: "Quy chế nghỉ phép (bản 2024)", version: "1", effectiveFrom: "2024-01-01", effectiveTo: "2026-01-01", classified: false, nUnits: 7, upload: false },
  right: { docId: "CTA-QC-003", soHieu: "01/2026/QĐ-CTA", title: "Quy chế nghỉ phép (bản 2026)", version: "2", effectiveFrom: "2026-01-01", effectiveTo: null, classified: false, nUnits: 11, upload: false },
  counts: { them: 1, bo: 0, sua: 2, diChuyen: 0, giuNguyen: 1 },
  pairedRatio: 1,
  changes,
  explainStatus: "off",
  needsReview: false,
  reviewReasons: [],
  model: "",
  latencyMs: 12,
};

/** Dữ liệu giả để làm giao diện khi chưa có backend. */
export function createMockCompareApi(delayMs = 600): CompareApi {
  const wait = () => new Promise((r) => setTimeout(r, delayMs));
  return {
    async suggestions() {
      return suggestions;
    },
    async compare(req) {
      await wait();
      if ("leftDocId" in req && req.leftDocId === req.rightDocId) throw new Error("Hãy chọn hai văn bản khác nhau.");
      return structuredClone(result);
    },
    async compareFiles(req) {
      await wait();
      const side = (src: UploadSource, base: CompareResult["left"]): CompareResult["left"] => {
        if (!("file" in src)) return base;
        if (/\.(doc|docm|rtf|odt)$/i.test(src.file.name)) throw new Error(`Tệp (${src.file.name}): Đây là tệp Word đời cũ (.doc). Hãy mở bằng Word rồi lưu lại thành .docx.`);
        return { docId: "@upload", soHieu: null, title: src.file.name, version: null, effectiveFrom: null, effectiveTo: null, classified: req.classified, nUnits: 7, upload: true };
      };
      return { ...structuredClone(result), left: side(req.left, result.left), right: side(req.right, result.right) };
    },
    async explain(_runId, index) {
      await wait();
      const c = changes.find((x) => x.index === index);
      if (!c) throw new Error("Thay đổi này không cần giải thích (nội dung không đổi).");
      return {
        ...c,
        giaiThich: {
          tomTat: c.soThayDoi[0] ? `Đổi từ ${c.soThayDoi[0].truoc} sang ${c.soThayDoi[0].sau}.` : "Điều này được thêm mới ở bản sau.",
          doiTuongAnhHuong: ["Người lao động đủ 12 tháng"],
          viSaoQuanTrong: "Ảnh hưởng trực tiếp đến số ngày nghỉ của người lao động.",
        },
      };
    },
    async exportDocx() {
      await wait();
      return new Blob(["mock"], { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" });
    },
  };
}
