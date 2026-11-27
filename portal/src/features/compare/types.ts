/**
 * Hợp đồng của trang So sánh phiên bản văn bản với backend (backend/app/api/compare.py, docs/12). JSON camelCase.
 * Phần TÌM thay đổi do chương trình làm (tất định); model chỉ viết lời giải thích khi người dùng bấm.
 */
export type ChangeKind = "them" | "bo" | "sua" | "diChuyen" | "giuNguyen";
export type BackendKind = "them" | "bo" | "sua" | "di_chuyen" | "giu_nguyen";
export type Level = "cao" | "trung_binh" | "thap";
export type ExplainStatus = "off" | "ok" | "skipped_classified";

export interface Segment {
  op: "equal" | "insert" | "delete";
  text: string;
}

export interface Line {
  /** giu = không đổi, sua = sửa trong dòng, them = dòng mới, bo = dòng bị bỏ. */
  kieu: "giu" | "sua" | "them" | "bo";
  /** "Khoản 2" nếu dòng bắt đầu bằng số thứ tự. */
  khoan: string | null;
  truoc: string;
  sau: string;
  /** Chỉ có khi kieu = sua: các đoạn equal/delete/insert ghép lại ra câu cũ và câu mới. */
  segments: Segment[];
}

export interface Explanation {
  tomTat: string;
  doiTuongAnhHuong: string[];
  viSaoQuanTrong: string;
}

export interface Change {
  index: number;
  loai: BackendKind;
  label: string;
  labelTrai: string | null;
  labelPhai: string | null;
  doiSo: boolean;
  doiTen: boolean;
  doiCho: boolean;
  doGiong: number;
  mucDo: Level;
  lyDoMucDo: string[];
  /** Các con số đổi, kèm đơn vị: { truoc: "12 ngày", sau: "14 ngày" }. Bên không có = chuỗi rỗng. */
  soThayDoi: { truoc: string; sau: string }[];
  /** Rỗng với mục chỉ đổi số/vị trí hoặc giữ nguyên (nội dung không đổi). */
  lines: Line[];
  giaiThich: Explanation | null;
}

export interface VersionInfo {
  docId: string;
  soHieu: string | null;
  title: string;
  version: string | null;
  effectiveFrom: string | null;
  effectiveTo: string | null;
  classified: boolean;
  nUnits: number;
  /** true = tệp người dùng tải lên (docId = "@upload", title = tên tệp), không phải văn bản trong kho. */
  upload: boolean;
}

export interface CompareResult {
  id: string;
  left: VersionInfo;
  right: VersionInfo;
  counts: Record<ChangeKind, number>;
  /** Tỉ lệ Điều ghép được. Thấp = nhiều khả năng hai văn bản không phải hai phiên bản của nhau. */
  pairedRatio: number;
  /** Đã sắp: mức cao trước, mục giữ nguyên cuối. */
  changes: Change[];
  explainStatus: ExplainStatus;
  needsReview: boolean;
  reviewReasons: string[];
  model: string;
  latencyMs: number;
}

export type CompareRequest =
  | { leftDocId: string; rightDocId: string; explain?: boolean }
  | { document: string; fromDate?: string; toDate?: string; explain?: boolean };

export interface DocOption {
  docId: string;
  soHieu: string | null;
  title: string;
  docType: string | null;
  version: string | null;
  effectiveFrom: string | null;
  effectiveTo: string | null;
  status: "hieu-luc" | "het-hieu-luc" | "chua-hieu-luc";
  classified: boolean;
}

export interface SuggestedPair {
  leftDocId: string;
  rightDocId: string;
  leftTitle: string;
  rightTitle: string;
}

export interface Suggestions {
  documents: DocOption[];
  pairs: SuggestedPair[];
}

/** Một bên của phép so sánh có tệp: văn bản trong kho hoặc tệp tải lên (.docx, .md, .txt, PDF có lớp chữ). */
export type UploadSource = { docId: string } | { file: File };

export interface FilesRequest {
  left: UploadSource;
  right: UploadSource;
  /** Tệp tải lên thuộc diện Mật (mặc định true: hệ thống không tự biết). Khi đó model cloud không được giải thích tệp. */
  classified: boolean;
}

export interface CompareApi {
  suggestions(): Promise<Suggestions>;
  compare(req: CompareRequest): Promise<CompareResult>;
  /** Ít nhất một bên là tệp tải lên. Tệp không được lưu; kết quả lưu tạm như `compare`. */
  compareFiles(req: FilesRequest): Promise<CompareResult>;
  /** Giải thích MỘT thay đổi (model chạy trên máy: vài giây đến vài chục giây). Lỗi nếu lời giải thích có số bịa. */
  explain(runId: string, index: number): Promise<Change>;
  /** Bảng so sánh sửa đổi dạng .docx. */
  exportDocx(runId: string): Promise<Blob>;
}
