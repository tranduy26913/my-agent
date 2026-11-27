"use client";

import { useCallback, useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { AuditPage, createHttpAuditApi, createMockAuditApi } from "@/features/audit";
import { TracesPage, createHttpTracesApi, createMockTracesApi } from "@/features/traces";
import { UsagePage, createHttpUsageApi, createMockUsageApi } from "@/features/usage";
import { UsersPage, createHttpUsersApi } from "@/features/users";

/**
 * ADAPTER cho nhóm trang quản trị đọc dữ liệu từ backend (/api/admin/*): chọn nguồn dữ liệu. Cùng công tắc với Kho tri
 * thức: có NEXT_PUBLIC_KB_API_URL (ví dụ "/api/kb") thì gọi backend thật qua BFF, bỏ trống thì dùng dữ liệu giả.
 */
const USE_BACKEND = !!process.env.NEXT_PUBLIC_KB_API_URL;
const ADMIN_BASE = "/api/admin";

export function AuditNextHost() {
  const api = useMemo(() => (USE_BACKEND ? createHttpAuditApi({ baseUrl: ADMIN_BASE }) : createMockAuditApi()), []);
  return <AuditPage api={api} traceHref={(id) => `/admin/traces?id=${id}`} />;
}

/** Trace đang mở nằm trên URL (?id=...) để admin gửi link cho nhau và để Nhật ký mở thẳng được một trace. */
export function TracesNextHost() {
  const api = useMemo(() => (USE_BACKEND ? createHttpTracesApi({ baseUrl: ADMIN_BASE }) : createMockTracesApi()), []);
  const router = useRouter();
  const pathname = usePathname();
  const id = useSearchParams().get("id");
  const onTraceChange = useCallback(
    (next: string | null) => router.replace(next ? `${pathname}?id=${next}` : pathname, { scroll: false }),
    [router, pathname],
  );
  return <TracesPage api={api} traceId={id} onTraceChange={onTraceChange} />;
}

export function UsageNextHost() {
  const api = useMemo(() => (USE_BACKEND ? createHttpUsageApi({ baseUrl: ADMIN_BASE }) : createMockUsageApi()), []);
  return <UsagePage api={api} />;
}

/** Trang Tài khoản không có dữ liệu giả: tạo/khoá tài khoản thật chỉ có nghĩa khi gọi backend (docs/07 mục 9). */
export function UsersNextHost() {
  const api = useMemo(() => createHttpUsersApi({ baseUrl: ADMIN_BASE }), []);
  return <UsersPage api={api} />;
}
