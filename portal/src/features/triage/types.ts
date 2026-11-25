/**
 * Hợp đồng của trang Phân loại ticket/email với backend (POST /api/triage/analyze, GET /api/triage/taxonomy;
 * backend/app/api/triage.py). JSON camelCase. Hệ thống không gửi thư và không tạo ticket: kết quả chỉ để người
 * dùng đọc, sửa rồi tự gửi.
 */
export type Channel = "email" | "ticket";
export type AnalyzeStatus = "ok" | "blocked" | "failed";
export type SoanMode = "kb" | "mau" | "khong";

export interface AnalyzeRequest {
  subject: string;
  body: string;
  senderName: string;
  channel: Channel;
  /** Có = người chọn tay, backend bỏ bước phân loại của model (dùng cho "soạn lại theo loại khác"). */
  loai?: string;
  wantDraft?: boolean;
}

export interface TriageDraft {
  tieuDe: string;
  /** Cả thư: lời chào, thân, nguồn, chữ ký. Người dùng sửa được trước khi sao chép. */
  noiDung: string;
  /** Những điều nên hỏi lại người gửi. */
  thieuThongTin: string[];
  /** Các nguồn đã trích trong nháp, dạng "[1] CTA-QC-003 – Điều 4". */
  nguon: string[];
  /** Câu đã đem đi tra kho tri thức (rỗng nếu loại này không tra kho). */
  kbQuery: string;
  /** null = loại này không tra kho; false = tra mà kho không có thông tin. */
  kbFound: boolean | null;
}

export interface AnalyzeResult {
  status: AnalyzeStatus;
  loai: string;
  loaiTen: string;
  loaiDoNguoiChon: boolean;
  uuTien: string;
  uuTienTen: string;
  uuTienLyDo: string[];
  phong: string;
  phongTen: string;
  slaGio: number;
  tomTat: string;
  /** Cụm model trích từ thư làm căn cứ chọn loại. */
  bangChung: string;
  /** false = cụm này không có trong thư (model bịa): phải tự đọc lại. */
  bangChungKhop: boolean;
  doChacChan: string;
  nhayCam: string[];
  chiDanLa: string[];
  soan: SoanMode;
  draft: TriageDraft | null;
  needsReview: boolean;
  reviewReasons: string[];
  error: string;
  model: string;
  latencyMs: number;
}

export interface TaxonomyLoai {
  key: string;
  ten: string;
  moTa: string;
  phong: string;
  phongTen: string;
  soan: SoanMode;
}

export interface TaxonomyLevel {
  key: string;
  ten: string;
  slaGio: number;
}

export interface Taxonomy {
  loai: TaxonomyLoai[];
  uuTien: TaxonomyLevel[];
}

export interface TriageApi {
  analyze(req: AnalyzeRequest): Promise<AnalyzeResult>;
  taxonomy(): Promise<Taxonomy>;
}
