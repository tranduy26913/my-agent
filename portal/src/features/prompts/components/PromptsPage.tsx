import { useEffect, useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, Check, ChevronLeft, ChevronRight, Copy, MessageSquareText, Pencil, Plus, Trash2, TriangleAlert } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { categoryLabel, variablesOf } from "../labels";
import type { PromptInput, PromptItem, PromptsApi } from "../types";

const ALL = "all";
const key = ["prompts"] as const;
const errText = (e: unknown) => (e instanceof Error ? e.message : "Đã có lỗi xảy ra");
const fmtDate = (iso: string) => new Date(iso).toLocaleDateString("vi-VN");

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

function CopyButton({ text, label = "Sao chép" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
      setTimeout(() => setDone(false), 1500);
    } catch {
      /* clipboard bị từ chối: người dùng vẫn chọn và chép tay được */
    }
  }
  return (
    <Button type="button" size="sm" onClick={copy}>
      {done ? <Check /> : <Copy />}
      {done ? "Đã chép" : label}
    </Button>
  );
}

/** Tô nổi các biến {{...}} trong nội dung prompt để người dùng thấy chỗ cần thay. */
function Body({ text }: { text: string }) {
  const parts = text.split(/(\{\{[^{}]+\}\})/g);
  return (
    <pre className="max-h-[50vh] overflow-y-auto rounded-md bg-muted/50 p-3 font-sans text-sm leading-relaxed whitespace-pre-wrap break-words">
      {parts.map((p, i) =>
        p.startsWith("{{") ? (
          <mark key={i} className="rounded bg-primary/15 px-1 text-foreground">
            {p}
          </mark>
        ) : (
          <span key={i}>{p}</span>
        ),
      )}
    </pre>
  );
}

const EMPTY_FORM: PromptInput = { title: "", description: "", body: "", category: "khac", official: false };

/** Hộp thoại thêm / sửa prompt (chỉ gắn vào cây khi mở, nên state khởi tạo từ `initial`). Không đóng được khi đang lưu. */
function PromptFormDialog({
  open,
  initial,
  editingId,
  categories,
  isAdmin,
  api,
  onClose,
}: {
  open: boolean;
  initial: PromptInput;
  editingId: number | null;
  categories: string[];
  isAdmin: boolean;
  api: PromptsApi;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [form, setForm] = useState<PromptInput>(initial);

  const save = useMutation({
    mutationFn: () => (editingId == null ? api.create(form) : api.update(editingId, form)),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: key });
      onClose();
    },
  });
  const set = <K extends keyof PromptInput>(k: K, v: PromptInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const canSave = form.title.trim() !== "" && form.body.trim() !== "" && !save.isPending;

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o && !save.isPending) {
          save.reset();
          onClose();
        }
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{editingId == null ? "Thêm prompt" : "Sửa prompt"}</DialogTitle>
          <DialogDescription>
            Prompt bạn thêm hiện cho mọi người trong công ty, đừng đưa dữ liệu mật vào. Dùng {"{{ten_bien}}"} cho chỗ người dùng cần điền.
          </DialogDescription>
        </DialogHeader>
        <form
          id="prompt-form"
          className="-mx-1 flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-1"
          onSubmit={(e) => {
            e.preventDefault();
            if (canSave) save.mutate();
          }}
        >
          <div className="grid gap-4 sm:grid-cols-[1fr_12rem]">
            <div className="grid gap-1.5">
              <Label htmlFor="p-title">Tiêu đề</Label>
              <Input id="p-title" value={form.title} maxLength={120} onChange={(e) => set("title", e.target.value)} placeholder="Ví dụ: Soạn email xin báo giá" />
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="p-cat">Nhóm</Label>
              <Select value={form.category} onValueChange={(v) => set("category", v)}>
                <SelectTrigger id="p-cat" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {categories.map((c) => (
                    <SelectItem key={c} value={c}>
                      {categoryLabel(c)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="p-desc">Mô tả ngắn (không bắt buộc)</Label>
            <Input id="p-desc" value={form.description} maxLength={300} onChange={(e) => set("description", e.target.value)} placeholder="Dùng khi nào, cho ra kết quả gì" />
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="p-body">Nội dung prompt</Label>
            <Textarea id="p-body" value={form.body} rows={10} maxLength={8000} onChange={(e) => set("body", e.target.value)} className="font-mono text-xs" />
          </div>
          {isAdmin ? (
            <Label className="flex items-center gap-2 font-normal">
              <Checkbox checked={!!form.official} onCheckedChange={(c) => set("official", c === true)} />
              Đánh dấu là mẫu chuẩn của công ty
            </Label>
          ) : null}
          {save.error ? (
            <Alert variant="destructive" className="border-0 bg-destructive/10 px-4 py-3 text-sm">
              {errText(save.error)}
            </Alert>
          ) : null}
        </form>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose} disabled={save.isPending}>
            Huỷ
          </Button>
          <Button type="submit" form="prompt-form" disabled={!canSave}>
            {save.isPending ? <Spinner /> : null}
            {editingId == null ? "Thêm prompt" : "Lưu thay đổi"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Hộp thoại xem một prompt: nội dung đầy đủ, sao chép, và sửa/xoá nếu có quyền. */
function PromptViewDialog({
  prompt,
  deleteError,
  onClose,
  onEdit,
  onDelete,
}: {
  prompt: PromptItem | null;
  deleteError: unknown;
  onClose: () => void;
  onEdit: (p: PromptItem) => void;
  onDelete: (p: PromptItem) => void;
}) {
  const vars = prompt ? variablesOf(prompt.body) : [];
  return (
    <Dialog open={!!prompt} onOpenChange={(o) => (!o ? onClose() : undefined)}>
      <DialogContent>
        {prompt ? (
          <>
            <DialogHeader>
              <DialogTitle>{prompt.title}</DialogTitle>
              <DialogDescription>
                {categoryLabel(prompt.category)} · {prompt.mine ? "Bạn" : prompt.authorName} · {fmtDate(prompt.createdAt)}
                {prompt.official ? " · Mẫu chuẩn" : ""}
              </DialogDescription>
            </DialogHeader>
            <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto">
              {prompt.description ? <p className="text-sm text-muted-foreground">{prompt.description}</p> : null}
              <Body text={prompt.body} />
              {vars.length > 0 ? (
                <p className="text-xs text-muted-foreground">Thay các chỗ cần điền trước khi gửi: {vars.map((v) => `{{${v}}}`).join(", ")}</p>
              ) : null}
              {deleteError ? (
                <Alert variant="destructive" className="border-0 bg-destructive/10 px-4 py-3 text-sm">
                  {errText(deleteError)}
                </Alert>
              ) : null}
            </div>
            <DialogFooter>
              {prompt.canManage ? (
                <>
                  <Button type="button" variant="outline" size="sm" onClick={() => onDelete(prompt)}>
                    <Trash2 />
                    Xoá
                  </Button>
                  <Button type="button" variant="outline" size="sm" onClick={() => onEdit(prompt)}>
                    <Pencil />
                    Sửa
                  </Button>
                </>
              ) : null}
              <CopyButton text={prompt.body} label="Sao chép prompt" />
            </DialogFooter>
          </>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

/** Trang Thư viện prompt: bảng prompt có phân trang; xem, thêm, sửa trong hộp thoại; ai cũng thêm được. */
export function PromptsPage({ api }: { api: PromptsApi }) {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [mine, setMine] = useState(false);
  const [page, setPage] = useState(1);
  const dq = useDebounced(q, 250);
  const [selected, setSelected] = useState<PromptItem | null>(null);
  const [form, setForm] = useState<{ initial: PromptInput; editingId: number | null } | null>(null);
  const [deleting, setDeleting] = useState<PromptItem | null>(null);

  // Đổi bộ lọc thì về trang 1 (đặt cùng lúc với giá trị lọc để không gọi API với trang không còn tồn tại).
  const changeFilter = (fn: () => void) => {
    fn();
    setPage(1);
  };

  const { data, isLoading, isPlaceholderData, error, refetch } = useQuery({
    queryKey: [...key, dq, category, mine, page],
    queryFn: () => api.list({ q: dq, category, mine, page }),
    placeholderData: keepPreviousData,
  });
  const loading = isLoading || isPlaceholderData;
  const pages = data ? Math.max(1, Math.ceil(data.total / data.pageSize)) : 1;

  const del = useMutation({
    mutationFn: (id: number) => api.remove(id),
    onSuccess: () => {
      // Xoá dòng duy nhất của trang cuối thì lùi một trang, kẻo hiện trang rỗng.
      if (page > 1 && data?.items.length === 1) setPage(page - 1);
      qc.invalidateQueries({ queryKey: key });
      setDeleting(null);
      setSelected(null);
    },
  });

  const categories = data?.categories ?? [];
  const from = data && data.total > 0 ? (data.page - 1) * data.pageSize + 1 : 0;
  const to = data ? Math.min(data.total, data.page * data.pageSize) : 0;

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-4 text-foreground">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <Input
          value={q}
          onChange={(e) => changeFilter(() => setQ(e.target.value))}
          placeholder="Tìm prompt theo tiêu đề hoặc nội dung"
          aria-label="Tìm prompt"
          className="bg-card sm:w-80"
        />
        <Select value={category || ALL} onValueChange={(v) => changeFilter(() => setCategory(v === ALL ? "" : v))}>
          <SelectTrigger className="w-full bg-card sm:w-48" aria-label="Nhóm">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>Mọi nhóm</SelectItem>
            {categories.map((c) => (
              <SelectItem key={c} value={c}>
                {categoryLabel(c)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Label className="flex items-center gap-2 text-sm font-normal">
          <Checkbox checked={mine} onCheckedChange={(c) => changeFilter(() => setMine(c === true))} />
          Của tôi
        </Label>
        <Button type="button" className="sm:ml-auto" onClick={() => setForm({ initial: EMPTY_FORM, editingId: null })} disabled={!data}>
          <Plus />
          Thêm prompt
        </Button>
      </div>

      {error ? (
        <Alert variant="destructive" className="flex items-center gap-3 border-0 bg-destructive/10 px-4 py-3">
          <TriangleAlert className="size-4 shrink-0" />
          <p className="min-w-0 flex-1 text-sm">{errText(error)}</p>
          <Button type="button" variant="link" size="sm" onClick={() => refetch()} className="h-auto shrink-0 p-0 text-destructive">
            Thử lại
          </Button>
        </Alert>
      ) : null}

      <Card className="gap-0 overflow-hidden py-0">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-4">Prompt</TableHead>
              <TableHead className="hidden w-36 sm:table-cell">Nhóm</TableHead>
              <TableHead className="hidden w-40 md:table-cell">Người tạo</TableHead>
              <TableHead className="hidden w-28 pr-4 md:table-cell">Ngày tạo</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {isLoading
              ? Array.from({ length: 8 }, (_, i) => (
                  <TableRow key={i} className="hover:bg-transparent">
                    <TableCell className="pl-4" colSpan={4}>
                      <Skeleton className="h-5 w-full" />
                    </TableCell>
                  </TableRow>
                ))
              : data?.items.map((p) => (
                  <TableRow
                    key={p.id}
                    tabIndex={0}
                    onClick={() => setSelected(p)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setSelected(p);
                      }
                    }}
                    className={`cursor-pointer outline-none focus-visible:bg-accent/60 ${loading ? "opacity-60" : ""}`}
                  >
                    <TableCell className="min-w-56 whitespace-normal pl-4">
                      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm font-medium">
                        {p.title}
                        {p.official ? (
                          <Badge className="gap-1 bg-success/10 font-normal text-success">
                            <BadgeCheck className="size-3" />
                            Mẫu chuẩn
                          </Badge>
                        ) : null}
                      </p>
                      <p className="line-clamp-1 text-xs text-muted-foreground">{p.description || p.body}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground sm:hidden">{categoryLabel(p.category)}</p>
                    </TableCell>
                    <TableCell className="hidden sm:table-cell">
                      <Badge variant="secondary" className="font-normal">
                        {categoryLabel(p.category)}
                      </Badge>
                    </TableCell>
                    <TableCell className="hidden text-sm md:table-cell">{p.mine ? "Bạn" : p.authorName}</TableCell>
                    <TableCell className="hidden pr-4 text-sm tabular-nums text-muted-foreground md:table-cell">{fmtDate(p.createdAt)}</TableCell>
                  </TableRow>
                ))}
          </TableBody>
        </Table>

        {!loading && !error && data && data.items.length === 0 ? (
          <Empty className="border-0 py-10">
            <EmptyHeader>
              <EmptyMedia variant="icon">
                <MessageSquareText />
              </EmptyMedia>
              <EmptyTitle className="text-base">Chưa có prompt nào khớp</EmptyTitle>
              <EmptyDescription>Thử gõ ít chữ hơn, đổi nhóm, hoặc thêm prompt của bạn.</EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : null}

        {data && data.total > 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-2.5">
            <p className="text-sm text-muted-foreground" aria-live="polite">
              {from}–{to} / {data.total} prompt
            </p>
            <div className="flex items-center gap-2">
              <span className="text-sm text-muted-foreground tabular-nums">
                Trang {data.page}/{pages}
              </span>
              <Button type="button" variant="outline" size="icon-sm" aria-label="Trang trước" disabled={page <= 1 || loading} onClick={() => setPage((p) => p - 1)}>
                <ChevronLeft />
              </Button>
              <Button type="button" variant="outline" size="icon-sm" aria-label="Trang sau" disabled={page >= pages || loading} onClick={() => setPage((p) => p + 1)}>
                <ChevronRight />
              </Button>
            </div>
          </div>
        ) : null}
      </Card>

      <PromptViewDialog
        prompt={selected}
        deleteError={del.error}
        onClose={() => {
          del.reset();
          setSelected(null);
        }}
        onEdit={(p) => {
          setForm({ initial: { title: p.title, description: p.description, body: p.body, category: p.category, official: p.official }, editingId: p.id });
          setSelected(null);
        }}
        onDelete={setDeleting}
      />

      {form ? (
        <PromptFormDialog
          key={form.editingId ?? "new"}
          open
          initial={form.initial}
          editingId={form.editingId}
          categories={categories}
          isAdmin={!!data?.isAdmin}
          api={api}
          onClose={() => setForm(null)}
        />
      ) : null}

      <AlertDialog open={!!deleting} onOpenChange={(o) => (!o && !del.isPending ? setDeleting(null) : undefined)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Xoá prompt “{deleting?.title}”?</AlertDialogTitle>
            <AlertDialogDescription>Prompt sẽ biến mất với mọi người và không khôi phục được.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={del.isPending}>Giữ lại</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              disabled={del.isPending}
              onClick={(e) => {
                e.preventDefault();
                if (deleting) del.mutate(deleting.id);
              }}
            >
              {del.isPending ? <Spinner /> : null}
              Xoá prompt
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
