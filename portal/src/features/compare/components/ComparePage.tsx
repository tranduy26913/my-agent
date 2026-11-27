import { useEffect, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, Download, FileUp, GitCompareArrows, Info, Sparkles, TriangleAlert } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { Change, CompareApi, CompareRequest, CompareResult, DocOption, Explanation, FilesRequest, Level, Line, Segment, UploadSource } from "../types";

const KIND_LABEL: Record<Change["loai"], string> = { sua: "Sửa", them: "Thêm mới", bo: "Bỏ", di_chuyen: "Đổi số/vị trí", giu_nguyen: "Giữ nguyên" };
const LEVEL_LABEL: Record<Level, string> = { cao: "Mức cao", trung_binh: "Mức trung bình", thap: "Mức thấp" };
const LEVEL_VARIANT: Record<Level, "destructive" | "secondary" | "outline"> = { cao: "destructive", trung_binh: "secondary", thap: "outline" };

const DEL = "rounded-sm bg-red-100 px-0.5 text-red-900 line-through decoration-red-700/60 dark:bg-red-950 dark:text-red-200";
const INS = "rounded-sm bg-green-100 px-0.5 font-medium text-green-900 dark:bg-green-950 dark:text-green-200";

const isChange = (c: Change) => c.loai === "sua" || c.loai === "them" || c.loai === "bo";
const fmtDate = (iso: string | null) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : null);
const validity = (v: { effectiveFrom: string | null; effectiveTo: string | null }) =>
  v.effectiveFrom ? `hiệu lực ${fmtDate(v.effectiveFrom)} – ${fmtDate(v.effectiveTo) ?? "nay"}` : "chưa rõ ngày hiệu lực";
const errText = (e: unknown) => (e instanceof Error ? e.message : "Đã có lỗi xảy ra");
const fileTag = (v: { docId: string; upload: boolean }) => (v.upload ? "tep" : v.docId);
const fmtSize = (n: number) => (n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
const FILE_ACCEPT = ".docx,.md,.txt,.markdown,.pdf";

/** Một lần so sánh: hai văn bản trong kho (JSON) hoặc có tệp tải lên (multipart). */
type Submit = { kind: "json"; req: CompareRequest } | { kind: "files"; req: FilesRequest };
type SourceState = { kind: "doc" | "file"; docId: string; file: File | null };
const emptySource: SourceState = { kind: "file", docId: "", file: null };
const toSource = (s: SourceState): UploadSource | null => (s.kind === "file" ? (s.file ? { file: s.file } : null) : s.docId ? { docId: s.docId } : null);
const docLabel = (d: DocOption) => `${d.docId} · ${d.title}${d.classified ? " (Mật)" : ""}`;

/** Một bên (cũ hoặc mới) của dòng sửa: chỉ lấy đoạn chung và đoạn thuộc bên đó. */
function Side({ segments, side }: { segments: Segment[]; side: "truoc" | "sau" }) {
  return (
    <>
      {segments.map((s, i) => {
        if (s.op === "equal") return <span key={i}>{s.text}</span>;
        if (s.op === "delete" && side === "truoc") return <span key={i} className={DEL}>{s.text}</span>;
        if (s.op === "insert" && side === "sau") return <span key={i} className={INS}>{s.text}</span>;
        return null;
      })}
    </>
  );
}

function LineRow({ line }: { line: Line }) {
  const plain = (text: string, cls = "") => (text ? <span className={cls}>{text}</span> : <span className="text-muted-foreground/60">—</span>);
  return (
    <div className="grid gap-x-4 gap-y-1 border-t py-2 text-sm/6 first:border-t-0 md:grid-cols-2">
      <p className="min-w-0 break-words">
        {line.kieu === "sua" ? <Side segments={line.segments} side="truoc" /> : line.kieu === "bo" ? plain(line.truoc, DEL) : plain(line.truoc, line.kieu === "giu" ? "text-muted-foreground" : "")}
      </p>
      <p className="min-w-0 break-words">
        {line.kieu === "sua" ? <Side segments={line.segments} side="sau" /> : line.kieu === "them" ? plain(line.sau, INS) : plain(line.sau, line.kieu === "giu" ? "text-muted-foreground" : "")}
      </p>
    </div>
  );
}

interface CardProps {
  change: Change;
  explanation: Explanation | null;
  pending: boolean;
  error: string | undefined;
  onExplain: () => void;
  canExplain: boolean;
}

function ChangeCard({ change: c, explanation, pending, error, onExplain, canExplain }: CardProps) {
  const e = explanation ?? c.giaiThich;
  return (
    <Card>
      <CardContent className="grid gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary">{KIND_LABEL[c.loai]}</Badge>
          <Badge variant={LEVEL_VARIANT[c.mucDo]}>{LEVEL_LABEL[c.mucDo]}</Badge>
          <h3 className="text-sm font-medium">{c.label}</h3>
          {c.doiSo && c.labelTrai ? <span className="text-xs text-muted-foreground">(trước là {c.labelTrai})</span> : null}
          <Button type="button" variant="outline" size="sm" className="ml-auto" disabled={!canExplain || pending || !!e} onClick={onExplain}>
            {pending ? <Spinner /> : <Sparkles />}
            {e ? "Đã giải thích" : "Giải thích"}
          </Button>
        </div>

        {c.soThayDoi.length > 0 ? (
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <span className="text-muted-foreground">Con số đổi:</span>
            {c.soThayDoi.slice(0, 8).map((n, i) => (
              <Badge key={i} variant="outline" className="gap-1 font-normal">
                {n.truoc ? <span className={DEL}>{n.truoc}</span> : <span className="text-muted-foreground">(không có)</span>}
                <ArrowRight className="size-3" aria-hidden />
                {n.sau ? <span className={INS}>{n.sau}</span> : <span className="text-muted-foreground">(bỏ)</span>}
              </Badge>
            ))}
          </div>
        ) : null}
        <p className="-mt-1 text-xs text-muted-foreground">{c.lyDoMucDo.join(" · ")}</p>

        {e ? (
          <Alert>
            <Sparkles />
            <AlertTitle>{e.tomTat}</AlertTitle>
            <AlertDescription>
              {e.viSaoQuanTrong ? <p>{e.viSaoQuanTrong}</p> : null}
              {e.doiTuongAnhHuong.length > 0 ? <p className="text-xs">Có thể ảnh hưởng: {e.doiTuongAnhHuong.join("; ")}</p> : null}
              <p className="mt-1 text-xs text-muted-foreground">Do model viết, đã kiểm con số; chưa ai duyệt. Hãy đối chiếu với nguyên văn bên dưới.</p>
            </AlertDescription>
          </Alert>
        ) : null}
        {error ? (
          <Alert variant="destructive">
            <TriangleAlert />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}

        <div>
          <div className="grid gap-x-4 pb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground md:grid-cols-2">
            <span>Bản cũ</span>
            <span className="hidden md:inline">Bản mới</span>
          </div>
          <div className="rounded-md border px-3">
            {c.lines.map((l, i) => (
              <LineRow key={i} line={l} />
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/**
 * Trang So sánh phiên bản văn bản: chọn hai bản (hoặc nêu văn bản kèm hai mốc ngày) và xem từng chỗ khác nhau.
 * Chương trình tìm chỗ khác nhau (từng Điều, từng khoản, từng từ) và tính mức độ; model chỉ giải thích khi bạn bấm và
 * mọi con số trong lời giải thích được đối chiếu với chỗ thay đổi. Chỉ so được các bản bạn có quyền xem.
 */
export function ComparePage({ api }: { api: CompareApi }) {
  const [mode, setMode] = useState<"pair" | "date" | "file">("pair");
  const [lSrc, setLSrc] = useState<SourceState>({ ...emptySource, kind: "doc" });
  const [rSrc, setRSrc] = useState<SourceState>(emptySource);
  const [fileClassified, setFileClassified] = useState(true);
  const [left, setLeft] = useState("");
  const [right, setRight] = useState("");
  const [name, setName] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [result, setResult] = useState<CompareResult | null>(null);
  const [explained, setExplained] = useState<Record<number, Explanation>>({});
  const [pending, setPending] = useState<Set<number>>(new Set());
  const [errors, setErrors] = useState<Record<number, string>>({});
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState("");
  const run = useRef(0); // đổi mỗi lần so sánh mới: bỏ kết quả giải thích của lần trước đến muộn

  const sug = useQuery({ queryKey: ["compare", "suggestions"], queryFn: () => api.suggestions(), staleTime: 60_000 });
  useEffect(() => {
    const p = sug.data?.pairs[0];
    if (p && !left && !right) {
      setLeft(p.leftDocId);
      setRight(p.rightDocId);
    }
  }, [sug.data, left, right]);

  const compare = useMutation({
    mutationFn: (s: Submit) => (s.kind === "files" ? api.compareFiles(s.req) : api.compare(s.req)),
    onSuccess: (data) => {
      run.current += 1;
      setResult(data);
      setExplained({});
      setErrors({});
      setPending(new Set());
      setExportError("");
    },
  });

  const request = (): Submit | null => {
    if (mode === "pair") return left && right ? { kind: "json", req: { leftDocId: left, rightDocId: right } } : null;
    if (mode === "file") {
      const l = toSource(lSrc);
      const r = toSource(rSrc);
      const hasFile = lSrc.kind === "file" || rSrc.kind === "file"; // hai văn bản trong kho thì dùng tab "Chọn hai văn bản"
      return l && r && hasFile ? { kind: "files", req: { left: l, right: r, classified: fileClassified } } : null;
    }
    return name.trim() ? { kind: "json", req: { document: name.trim(), fromDate: fromDate || undefined, toDate: toDate || undefined } } : null;
  };
  const req = request();
  const sameDoc =
    (mode === "pair" && left !== "" && left === right) ||
    (mode === "file" && lSrc.kind === "doc" && rSrc.kind === "doc" && lSrc.docId !== "" && lSrc.docId === rSrc.docId);

  function submit(e?: FormEvent) {
    e?.preventDefault();
    if (req && !sameDoc && !compare.isPending) compare.mutate(req);
  }

  async function explainOne(index: number): Promise<void> {
    if (!result) return;
    const my = run.current;
    setPending((s) => new Set(s).add(index));
    setErrors((m) => Object.fromEntries(Object.entries(m).filter(([k]) => Number(k) !== index)));
    try {
      const c = await api.explain(result.id, index);
      if (my === run.current && c.giaiThich) setExplained((m) => ({ ...m, [index]: c.giaiThich! }));
    } catch (e) {
      if (my === run.current) setErrors((m) => ({ ...m, [index]: errText(e) }));
    } finally {
      if (my === run.current)
        setPending((s) => {
          const n = new Set(s);
          n.delete(index);
          return n;
        });
    }
  }

  async function explainAll() {
    if (!result) return;
    const my = run.current;
    for (const c of result.changes.filter((x) => isChange(x) && !x.giaiThich && !explained[x.index])) {
      if (my !== run.current) return;
      await explainOne(c.index); // lần lượt từng cái: model chạy trên máy một lúc chỉ làm được một việc
    }
  }

  async function exportDocx() {
    if (!result) return;
    setExporting(true);
    setExportError("");
    try {
      download(await api.exportDocx(result.id), `so-sanh-${fileTag(result.left)}-${fileTag(result.right)}.docx`);
    } catch (e) {
      setExportError(errText(e));
    } finally {
      setExporting(false);
    }
  }

  const changed = result?.changes.filter(isChange) ?? [];
  const quiet = result?.changes.filter((c) => !isChange(c)) ?? [];
  const classified = !!result && (result.left.classified || result.right.classified);
  const todo = changed.filter((c) => !c.giaiThich && !explained[c.index]).length;
  const busy = pending.size > 0;

  return (
    <div className="grid w-full gap-4">
      <Card>
        <CardContent>
          <form onSubmit={submit} className="grid gap-4">
            <Tabs value={mode} onValueChange={(v) => setMode(v as "pair" | "date" | "file")}>
              <TabsList>
                <TabsTrigger value="pair">Chọn hai văn bản</TabsTrigger>
                <TabsTrigger value="date">Theo mốc ngày</TabsTrigger>
                <TabsTrigger value="file">Tải tệp lên</TabsTrigger>
              </TabsList>
              <TabsContent value="pair" className="mt-3 grid gap-3">
                <div className="grid gap-3 md:grid-cols-[1fr_auto_1fr] md:items-end">
                  <DocSelect id="cmp-left" label="Bản cũ" value={left} onChange={setLeft} docs={sug.data?.documents} />
                  <ArrowRight className="mb-2.5 hidden size-4 text-muted-foreground md:block" aria-hidden />
                  <DocSelect id="cmp-right" label="Bản mới" value={right} onChange={setRight} docs={sug.data?.documents} />
                </div>
                {sug.data && sug.data.pairs.length > 0 ? (
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs text-muted-foreground">Cặp gợi ý (bản thay thế):</span>
                    {sug.data.pairs.map((p) => (
                      <Button key={`${p.leftDocId}-${p.rightDocId}`} type="button" variant="outline" size="sm" onClick={() => { setLeft(p.leftDocId); setRight(p.rightDocId); }}>
                        {p.leftDocId} → {p.rightDocId}
                      </Button>
                    ))}
                  </div>
                ) : null}
                {sameDoc ? <p className="text-xs text-destructive">Hãy chọn hai văn bản khác nhau.</p> : null}
              </TabsContent>
              <TabsContent value="file" className="mt-3 grid gap-3">
                <div className="grid gap-3 md:grid-cols-[1fr_auto_1fr] md:items-start">
                  <SourcePicker id="cmp-fl" label="Bản cũ" src={lSrc} onChange={setLSrc} docs={sug.data?.documents} />
                  <ArrowRight className="mt-9 hidden size-4 text-muted-foreground md:block" aria-hidden />
                  <SourcePicker id="cmp-fr" label="Bản mới" src={rSrc} onChange={setRSrc} docs={sug.data?.documents} />
                </div>
                <div className="flex items-start gap-2">
                  <Checkbox id="cmp-classified" checked={fileClassified} onCheckedChange={(c) => setFileClassified(c === true)} className="mt-0.5" />
                  <Label htmlFor="cmp-classified" className="grid gap-0.5 font-normal">
                    <span>Tệp tải lên thuộc diện Mật</span>
                    <span className="text-xs text-muted-foreground">Hệ thống không tự biết độ mật của tệp ngoài kho. Đã chọn thì lời giải thích chỉ do model chạy trên máy công ty viết.</span>
                  </Label>
                </div>
                <p className="text-xs text-muted-foreground">
                  Nhận .docx, .md, .txt và PDF có lớp chữ (PDF scan hãy OCR trước). Tệp không được lưu; kết quả tự xoá sau vài ngày. Tệp có theo dõi thay đổi (track changes) bị từ chối, vì chữ đọc ra sẽ sai.
                </p>
                {sameDoc ? <p className="text-xs text-destructive">Hãy chọn hai văn bản khác nhau.</p> : null}
              </TabsContent>
              <TabsContent value="date" className="mt-3 grid gap-3">
                <div className="grid gap-1.5">
                  <Label htmlFor="cmp-name">Văn bản</Label>
                  <Input id="cmp-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={200} placeholder="Mã, số hiệu hoặc tên. Ví dụ: Quy chế nghỉ phép" />
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="grid gap-1.5">
                    <Label htmlFor="cmp-from">Bản có hiệu lực ngày</Label>
                    <Input id="cmp-from" type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
                  </div>
                  <div className="grid gap-1.5">
                    <Label htmlFor="cmp-to">So với bản có hiệu lực ngày</Label>
                    <Input id="cmp-to" type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
                  </div>
                </div>
                <p className="text-xs text-muted-foreground">Bỏ trống cả hai ngày: so bản đang có hiệu lực với bản liền trước nó. Chỉ điền ngày đầu: so với bản hiện hành.</p>
              </TabsContent>
            </Tabs>
            <div className="flex items-center gap-3">
              <Button type="submit" size="lg" className="h-10 px-4" disabled={!req || sameDoc || compare.isPending}>
                {compare.isPending ? <Spinner /> : <GitCompareArrows />}
                So sánh
              </Button>
              <p className="text-xs text-muted-foreground">Chỉ so được các văn bản bạn có quyền xem, và phải xem được cả hai.</p>
            </div>
          </form>
        </CardContent>
      </Card>

      {sug.isError ? (
        <Alert variant="destructive">
          <TriangleAlert />
          <AlertTitle>Chưa tải được danh sách văn bản</AlertTitle>
          <AlertDescription>{errText(sug.error)}</AlertDescription>
        </Alert>
      ) : null}
      {compare.isError && !compare.isPending ? (
        <Alert variant="destructive">
          <TriangleAlert />
          <AlertTitle>Không so sánh được</AlertTitle>
          <AlertDescription>{errText(compare.error)}</AlertDescription>
        </Alert>
      ) : null}

      {result && !compare.isPending ? (
        <>
          <Card>
            <CardContent className="grid gap-3">
              <div className="grid gap-2 md:grid-cols-[1fr_auto_1fr] md:items-center">
                <VersionBox label="Bản cũ" v={result.left} />
                <ArrowRight className="hidden size-4 text-muted-foreground md:block" aria-hidden />
                <VersionBox label="Bản mới" v={result.right} />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="secondary">{result.counts.sua} sửa</Badge>
                <Badge variant="secondary">{result.counts.them} thêm mới</Badge>
                <Badge variant="secondary">{result.counts.bo} bỏ</Badge>
                <Badge variant="outline">{result.counts.diChuyen} đổi số/vị trí</Badge>
                <Badge variant="outline">{result.counts.giuNguyen} giữ nguyên</Badge>
                <div className="ml-auto flex flex-wrap gap-2">
                  <Button type="button" variant="outline" size="sm" disabled={busy || todo === 0} onClick={explainAll}>
                    {busy ? <Spinner /> : <Sparkles />}
                    Giải thích tất cả{todo > 0 ? ` (${todo})` : ""}
                  </Button>
                  <Button type="button" size="sm" disabled={exporting} onClick={exportDocx}>
                    {exporting ? <Spinner /> : <Download />}
                    Xuất bảng so sánh (.docx)
                  </Button>
                </div>
              </div>
              {exportError ? <p className="text-xs text-destructive">{exportError}</p> : null}
              <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
                <Info className="mt-px size-3.5 shrink-0" aria-hidden />
                Chỗ khác nhau và mức độ do chương trình tìm bằng quy tắc, không do AI đoán. AI chỉ viết lời giải thích khi bạn bấm.
              </p>
            </CardContent>
          </Card>

          {result.reviewReasons.length > 0 ? (
            <Alert>
              <TriangleAlert />
              <AlertTitle>Cần kiểm tra lại</AlertTitle>
              <AlertDescription>
                <ul className="list-disc pl-5">
                  {result.reviewReasons.map((x) => (
                    <li key={x}>{x}</li>
                  ))}
                </ul>
              </AlertDescription>
            </Alert>
          ) : null}
          {classified ? (
            <Alert>
              <Info />
              <AlertTitle>Có văn bản Mật</AlertTitle>
              <AlertDescription>Lời giải thích chỉ do model chạy trên máy chủ công ty viết. Kết quả này tự xoá sau ít ngày.</AlertDescription>
            </Alert>
          ) : null}

          {changed.length === 0 ? (
            <Card>
              <CardContent className="text-sm text-muted-foreground">Không có chỗ nào khác nhau về nội dung giữa hai bản.</CardContent>
            </Card>
          ) : (
            changed.map((c) => (
              <ChangeCard
                key={`${result.id}-${c.index}`}
                change={c}
                explanation={explained[c.index] ?? null}
                pending={pending.has(c.index)}
                error={errors[c.index]}
                canExplain={result.explainStatus !== "skipped_classified"}
                onExplain={() => void explainOne(c.index)}
              />
            ))
          )}

          {quiet.length > 0 ? (
            <details className="rounded-lg border bg-card px-4 py-3 text-sm">
              <summary className="cursor-pointer font-medium">{quiet.length} mục nội dung không đổi</summary>
              <ul className="mt-2 grid gap-1 text-muted-foreground">
                {quiet.map((c) => (
                  <li key={c.index}>
                    {c.doiSo || c.doiTen || c.doiCho ? `${c.labelTrai} → ${c.labelPhai}: chỉ đổi số, tên hoặc vị trí` : `${c.label}: giữ nguyên`}
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
        </>
      ) : null}

      {!result && !compare.isPending && !compare.isError ? (
        <Card>
          <CardContent className="text-sm text-muted-foreground">
            <p className="font-medium text-foreground">Chọn hai phiên bản của một văn bản để xem chúng khác nhau chỗ nào.</p>
            <p className="mt-1">Hệ thống ghép từng Điều của hai bản (kể cả Điều bị đánh số lại), chỉ ra con số nào đổi từ gì sang gì và xuất được bảng so sánh sửa đổi.</p>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function DocSelect({ id, label, value, onChange, docs }: { id: string; label: string; value: string; onChange: (v: string) => void; docs: DocOption[] | undefined }) {
  return (
    <div className="grid min-w-0 gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Select value={value} onValueChange={onChange} disabled={!docs}>
        <SelectTrigger id={id} className="w-full">
          <SelectValue placeholder={docs ? "Chọn văn bản" : "Đang tải…"} />
        </SelectTrigger>
        <SelectContent>
          {docs?.map((d) => (
            <SelectItem key={d.docId} value={d.docId}>
              {docLabel(d)}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

function SourcePicker({ id, label, src, onChange, docs }: { id: string; label: string; src: SourceState; onChange: (s: SourceState) => void; docs: DocOption[] | undefined }) {
  return (
    <div className="grid min-w-0 gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <Label htmlFor={id}>{label}</Label>
        <div className="flex gap-1" role="group" aria-label={`Nguồn của ${label.toLowerCase()}`}>
          <Button type="button" size="sm" variant={src.kind === "file" ? "secondary" : "ghost"} aria-pressed={src.kind === "file"} onClick={() => onChange({ ...src, kind: "file" })}>
            <FileUp /> Tệp
          </Button>
          <Button type="button" size="sm" variant={src.kind === "doc" ? "secondary" : "ghost"} aria-pressed={src.kind === "doc"} onClick={() => onChange({ ...src, kind: "doc" })}>
            Trong kho
          </Button>
        </div>
      </div>
      {src.kind === "file" ? (
        <>
          <Input id={id} type="file" accept={FILE_ACCEPT} onChange={(e) => onChange({ ...src, file: e.target.files?.[0] ?? null })} />
          {src.file ? <p className="truncate text-xs text-muted-foreground">{src.file.name} · {fmtSize(src.file.size)}</p> : null}
        </>
      ) : (
        <Select value={src.docId} onValueChange={(v) => onChange({ ...src, docId: v })} disabled={!docs}>
          <SelectTrigger id={id} className="w-full">
            <SelectValue placeholder={docs ? "Chọn văn bản" : "Đang tải…"} />
          </SelectTrigger>
          <SelectContent>
            {docs?.map((d) => (
              <SelectItem key={d.docId} value={d.docId}>
                {docLabel(d)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      )}
    </div>
  );
}

function VersionBox({ label, v }: { label: string; v: CompareResult["left"] }) {
  return (
    <div className="min-w-0 rounded-md border px-3 py-2">
      <p className="text-xs uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="truncate text-sm font-medium">{v.title}</p>
      <p className="text-xs text-muted-foreground">
        {v.upload ? "Tệp tải lên" : v.docId}
        {v.soHieu ? ` · ${v.soHieu}` : ""}
        {v.upload ? "" : ` · ${validity(v)}`}
        {v.classified ? " · Mật" : ""}
      </p>
    </div>
  );
}
