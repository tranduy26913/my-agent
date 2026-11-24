import { Pencil, Plus, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ACCOUNTS } from "../mock";
import { MockNotice, StatusBadge, Toolbar } from "./parts";

export function AdminAccountsPage() {
  return (
    <div className="flex w-full flex-col gap-4">
      <MockNotice />
      <Toolbar title="Quản lý Account" description="Tài khoản AI của công ty: hạn mức tháng, người hoặc nhóm được dùng.">
        <Button type="button">
          <Plus />
          Thêm account
        </Button>
      </Toolbar>
      <Card className="py-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Account</TableHead>
              <TableHead>Provider</TableHead>
              <TableHead>Được dùng bởi</TableHead>
              <TableHead className="w-56">Hạn mức tháng</TableHead>
              <TableHead>Key</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="text-right">Thao tác</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {ACCOUNTS.map((a) => {
              const pct = a.monthlyLimit ? Math.round((a.used / a.monthlyLimit) * 100) : 0;
              return (
                <TableRow key={a.id}>
                  <TableCell className="font-medium">{a.name}</TableCell>
                  <TableCell>{a.provider}</TableCell>
                  <TableCell>{a.owner}</TableCell>
                  <TableCell>
                    {a.monthlyLimit ? (
                      <div className="flex flex-col gap-1">
                        <Progress value={pct} />
                        <span className="text-xs tabular-nums text-muted-foreground">
                          {a.used} / {a.monthlyLimit} USD
                        </span>
                      </div>
                    ) : (
                      <span className="text-muted-foreground">Không giới hạn</span>
                    )}
                  </TableCell>
                  <TableCell>{a.keys}</TableCell>
                  <TableCell>
                    <StatusBadge status={a.status} />
                  </TableCell>
                  <TableCell className="text-right">
                    <Button type="button" variant="ghost" size="icon" aria-label="Gán người dùng">
                      <UserPlus />
                    </Button>
                    <Button type="button" variant="ghost" size="icon" aria-label="Sửa account">
                      <Pencil />
                    </Button>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
