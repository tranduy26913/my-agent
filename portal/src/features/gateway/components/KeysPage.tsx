import { Copy, Plus, Search, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { KEYS } from "../mock";
import { MockNotice, StatusBadge, Toolbar } from "./parts";

export function KeysPage() {
  return (
    <div className="flex w-full flex-col gap-4">
      <MockNotice />
      <Toolbar title="Quản lý keys" description="Khoá API dùng để gọi qua Gateway. Khoá chỉ hiện đầy đủ một lần khi tạo.">
        <div className="relative">
          <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input placeholder="Tìm theo tên key" aria-label="Tìm key" className="w-56 pl-9" />
        </div>
        <Button type="button">
          <Plus />
          Tạo key
        </Button>
      </Toolbar>

      <Card className="py-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Tên</TableHead>
              <TableHead>Key</TableHead>
              <TableHead>Account</TableHead>
              <TableHead>Ngày tạo</TableHead>
              <TableHead>Dùng gần nhất</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="text-right">Thao tác</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {KEYS.map((k) => (
              <TableRow key={k.id}>
                <TableCell className="font-medium">{k.name}</TableCell>
                <TableCell className="font-mono text-xs">{k.value}</TableCell>
                <TableCell>{k.account}</TableCell>
                <TableCell>{k.created}</TableCell>
                <TableCell>{k.lastUsed}</TableCell>
                <TableCell>
                  <StatusBadge status={k.status} />
                </TableCell>
                <TableCell className="text-right">
                  <Button type="button" variant="ghost" size="icon" aria-label="Sao chép key">
                    <Copy />
                  </Button>
                  <Button type="button" variant="ghost" size="icon" aria-label="Thu hồi key" className="text-destructive">
                    <Trash2 />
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
