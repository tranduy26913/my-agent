import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { getMe } from "@/lib/me.server";
import { ROLE_ADMIN, hasAnyRole } from "@/lib/me";

/** Cổng chung của /gateway/admin/*: chỉ admin. Ẩn menu chỉ để gọn; đây mới là chỗ chặn khi gõ thẳng URL. */
export default async function GatewayAdminLayout({ children }: { children: ReactNode }) {
  const me = await getMe();
  if (!hasAnyRole(me, [ROLE_ADMIN])) redirect("/403?need=admin");
  return children;
}
