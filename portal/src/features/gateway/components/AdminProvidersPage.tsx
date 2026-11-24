import { Pencil, Plus, Power } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PROVIDERS } from "../mock";
import { MockNotice, StatusBadge, Toolbar } from "./parts";

export function AdminProvidersPage() {
  return (
    <div className="flex w-full flex-col gap-4">
      <MockNotice />
      <Toolbar title="Quản lý Provider" description="Khai báo nhà cung cấp AI, địa chỉ API và các model cho phép.">
        <Button type="button">
          <Plus />
          Thêm provider
        </Button>
      </Toolbar>
      <Card className="py-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Provider</TableHead>
              <TableHead>Base URL</TableHead>
              <TableHead>Model</TableHead>
              <TableHead>Account</TableHead>
              <TableHead>Độ trễ</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="text-right">Thao tác</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {PROVIDERS.map((p) => (
              <TableRow key={p.id}>
                <TableCell className="font-medium">{p.name}</TableCell>
                <TableCell className="font-mono text-xs">{p.baseUrl}</TableCell>
                <TableCell>{p.models.length}</TableCell>
                <TableCell>{p.accounts}</TableCell>
                <TableCell className="tabular-nums">{p.latency ? `${p.latency} ms` : "—"}</TableCell>
                <TableCell>
                  <StatusBadge status={p.status} />
                </TableCell>
                <TableCell className="text-right">
                  <Button type="button" variant="ghost" size="icon" aria-label="Sửa provider">
                    <Pencil />
                  </Button>
                  <Button type="button" variant="ghost" size="icon" aria-label="Bật hoặc tắt provider">
                    <Power />
                  </Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
