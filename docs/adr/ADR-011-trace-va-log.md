# ADR-011: Trace xuyên dịch vụ, lưu ở đâu, ghi gì

- Trạng thái: **Đã có mã** (2026-11-27), bước 1 của docs/15 mục 14. Backend: `app/tracing.py`, `app/trace_service.py`, `GET /api/admin/traces`. `erp-mcp`: `erp_mcp/tracing.py`. Portal: trang `/admin/traces`, link "Xem trace" ở Nhật ký. Test: backend 857 qua, `erp-mcp` 64 qua. Đã thử chạy thật: hai MCP server nhận cùng `X-LibreChat-Message-Id` thì ghi chung một trace; trên portal đã đăng nhập, một câu Tra cứu hiện đủ cây `POST /api/kb/ask` → `rag.ask` → `rag.retrieve`, `llm.call`, kèm dòng Nhật ký, và link "Xem trace" từ Nhật ký mở đúng trace. **Chưa thử** qua LibreChat thật (Việc còn lại 1).
- Liên quan: [docs/15](../15-ke-hoach-van-hanh.md) mục 4, ADR-001 (dữ liệu Mật chỉ ở máy local), ADR-004 (portal gọi backend qua BFF), ADR-005 và ADR-006 (OCR, STT không lưu file gốc), ADR-009 (`erp-mcp`).
- Phạm vi: gán `trace_id` cho từng yêu cầu, ghi các bước (span), nối với `audit_logs` và `usage_logs`. **Không** gồm che PII (docs/15 bước 4), chỉ số và cảnh báo (bước 8).

## Bối cảnh

1. Audit đã ghi khá đủ (`llm_call`, `tool_call`, `tool_denied`, `rag_ask`, `text2sql_*`, `project_denied`...), nhưng các dòng **không nối được với nhau**. Một câu hỏi trên LibreChat có thể chạm `knowledge-mcp`, `erp-mcp`, model local và Postgres. Khi người dùng báo "trả lời sai" thì không biết dòng audit nào thuộc lượt chat đó.
2. Không dựng được Langfuse tự host (bản v3 cần ClickHouse, Redis, object storage), vì RAM máy demo gần cạn khi khởi động lạnh. Cũng không dùng Langfuse Cloud được, vì trace có thể chạm dữ liệu Mật (ADR-001).
3. **Đã kiểm mã nguồn LibreChat v0.8.9 (`librechat-src/`):** LibreChat **không gửi** header `traceparent` khi gọi MCP server. Tuy vậy, `mcpServers.<tên>.requestHeaders` nhận placeholder `{{LIBRECHAT_BODY_CONVERSATIONID}}`, `{{LIBRECHAT_BODY_MESSAGEID}}` và `{{LIBRECHAT_BODY_PARENTMESSAGEID}}` (`packages/api/src/utils/env.ts`, `ALLOWED_BODY_FIELDS`). Các placeholder này được thay bằng giá trị của lượt chat đang chạy. Lúc LibreChat chỉ lấy danh sách tool, chưa có lượt chat nào, thì header này bị bỏ qua.
4. Audit hiện được ghi theo hai cách: qua `DbAuditSink`, và tạo thẳng `AuditLog(...)` ở khoảng 10 chỗ (`rag/answer.py`, `text2sql/service.py`, `hr/service.py`...). Muốn nối được audit với trace thì phải gắn `trace_id` vào **mọi** dòng mà không sửa từng chỗ.

## Quyết định

### 1. Định dạng mã theo W3C Trace Context

`trace_id` là 32 ký tự hex, `span_id` là 16 ký tự hex. Header truyền giữa các dịch vụ là `traceparent: 00-<trace_id>-<span_id>-01`. Dùng chuẩn này để sau này gắn thêm OpenTelemetry mà không phải đổi gì.

### 2. Nguồn của `trace_id`, theo thứ tự ưu tiên

| Nguồn | Khi nào |
|---|---|
| Header `traceparent` hợp lệ | Portal (BFF) gọi backend. Backend gọi model local, OCR, STT |
| `sha256("librechat:" + message_id)`, lấy 32 ký tự đầu | LibreChat gọi MCP, kèm header `X-LibreChat-Message-Id` |
| Sinh ngẫu nhiên | Mọi trường hợp còn lại, kể cả khi placeholder chưa được thay (giá trị còn chứa `{{`) |

Cách suy `trace_id` từ mã tin nhắn là **hàm thuần, giống hệt** ở `knowledge-mcp` và `erp-mcp`. Nhờ vậy mọi lời gọi MCP trong cùng một lượt chat rơi vào cùng một trace, dù hai server không nói chuyện với nhau. `conversation_id` được ghi thành thuộc tính của span, không dùng làm `trace_id`, vì một hội thoại có nhiều lượt.

### 3. Lưu trong Postgres đang có, bảng `trace_spans`

| Cột | Ý nghĩa |
|---|---|
| `trace_id`, `span_id`, `parent_id` | Dựng cây span |
| `name` | `http.request`, `mcp.tool`, `llm.call`, `rag.retrieve`, `rag.ask`, `db.query`, `ocr.engine`, `stt.engine`, `agent.tool` |
| `service` | `backend`, `knowledge-mcp`, `erp-mcp` |
| `start_ts`, `duration_ms`, `status` (`ok` hoặc `error`) | |
| `user_email` | Người gọi, nếu đã biết (audit vốn đã ghi email) |
| `attrs` (JSON) | Tên thuộc tính theo OpenTelemetry GenAI semantic conventions khi có, ví dụ `gen_ai.request.model`, `gen_ai.usage.input_tokens` |

- Span được **đẩy vào hàng đợi trong bộ nhớ**, một luồng nền ghi theo lô. Request không phải chờ ghi DB.
- Ghi span lỗi thì chỉ log cảnh báo. **Trace không bao giờ được làm hỏng yêu cầu chính.** Hàng đợi có giới hạn; đầy thì bỏ span và đếm số span bị bỏ.
- `erp-mcp` có DB riêng (ADR-009). Nó ghi span vào `trace_spans` của backend **chỉ khi** cấu hình `ERP_TRACE_DATABASE_URL`. Không cấu hình thì `trace_id` vẫn có trong audit của `erp-mcp`, chỉ không có span. Đây là vai trò của một "collector" thu nhỏ: bảng span là nơi tập trung, còn dữ liệu nghiệp vụ ERP vẫn tách riêng.

### 4. Trace chỉ chứa số đo, nội dung nằm ở audit

| Ghi trong span | Không ghi trong span |
|---|---|
| Model, số token, độ trễ, mã lỗi (tên lớp lỗi) | Câu hỏi, câu trả lời, prompt |
| Id chunk lấy được, số chunk Mật bị giữ lại | Nội dung chunk |
| Số dòng SQL trả về, có bị cắt không | Câu SQL, dữ liệu các dòng |
| Tên tool, mã dự án, quyết định allow hoặc deny | Token, cookie, khoá API, nội dung file |

Audit vốn đã lưu câu hỏi và câu SQL ở nơi chỉ admin xem được. Trace **không nhân bản** nội dung đó, mà nối tới audit bằng `trace_id`. Như vậy chỉ có một nơi giữ nội dung nhạy cảm, và một nơi phải xoá khi hết hạn lưu (ADR-012).

### 5. Gắn `trace_id` vào audit và usage tự động

- Thêm cột `trace_id` (cho phép rỗng, có index) vào `audit_logs` và `usage_logs` của backend, và vào `audit_logs` của `erp-mcp`.
- Dùng một listener SQLAlchemy `before_insert`: dòng nào chưa có `trace_id` thì lấy từ trace đang chạy (`contextvars`). **Không phải sửa khoảng 10 chỗ** đang tạo `AuditLog(...)`.
- Bảng đã có sẵn thì migrate bằng `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` lúc khởi động, cùng kiểu với `prompt_service.startup()`. Repo chưa dùng Alembic.

### 6. Truyền ngữ cảnh

- Backend: một middleware ASGI thuần (không dùng `BaseHTTPMiddleware`) mở span gốc `http.request`, đặt vào `contextvars`, và trả lại header `x-trace-id`. Endpoint đồng bộ chạy trong threadpool của anyio vẫn thấy ngữ cảnh này, vì anyio sao chép `contextvars` sang luồng.
- Luồng nền (`ThreadPoolExecutor` của job OCR và STT) **không** tự kế thừa ngữ cảnh. `tracing.bind()` sao chép ngữ cảnh lúc tạo job, nên span `job.ocr`/`job.stt` (kèm `job_id`) là con của request đã tạo job và nằm chung trace. Span con có thể kết thúc sau span cha; đó là chuyện bình thường với việc chạy nền.
- Gọi ra ngoài (model local, OCR, STT): gắn header `traceparent` của span hiện tại.

### 7. Bật tắt

`TRACE_ENABLED` (mặc định bật) và `TRACE_SAMPLE_RATE` (mặc định 1.0, vì lượng dùng của bản demo nhỏ). Lấy mẫu theo `trace_id` để hoặc giữ cả trace, hoặc bỏ cả trace, không giữ nửa vời.

### 8. Thời hạn lưu

Giữ 30 ngày (docs/15 mục 11). Việc xoá theo hạn làm ở bước 10 cùng ADR-012. Trước khi có job xoá, bảng chỉ lớn lên. Với lượng dùng của bản demo thì chấp nhận được.

## Các phương án đã cân nhắc

| Phương án | Vì sao không chọn |
|---|---|
| Langfuse tự host | Không đủ RAM (Bối cảnh 2) |
| Langfuse Cloud, Datadog, Honeycomb | Trace ra khỏi máy, trái ADR-001 |
| OpenTelemetry SDK + collector + Jaeger | Thêm hai dịch vụ chạy thường trực. Định dạng mã và tên thuộc tính đã chọn theo chuẩn OTel, nên chuyển sang sau được |
| Chỉ ghi `trace_id` vào JSON `detail` của audit, không có bảng span | Không có độ trễ từng bước, không thấy bước nào chậm |
| Lấy `conversation_id` làm `trace_id` | Một hội thoại có nhiều lượt, trace sẽ dài vô hạn |

## Hệ quả

- Từ một dòng audit, admin mở được trace của cả lượt đó: các lời gọi MCP, LLM, RAG, SQL, kèm thời gian từng bước.
- Thêm một lần ghi DB theo lô cho mỗi yêu cầu, chạy ở luồng nền.
- Muốn LibreChat gửi `X-LibreChat-Message-Id` thì phải sửa `librechat.yaml` và khởi động lại LibreChat. Chưa làm thì mỗi lời gọi MCP là một trace riêng.
- Bảng `trace_spans` không có nội dung, nên rủi ro rò rỉ thấp hơn audit. Tuy vậy, nó vẫn cho biết ai hỏi lúc nào, nên chỉ admin được xem.

## Việc còn lại

1. Kiểm trên LibreChat đang chạy (image `librechat-dev:latest`) xem `requestHeaders` có được thay đúng không. Mới kiểm trên mã nguồn v0.8.9.
2. Job xoá theo hạn (ADR-012).
3. Đặt `ERP_TRACE_DATABASE_URL` trong `erp-mcp/.env` của máy demo để span của `erp-mcp` vào cùng bảng.

## Điều học được khi làm

- Lỗi chưa bắt trong FastAPI được `ServerErrorMiddleware` (lớp ngoài cùng) đổi thành phản hồi 500, nên middleware trace không thấy phản hồi đó: span vẫn ghi lỗi và mã 500, nhưng phản hồi không có `x-trace-id`.
- Đường dẫn không khớp route nào không được ghi vào span, vì ai cũng gửi được chuỗi tuỳ ý (kể cả dữ liệu cá nhân) vào đường dẫn.
- Fixture test thay sink phải trả lại sink cũ, không đặt về `None`. Nếu đặt về `None`, các test chạy sau tự tạo sink ghi vào DB thật.
- **Chỉ thấy khi chạy thật, test không bắt được:** FastAPI 0.165 gắn router con lồng nhau, nên `scope["route"].path` mất tiền tố (`/traces` thay vì `/api/admin/traces`), và route khai `@router.get("")` có mẫu rỗng. `route_template()` ghép lại tiền tố từ đường dẫn thật. Test giờ dựng app có prefix.
- Email người gọi được gắn ở `OidcVerifier.identity()`, vì mọi đường xác thực đều đi qua đó. Dependency đồng bộ chạy ở luồng khác nhưng vẫn sửa được span gốc, vì `set_user` sửa chính đối tượng span chứ không gán lại contextvar.
- Không trace chính `/api/admin/traces`: mở trang xem trace mà lại sinh thêm trace thì danh sách toàn nhiễu.
- Tắt tiến trình phải ghi nốt hàng đợi span (`tracing.shutdown()` trong lifespan). Nếu không, request đang chạy lúc tắt mất span gốc, chỉ còn span con.
