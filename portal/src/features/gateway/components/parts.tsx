import type { ReactNode } from "react";
import { Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { STATUS_META, type Status } from "../mock";

/** Đầu trang: tiêu đề phụ + nút hành động (chưa gắn sự kiện). */
export function Toolbar({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 className="text-lg font-semibold">{title}</h2>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      {children ? <div className="flex flex-wrap items-center gap-2">{children}</div> : null}
    </div>
  );
}

/** Nhắc rằng đây là giao diện tạm, dữ liệu minh hoạ. */
export function MockNotice() {
  return (
    <p className="flex items-center gap-2 rounded-lg bg-primary/10 px-3 py-2 text-sm text-primary-ink">
      <Info className="size-4 shrink-0" />
      Giao diện tạm với dữ liệu minh hoạ; chưa kết nối backend.
    </p>
  );
}

export function StatusBadge({ status }: { status: Status }) {
  const m = STATUS_META[status];
  return (
    <Badge variant="secondary" className={m.cls}>
      {m.label}
    </Badge>
  );
}
