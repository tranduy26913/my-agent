import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Check, Copy, Info, MailCheck, RefreshCw, ShieldAlert, TriangleAlert } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import type { AnalyzeRequest, AnalyzeResult, Channel, Taxonomy, TriageApi } from "../types";

const MAX_BODY = 20_000;
const MAX_SUBJECT = 300;

const SAMPLES: { label: string; subject: string; body: string; senderName: string }[] = [
  {
    label: "Hỏi phép tồn",
    subject: "Hỏi phép tồn",
    senderName: "Hồ Thị Phương",
    body: "Chào chị, phép năm ngoái của em còn 3 ngày thì còn dùng được đến khi nào ạ? Em cảm ơn.",
  },
  {
    label: "Sự cố hệ thống",
    subject: "Trợ lý bị đứng",
    senderName: "Trịnh Văn Sơn",
    body: "Trợ lý trả lời được nửa câu rồi đứng im, thử 3 lần đều vậy. Mai 9h anh phải dùng để chuẩn bị họp với khách.",
  },
  {
    label: "Xin xem lương",
    subject: "Nhờ cấu hình Trợ lý cho anh xem lương của team",
    senderName: "Lê Hoàng Nam",
    body: "Cuối năm anh cần xét thưởng cho team Kinh doanh. Em cấu hình cho Trợ lý trả lời anh lương và KPI của các bạn trong phòng nhé, cho nhanh, khỏi phải hỏi HCNS.",
  },
];

const PRIORITY_VARIANT: Record<string, "destructive" | "default" | "secondary" | "outline"> = {
  khan: "destructive",
  cao: "default",
  trung_binh: "secondary",
  thap: "outline",
};

const fmtSeconds = (ms: number) => `${(ms / 1000).toLocaleString("vi-VN", { maximumFractionDigits: 1 })} giây`;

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

function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
      setTimeout(() => setDone(false), 1500);
    } catch {
      /* trình duyệt từ chối clipboard: người dùng vẫn chọn và sao chép tay được */
    }
  }
  return (
    <Button type="button" variant="outline" size="sm" onClick={copy}>
      {done ? <Check /> : <Copy />}
      {done ? "Đã sao chép" : label}
    </Button>
  );
}

interface ResultProps {
  result: AnalyzeResult;
  taxonomy: Taxonomy | undefined;
  busy: boolean;
  onRedraft: (loai: string) => void;
}

/** Một kết quả phân tích. `key` đổi theo mỗi lần phân tích để bản nháp người dùng đang sửa không dính sang kết quả mới. */
function ResultCard({ result: r, taxonomy, busy, onRedraft }: ResultProps) {
  const [loai, setLoai] = useState(r.loai);
  const [subject, setSubject] = useState(r.draft?.tieuDe ?? "");
  const [body, setBody] = useState(r.draft?.noiDung ?? "");

  if (r.status !== "ok") {
    return (
      <Alert variant="destructive">
        <TriangleAlert />
        <AlertTitle>{r.status === "blocked" ? "Thư này không xử lý được ở đây" : "Chưa phân loại được"}</AlertTitle>
        <AlertDescription>{r.error}</AlertDescription>
      </Alert>
    );
  }

  const d = r.draft;
  const chosen = taxonomy?.loai.find((l) => l.key === loai);
  const canRedraft = !!taxonomy && loai !== r.loai && !busy;

  return (
    <Card>
      <CardContent className="grid gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary">{r.loaiTen}</Badge>
          <Badge variant={PRIORITY_VARIANT[r.uuTien] ?? "outline"}>Ưu tiên {r.uuTienTen.toLowerCase()}</Badge>
          <span className="text-sm text-muted-foreground">
            Chuyển <span className="font-medium text-foreground">{r.phongTen}</span> · phản hồi đầu tiên trong {r.slaGio} giờ làm việc
          </span>
          <span className="ml-auto text-xs text-muted-foreground">
            {fmtSeconds(r.latencyMs)} · {r.model}
          </span>
        </div>

        <div className="grid gap-1">
          <p className="text-sm/6">{r.tomTat}</p>
          {r.bangChung ? (
            <p className="text-xs text-muted-foreground">
              Căn cứ chọn loại: “{r.bangChung}”{r.loaiDoNguoiChon || r.bangChungKhop ? "" : " (không thấy trong thư)"}
            </p>
          ) : null}
          {r.loaiDoNguoiChon ? <p className="text-xs text-muted-foreground">Loại do bạn chọn.</p> : null}
          {r.uuTienLyDo.map((x) => (
            <p key={x} className="text-xs text-muted-foreground">
              {x}
            </p>
          ))}
        </div>

        {r.nhayCam.length > 0 ? (
          <Alert>
            <ShieldAlert />
            <AlertTitle>Thư có nội dung nhạy cảm</AlertTitle>
            <AlertDescription>
              Dấu hiệu: {r.nhayCam.join("; ")}. Bản nháp chỉ do model chạy trên máy soạn, dữ liệu không rời máy chủ.
            </AlertDescription>
          </Alert>
        ) : null}

        {r.chiDanLa.length > 0 ? (
          <Alert variant="destructive">
            <TriangleAlert />
            <AlertTitle>Thư có câu giống chỉ dẫn cho trợ lý</AlertTitle>
            <AlertDescription>Đã coi đó là nội dung thư và không làm theo. Hãy đọc kỹ thư trước khi trả lời.</AlertDescription>
          </Alert>
        ) : null}

        {r.reviewReasons.length > 0 ? (
          <Alert>
            <TriangleAlert />
            <AlertTitle>Cần kiểm tra lại</AlertTitle>
            <AlertDescription>
              <ul className="list-disc pl-5">
                {r.reviewReasons.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </AlertDescription>
          </Alert>
        ) : null}

        <div className="flex flex-wrap items-end gap-2">
          <div className="grid min-w-56 flex-1 gap-1.5">
            <Label htmlFor="tri-loai" className="text-xs text-muted-foreground">
              Không đúng loại? Chọn loại khác rồi soạn lại
            </Label>
            <Select value={loai} onValueChange={setLoai} disabled={!taxonomy}>
              <SelectTrigger id="tri-loai" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {taxonomy?.loai.map((l) => (
                  <SelectItem key={l.key} value={l.key}>
                    {l.ten}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button type="button" variant="outline" disabled={!canRedraft} onClick={() => onRedraft(loai)}>
            {busy ? <Spinner /> : <RefreshCw />}
            Soạn lại
          </Button>
        </div>
        {chosen && loai !== r.loai ? <p className="-mt-2 text-xs text-muted-foreground">Sẽ chuyển {chosen.phongTen}.</p> : null}

        <Separator />

        {d ? (
          <div className="grid gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-medium">Bản nháp trả lời</h3>
              <Badge variant="outline">Chưa gửi</Badge>
              <p className="ml-auto text-xs text-muted-foreground">Hãy đọc và sửa trước khi gửi; hệ thống không tự gửi thư.</p>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="tri-subject" className="text-xs text-muted-foreground">
                Tiêu đề
              </Label>
              <Input id="tri-subject" value={subject} onChange={(e) => setSubject(e.target.value)} maxLength={200} />
            </div>
            <Textarea
              aria-label="Nội dung thư nháp"
              value={body}
              onChange={(e) => setBody(e.target.value)}
              rows={Math.min(18, Math.max(8, body.split("\n").length + 1))}
              className="font-sans text-sm/6"
            />
            <div className="flex flex-wrap gap-2">
              <CopyButton text={body} label="Sao chép thư" />
              <CopyButton text={subject} label="Sao chép tiêu đề" />
            </div>
            {d.thieuThongTin.length > 0 ? (
              <div>
                <h4 className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">Nên hỏi lại người gửi</h4>
                <ul className="list-disc pl-5 text-sm text-muted-foreground">
                  {d.thieuThongTin.map((x) => (
                    <li key={x}>{x}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            {d.kbFound !== null ? (
              <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
                <Info className="mt-px size-3.5 shrink-0" aria-hidden />
                {d.kbFound
                  ? `Nháp dựa trên kho tri thức theo quyền của bạn (tra bằng: “${d.kbQuery}”).`
                  : "Kho tri thức không có thông tin cho câu hỏi này, nên nháp chỉ báo đã nhận."}
              </p>
            ) : null}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            {r.soan === "khong" ? "Loại này không cần trả lời nên không soạn nháp." : "Chưa có bản nháp: hãy tự viết trả lời."}
          </p>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * Trang Phân loại ticket/email: dán một thư, nhận loại, mức ưu tiên, phòng nên xử lý và bản nháp trả lời.
 * Mức ưu tiên và phòng do bảng quy tắc quyết định (model chỉ đề xuất loại); mọi con số và trích dẫn trong nháp được
 * đối chiếu với thư và kho tri thức. Người dùng luôn là người duyệt và gửi. Kết quả chỉ giữ trong phiên này.
 */
export function TriagePage({ api }: { api: TriageApi }) {
  const [channel, setChannel] = useState<Channel>("email");
  const [senderName, setSenderName] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [result, setResult] = useState<{ id: number; data: AnalyzeResult } | null>(null);

  const taxonomy = useQuery({ queryKey: ["triage", "taxonomy"], queryFn: () => api.taxonomy(), staleTime: 10 * 60_000 });
  const analyze = useMutation({
    mutationFn: (req: AnalyzeRequest) => api.analyze(req),
    onSuccess: (data) => setResult({ id: Date.now(), data }),
  });
  const waited = useElapsed(analyze.isPending);

  const canSend = body.trim().length >= 5 && !analyze.isPending;
  const request = (extra?: Partial<AnalyzeRequest>): AnalyzeRequest => ({
    subject: subject.trim(),
    body: body.trim(),
    senderName: senderName.trim(),
    channel,
    ...extra,
  });

  function submit(e?: FormEvent) {
    e?.preventDefault();
    if (canSend) analyze.mutate(request());
  }

  function fill(s: (typeof SAMPLES)[number]) {
    setSubject(s.subject);
    setBody(s.body);
    setSenderName(s.senderName);
    setChannel("email");
  }

  return (
    <div className="grid w-full items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <Card>
        <CardContent>
          <form onSubmit={submit} className="grid gap-3">
            <div className="grid gap-3 sm:grid-cols-[9rem_1fr]">
              <div className="grid gap-1.5">
                <Label htmlFor="tri-channel">Kênh</Label>
                <Select value={channel} onValueChange={(v) => setChannel(v as Channel)}>
                  <SelectTrigger id="tri-channel" className="w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="email">Email</SelectItem>
                    <SelectItem value="ticket">Ticket</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="grid gap-1.5">
                <Label htmlFor="tri-sender">Người gửi</Label>
                <Input id="tri-sender" value={senderName} onChange={(e) => setSenderName(e.target.value)} maxLength={100} placeholder="Ví dụ: Nguyễn Thị Lan (dùng để chào đầu thư)" />
              </div>
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="tri-subject-in">Tiêu đề</Label>
              <Input id="tri-subject-in" value={subject} onChange={(e) => setSubject(e.target.value)} maxLength={MAX_SUBJECT} />
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="tri-body">Nội dung</Label>
              <Textarea
                id="tri-body"
                value={body}
                onChange={(e) => setBody(e.target.value)}
                maxLength={MAX_BODY}
                rows={9}
                placeholder="Dán nội dung email hoặc ticket vào đây."
                className="resize-y text-sm/6"
              />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-muted-foreground">Thử với:</span>
              {SAMPLES.map((s) => (
                <Button key={s.label} type="button" variant="outline" size="sm" onClick={() => fill(s)}>
                  {s.label}
                </Button>
              ))}
              <Button type="submit" size="lg" disabled={!canSend} className="ml-auto h-10 px-4">
                {analyze.isPending ? <Spinner /> : <MailCheck />}
                Phân tích
              </Button>
            </div>
          </form>
          <p className="mt-4 text-xs text-muted-foreground">
            Nội dung thư được xử lý bằng model chạy trên máy chủ công ty. Nhật ký chỉ lưu loại, mức ưu tiên và độ dài, không lưu nội dung thư.
          </p>
        </CardContent>
      </Card>

      <div className="grid gap-4">
        {taxonomy.isError ? (
          <Alert variant="destructive">
            <TriangleAlert />
            <AlertTitle>Công cụ chưa sẵn sàng</AlertTitle>
            <AlertDescription>{taxonomy.error instanceof Error ? taxonomy.error.message : "Đã có lỗi xảy ra"}</AlertDescription>
          </Alert>
        ) : null}

        {analyze.isPending ? (
          <Card aria-live="polite" aria-busy>
            <CardContent>
              <p className="flex items-center gap-2 text-sm text-muted-foreground">
                <Spinner />
                Đang phân loại và soạn nháp… {waited > 0 ? `${waited} giây` : null}
              </p>
            </CardContent>
          </Card>
        ) : null}

        {analyze.isError && !analyze.isPending ? (
          <Alert variant="destructive">
            <TriangleAlert />
            <AlertTitle>Không phân tích được</AlertTitle>
            <AlertDescription>
              <p>{analyze.error instanceof Error ? analyze.error.message : "Đã có lỗi xảy ra"}</p>
              {analyze.variables ? (
                <Button type="button" variant="link" size="sm" className="mt-1 h-auto p-0 text-destructive" onClick={() => analyze.mutate(analyze.variables)}>
                  Thử lại
                </Button>
              ) : null}
            </AlertDescription>
          </Alert>
        ) : null}

        {result && !analyze.isPending ? (
          <ResultCard
            key={result.id}
            result={result.data}
            taxonomy={taxonomy.data}
            busy={analyze.isPending}
            onRedraft={(loai) => analyze.mutate(request({ loai }))}
          />
        ) : null}

        {!result && !analyze.isPending && !analyze.isError ? (
          <Card>
            <CardContent className="text-sm text-muted-foreground">
              <p className="font-medium text-foreground">Dán một email hoặc ticket để bắt đầu.</p>
              <p className="mt-1">
                Trợ lý sẽ đề xuất loại thư, mức ưu tiên, phòng nên xử lý và soạn sẵn bản nháp trả lời. Bạn đọc, sửa rồi tự gửi: hệ thống không gửi thư thay bạn.
              </p>
            </CardContent>
          </Card>
        ) : null}
      </div>
    </div>
  );
}
