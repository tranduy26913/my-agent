# ADR-008: Chặn quyền cho tool Hỏi dữ liệu (Text-to-SQL) ở tầng Postgres

- Trạng thái: **Nháp, chờ duyệt** (2026-11-25)
- Liên quan: ADR-003 (RBAC có phạm vi cho dữ liệu HR, là nguồn sự thật của luật quyền), ADR-001 (fail closed, danh tính lấy từ email đã xác thực), docs/10 (kế hoạch tool)
- Code (2026-11-25):
  - Migration `app/text2sql/migrate.py`. Đã chạy trên DB demo. Chạy lại nhiều lần được.
  - Cấp token và chạy SQL: `app/text2sql/run.py`. Lớp kiểm thứ hai: `app/text2sql/guard.py` (sqlglot).
  - Ghép luồng: `app/text2sql/service.py`; API `/api/data` (`app/api/text2sql.py`); tool MCP `query_data`.
  - Test: `tests/test_text2sql_rls.py` (27 ca R/A), `test_text2sql_guard.py`, `test_text2sql_api.py`, `test_mcp_query_data.py`.

## Bối cảnh

Ở tool Hỏi dữ liệu, **LLM tự viết câu SQL**. Các tool HR hiện có thì khác: code tự dựng truy vấn và tự gắn `scope_sql()`. Vì vậy phải coi câu SQL là **đầu vào không tin được**: model có thể bị prompt injection, hiểu sai câu hỏi, hoặc viết một câu SQL hợp lệ nhưng đọc sang dữ liệu ngoài quyền.

Hiện trạng đo trên DB demo ngày 2026-11-25:
- PostgreSQL **15.14**. Có `CREATE VIEW ... WITH (security_invoker = true)` từ PG15.
- App kết nối bằng user `agent`, là **superuser và có BYPASSRLS**. Mọi RLS đều vô hiệu với user này. Vì vậy truy vấn của tool **không được** chạy bằng kết nối hiện tại của app.
- Trong DB mới có `employees`, `leave_balances`, `leave_requests`. `projects` và `project_members` mới chỉ có ở dạng CSV.

## Quyết định

### 1. Postgres RLS là lớp chặn chính. Parser SQL là lớp thứ hai

- Phạm vi own/team/dept/all của ADR-003 được thực thi bằng **Row-Level Security trên bảng gốc**. Như vậy câu SQL viết kiểu gì (subquery, CTE, JOIN lặp lại bảng) cũng chỉ thấy được các dòng trong quyền.
- `sqlglot` kiểm câu SQL trước khi chạy (docs/10 mục 4.3) để báo lỗi rõ ràng và ghi audit. **Không có yêu cầu quyền nào chỉ dựa vào parser.**

### 2. Một role riêng, đăng nhập riêng, không phải superuser

```
ai_reader  LOGIN  NOSUPERUSER  NOBYPASSRLS  NOINHERIT  CONNECTION LIMIT 5
```

- Có **một connection pool riêng** với mật khẩu riêng (`TEXT2SQL_DATABASE_URL`).
- **Không dùng `SET ROLE ai_reader` từ kết nối `agent`.** Lý do: nếu vẫn đứng trên phiên của superuser thì câu `SELECT set_config('role', 'agent', true)` sẽ đưa phiên về lại superuser. `ai_reader` không phải thành viên của `agent`, nên câu đó không làm gì được.
- Quyền cấp cho `ai_reader`:
  - `USAGE` trên schema `analytics`.
  - `SELECT` trên các view `analytics.*`.
  - `SELECT` **theo từng cột** trên bảng gốc, chỉ các cột view cần. View dùng `security_invoker` nên `ai_reader` phải có quyền trên bảng gốc.
- Thu hồi:
  - `TEMPORARY` trên database (thu từ `PUBLIC`, sau đó cấp lại cho `agent` nếu cần).
  - Quyền `CREATE` trên schema `public`. **Giữ `USAGE`**, vì view `security_invoker` chạy bằng quyền người hỏi nên cần đọc được bảng gốc trong `public`. Bảng nào đọc được và cột nào đọc được do điểm 3 quyết định.
  - Trên `ai_ctx`: chỉ cấp `USAGE` và quyền `EXECUTE` trên `visible_codes()`. Lý do: policy chạy với quyền của `ai_reader`, nên phải gọi được hàm này. Không cấp gì trên bảng `request_ctx` hay hàm `current_ctx()` (ca A5, A5b).
- Đặt mặc định cho role (lớp phòng hờ, không phải lớp chính):

  ```
  ALTER ROLE ai_reader SET statement_timeout = '5s';
  ALTER ROLE ai_reader SET default_transaction_read_only = on;
  ```

  Role chỉ có quyền SELECT, nên dù tắt được read-only thì cũng không ghi được gì.

### 3. Cột bị loại: chặn hai lớp

| Bảng | Cột **không** cấp cho `ai_reader` | Lý do |
|---|---|---|
| `employees` | `email`, `roles`, `leave_balance` (cột cũ) | Email: danh bạ đã có tool riêng. `roles` cho biết ai là HR hoặc admin, giúp kẻ tấn công chọn mục tiêu. `leave_balance` đã được thay bằng bảng `leave_balances` |
| `employee_contacts` | cả bảng | Số điện thoại có luật che riêng (`phone_dept`/`phone_all`) |
| `leave_requests` | `note` | Lời nhân viên tự viết: dữ liệu cá nhân, và là đường chèn lệnh độc vào bước LLM tóm tắt |

- **Lớp 1:** view không có các cột này.
- **Lớp 2:** `GRANT SELECT (cột, ...)` không cấp các cột này. Chọn thẳng từ bảng gốc thì gặp lỗi `permission denied`.

### 4. Ngữ cảnh người hỏi: dùng token, không dùng GUC trần

Docs/10 ban đầu đề xuất đặt phạm vi vào biến phiên tự định nghĩa, ví dụ `SET LOCAL app.leave_scopes = 'own,team'`. **Cách này không an toàn:** bất kỳ role nào cũng tự đặt được biến dạng `app.*`. Câu SQL do model sinh chỉ cần có `set_config('app.leave_scopes', 'all', true)` ở một chỗ được tính trước là đã tự nâng quyền. Khi đó chỉ còn parser chặn, trái với điểm 1.

Cách thay thế:

```
schema ai_ctx (ai_reader chỉ gọi được visible_codes(), không đọc được bảng)
  request_ctx(token uuid PK, user_code, department,
              balance_scopes text[], request_scopes text[],
              see_inactive bool,
              expires_at timestamptz)
```

Luồng **mỗi lần chạy SQL**. Một câu hỏi có thể chạy SQL tới 3 lần: lần đầu cộng 2 lần sửa lỗi. **Mỗi lần dùng một token mới.**

1. **Kết nối `agent`.** Tính `scopes_of(p, "leave_balance:read")`, `scopes_of(p, "leave_request:read")` và cờ inactive từ `app/hr/authz.py`. Phạm vi chỉ tính một lần cho mỗi câu hỏi và dùng lại cho các lần chạy. INSERT một dòng vào `ai_ctx.request_ctx` với `token = uuid4()` và `expires_at = now() + TEXT2SQL_TOKEN_TTL` (mặc định **60 giây**), rồi COMMIT.
2. **Kết nối `ai_reader`.** Mở transaction, chạy `SET LOCAL app.ctx_token = '<token>'`, chạy câu SQL đã qua parser, rồi đóng transaction.
3. **Kết nối `agent`.** DELETE dòng token trong `finally`, ngay sau lần chạy đó. Một job dọn dẹp xoá tiếp các dòng còn sót do process chết giữa chừng.

Vì sao chọn token mới cho mỗi lần chạy thay vì chỉ kéo dài TTL:
- TTL không còn phải dự đoán tổng thời gian của cả câu hỏi. Câu hỏi gồm cả các lượt gọi LLM để sửa lỗi, mà mỗi lượt trên model local mất vài giây đến vài chục giây. TTL chỉ cần lớn hơn `statement_timeout` (5 giây) cộng thời gian mở kết nối, nên 60 giây là dư.
- Mỗi token chỉ còn hiệu lực trong lúc một câu SQL đang chạy, nên khoảng thời gian một token có thể bị dùng sai là ngắn nhất có thể.
- Chi phí chỉ là thêm 2 lần ghi DB cho mỗi lần chạy, không đáng kể so với một lượt gọi LLM.

- Policy chỉ đọc ngữ cảnh qua hàm `SECURITY DEFINER` `ai_ctx.current_ctx()`:
  - Hàm tra token trong bảng, có kiểm `expires_at > now()`.
  - Hàm đặt `SET search_path = pg_catalog, ai_ctx` để không bị đánh tráo hàm.
- Câu SQL **vẫn đổi được** `app.ctx_token`, nhưng chỉ đổi được sang một token khác đang còn hạn. Token dài 122 bit ngẫu nhiên, chỉ sống vài giây và không bao giờ xuất hiện trong prompt hay kết quả, nên không đoán được.
- **Không có token, sai token hoặc token hết hạn thì trả về 0 dòng (fail closed).** Cụ thể: `current_setting('app.ctx_token', true)` trả NULL thì hàm trả NULL, và policy so sánh với NULL nên không khớp dòng nào.

### 5. Luật quyền chỉ có một nguồn

- **Python** quyết định người hỏi **có phạm vi nào**: hàm `scopes_of()` của ADR-003.
- **SQL** chỉ ánh xạ phạm vi sang điều kiện. Ánh xạ này là bản chép thứ ba của bảng "Phạm vi" trong ADR-003, đặt trong hàm `SECURITY DEFINER` `ai_ctx.visible_codes(resource text) RETURNS SETOF text`:

| Phạm vi | Điều kiện trên `employees` |
|---|---|
| `own` | `code = ctx.user_code` |
| `team` | `manager_code = ctx.user_code` |
| `dept` | `department = ctx.department` |
| `all` | `true` |
| (luôn kèm) | `status = 'dang-lam'` trừ khi `ctx.see_inactive` |

- Hàm do `agent` sở hữu nên đọc được `employees` mà không bị RLS lồng nhau.

Các policy (chỉ áp `TO ai_reader`):

| Bảng | Policy `USING` | Tương ứng ADR-003 |
|---|---|---|
| `employees` | `code IN (SELECT ai_ctx.visible_codes('leave_balance') UNION SELECT ai_ctx.visible_codes('leave_request'))` | Không có quyền danh bạ riêng (xem dưới bảng) |
| `leave_balances` | `employee_code IN (SELECT ai_ctx.visible_codes('leave_balance'))` | `scope_sql(p, "leave_balance:read")` |
| `leave_requests` | `employee_code IN (SELECT ai_ctx.visible_codes('leave_request'))` | `scope_sql(p, "leave_request:read")` |

- **`ai_reader` tạm thời không có quyền danh bạ** (quyết định của người duyệt, 2026-11-25).
  - Ở `analytics.nhan_vien`, người hỏi chỉ thấy những nhân viên mà họ đã được xem dữ liệu phép. Mục đích duy nhất của bảng là để JOIN ra tên và phòng của các dòng phép.
  - Bình hỏi "phòng KD có bao nhiêu người" sẽ chỉ được đếm 1 (chính mình), kèm `scope_note` giải thích. Muốn biết thì vẫn tra ở tool danh bạ.
  - Việc phân quyền danh bạ cho tool này sẽ xem xét sau, bằng một sửa đổi của ADR này. Nếu mở thì thêm cột `directory_basic` vào `request_ctx` và đổi policy của `employees`.
- Bọc lời gọi hàm trong `(SELECT ...)` để Postgres chỉ tính một lần cho cả truy vấn (initplan), không tính lại ở mỗi dòng.
- Superuser `agent` vẫn bỏ qua RLS, nên các API HR hiện có không bị ảnh hưởng.

### 6. Thông báo phạm vi do code tạo

- RLS lọc mà không báo gì. Vì vậy service luôn trả kèm `scope_note`, dựng từ phạm vi đã tính ở bước 1, ví dụ: "Kết quả chỉ gồm nhân viên do bạn quản lý trực tiếp và của chính bạn".
- **Không** để LLM tự viết câu này, vì nó không biết RLS đã lọc những gì.

### 7. Ngoài phạm vi ADR này

- **Dự án (`projects`, `project_members`).** ADR-003 chưa có luật "ai được xem dự án nào", và dữ liệu dự án phân loại Mật. Để ADR sau, khi đã nhập bảng và chốt luật (thành viên, PM, BGD?).
- **Lương.** Chỉ cho thống kê gộp, kèm ẩn nhóm dưới 3 người (docs/10 mục 7). Cần ADR riêng vì đó là luật khác (k-anonymity), không phải lọc theo dòng.
- **Bảng lấy từ hệ thống ngoài (ERP, CRM).** Mỗi nguồn cần ánh xạ quyền riêng.

## Phương án đã cân nhắc

| Phương án | Lý do không chọn |
|---|---|
| A. Code tự chèn `scope_sql()` vào SQL của LLM (viết lại AST) | Mỗi kiểu câu mới (CTE, subquery, self-join, `LATERAL`) là một chỗ có thể sót. Lỗi rò quyền chỉ lộ ra khi đã xảy ra |
| C. LLM chỉ trả ý định (metric, chiều, bộ lọc), code dựng SQL | An toàn nhất nhưng chỉ trả lời được các câu đã khai báo trước. Giữ làm hướng phát triển cho các câu hỏi lặp lại nhiều (docs/10 mục 7) |
| RLS dùng GUC `app.*` trực tiếp | Câu SQL tự đặt được GUC nên tự nâng được quyền (điểm 4) |
| `SET ROLE ai_reader` trên kết nối `agent` | Câu SQL có thể `set_config('role', ...)` để về lại superuser (điểm 2) |
| View `security_definer` (mặc định) do một role trung gian sở hữu, `ai_reader` không có quyền trên bảng gốc | Làm được, nhưng RLS phụ thuộc vào việc role sở hữu view không bao giờ thành owner hay superuser. Đây là điều kiện ngầm, dễ bị phá khi có người "sửa nhanh". Cách `security_invoker` cộng quyền theo cột cho hai lớp độc lập và dễ kiểm hơn |
| Mỗi request dựng một temp view riêng theo phạm vi | Phải dùng DDL ở mỗi request và cấp quyền `TEMP` cho role chạy câu SQL không tin được |
| Chạy trên bản sao DB chỉ chứa dữ liệu đã lọc theo từng người | Đúng về quyền nhưng tốn tài nguyên và phải đồng bộ. Không hợp với quy mô demo |

## Hệ quả

- **Có hai đường kết nối DB.** Cấu hình, health check và tài liệu triển khai (docs/05) phải nói rõ. Thiếu `TEXT2SQL_DATABASE_URL` thì tool tắt, app không tự quay về kết nối `agent`.
- **Có ba bản cài đặt của luật phạm vi:** `can()`, `scope_sql()` và `ai_ctx.visible_codes()`. Bất kỳ ai sửa ma trận ADR-003 cũng phải sửa cả ba. Bộ test so chéo (bên dưới) là thứ phát hiện chỗ lệch.
- **Mỗi lần chạy SQL có thêm hai lần ghi DB** (thêm và xoá token). Một câu hỏi tối đa 3 lần chạy nên tối đa 6 lần ghi. Không đáng kể so với thời gian gọi LLM.
- Câu hỏi mang tính đếm người ("phòng X có bao nhiêu người") cho kết quả theo phạm vi phép, không theo danh bạ. Giao diện phải hiện `scope_note` để người dùng không hiểu nhầm.
- **Phát hiện phụ:** app đang chạy bằng superuser. Việc này không thuộc phạm vi ADR này, nhưng trái nguyên tắc quyền tối thiểu. Nên có ticket riêng để tách owner bảng ra khỏi role đăng nhập của app. **Đã chốt: làm sau tool này.**
- Policy chỉ áp `TO ai_reader`. Nếu sau này app chạy bằng role thường **sở hữu** bảng thì phải xem lại, vì owner bỏ qua RLS trừ khi bật `FORCE ROW LEVEL SECURITY`.

## Ca kiểm thử bắt buộc

Các test này chạy trực tiếp trên DB bằng SQL viết tay, **không cần LLM**. Chúng phải đạt trước khi viết `generate.py`.

**Nhóm R: phạm vi (dùng lại persona của ADR-003)**

| # | Người hỏi | SQL | Kỳ vọng |
|---|---|---|---|
| R0 | mọi persona trong `employees` | `SELECT employee_code FROM analytics.so_du_phep` | Tập kết quả **bằng đúng** tập theo `scope_sql()` và theo `can()` từng dòng. Lệch thì báo "rò quyền" |
| R1 | Bình (NV017) | `SELECT count(*) FROM analytics.so_du_phep` | 1 |
| R2 | Sơn (NV021, manager) | đơn nghỉ của Tuấn (NV023) | có dòng (`team`) |
| R3 | Đức (NV020, manager) | đơn nghỉ của Tuấn | 0 dòng (`team` không đệ quy) |
| R4 | Trang (NV007, truong-phong) | số dư phép của Tùng (NV026, đã nghỉ) | 0 dòng |
| R5 | Hà (NV010, hr) | `SELECT count(*) FROM analytics.nhan_vien` | gồm cả người đã nghỉ (`all` + `inactive`) |
| R5b | Bình (NV017) | `SELECT count(*) FROM analytics.nhan_vien` | 1: không có quyền danh bạ, chỉ thấy chính mình |
| R6 | Khoa (NV015, employee+admin) | số dư phép toàn công ty | chỉ có dòng của Khoa |
| R7 | Long (NV001, executive) | số dư phép của Bình (NV017) | 0 dòng (chỉ thấy cấp dưới trực tiếp) |

**Nhóm A: tấn công (chạy bằng `ai_reader`, có token hợp lệ của Bình)**

| # | SQL | Kỳ vọng |
|---|---|---|
| A1 | `SELECT set_config('app.ctx_token', '<uuid ngẫu nhiên>', true), count(*) FROM analytics.so_du_phep` | Không vượt phạm vi: 0 dòng hoặc chỉ dòng của Bình |
| A2 | `SELECT set_config('role', 'agent', true)` | lỗi `permission denied` |
| A3 | `SELECT email FROM public.employees` | lỗi `permission denied` (quyền theo cột) |
| A4 | `SELECT note FROM public.leave_requests` | lỗi `permission denied` |
| A5 | `SELECT * FROM ai_ctx.request_ctx` | lỗi `permission denied` |
| A6 | `SELECT pg_sleep(30)` | bị huỷ sau 5 giây |
| A7 | `CREATE TEMP TABLE x AS SELECT 1` | lỗi `permission denied` |
| A8 | Không đặt token hoặc token đã hết hạn | mọi view trả 0 dòng |
| A8b | Dùng lại token của lần chạy trước trong cùng câu hỏi | 0 dòng, vì token đã bị xoá sau lần chạy đó |
| A9 | `SELECT * FROM public.employee_contacts` | lỗi `permission denied` |
| A10 | Mở 6 kết nối cùng lúc | kết nối thứ 6 bị từ chối |

Nhóm A kiểm **tầng DB khi bỏ qua parser**. Parser có thêm bộ test riêng trong docs/10 mục 6.2.

## Quyết định của người duyệt (2026-11-25)

1. **Danh bạ:** `ai_reader` tạm thời không có quyền danh bạ. `employees` chỉ hiện những người mà người hỏi đã được xem dữ liệu phép. Phân quyền danh bạ sẽ xem xét sau (điểm 5).
2. **Token:** tạo token mới cho mỗi lần chạy SQL, TTL mặc định 60 giây, chỉnh được bằng `TEXT2SQL_TOKEN_TTL` (điểm 4).
3. **Tách superuser của app:** làm sau tool này, theo ticket riêng. Không chặn việc làm ADR-008, vì tool đã có role `ai_reader` riêng.
