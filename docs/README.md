# Bộ tài liệu học tập AI Agent Engineer

Điểm bắt đầu: [00-ke-hoach-hoc-tap.md](00-ke-hoach-hoc-tap.md) – kế hoạch 3 tuần. Mọi tài liệu khác phục vụ kế hoạch này.

## 1. Tài liệu chuyên ngành – `01-chuyen-nganh/`
Tài liệu định hướng: bản chất, hiểu lầm hay gặp, câu hỏi tự kiểm, nguồn gốc để đọc tiếp. **Không thay thế** việc đọc nguồn gốc và tự viết note của bạn trong `docs/notes/`.

| File | Giai đoạn |
|---|---|
| [00-thuat-ngu.md](01-chuyen-nganh/00-thuat-ngu.md) | Tra cứu Anh–Việt mọi giai đoạn |
| [01-librechat.md](01-chuyen-nganh/01-librechat.md) | GĐ0, GĐ4 |
| [02-agent-va-tool-calling.md](01-chuyen-nganh/02-agent-va-tool-calling.md) | GĐ1 ngày 3–5, 7 |
| [03-mcp.md](01-chuyen-nganh/03-mcp.md) | GĐ1 ngày 6–7 |
| [04-rag-ocr-eval.md](01-chuyen-nganh/04-rag-ocr-eval.md) | GĐ2 |
| [05-skills-va-experience-memory.md](01-chuyen-nganh/05-skills-va-experience-memory.md) | GĐ3 ngày 12–13 |
| [06-tu-dong-hoa-va-kenh-chat.md](01-chuyen-nganh/06-tu-dong-hoa-va-kenh-chat.md) | GĐ3 ngày 14–15 |
| [07-van-hanh-bao-mat-chi-phi.md](01-chuyen-nganh/07-van-hanh-bao-mat-chi-phi.md) | GĐ4 |
| [08-system-design-phong-van.md](01-chuyen-nganh/08-system-design-phong-van.md) | GĐ5 |

## 2. Dữ liệu cho RAG và MCP – `../data/`
Công ty giả lập **Công ty A (CTA)**: 14 văn bản có metadata phân quyền/hiệu lực/phiên bản, bản scan cho OCR, dữ liệu nhân sự CSV, golden set 35 câu. Đọc [../data/README.md](../data/README.md) trước khi nạp.

## 3. Mô phỏng công việc – `03-mo-phong-cong-viec/`
Ticket, email, kịch bản đóng vai, tư liệu mini-app. Đọc [03-mo-phong-cong-viec/README.md](03-mo-phong-cong-viec/README.md) để có lịch dùng theo ngày.

## 4. Quy trình chuẩn hóa tự động hóa với Agent
[04-quy-trinh-chuan-hoa-tu-dong-hoa-agent.md](04-quy-trinh-chuan-hoa-tu-dong-hoa-agent.md) – 9 giai đoạn (G0–G8), cổng kiểm soát, thang tự động hóa L0–L5, RACI, 15 biểu mẫu, ví dụ xuyên suốt tại CTA. Dùng cho câu hỏi phỏng vấn "làm việc với phòng ban để chọn bài toán" và cho buổi demo trước Ban Giám đốc.

## 5. Nhật ký triển khai demo
[05-nhat-ky-trien-khai-demo.md](05-nhat-ky-trien-khai-demo.md) – tiến độ đưa demo lên domain qua Cloudflare Tunnel, chạy model local (Qwen3-4B) cho chat và RAG, vấn đề còn tồn tại, cách chạy lại.

## 6. Kế hoạch tool tương lai
[09-ke-hoach-tools-van-ban.md](09-ke-hoach-tools-van-ban.md) – 4 tool xử lý văn bản: soạn văn bản hành chính (NĐ 30), dịch giữ định dạng có glossary, trích xuất hoá đơn/hợp đồng ra Excel, so sánh phiên bản văn bản. Riêng tool so sánh đã code (xem docs/12); ba tool còn lại chưa làm.

[12-so-sanh-phien-ban.md](12-so-sanh-phien-ban.md) – tool So sánh phiên bản văn bản: code tìm thay đổi (ghép Điều, diff từng từ, bắt con số đổi, mức độ có lý do), LLM local chỉ giải thích khi bấm và bị kiểm số, kiểm quyền cả hai bản, xuất docx, tool MCP `compare_versions`. Đã code, có số đo trên bộ biến thể, chưa lên demo.

[11-phan-loai-ticket-va-soan-nhap.md](11-phan-loai-ticket-va-soan-nhap.md) – tool Phân loại ticket/email và soạn nháp trả lời: LLM chỉ đề xuất loại, mức ưu tiên và phòng do bảng quy tắc quyết định, nháp được code kiểm số/nguồn/lời hứa, model local mặc định. Đã code, có số đo, chưa lên demo.

[13-ke-hoach-tra-cuu-du-lieu-van-hanh.md](13-ke-hoach-tra-cuu-du-lieu-van-hanh.md) – bộ công cụ chat và tra cứu tổng hợp 6 mảng (bộ máy, vận hành dự án, tình trạng dự án, tài chính, đơn hàng, QA/QC): khoá chung và dữ liệu giả lập khớp văn bản, phạm vi quyền `project`/`project_lead` (ADR-009), lớp metric một định nghĩa (ADR-010), router 4 đường, thẻ Project 360, chặn suy ngược lương từ số gộp. ADR-009 có bản nháp; bản dựng đầu ở docs/14.

[14-erp-gia-lap-va-mcp.md](14-erp-gia-lap-va-mcp.md) – ERP giả lập của CTA (dự án `erp-mcp/`): DB riêng có 4 dự án với tình huống cài sẵn và ca bẫy, chat chỉ đọc được qua MCP viết bằng FastAPI (5 tool, 12 chỉ số), quyền theo ADR-009, 59 test. Chạy được trên SQLite, chưa thử trên Postgres và trong LibreChat.

[10-ke-hoach-text-to-sql.md](10-ke-hoach-text-to-sql.md) – tool Hỏi dữ liệu (Text-to-SQL) trên dữ liệu nhân sự và dự án: chặn quyền bằng Postgres RLS dùng lại ma trận ADR-003, kiểm SQL bằng sqlglot, báo phạm vi cho người dùng, bộ eval độ chính xác và phân quyền. Chưa làm.

[17-agent-builder-bao-cao-va-ra-soat.md](17-agent-builder-bao-cao-va-ra-soat.md) – demo 2 workflow bằng Agent Builder của LibreChat v0.8.9, ghép từ tool có sẵn: Báo cáo nhanh (agent điều phối chuyển sang agent dự án/erp-mcp và agent nhân sự/`query_data`, báo cáo tuần dạng artifact) và Rà soát thay đổi quy định (`compare_versions` + `ask_knowledge` để phân tích ảnh hưởng, chuyển sang agent soạn nháp thông báo). Có instructions mẫu, 16 câu demo theo persona kèm ca bẫy, tiêu chí đạt, lỗ hổng "guardrail không đi theo sang lớp chat". Chưa cấu hình.

## 7. Kế hoạch vận hành
[15-ke-hoach-van-hanh.md](15-ke-hoach-van-hanh.md) – đưa bộ tool từ "demo chạy được" lên "vận hành được": hiện trạng đã kiểm trong code, tracing lưu vào Postgres theo chuẩn OpenTelemetry GenAI (ADR-011), eval hai tầng có ngưỡng rò rỉ quyền bằng 0, guardrail lúc chạy (injection, lọc link/ảnh, che PII), rate limit và hàng đợi GPU, dự phòng không đẩy dữ liệu Mật lên cloud, cảnh báo và SLO, vòng phản hồi thành golden set, compose có profile, backup mã hoá và diễn tập khôi phục, thời hạn lưu (ADR-012), runbook, đo hiệu quả. Chưa code.

## Gợi ý dùng theo ngày

| Ngày | Đọc | Dữ liệu | Mô phỏng |
|---|---|---|---|
| 1–2 | 01-librechat | tạo user theo persona trong data/README | CTA-AI-001…004 |
| 3–5 | 02-agent | hr/employees.csv | K01 + quy trình G1–G3 |
| 6–7 | 03-mcp | hr/*.csv | K02 |
| 8–11 | 04-rag | knowledge/, scan/, eval/ | K03, K04, K05 |
| 12–15 | 05, 06 | – | K06, K11, K12 |
| 16–17 | 07 | – | K07, K08, K09 |
| 18–19 | 08 + quy trình mục 16 | – | K10 |
