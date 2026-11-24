import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { QUOTAS } from "../mock";
import { MockNotice, Toolbar } from "./parts";

export function UsagePage() {
  return (
    <div className="flex w-full flex-col gap-4">
      <MockNotice />
      <Toolbar title="Usage & Quota" description="Mức đã dùng so với hạn mức tháng của từng account." />
      <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-4">
        {QUOTAS.map((q) => {
          const pct = q.limit ? Math.round((q.used / q.limit) * 100) : 0;
          const hot = pct >= 90;
          return (
            <Card key={q.name}>
              <CardContent className="flex flex-col gap-3">
                <p className="text-sm font-medium">{q.name}</p>
                <p className="text-2xl font-semibold tabular-nums">
                  {q.used}{" "}
                  <span className="text-sm font-normal text-muted-foreground">
                    / {q.limit} {q.unit}
                  </span>
                </p>
                <Progress value={pct} className={hot ? "[&>div]:bg-destructive" : undefined} />
                <p className="flex justify-between text-xs text-muted-foreground">
                  <span className={hot ? "font-medium text-destructive" : undefined}>{pct}% hạn mức</span>
                  <span>Đặt lại {q.resets}</span>
                </p>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
