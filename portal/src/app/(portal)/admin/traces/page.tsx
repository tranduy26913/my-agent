import { Suspense } from "react";
import { TracesNextHost } from "@/host/AdminNextHost";

export const metadata = { title: "Trace" };

export default function TracesRoute() {
  // useSearchParams() trong host cần Suspense khi dựng trang tĩnh.
  return (
    <Suspense>
      <TracesNextHost />
    </Suspense>
  );
}
