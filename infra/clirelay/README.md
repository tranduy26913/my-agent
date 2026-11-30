# CliRelay → gateway.tranduyai.id.vn

CliRelay (https://github.com/kittors/CliRelay, bản clone nằm ở `clirelay/`, nằm ngoài git của repo này) là gateway
gộp tài khoản/khóa AI về một endpoint OpenAI/Anthropic/Gemini. **Độc lập** với mục `/gateway/*` trong portal
(đó là giao diện tạm của docs/15), không sửa gì ở portal.

```
Internet ─► Cloudflare ─ tunnel "demo-ai" ─► 127.0.0.1:8318  gateway-edge (nginx: chặn /manage, /v0/*, /readyz)
                                                     └─► cli-proxy-api:8317 ─► postgres, redis
Quản trị viên (trên máy này) ─► http://localhost:8317/manage   (cổng 8317 chỉ bind 127.0.0.1)
```

## Chạy

```powershell
D:\Project\AI\infra\clirelay\up.ps1            # docker compose up -d
D:\Project\AI\infra\clirelay\up.ps1 logs -f cli-proxy-api
D:\Project\AI\infra\clirelay\up.ps1 down
```

Dùng `up.ps1` chứ không gọi `docker compose` trong `clirelay/` trực tiếp: nó gộp `docker-compose.override.yml`
và đặt `PWD` đúng (upstream ghi `.env`, `config.yaml`, `postgres-data` vào `${PWD}`; chạy từ thư mục khác sẽ rải file ra đó).

## Quyết định

- **Không chạy `clirelay-updater`** (profile `updater`): cần `docker.sock` + gắn thư mục cùng đường dẫn, không chạy trên Windows, và tự kéo ảnh mới. `auto-update.enabled: false`. Ảnh dùng `latest` (build `main-1c3d76f`), `pull_policy: missing`.
- **Không lộ phần quản trị ra internet** theo `clirelay/docs/production-checklist.md`. Vì Docker Desktop làm kết nối từ host trông như đến từ 172.x, upstream coi là "remote" nên `/manage` chỉ dùng được khi `remote-management.allow-remote: true`; lớp chặn thay thế là nginx (`nginx.conf`) ở cổng 8318 mà tunnel trỏ vào. Cổng 8317 chỉ bind localhost.
- RAM đo lúc rảnh: cli-proxy-api ~43 MB, postgres ~38 MB, redis ~6 MB, nginx ~11 MB (docs/05 mục 4.1 nói máy rất hẹp RAM).
- Mật khẩu `admin`, mật khẩu Postgres, token updater do init tự sinh trong `clirelay/.env` (đã `.gitignore`). Sao lưu `clirelay/.env`, `clirelay/postgres-data`, `clirelay/auths`.
- `config.yaml` là file bind-mount đơn: sửa bằng trình soạn thảo ghi tại chỗ; `sed -i` đổi inode nên container không thấy → cần `docker restart cli-proxy-api`.

## Route Cloudflare (làm tay trên dashboard)

Tunnel chạy bằng token (`--token-file`), nên route cấu hình trên dashboard: Zero Trust → Networks → Tunnels → `demo-ai`
→ Public Hostname → Add:

| Subdomain | Domain | Service |
|---|---|---|
| `gateway` | `tranduyai.id.vn` | `HTTP` `localhost:8318` |

Kiểm: `curl https://gateway.tranduyai.id.vn/healthz` → 204; `/v1/models` không key → 401; `/manage` → 404.
