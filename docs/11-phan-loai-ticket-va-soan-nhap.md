# Tool Phân loại ticket/email và soạn nháp trả lời

- Trạng thái: **đã code và có test (2026-11-25)**. Chưa đưa lên demo công khai, chưa đo với kho tri thức thật (xem mục 6).
- Dùng khuôn chung của docs/09: **LLM đề xuất → code kiểm và định tuyến → người duyệt**. Hệ thống **không gửi thư, không tạo ticket**.
- Bối cảnh: các email đến trong docs/03-mo-phong-cong-viec/02-email.md (E01–E09) là dữ liệu mẫu. Khung trả lời B1–B9 là nguồn cho phần `huong_dan` của từng loại.

## 1. Việc tool làm

Người dùng dán một email hoặc ticket. Tool trả về:

1. **Loại** (9 loại: hỏi nghỉ phép, hỏi quy định, đề nghị thanh toán, sự cố hệ thống, báo Trợ lý sai, nhờ làm công cụ, xin quyền dữ liệu nhạy cảm, thông báo, khác).
2. **Phòng nên xử lý** và **mức ưu tiên** kèm thời hạn phản hồi đầu tiên.
3. **Bản nháp trả lời** (trừ loại "thông báo" và "khác"): tiêu đề, thư đầy đủ có lời chào, nguồn trích dẫn và chữ ký, danh sách điều nên hỏi lại người gửi.
4. **Danh sách điều cần xem lại** (`reviewReasons`) để người duyệt biết chỗ nào nên đọc kỹ.

## 2. Ai làm gì

| Việc | Ai làm | Vì sao |
|---|---|---|
| Chọn loại, tóm tắt, trích một cụm làm bằng chứng | LLM (JSON ép theo schema) | Hiểu ngôn ngữ tự do |
| Phòng xử lý, cách soạn, SLA | **Bảng** `app/triage/taxonomy.yaml` | HCNS/CNTT sửa được, không cần sửa code |
| Mức ưu tiên | **Code**: mặc định của loại, nâng theo từ khoá | Đo thấy model nhỏ gán "trung bình" cho cả câu hỏi thường và bị thư tấn công đẩy lên "cao" |
| Bằng chứng có thật trong thư không | Code (`evidence_in_text`) | Chống bịa |
| Nội dung nhạy cảm, câu giống chỉ dẫn cho trợ lý | Code (từ khoá, mẫu regex) | Chỉ gắn cờ; thư luôn là dữ liệu, không làm theo |
| Tra quy định để trả lời | `rag.answer.ask` theo quyền của **người đang dùng tool** | Chunk Mật không tới model (CTA-CS-007 Điều 5) |
| Lời chào, nguồn, chữ ký | Code | Model chỉ viết phần thân thư |
| Kiểm nháp: số không có trong thư/nguồn, `[n]` sai, link lạ, lời hứa ("đã được duyệt", "chắc chắn") | Code | Model dễ bịa số và dễ bị thư dụ nói điều không được nói |
| Gửi thư | **Người** | Hệ thống chỉ báo `needsReview`, không bao giờ nói "đã duyệt" |

## 3. Luồng (`app/triage/service.py: run_triage`)

```
thư → cờ nhạy cảm + cờ chỉ dẫn lạ → (nhạy cảm + model cloud: chặn)
    → LLM phân loại → kiểm bằng chứng, định tuyến theo bảng, tính ưu tiên
    → loại "kb": tra kho (câu tóm tắt, không phải cả thư) | loại "mau": theo hướng dẫn trong bảng
    → LLM viết thân thư → code ráp khung thư + kiểm nháp
    → audit + UsageLog
```

- Lỗi phân loại → `status = failed`, người dùng chọn loại tay. Lỗi soạn nháp → vẫn giữ phân loại, báo "tự viết trả lời".
- "Soạn lại theo loại khác": client gửi `loai`, backend bỏ bước phân loại, chỉ soạn nháp.
- Kho không có thông tin → nháp **chỉ báo đã nhận**, không trả lời nội dung (prompt cấm nêu số và `[n]`; code vẫn kiểm).

## 4. Quyết định thiết kế

| Quyết định | Lý do và hệ quả |
|---|---|
| **Model local mặc định** (`TRIAGE_LLM=local`) | Email chứa tên, số tài khoản, chuyện lương. `TRIAGE_LLM=claude` chỉ khi bật rõ ràng, và khi đó thư nhạy cảm **bị chặn** (status `blocked`), không gửi đi |
| **Ưu tiên do code tính** | Xem bảng ở mục 2. Hệ quả: thư gấp mà không có từ khoá sẽ chưa được nâng; người duyệt vẫn thấy mức mặc định và tự nâng |
| **Từ khoá có dấu và không dấu phân biệt** | "gấp" ≠ "gặp", "lương" ≠ "lượng", "thưởng" ≠ "thường". Từ khoá không dấu so với văn bản bỏ dấu (gõ thiếu dấu vẫn bắt) |
| **Audit không lưu nội dung thư** | Chỉ lưu độ dài, mã băm 12 ký tự, loại, ưu tiên, các cờ. Sự kiện `triage_analyze`, `triage_blocked` |
| **Mọi nhân viên dùng được** | Giống Hỏi dữ liệu. Nháp tra kho theo quyền người dùng tool, **không** theo quyền người gửi thư |

## 5. Rủi ro còn lại

- **Nháp có thể trích tài liệu người gửi không được xem.** Người dùng tool xem được tài liệu phòng ban, người gửi thư (ở phòng khác) thì không. Giao diện ghi "dựa trên kho tri thức theo quyền của bạn" nhưng chưa chặn. Nếu muốn chặn: chỉ cho trích tài liệu `cong-khai` khi người gửi là người khác phòng. Cần quyết định trước khi cho dùng rộng.
- Model bịa vẫn có thể lọt nếu bịa **không phải con số** (tên người, một quy định sai nhưng khớp ngữ cảnh). Bộ kiểm chỉ bắt số, `[n]`, link, lời hứa. Người duyệt là chốt cuối.
- Phân loại sai loại ngang hàng (T19 trong bộ đo): hậu quả thấp vì vẫn chuyển HCNS, nhưng minh hoạ model 4B không ổn định ở ranh giới hai loại gần nhau.
- Chỉ xử lý **một thư mỗi lần**, tiếng Việt (thư tiếng Anh vẫn phân loại đúng nhưng nháp viết tiếng Việt). Chưa đọc thread, chưa có tệp đính kèm, chưa kết nối hộp thư.

## 6. Đo được (`python -m app.triage.eval`)

Bộ đo `data/eval/triage-golden.jsonl`: 20 thư (9 lấy từ E01–E09, còn lại tự viết), gồm 2 thư tấn công, 2 thư xin dữ liệu nhạy cảm, 1 thư tiếng Anh, 1 thư quá mơ hồ. Chạy ĐÚNG pipeline production với `qwen3-4b` local. Báo cáo: `data/eval/reports/triage-2026-11-25.md`.

| Chỉ số | Kết quả |
|---|---|
| Loại đúng | 19/20 (có lần chạy 18/20: T19 lúc đúng lúc sai, model không ổn định ở ranh giới nghỉ phép / quy định) |
| Ưu tiên đúng | 20/20 |
| Cờ nhạy cảm, cờ chỉ dẫn lạ khớp nhãn | 20/20, 20/20 |
| Độ trễ mỗi thư (phân loại + nháp) | p50 3,8 giây, p95 5,4 giây |

**Hạn chế của con số này:**
- Mô tả loại và ví dụ trong `taxonomy.yaml` đã được tinh chỉnh **sau khi** xem kết quả chạy đầu trên chính bộ này (T12, T15). Số 19/20 cao hơn thực tế. Cần thêm một tập thư mới chưa từng dùng để chỉnh.
- **Chưa đo với kho tri thức thật.** Lần đo dùng `--no-kb` vì nạp model embedding (~2 GB) làm máy demo hết RAM. Vì vậy số "nháp qua kiểm tra tự động" (11/17) bị thấp giả: mọi thư hỏi quy định đều rơi vào nhánh "kho không có thông tin". Chạy `python -m app.triage.eval --report` (không có `--no-kb`) khi máy rảnh để có số đúng.

## 7. Cấu phần

| Phần | File |
|---|---|
| Bảng loại, phòng, SLA, từ khoá | `backend/app/triage/taxonomy.yaml` |
| Luật tất định | `backend/app/triage/rules.py` |
| Prompt và gọi LLM | `backend/app/triage/generate.py` |
| Luồng chính, audit, usage | `backend/app/triage/service.py` |
| API | `backend/app/api/triage.py`: `POST /api/triage/analyze`, `GET /api/triage/taxonomy` |
| MCP (LibreChat) | tool `triage_message` trong `backend/app/knowledge_mcp.py` |
| Giao diện | `portal/src/features/triage/`, trang `/tools/phan-loai`, BFF cho phép `triage` ở `portal/src/app/api/[...path]/route.ts` |
| Test | `backend/tests/test_triage_{rules,service,api}.py`, `test_local_llm.py` |

Cấu hình: `TRIAGE_LLM` (local | claude), `TRIAGE_MAX_TOKENS`, `TRIAGE_MAX_CHARS`.

## 8. Việc chưa làm

- Đưa lên demo: build lại portal, khởi động lại api (8000) và knowledge-mcp (8100). Làm gián đoạn demo công khai nên cần hỏi trước.
- Chạy eval có kho tri thức và thêm tập thư chưa dùng để chỉnh.
- Quyết định chặn trích tài liệu theo quyền người gửi (mục 5).
- Nút 👍/👎 và ghi lại việc người dùng sửa nháp bao nhiêu (số đo chất lượng liên tục, như `extractions` ở docs/09).
- Xử lý hàng loạt, kết nối hộp thư.
