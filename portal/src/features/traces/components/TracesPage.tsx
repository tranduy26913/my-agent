import { useMemo, useState } from "react";
import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { RotateCcw, Search, TriangleAlert, Waypoints } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardFooter } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";
import type { SpanItem, TraceQuery, TracesApi } from "../types";

const ALL = "all";
const SERVICES = ["backend", "knowledge-mcp", "erp-mcp"];
const EMPTY_QUERY: TraceQuery = { user: "", service: "", onlyErrors: false };
const TRACE_ID = /^[0-9a-f]{32}$/;

function fmtDateTime(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  const year = d.getFullYear() === new Date().getFullYear() ? "" : `/${d.getFullYear()}`;
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}${year} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function fmtMs(ms: number): string {
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toLocaleString("vi-VN", { maximumFractionDigits: 1 })} s`;
}

/** Thuộc tính của span dạng "top_k 8 · hits 8". Bỏ các khoá đã thể hiện ở nhãn. */
function attrText(attrs: Record<string, unknown>): string {
  const skip = new Set(["mcp.server", "mcp.tool", "http.request.method", "http.route"]);
  return Object.entries(attrs)
    .filter(([k, v]) => !skip.has(k) && v !== null && v !== "")
    .map(([k, v]) => {
      const key = k.replace(/^gen_ai\.(usage|request|response)\./, "").replaceAll("_", " ");
      const val = Array.isArray(v) ? `[${v.join(", ")}]` : typeof v === "boolean" ? (v ? "có" : "không") : String(v);
      return `${key} ${val}`;
    })
    .join(" · ");
}

interface Row {
  span: SpanItem;
  depth: number;
}

/** Xếp span thành cây theo thứ tự thời gian. Span có cha ở dịch vụ chưa ghi span (vd portal) được coi là gốc. */
function toRows(spans: SpanItem[]): Row[] {
  const ids = new Set(spans.map((s) => s.spanId));
  const children = new Map<string, SpanItem[]>();
  const roots: SpanItem[] = [];
  for (const s of spans) {
    if (s.parentId && ids.has(s.parentId)) children.set(s.parentId, [...(children.get(s.parentId) ?? []), s]);
    else roots.push(s);
  }
  const byStart = (a: SpanItem, b: SpanItem) => Date.parse(a.startTs) - Date.parse(b.startTs);
  const out: Row[] = [];
  const walk = (s: SpanItem, depth: number) => {
    out.push({ span: s, depth });
    for (const c of (children.get(s.spanId) ?? []).sort(byStart)) walk(c, depth + 1);
  };
  for (const r of roots.sort(byStart)) walk(r, 0);
  return out;
}

function TraceDetailSheet({ api, traceId, onClose }: { api: TracesApi; traceId: string | null; onClose: () => void }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["trace", traceId],
    queryFn: () => api.get(traceId as string),
    enabled: !!traceId,
    retry: false,
  });
  const rows = useMemo(() => toRows(data?.spans ?? []), [data]);
  const start = Math.min(...(data?.spans ?? []).map((s) => Date.parse(s.startTs)));
  const end = Math.max(...(data?.spans ?? []).map((s) => Date.parse(s.startTs) + s.durationMs));
  const total = Math.max(1, end - start);

  return (
    <Sheet open={!!traceId} onOpenChange={(o) => (o ? null : onClose())}>
      <SheetContent side="right" className="w-full gap-0 overflow-y-auto p-0 data-[side=right]:sm:max-w-[48rem]">
        <SheetHeader className="px-6 pb-4 pt-5 pr-14">
          <SheetTitle className="text-lg font-semibold">Trace</SheetTitle>
          <SheetDescription className="break-all font-mono text-xs">{traceId}</SheetDescription>
          {data ? (
            <p className="text-sm text-muted-foreground">
              {fmtDateTime(new Date(start).toISOString())} · {fmtMs(end - start)} · {data.spans.length} bước
            </p>
          ) : null}
        </SheetHeader>

        <div className="flex flex-col gap-6 px-6 pb-8">
          {isLoading ? <Skeleton className="h-40 w-full" /> : null}
          {error ? (
            <Alert variant="destructive" className="flex items-center gap-3 border-0 bg-destructive/10 px-4 py-3">
              <TriangleAlert className="size-4 shrink-0" />
              <p className="text-sm">{error.message}</p>
            </Alert>
          ) : null}

          {data && rows.length ? (
            <section className="flex flex-col gap-1" aria-label="Các bước">
              {rows.map(({ span: s, depth }) => {
                const left = ((Date.parse(s.startTs) - start) / total) * 100;
                const width = Math.max(0.5, (s.durationMs / total) * 100);
                return (
                  <div key={s.spanId} className={cn("rounded-lg px-2 py-1.5", s.status === "error" && "bg-destructive/5")}>
                    <div className="flex items-baseline gap-2" style={{ paddingLeft: `${depth * 16}px` }}>
                      <span className={cn("min-w-0 flex-1 truncate text-sm font-medium", s.status === "error" && "text-destructive")}>{s.name}</span>
                      <Badge variant="secondary" className="shrink-0 rounded-md text-[11px]">{s.service}</Badge>
                      <span className="w-16 shrink-0 text-right text-xs tabular-nums text-muted-foreground">{fmtMs(s.durationMs)}</span>
                    </div>
                    <div className="relative mt-1 h-1.5 rounded-full bg-muted" aria-hidden>
                      <div
                        className={cn("absolute h-1.5 rounded-full", s.status === "error" ? "bg-destructive" : "bg-primary")}
                        style={{ left: `${left}%`, width: `${Math.min(width, 100 - left)}%` }}
                      />
                    </div>
                    {attrText(s.attrs) ? (
                      <p className="mt-1 break-words text-xs text-muted-foreground" style={{ paddingLeft: `${depth * 16}px` }}>{attrText(s.attrs)}</p>
                    ) : null}
                  </div>
                );
              })}
            </section>
          ) : data ? (
            <p className="text-sm text-muted-foreground">Trace này chưa có bước nào được ghi, chỉ có dòng nhật ký bên dưới.</p>
          ) : null}

          {data ? (
            <section className="flex flex-col gap-2" aria-label="Nhật ký cùng trace">
              <h3 className="text-sm font-semibold">Nhật ký cùng trace</h3>
              {data.audit.length ? (
                data.audit.map((a) => (
                  <div key={a.id} className="flex flex-wrap items-baseline gap-x-2 text-sm">
                    <span className="tabular-nums text-muted-foreground">{fmtDateTime(a.ts)}</span>
                    <Badge variant="secondary" className="rounded-lg">{a.label}</Badge>
                    <span className="truncate">{a.actor}</span>
                    {a.summary ? <span className="text-muted-foreground">{a.summary}</span> : null}
                  </div>
                ))
              ) : (
                <p className="text-sm text-muted-foreground">Không có dòng nhật ký nào của backend cùng trace này.</p>
              )}
            </section>
          ) : null}

          <p className="text-xs text-muted-foreground">
            Trace chỉ ghi số đo: thời gian, model, số token, mã đoạn tài liệu, số dòng dữ liệu. Câu hỏi và kết quả không được ghi ở đây.
          </p>
        </div>
      </SheetContent>
    </Sheet>
  );
}

/** Trang Trace (ADR-011): danh sách trace gần nhất, mở một trace để xem từng bước. Không gồm khung portal. */
export function TracesPage({
  api,
  traceId,
  onTraceChange,
}: {
  api: TracesApi;
  /** Trace đang mở (lấy từ URL ở ứng dụng chủ); null = đóng */
  traceId: string | null;
  onTraceChange: (traceId: string | null) => void;
}) {
  const [query, setQuery] = useState<TraceQuery>(EMPTY_QUERY);
  const [lookup, setLookup] = useState("");
  const filtered = query.user !== "" || query.service !== "" || query.onlyErrors;
  const set = (patch: Partial<TraceQuery>) => setQuery((q) => ({ ...q, ...patch }));

  const { data, isLoading, isPlaceholderData, error, refetch, fetchNextPage, hasNextPage, isFetchingNextPage } = useInfiniteQuery({
    queryKey: ["traces", query],
    queryFn: ({ pageParam }) => api.list(query, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.nextCursor,
    placeholderData: keepPreviousData,
  });
  const loading = isLoading || isPlaceholderData;
  const items = useMemo(() => data?.pages.flatMap((p) => p.items) ?? [], [data]);
  const lookupId = lookup.trim().toLowerCase();

  return (
    <div className="flex flex-col gap-4 text-foreground">
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (TRACE_ID.test(lookupId)) onTraceChange(lookupId);
        }}
      >
        <Input
          value={lookup}
          onChange={(e) => setLookup(e.target.value)}
          placeholder="Mã trace (32 ký tự), ví dụ từ thông báo lỗi người dùng gửi"
          aria-label="Mã trace"
          className="bg-card font-mono sm:max-w-md"
        />
        <Button type="submit" variant="secondary" disabled={!TRACE_ID.test(lookupId)}>
          <Search />
          Mở
        </Button>
      </form>

      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
        <Input
          value={query.user}
          onChange={(e) => set({ user: e.target.value })}
          placeholder="Người gọi (email)"
          aria-label="Người gọi"
          className="bg-card sm:w-64"
        />
        <Select value={query.service || ALL} onValueChange={(v) => set({ service: v === ALL ? "" : v })}>
          <SelectTrigger className="w-full bg-card sm:w-48" aria-label="Dịch vụ">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>Mọi dịch vụ</SelectItem>
            {SERVICES.map((s) => (
              <SelectItem key={s} value={s}>{s}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="flex items-center gap-2">
          <Checkbox id="only-errors" checked={query.onlyErrors} onCheckedChange={(c) => set({ onlyErrors: c === true })} />
          <Label htmlFor="only-errors" className="font-normal">Chỉ trace có lỗi</Label>
        </div>
        {filtered ? (
          <Button type="button" variant="ghost" onClick={() => setQuery(EMPTY_QUERY)}>
            <RotateCcw />
            Bỏ lọc
          </Button>
        ) : null}
      </div>

      {error ? (
        <Alert variant="destructive" className="flex items-center gap-3 border-0 bg-destructive/10 px-4 py-3">
          <TriangleAlert className="size-4 shrink-0" />
          <p className="min-w-0 flex-1 text-sm">{error.message}</p>
          <Button type="button" variant="link" size="sm" onClick={() => refetch()} className="h-auto shrink-0 p-0 text-destructive">
            Thử lại
          </Button>
        </Alert>
      ) : null}

      <Card className="gap-0 overflow-hidden py-0">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-36 pl-4">Thời gian</TableHead>
              <TableHead>Bước gốc</TableHead>
              <TableHead className="hidden w-56 md:table-cell">Người gọi</TableHead>
              <TableHead className="hidden w-56 lg:table-cell">Dịch vụ</TableHead>
              <TableHead className="w-24 text-right">Thời lượng</TableHead>
              <TableHead className="w-20 pr-4 text-right">Bước</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {loading
              ? Array.from({ length: 6 }, (_, i) => (
                  <TableRow key={i} className="hover:bg-transparent">
                    <TableCell className="pl-4" colSpan={6}>
                      <Skeleton className="h-5 w-full" />
                    </TableCell>
                  </TableRow>
                ))
              : items.map((t) => (
                  <TableRow
                    key={t.traceId}
                    className={cn("cursor-pointer", t.errors > 0 && "bg-destructive/5 hover:bg-destructive/10")}
                    onClick={() => onTraceChange(t.traceId)}
                  >
                    <TableCell className="pl-4 tabular-nums text-muted-foreground">{fmtDateTime(t.startTs)}</TableCell>
                    <TableCell className="whitespace-normal">
                      <button type="button" className="text-left text-sm font-medium hover:underline" onClick={() => onTraceChange(t.traceId)}>
                        {t.root}
                      </button>
                      <p className="truncate text-xs text-muted-foreground md:hidden">{t.userEmail ?? "—"}</p>
                    </TableCell>
                    <TableCell className="hidden max-w-56 truncate md:table-cell">{t.userEmail ?? "—"}</TableCell>
                    <TableCell className="hidden lg:table-cell">
                      <div className="flex flex-wrap gap-1">
                        {t.services.map((s) => (
                          <Badge key={s} variant="secondary" className="rounded-md text-[11px]">{s}</Badge>
                        ))}
                      </div>
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{fmtMs(t.durationMs)}</TableCell>
                    <TableCell className="pr-4 text-right tabular-nums">
                      {t.spans}
                      {t.errors ? <span className="text-destructive"> ({t.errors} lỗi)</span> : null}
                    </TableCell>
                  </TableRow>
                ))}
          </TableBody>
        </Table>

        {!loading && !error && items.length === 0 ? (
          <Empty className="border-0 py-10">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <Waypoints />
              </EmptyMedia>
              <EmptyTitle className="text-base">{filtered ? "Không có trace nào khớp bộ lọc" : "Chưa có trace nào"}</EmptyTitle>
              <EmptyDescription>
                {filtered ? "Thử bỏ bớt điều kiện lọc." : "Mỗi lần gọi công cụ hoặc API sẽ tạo một trace ở đây."}
              </EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : null}

        {hasNextPage && !loading ? (
          <CardFooter className="justify-center border-t py-3">
            <Button type="button" variant="secondary" disabled={isFetchingNextPage} onClick={() => fetchNextPage()}>
              {isFetchingNextPage ? <Spinner /> : null}
              Tải thêm
            </Button>
          </CardFooter>
        ) : null}
      </Card>

      <p className="text-xs text-muted-foreground">
        Mỗi trace là một yêu cầu: một lượt chat trên LibreChat hoặc một lần dùng công cụ trên portal. Trace được giữ 30 ngày.
      </p>

      <TraceDetailSheet api={api} traceId={traceId} onClose={() => onTraceChange(null)} />
    </div>
  );
}
