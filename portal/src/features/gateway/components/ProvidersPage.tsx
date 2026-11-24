import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { ACCOUNTS, PROVIDERS } from "../mock";
import { MockNotice, StatusBadge, Toolbar } from "./parts";

export function ProvidersPage() {
  return (
    <div className="flex w-full flex-col gap-4">
      <MockNotice />
      <Toolbar title="Provider & Account" description="Nhà cung cấp AI và các tài khoản bạn được phép dùng qua Gateway." />
      <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
        {PROVIDERS.map((p) => {
          const accs = ACCOUNTS.filter((a) => a.provider === p.name);
          return (
            <Card key={p.id}>
              <CardContent className="flex flex-col gap-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3 className="font-semibold">{p.name}</h3>
                    <p className="truncate font-mono text-xs text-muted-foreground">{p.baseUrl}</p>
                  </div>
                  <StatusBadge status={p.status} />
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {p.models.map((m) => (
                    <Badge key={m} variant="outline" className="font-mono text-[0.7rem]">
                      {m}
                    </Badge>
                  ))}
                </div>
                <ul className="flex flex-col divide-y rounded-lg border">
                  {accs.map((a) => (
                    <li key={a.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                      <span className="min-w-0">
                        <span className="block truncate font-medium">{a.name}</span>
                        <span className="text-xs text-muted-foreground">
                          {a.owner} · {a.keys} key
                        </span>
                      </span>
                      <StatusBadge status={a.status} />
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
