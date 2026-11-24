import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { BY_MODEL, DAILY } from "../mock";
import { MockNotice, Toolbar } from "./parts";

const STATS = [
  { label: "Lượt gọi (7 ngày)", value: "9.410" },
  { label: "Token", value: "16,3 triệu" },
  { label: "Chi phí", value: "$193,2" },
  { label: "Độ trễ p50", value: "780 ms" },
];

export function AnalyticsPage() {
  const max = Math.max(...DAILY.map((d) => d.calls));
  return (
    <div className="flex w-full flex-col gap-4">
      <MockNotice />
      <Toolbar title="Analytics" description="Thống kê 7 ngày gần nhất qua Gateway." />
      <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {STATS.map((s) => (
          <li key={s.label}>
            <Card className="h-full">
              <CardContent>
                <p className="text-sm text-muted-foreground">{s.label}</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums">{s.value}</p>
              </CardContent>
            </Card>
          </li>
        ))}
      </ul>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <Card>
          <CardContent className="flex flex-col gap-4">
            <h3 className="font-semibold">Lượt gọi theo ngày</h3>
            <div className="flex h-48 items-end gap-3">
              {DAILY.map((d) => (
                <div key={d.day} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
                  <span className="text-xs tabular-nums text-muted-foreground">{d.calls}</span>
                  <div className="w-full rounded-t-md bg-primary" style={{ height: `${(d.calls / max) * 100}%` }} />
                  <span className="text-xs text-muted-foreground">{d.day}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card className="py-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Model</TableHead>
                <TableHead className="text-right">Lượt gọi</TableHead>
                <TableHead className="text-right">Token</TableHead>
                <TableHead className="text-right">Chi phí</TableHead>
                <TableHead className="text-right">p50</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {BY_MODEL.map((m) => (
                <TableRow key={m.model}>
                  <TableCell className="font-mono text-xs">{m.model}</TableCell>
                  <TableCell className="text-right tabular-nums">{m.calls.toLocaleString("vi-VN")}</TableCell>
                  <TableCell className="text-right">{m.tokens}</TableCell>
                  <TableCell className="text-right tabular-nums">${m.cost.toFixed(1)}</TableCell>
                  <TableCell className="text-right tabular-nums">{m.p50} ms</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      </div>
    </div>
  );
}
