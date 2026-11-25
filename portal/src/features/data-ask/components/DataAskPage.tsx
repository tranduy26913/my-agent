import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { CircleHelp, Info, Send, ShieldCheck, TriangleAlert } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Spinner } from "@/components/ui/spinner";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import type { Cell, DataAnswer, DataAskApi, DataAskRequest } from "../types";

const MAX_LEN = 500;
/** Bảng dài thì chỉ hiện ngần này dòng, có nút xem hết. */
const PREVIEW_ROWS = 20;

interface Turn {
  id: number;
  answer: DataAnswer;
}

const fmtSeconds = (ms: number) => `${(ms / 1000).toLocaleString("vi-VN", { maximumFractionDigits: 1 })} giây`;

function fmtCell(v: Cell): string {
  if (v === null) return "–";
  if (typeof v === "number") return v.toLocaleString("vi-VN", { maximumFractionDigits: 2 });
  if (typeof v === "boolean") return v ? "Có" : "Không";
  if (/^\d{4}-\d{2}-\d{2}$/.test(v)) return v.split("-").reverse().join("/");
  return v;
}

function useElapsed(active: boolean) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!active) return;
    const t0 = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - t0) / 1000)), 1000);
    return () => {
      clearInterval(timer);
      setSeconds(0);
    };
  }, [active]);
  return seconds;
}

function ResultTable({ answer }: { answer: DataAnswer }) {
  const [all, setAll] = useState(false);
  const rows = all ? answer.rows : answer.rows.slice(0, PREVIEW_ROWS);
  const numeric = answer.columns.map((_, i) => answer.rows.length > 0 && answer.rows.every((r) => r[i] === null || typeof r[i] === "number"));
  if (answer.rows.length === 0) {
    return <p className="text-sm text-muted-foreground">Không có dòng nào phù hợp trong phạm vi dữ liệu của bạn.</p>;
  }
  return (
    <div className="grid gap-2">
      <div className="rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              {answer.columns.map((c, i) => (
                <TableHead key={c + i} className={numeric[i] ? "text-right" : undefined}>
                  {c}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((r, ri) => (
              <TableRow key={ri}>
                {r.map((v, ci) => (
                  <TableCell key={ci} className={numeric[ci] ? "text-right tabular-nums" : undefined}>
                    {fmtCell(v)}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
        <span>
          {answer.rows.length.toLocaleString("vi-VN")} dòng{answer.truncated ? " (đã cắt ở giới hạn)" : ""}
        </span>
        {answer.rows.length > PREVIEW_ROWS ? (
          <Button type="button" variant="link" size="sm" className="h-auto p-0 text-xs" onClick={() => setAll((x) => !x)}>
            {all ? "Thu gọn" : `Xem cả ${answer.rows.length} dòng`}
          </Button>
        ) : null}
      </div>
    </div>
  );
}

function AnswerCard({ answer }: { answer: DataAnswer }) {
  return (
    <Card>
      <CardContent className="grid gap-4">
        <div>
          <p className="text-sm font-medium">{answer.question}</p>
          <p className="mt-0.5 text-xs text-muted-foreground">
            {fmtSeconds(answer.latencyMs)} · {answer.model}
            {answer.attempts > 1 ? ` · tự sửa ${answer.attempts - 1} lần` : ""}
          </p>
        </div>

        {/* Phạm vi luôn hiện: RLS lọc âm thầm, không báo thì người dùng tưởng là số của cả công ty (ADR-008 điểm 6). */}
        <p className="flex items-start gap-2 rounded-md bg-muted px-3 py-2 text-xs text-muted-foreground">
          <ShieldCheck className="mt-px size-3.5 shrink-0" aria-hidden />
          {answer.scopeNote}
        </p>

        {answer.status === "clarify" ? (
          <Alert>
            <CircleHelp />
            <AlertTitle>Cần nói rõ hơn</AlertTitle>
            <AlertDescription>{answer.clarifyQuestion}</AlertDescription>
          </Alert>
        ) : null}

        {answer.status === "denied" ? (
          <Alert>
            <Info />
            <AlertTitle>Chưa có quyền</AlertTitle>
            <AlertDescription>Tài khoản của bạn chưa được xem dữ liệu nào qua công cụ này.</AlertDescription>
          </Alert>
        ) : null}

        {answer.status === "failed" ? (
          <Alert variant="destructive">
            <TriangleAlert />
            <AlertTitle>Không trả lời được câu này</AlertTitle>
            <AlertDescription>
              <p>Trợ lý đã thử {answer.attempts} lần nhưng chưa viết được câu truy vấn hợp lệ. Hãy hỏi cụ thể hơn.</p>
              {answer.error ? <p className="mt-1 text-xs opacity-80">Lỗi cuối: {answer.error}</p> : null}
            </AlertDescription>
          </Alert>
        ) : null}

        {answer.status === "ok" ? (
          <>
            {answer.summary ? <p className="text-sm/7">{answer.summary}</p> : null}
            <ResultTable answer={answer} />
          </>
        ) : null}

        {answer.assumptions.length > 0 ? (
          <div>
            <h3 className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">Giả định</h3>
            <ul className="list-disc pl-5 text-sm text-muted-foreground">
              {answer.assumptions.map((a) => (
                <li key={a}>{a}</li>
              ))}
            </ul>
          </div>
        ) : null}

        {answer.reviewReasons.length > 0 ? (
          <Alert>
            <TriangleAlert />
            <AlertTitle>Cần kiểm tra lại</AlertTitle>
            <AlertDescription>
              <ul className="list-disc pl-5">
                {answer.reviewReasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </AlertDescription>
          </Alert>
        ) : null}

        {answer.sql ? (
          <details className="group text-xs">
            <summary className="cursor-pointer select-none text-muted-foreground hover:text-foreground">Xem câu SQL đã chạy</summary>
            <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-md bg-muted p-3 font-mono text-[0.75rem] [overflow-wrap:anywhere]">
              {answer.sql}
            </pre>
          </details>
        ) : null}
      </CardContent>
    </Card>
  );
}

/**
 * Trang Hỏi dữ liệu: hỏi bằng tiếng Việt về số dư phép và đơn nghỉ, nhận bảng số liệu + câu SQL + tóm tắt.
 * Dữ liệu đã lọc theo quyền của người đăng nhập ở tầng cơ sở dữ liệu. Lịch sử chỉ giữ trong phiên này.
 */
export function DataAskPage({ api }: { api: DataAskApi }) {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);

  const catalog = useQuery({ queryKey: ["data-ask", "catalog"], queryFn: () => api.catalog(), staleTime: 5 * 60_000 });
  const ask = useMutation({
    mutationFn: (req: DataAskRequest) => api.ask(req),
    onSuccess: (answer) => setTurns((cur) => [{ id: Date.now(), answer }, ...cur]),
  });
  const waited = useElapsed(ask.isPending);

  const trimmed = question.trim();
  const canAsk = catalog.data?.canAsk ?? true;
  const canSend = trimmed.length >= 3 && !ask.isPending && canAsk;

  function submit(e?: FormEvent) {
    e?.preventDefault();
    if (!canSend) return;
    ask.mutate({ question: trimmed });
    setQuestion("");
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) submit(e);
  }

  return (
    <div className="flex w-full flex-col gap-4">
      <Card>
        <CardContent>
          <form onSubmit={submit} className="grid gap-3">
            <Label htmlFor="data-question" className="sr-only">
              Câu hỏi
            </Label>
            <Textarea
              id="data-question"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={onKeyDown}
              maxLength={MAX_LEN}
              rows={2}
              disabled={!canAsk}
              placeholder="Hỏi về số dư phép, đơn nghỉ. Ví dụ: Phòng nào đã dùng nhiều ngày phép nhất năm nay?"
              className="min-h-16 resize-none text-sm"
            />
            <div className="flex flex-wrap items-center gap-3">
              {catalog.data ? (
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <ShieldCheck className="size-3.5" aria-hidden />
                  {catalog.data.scopeNote}
                </p>
              ) : null}
              <Button type="submit" size="lg" disabled={!canSend} className="ml-auto h-10 px-4">
                {ask.isPending ? <Spinner /> : <Send />}
                Hỏi
              </Button>
            </div>
          </form>

          {turns.length === 0 && !ask.isPending && (catalog.data?.suggestions.length ?? 0) > 0 ? (
            <div className="mt-4">
              <Separator className="mb-4" />
              <p className="mb-2 text-xs text-muted-foreground">Thử hỏi:</p>
              <div className="flex flex-wrap gap-2">
                {catalog.data?.suggestions.map((s) => (
                  <Button key={s} type="button" variant="outline" size="sm" className="h-auto whitespace-normal py-1.5 text-left" onClick={() => setQuestion(s)}>
                    {s}
                  </Button>
                ))}
              </div>
            </div>
          ) : null}

          {catalog.data ? (
            <details className="mt-4 text-xs text-muted-foreground">
              <summary className="cursor-pointer select-none hover:text-foreground">Có những dữ liệu gì?</summary>
              <div className="mt-2 grid gap-3 sm:grid-cols-3">
                {catalog.data.views.map((v) => (
                  <div key={v.name}>
                    <p className="font-medium text-foreground">
                      <Badge variant="secondary" className="mr-1 font-mono">
                        {v.name}
                      </Badge>
                    </p>
                    <p className="mt-1">{v.description}</p>
                    <ul className="mt-1 list-disc pl-4">
                      {v.columns.map((c) => (
                        <li key={c.name}>
                          <span className="font-mono">{c.name}</span>: {c.description}
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </details>
          ) : null}
        </CardContent>
      </Card>

      {catalog.isError ? (
        <Alert variant="destructive">
          <TriangleAlert />
          <AlertTitle>Công cụ chưa sẵn sàng</AlertTitle>
          <AlertDescription>{catalog.error instanceof Error ? catalog.error.message : "Đã có lỗi xảy ra"}</AlertDescription>
        </Alert>
      ) : null}

      {ask.isPending ? (
        <Card aria-live="polite" aria-busy>
          <CardContent className="grid gap-3">
            <p className="text-sm font-medium">{ask.variables?.question}</p>
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <Spinner />
              Đang viết và chạy truy vấn… {waited > 0 ? `${waited} giây` : null}
            </p>
          </CardContent>
        </Card>
      ) : null}

      {ask.isError && !ask.isPending ? (
        <Alert variant="destructive">
          <TriangleAlert />
          <AlertTitle>Không hỏi được</AlertTitle>
          <AlertDescription>
            <p>{ask.error instanceof Error ? ask.error.message : "Đã có lỗi xảy ra"}</p>
            {ask.variables ? (
              <Button type="button" variant="link" size="sm" className="mt-1 h-auto p-0 text-destructive" onClick={() => ask.mutate(ask.variables)}>
                Thử lại
              </Button>
            ) : null}
          </AlertDescription>
        </Alert>
      ) : null}

      {turns.map((t) => (
        <AnswerCard key={t.id} answer={t.answer} />
      ))}

      <p className="text-center text-xs text-muted-foreground">
        Trợ lý chỉ đọc dữ liệu bạn được phép xem, không sửa được dữ liệu. Câu hỏi và câu SQL được ghi nhật ký; kết quả thì không.
      </p>
    </div>
  );
}
