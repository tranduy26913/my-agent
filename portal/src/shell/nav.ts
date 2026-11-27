import {
  BarChart3,
  BookUser,
  CalendarDays,
  ChartColumn,
  FileText,
  Gauge,
  GitCompareArrows,
  House,
  KeyRound,
  Library,
  MailCheck,
  Mic,
  NotebookText,
  Plug,
  ScanText,
  ScrollText,
  Search,
  Server,
  UserCog,
  Users,
  Waypoints,
  type LucideIcon,
} from "lucide-react";

export type NavGroup = "main" | "gateway" | "tools" | "admin";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  group: NavGroup;
  /** Không khai = mọi người đều thấy. Chỉ để ẩn menu cho gọn; quyền thật do layout và API kiểm. */
  roles?: string[];
  /** Một câu mô tả, hiện ở lối tắt trang chủ. */
  description: string;
  /** false = trang tạm "Đang phát triển". */
  ready: boolean;
  /** true = ẩn khỏi sidebar và lối tắt trang chủ; trang vẫn còn, vào bằng đường dẫn trực tiếp. Bật lại = xoá dòng hidden. */
  hidden?: boolean;
}

/**
 * NGUỒN DUY NHẤT của điều hướng: sidebar, drawer điện thoại, tiêu đề trang và lối tắt trang chủ đều đọc từ đây
 * (docs/07 mục 2). Thêm trang mới = thêm một dòng ở đây + một file page.tsx.
 */
export const NAV: NavItem[] = [
  { href: "/", label: "Trang chủ", icon: House, group: "main", description: "Lối tắt tới các công cụ.", ready: true },

  { href: "/gateway/keys", label: "Quản lý keys", icon: KeyRound, group: "gateway", description: "Tạo, xem và thu hồi khoá API của bạn.", ready: true },
  { href: "/gateway/providers", label: "Provider & Account", icon: Plug, group: "gateway", description: "Các nhà cung cấp AI và tài khoản bạn được dùng.", ready: true },
  { href: "/gateway/usage", label: "Usage & Quota", icon: Gauge, group: "gateway", description: "Lượng dùng và hạn mức còn lại.", ready: true },
  { href: "/gateway/analytics", label: "Analytics", icon: BarChart3, group: "gateway", description: "Thống kê lượt gọi, token, chi phí, độ trễ.", ready: true },
  { href: "/gateway/admin/providers", label: "Quản lý Provider", icon: Server, group: "gateway", roles: ["admin"], description: "Thêm, sửa, bật/tắt nhà cung cấp AI.", ready: true },
  { href: "/gateway/admin/accounts", label: "Quản lý Account", icon: UserCog, group: "gateway", roles: ["admin"], description: "Quản lý tài khoản AI, hạn mức, gán người dùng.", ready: true },

  { href: "/tools/tra-cuu", label: "Tra cứu", icon: Search, group: "tools", description: "Hỏi đáp về quy chế, có trích dẫn nguồn.", ready: true },
  { href: "/tools/van-ban", label: "Văn bản", icon: FileText, group: "tools", description: "Duyệt các văn bản bạn được xem.", ready: true, hidden: true },
  { href: "/tools/nghi-phep", label: "Nghỉ phép", icon: CalendarDays, group: "tools", description: "Số ngày phép còn lại và đơn nghỉ.", ready: true, hidden: true },
  { href: "/tools/danh-ba", label: "Danh bạ", icon: BookUser, group: "tools", description: "Tìm đồng nghiệp theo tên, phòng ban.", ready: true, hidden: true },
  { href: "/tools/hoi-du-lieu", label: "Hỏi dữ liệu", icon: ChartColumn, group: "tools", description: "Hỏi số liệu phép, đơn nghỉ bằng tiếng Việt.", ready: true },
  { href: "/tools/phan-loai", label: "Phân loại thư", icon: MailCheck, group: "tools", description: "Phân loại email, ticket và soạn nháp trả lời.", ready: true },
  { href: "/tools/so-sanh", label: "So sánh phiên bản", icon: GitCompareArrows, group: "tools", description: "So hai phiên bản của một văn bản: Điều nào sửa, con số nào đổi.", ready: true },
  { href: "/tools/ocr", label: "OCR", icon: ScanText, group: "tools", description: "Lấy văn bản từ ảnh hoặc PDF.", ready: true },

  { href: "/tools/ghi-am", label: "Ghi âm", icon: Mic, group: "tools", description: "Chuyển ghi âm cuộc họp thành văn bản.", ready: true },
  { href: "/tools/prompt", label: "Thư viện prompt", icon: NotebookText, group: "tools", description: "Prompt mẫu cho việc hằng ngày, ai cũng thêm được.", ready: true },

  { href: "/admin/kb", label: "Kho tri thức", icon: Library, group: "admin", roles: ["admin"], description: "Nạp, kiểm tra và phân quyền tài liệu.", ready: true },
  { href: "/admin/users", label: "Tài khoản", icon: Users, group: "admin", roles: ["admin"], description: "Tạo, khoá, đặt lại mật khẩu.", ready: true },
  { href: "/admin/audit", label: "Nhật ký", icon: ScrollText, group: "admin", roles: ["admin"], description: "Ai đã làm gì, lúc nào.", ready: true },
  { href: "/admin/usage", label: "Chi phí", icon: BarChart3, group: "admin", roles: ["admin"], description: "Lượt gọi và chi phí theo người, theo model.", ready: true },
  { href: "/admin/traces", label: "Trace", icon: Waypoints, group: "admin", roles: ["admin"], description: "Từng bước của một yêu cầu: công cụ, model, thời gian.", ready: true },
];

export const GROUP_LABEL: Record<NavGroup, string | null> = {
  main: null,
  gateway: "Gateway AI",
  tools: "Công cụ",
  admin: "Quản trị",
};

export const CHAT_URL = process.env.NEXT_PUBLIC_CHAT_URL ?? "http://localhost:3080";

/** Trang không có trong menu nhưng vẫn cần tiêu đề ở header. */
export const EXTRA_TITLES: Record<string, string> = { "/403": "Không có quyền" };

export function findNavItem(pathname: string): NavItem | undefined {
  return NAV.find((n) => (n.href === "/" ? pathname === "/" : pathname === n.href || pathname.startsWith(`${n.href}/`)));
}
