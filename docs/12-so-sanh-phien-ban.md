# Tool So sánh phiên bản văn bản (tool 7 của docs/09)

- Trạng thái: **code xong bước 1-4 (2026-11-25), thêm đầu vào tệp tải lên (2026-11-26)**: lõi tìm thay đổi, API, giao diện, tool MCP. Chưa commit, chưa lên demo, chưa có người chấm điểm lời giải thích (bước 5).
- Kế hoạch gốc: [docs/09 mục 5](09-ke-hoach-tools-van-ban.md). Phân quyền: ADR-001.
- Dữ liệu thử: `CTA-QC-002` (2024) → `CTA-QC-003` (2026).

## 1. Nguyên tắc

> **Code tìm thay đổi. LLM chỉ giải thích. Người đọc quyết định.**

| Việc | Ai làm |
|---|---|
| Ghép Điều, tìm chỗ khác nhau từng dòng và từng từ, bắt con số đổi, tính mức độ | **Code** (`app/compare/diff.py`), tất định, không gọi model |
| Viết lời giải thích từng thay đổi | **LLM local** (qwen3-4b), chỉ khi người dùng bấm |
| Kiểm lời giải thích | **Code**: mọi con số trong lời giải thích phải có trong chỗ thay đổi, không thì bỏ lời giải thích |
| Dùng kết quả | **Người**. Hệ thống không nói "đã duyệt" |

## 2. Luồng

1. **Đầu vào.** Hai cách: chọn hai văn bản; hoặc nêu một văn bản (mã, số hiệu, tên) kèm hai mốc ngày, hệ thống lấy bản có hiệu lực ở mỗi ngày qua chuỗi `supersedes`.
2. **Quyền.** Phải xem được **cả hai** bản (`acl_sql`). Bản không có, bị hạn chế hoặc bị cách ly: cùng một thông báo 404, không lộ ra bản đó tồn tại. Chuỗi phiên bản chỉ đi qua các bản người đó xem được.
3. **Dựng cấu trúc** (`structure.py`) từ bảng `chunks` (không cần tệp gốc): bỏ dòng tiền tố ngữ cảnh, nối lại chunk cùng Điều và loại phần gối đầu. Mỗi Điều là một đơn vị; phần không thuộc Điều nào gom thành "Phần mở đầu". Văn bản không đánh số Điều thì mỗi heading là một đơn vị.
4. **Ghép cặp** (`diff.match_units`): cùng tiêu đề, rồi cùng số Điều, rồi giống nhất còn lại (tiêu đề chứa nhau + độ giống nội dung). Bắt được Điều đổi số, đổi tên, chuyển chỗ. Phân loại `them | bo | sua | di_chuyen | giu_nguyen`. Đổi chỗ phát hiện bằng dãy con tăng dài nhất.
5. **Diff** từng dòng rồi từng từ (`difflib`). Khác biệt chỉ về hình thức (in đậm, khoảng trắng, Unicode) bị bỏ qua. Con số là một từ (`30/6`, `0,5`), số thứ tự khoản (`1.`) và tham chiếu (`khoản 2`) không tính là con số quy định.
6. **Mức độ do code tính, kèm lý do** (khác bản đầu của docs/09, xem mục 5): đổi con số hoặc từ chỉ nghĩa vụ/giới hạn (`phải`, `tối đa`, `trước`...) hoặc thêm/bỏ cả Điều → **cao**; sửa từ 5 từ trở lên → trung bình; còn lại thấp. "Phần mở đầu" (số hiệu, ngày ban hành luôn đổi) không quá trung bình.
7. **Giải thích** (`explain.py`): mỗi lần một thay đổi, chỉ gửi các dòng đã đổi, dữ liệu nằm trong thẻ `<ban_cu>` / `<ban_moi>` và được dặn là dữ liệu không phải chỉ dẫn.
8. **Xuất** bảng so sánh sửa đổi `.docx` (khổ ngang, chỗ bỏ gạch đỏ, chỗ thêm in đậm xanh).

## 3. API (`app/api/compare.py`), mọi nhân viên, qua BFF `/api/compare`

| Method | Đường dẫn | Việc |
|---|---|---|
| GET | `/api/compare/documents` | Văn bản xem được và các cặp bản cũ → bản mới gợi ý theo `supersedes` |
| POST | `/api/compare` | `{leftDocId, rightDocId}` hoặc `{document, fromDate?, toDate?}`; `explain?` (mặc định `false`). Trả kết quả và `id` |
| POST | `/api/compare/files` | **multipart**: mỗi bên là tệp (`leftFile`, `rightFile`) hoặc mã văn bản trong kho (`leftDocId`, `rightDocId`), ít nhất một tệp; `classified` (mặc định `true`), `explain` |
| POST | `/api/compare/{id}/explain` | `{index}`: giải thích MỘT thay đổi, ghi vào kết quả đã lưu |
| GET | `/api/compare/{id}/export.docx` | Xuất docx |

- Kết quả lưu tạm ở bảng `compare_runs` (tự hết hạn sau `COMPARE_TTL_DAYS`, mặc định 7 ngày). **Chỉ chủ lần so sánh** xem/giải thích/xuất được, và khi đó vẫn phải còn xem được cả hai bản.
- Bảng được tạo lúc API khởi động (`compare.service.startup`, cùng cách với Thư viện prompt). **Cần khởi động lại API** sau khi cập nhật.
- Giải thích tách riêng thay vì làm trong lần so sánh đầu: phần tìm thay đổi trả ngay (dưới 1 giây), model local mất 2-4 giây mỗi thay đổi nên giao diện cho bấm từng mục hoặc "Giải thích tất cả".

### 3b. Tệp tải lên

- **Đọc và từ chối:** `docio.read` rồi `parse_blocks`. Tệp bị từ chối với thông báo rõ khi so sánh sẽ cho kết quả sai lặng lẽ: có **theo dõi thay đổi** (hướng dẫn chấp nhận/từ chối hết rồi lưu lại), `.doc`/RTF/odt/macro/đặt mật khẩu/zip bất thường, **PDF scan** (hướng dẫn OCR trước), tệp không có chữ nào. Các thứ chỉ cảnh báo (hộp văn bản, công thức, trường, số thứ tự tự động của Word, mất bố cục PDF...) đi vào `reviewReasons` và nói rõ bên nào.
- **Độ mật:** hệ thống không tự biết nhãn Mật của tệp ngoài kho. Người dùng khai bằng ô "Tệp tải lên thuộc diện Mật", **mặc định là có** (an toàn). Tệp coi là Mật + `COMPARE_LLM=claude` thì không có lời giải thích (giống văn bản Mật trong kho); với model local mặc định thì không khác gì. Một cờ áp cho mọi tệp tải lên của lần so sánh đó.
- **Quyền:** bên trong kho vẫn phải xem được (cùng 404 như trước) và được kiểm **trước** khi đọc tệp. Tệp upload không có quyền theo phòng ban: chỉ chủ lần so sánh xem được kết quả.
- **Lưu gì:** tệp gốc **không lưu**. Kết quả (gồm trích đoạn nội dung tệp và **tên tệp**, để hiện lại và đặt tên bảng so sánh) lưu tạm ở `compare_runs` như mọi lần so sánh, tự hết hạn sau `COMPARE_TTL_DAYS`. Tên tệp được làm sạch (bỏ đường dẫn, ký tự điều khiển, tối đa 120 ký tự). Bên là tệp có `docId = "@upload"`.
- **Audit** (`compare_run`): thêm `uploads.{left,right}` gồm số byte, đuôi tệp và mã băm SHA-256 12 ký tự; **không có tên tệp hay nội dung**.
- **Giới hạn:** dung lượng theo `OCR_MAX_MB` (20 MB), kiểm khi đọc từng khối nên vượt là dừng ngay (413) chứ không nạp cả tệp; các giới hạn zip/khối của `docio`. Chưa có hạn mức số lần tải lên mỗi người.
- **Đường chat (MCP) không nhận tệp** và vẫn chặn văn bản Mật.

## 4. Tích hợp agent

Tool MCP `compare_versions(document, from_date?, to_date?)` trong `knowledge_mcp.py`. Hỏi "quy chế nghỉ phép 2026 khác 2024 chỗ nào" trong LibreChat sẽ trả danh sách Điều sửa/thêm/bỏ kèm câu cũ và câu mới.

- **Không gọi model nào bên trong tool**: model chat tự diễn đạt từ phần code đã tìm, tool dặn phải giữ nguyên con số.
- **Văn bản Mật bị chặn** ở đường này (kết quả đi tới model chat, có thể là cloud). Chỉ so sánh được ở portal. Cùng tinh thần `ask_knowledge` giữ chunk Mật lại.
- Nhiều văn bản khớp tên (khác chuỗi phiên bản): tool trả danh sách mã để hỏi lại người dùng.
- Sau khi cập nhật: khởi động lại `knowledge-mcp`, rồi làm mới danh sách tool của agent trong LibreChat.

## 5. Khác với kế hoạch docs/09 (và lý do)

| docs/09 | Đã làm | Lý do |
|---|---|---|
| LLM trả `muc_do` | Code tính mức độ, model không đóng góp | Cùng bài học với tool Phân loại (docs/11): model 4B chấm theo văn phong chứ không theo hệ quả. Mức độ từ chỗ đã đổi thì kiểm được, test được |
| Ghép Điều bằng embedding | Ghép bằng tiêu đề + độ giống cặp từ (Dice) | Đủ cho cặp thật và bộ biến thể, không tải model embedding, tất định. Điều viết lại hoàn toàn mà đổi cả tiêu đề sẽ bị báo "bỏ" + "thêm" |
| Đầu vào (b) upload hai file | **Đã làm** (2026-11-26) | `POST /api/compare/files` + tab "Tải tệp lên": mỗi bên là tệp (.docx, .md, .txt, PDF có lớp chữ) hoặc văn bản trong kho. Đọc bằng `docio` ([ADR-007](adr/ADR-007-docio-doc-ghi-van-ban.md)), cùng `Unit` với văn bản trong kho nên so QC-002 → QC-003 ra cùng kết quả dù từ kho hay từ docx. Xem mục 3b |
| Giải thích trong lần so sánh đầu | Giải thích theo yêu cầu (có `explain: true` cho lần gọi một lượt) | Xem mục 3 |
| `GET /api/compare/{id}/export.docx` | Giống | |

## 6. Đo chất lượng

- **Bộ biến thể tự tạo** (`tests/test_compare_diff.py`): lấy QC-003, cài sẵn 10 thay đổi (đổi 5 con số/thời hạn, xoá một khoản, xoá một Điều, thêm một Điều, đổi tên Điều, đổi chỗ hai Điều, đổi định dạng và khoảng trắng). Kết quả: **precision 100%, recall 100%**; thay đổi chỉ về định dạng không bị báo.
  - Giới hạn thật: bộ này do chính người viết code tạo, chưa phải thay đổi do người khác nghĩ ra.
  - Hai Điều đổi chỗ cho nhau chỉ báo MỘT trong hai là đã đổi chỗ (thứ tự tương đối chỉ có hai trạng thái).
- **Cặp thật QC-002 → QC-003**: ghép đúng cả 6 Điều cũ (Điều 2→3, 3→4 đổi cả tên, 4→5 đổi cả tên, 5→6, 6→8, 1→1), 4 Điều thêm (2, 7, 9, 10), 0 bỏ. Bắt đúng `12 → 14 ngày`, `03 → 05 ngày`, `31/3 → 30/6`, `15 → 30 ngày`. **Chưa có danh sách chuẩn do người lập** nên chưa đo được trên cặp này ngoài việc kiểm tay.
- **Model thật (qwen3-4b local)** trên 11 thay đổi của cặp thật: 2-4 giây mỗi thay đổi, 11/11 qua bước kiểm số sau khi sửa. Trước khi sửa, bước kiểm số báo sai 2/11 vì chưa tính số Điều cũ (model nhắc "Điều 5 → Điều 6" là đúng); đã sửa và có test.
  - Lời giải thích của model 4B **tóm tắt chứ không đầy đủ**: ví dụ Điều 6 chỉ nói "đổi số", bỏ sót khoản nghỉ sinh nhật mới. Bảng đối chiếu nguyên văn ngay bên dưới là nguồn đáng tin; lời giải thích chỉ là gợi ý đọc nhanh.
  - **Chưa chấm điểm người** cho văn phong và độ đầy đủ lời giải thích (chỉ số còn lại của docs/09).

## 7. Giới hạn đã biết

- Kết quả với văn bản trong kho phụ thuộc cách chia chunk lúc nạp; với tệp tải lên phụ thuộc `docio` (docx do Word/WPS/Google Docs xuất **chưa được thử**, chỉ mới thử docx dựng từ văn bản của kho). Văn bản không có heading Điều so theo từng mục, kém chắc chắn hơn: giao diện có cảnh báo. Tệp có số thứ tự tự động của Word ("Điều 1." do danh sách sinh ra) có thể không tách được Điều nào.
- Cặp số cũ/mới trong "Con số đổi" ghép theo thứ tự xuất hiện trong dòng; khi một khoản bị viết lại nhiều có thể ghép lệch. Nguyên văn tô màu bên dưới luôn đúng.
- So sánh hai văn bản không liên quan: nếu dưới 30% Điều ghép được, có cảnh báo "có thể không phải hai phiên bản".
- Văn bản Mật + model cloud (khi `COMPARE_LLM=claude`): vẫn so sánh được, **không có** lời giải thích.

## 8. Tệp

```
backend/app/compare/structure.py   chunk -> Điều (không DB, không LLM)
backend/app/compare/diff.py        ghép cặp, diff, con số, mức độ (không DB, không LLM)
backend/app/compare/explain.py     prompt, model, kiểm số
backend/app/compare/service.py     quyền, chuỗi phiên bản, tệp tải lên, lưu tạm, audit, UsageLog
backend/app/compare/export.py      docx
backend/app/api/compare.py         router (JSON và multipart /files)
backend/app/knowledge_mcp.py       tool compare_versions
portal/src/features/compare/       trang /tools/so-sanh (mock.ts khi chưa bật backend)
```

Audit: `compare_run`, `compare_explain`, `compare_export`; chỉ lưu mã văn bản, số lượng thay đổi và cờ, **không lưu nội dung**. UsageLog `purpose="compare"`.

Test: `test_compare_diff.py` (thuần, gồm bộ đo), `test_compare_explain.py`, `test_compare_api.py` (Postgres thật, rollback), `test_compare_upload.py` (tệp tải lên, 17 ca), `test_mcp_compare.py`.
