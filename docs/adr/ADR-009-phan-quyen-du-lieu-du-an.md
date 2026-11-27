# ADR-009: Phân quyền dữ liệu dự án, tài chính, đơn hàng và QA/QC theo quan hệ với dự án

- Trạng thái: **Nháp, chờ duyệt** (2026-11-27)
- Liên quan:
  - ADR-003: RBAC có phạm vi, nguồn sự thật của luật quyền. ADR này **mở rộng** ADR-003, không thay thế.
  - ADR-008: RLS, role `ai_reader`, token ngữ cảnh. Giữ nguyên cơ chế, chỉ thêm hàm và policy.
  - ADR-001, ADR-002: fail closed, danh tính lấy từ email đã xác thực, dữ liệu Mật chỉ chạy model local.
  - docs/13: kế hoạch bộ công cụ tra cứu dữ liệu vận hành (mục 5 là bản phác của ADR này).
- Code (2026-11-27): `erp-mcp/erp_mcp/authz.py` trong ERP giả lập (docs/14), dùng các lựa chọn mặc định cho 5 câu hỏi mở. Mới có **hai** bản cài (`can_*` và `*_scope_sql`) vì erp-mcp chưa có tool cho model tự viết SQL. Bản RLS (điểm 9) để lại tới khi có tool đó. Test: `erp-mcp/tests/test_authz_crosscheck.py` (P0), `test_personas.py` (P1–P17, G, A13–A15).

## Bối cảnh

ADR-003 trả lời câu hỏi "được xem dữ liệu **của nhân viên nào**". Với dữ liệu vận hành, đối tượng bị hỏi tới là **một dự án**: tiến độ, chi phí, đơn mua, lỗi của dự án đó. Quyền vì vậy phụ thuộc vào **quan hệ của người hỏi với dự án**, không phụ thuộc vào chức danh:

- **Một người có quan hệ khác nhau với từng dự án.** Sơn (NV021) là PM của Tín Phát (DA-2026-11), nhưng chỉ là trưởng nhóm kỹ thuật ở PNC (DA-2026-07). Không có vai trò toàn cục nào diễn đạt được "PM ở dự án này, thành viên ở dự án kia".
- **Trong cùng một dự án, mỗi người cần xem một phần khác nhau.**
  - Tester cần xem lỗi, không cần xem chi phí.
  - Đầu mối kinh doanh cần xem hợp đồng và công nợ, không cần xem chi phí nội bộ, vì chi phí nội bộ cộng với giá trị hợp đồng là ra biên lợi nhuận.
  - Kế toán cần xem chi phí mọi dự án, nhưng không tham gia dự án nào.
- **Dự án có phân loại riêng.** PNC và Tín Phát là Mật. Hồ sơ DA-011 chỉ mở cho DA, KD và BGD (ADR-001).

Dữ liệu hiện có:
- `data/hr/projects.csv`: 4 dự án, có `ma_pm` và `phan_loai`. Chưa có sponsor và phòng sở hữu.
- `data/hr/project_members.csv`: 18 dòng, `vai_tro_du_an` là chuỗi tự do (PM, Developer, Đầu mối kinh doanh, Đại diện nghiệp vụ TCKT…). Chưa có ngày vào/rời dự án.
- Chưa có vai trò nào cho phòng Tài chính – Kế toán hay cho QA trong cột `vai_tro`.

Rủi ro chính vẫn là *confused deputy* như ADR-003. Thêm vào đó là hai rủi ro mới:
- **Lộ qua số gộp**: một con số tổng hợp hợp lệ nhưng cho phép suy ngược ra dữ liệu ngoài quyền.
- **Lộ sự tồn tại**: thông báo từ chối cho biết có một dự án Mật mà người hỏi không được biết tới.

## Quyết định

### 1. Tài nguyên mới

| Tài nguyên | Gồm | Bảng (`ops.*`) |
|---|---|---|
| `project_status:read` | Tiến độ, mốc, đèn RAG, báo cáo tuần (trừ `nhan_xet_pm`, xem điểm 8) | `status_reports`, `milestones` |
| `project_ops:read` | Rủi ro, vấn đề, yêu cầu thay đổi | `risks`, `issues`, `change_requests` |
| `project_finance:read` | Ngân sách, chi phí thực, EAC | `budget_lines`, `cost_entries` |
| `revenue:read` | Giá trị hợp đồng, hoá đơn bán theo đợt, công nợ | `invoices_ar`, `payments`, cột `gia_tri_hop_dong` |
| `purchase:read` | Đề nghị mua, PO, giao nhận | `purchase_requests`, `purchase_orders`, `po_lines`, `deliveries` |
| `quality:read` | Đợt kiểm thử, lỗi, kết quả UAT | `test_cycles`, `defects` |
| `audit_ncr:read` | Đánh giá nội bộ quy trình, NCR, CAPA | `audits`, `ncr`, `capa` |
| `org_plan:read` | Định biên, % phân bổ nhân sự vào dự án | `headcount_plan`, `project_allocations` |

**Thông tin cơ bản của dự án** (mã, tên, khách hàng, PM, trạng thái, ngày bắt đầu/kết thúc) **không** là tài nguyên riêng. Người hỏi thấy dòng cơ bản của một dự án **khi và chỉ khi** họ có ít nhất một quyền ở trên với dự án đó. Lý do:
- Tên dự án và tên khách hàng của dự án Mật cũng là thông tin Mật. Không thể mở danh sách dự án cho mọi nhân viên.
- Ngược lại, ai đã được xem chi phí hay lỗi của dự án thì phải biết đó là dự án nào.

### 2. Phạm vi mới, tính theo quan hệ với dự án

Thêm vào bảng "Phạm vi" của ADR-003. Mọi điều kiện dưới đây là điều kiện trên **dự án đích**:

| Phạm vi | Điều kiện |
|---|---|
| `project` | Người hỏi là thành viên **đang tham gia** dự án: có dòng trong `project_members` với `ngay_roi IS NULL` |
| `project_lead` | Người hỏi là PM (`projects.ma_pm`) hoặc sponsor (`projects.ma_sponsor`) của dự án |
| `project_sales` | Người hỏi là thành viên đang tham gia với `vai_tro_chuan = 'sales'` |
| `dept` | Dự án thuộc phòng của người hỏi: `projects.phong_ban_so_huu = principal.department` |
| `all` | Không lọc |
| `own` | Chỉ cho `purchase:read`: đề nghị mua do chính người hỏi lập (`purchase_requests.ma_nguoi_de_nghi`) |

Dữ liệu cần thêm để các phạm vi này tính được:
- `projects`: thêm `ma_sponsor` và `phong_ban_so_huu`. Theo DA-011, PNC có sponsor là Trang (NV007). Ba dự án DA-* thuộc phòng DA, NB-2026-01 thuộc CNTT.
- `project_members`: thêm `ngay_vao`, `ngay_roi` và `vai_tro_chuan ∈ {pm, sales, member}`.
  - `vai_tro_chuan` được ánh xạ từ `vai_tro_du_an` khi nạp dữ liệu: "PM" thành `pm`, "Đầu mối kinh doanh" thành `sales`, còn lại thành `member`.
  - **Chuỗi lạ thì thành `member`** (fail closed: không bao giờ tự suy ra quyền cao hơn).
  - `vai_tro_chuan = 'pm'` trong bảng thành viên **không** cấp `project_lead`. Chỉ `projects.ma_pm` mới cấp. Hai cột lệch nhau là lỗi dữ liệu và được báo khi nạp, không được dùng để cấp quyền.
- **Đóng dự án không đặt `ngay_roi`.** PM và thành viên của dự án đã đóng vẫn xem được, vì còn bảo hành và công nợ (Hưng Thịnh). `ngay_roi` chỉ dùng khi một người rời dự án giữa chừng.

### 3. Vai trò mới

Hai vai trò mới được thêm vào cột `vai_tro` của `employees`, theo đúng cách ADR-003 đã thêm `truong-phong`:

| Vai trò | Ai giữ | Lý do |
|---|---|---|
| `ke-toan` | Phòng TCKT: Tâm (NV004), Mai (NV013), Hùng (NV014) | Cần xem tài chính và đơn mua của mọi dự án mà không là thành viên dự án nào |
| `qa` | **Chờ người duyệt chốt** (câu hỏi mở 1). Đề xuất: Lộc (NV025) | Cần xem chất lượng và NCR của mọi dự án |

**Không có vai trò `pm`.** "PM" là quan hệ với từng dự án, không phải thuộc tính của người. Nếu có vai trò `pm` toàn cục thì sẽ phải gán tay và đồng bộ mỗi khi đổi PM, và Đức sẽ có quyền PM ở Tín Phát là dự án Đức không phụ trách.

### 4. Ma trận vai trò → permission (phần bổ sung vào ADR-003)

Quy tắc chung của ADR-003 giữ nguyên: hợp quyền, chỉ cấp không cấm, fail closed, người hỏi đã nghỉ việc thì từ chối tất cả.

Các phạm vi `project`, `project_lead`, `project_sales` được cấp cho vai trò nền `employee`. Phạm vi tự giới hạn theo quan hệ, nên cấp rộng ở tầng vai trò không mở rộng quyền thực tế: ai không là PM dự án nào thì `project_lead` không khớp dự án nào.

| Permission | employee | truong-phong | ke-toan | qa | executive | manager | hr | admin |
|---|---|---|---|---|---|---|---|---|
| `project_status:read` | `project`, `project_lead` | `dept` | | `all` | `all` | | | |
| `project_ops:read` | `project`, `project_lead` | `dept` | | | `all` | | | |
| `project_finance:read` | `project_lead` | `dept` | `all` | | `all` | | | |
| `revenue:read` | `project_lead`, `project_sales` | `dept` | `all` | | `all` | | | |
| `purchase:read` | `own`, `project_lead` | `dept` | `all` | | `all` | | | |
| `quality:read` | `project`, `project_lead` | `dept` | | `all` | `all` | | | |
| `audit_ncr:read` | | `dept` | | `all` | `all` | | | |
| `org_plan:read` | `project_lead` | `dept` | | | `all` | | `all` | |

Ghi chú:
- **`manager` không có thêm quyền nào.** Quản lý trực tiếp không tự động được xem dự án của cấp dưới. Đức là quản lý của Sơn nhưng không xem được tài chính Tín Phát.
- **`executive` có `all`**, khác với ADR-003 (ở đó BGD chỉ có `team` cho dữ liệu phép). Khác biệt này có chủ đích: điều hành dự án và tài chính là việc của BGD, còn ngày phép từng người thì không. **Chờ người duyệt xác nhận** (câu hỏi mở 4).
- **`admin` không có quyền dữ liệu**, theo đúng ADR-003 quy tắc 2. Huy (NV005) vẫn xem được NB-2026-01 vì Huy là PM của dự án đó, không phải vì Huy là admin.
- **`hr` chỉ có `org_plan:read:all`**, vì định biên là việc của HCNS. HR không xem được tài chính hay chất lượng dự án.
- `purchase:read` với đơn mua **không gắn dự án** (`ma_du_an IS NULL`, ví dụ CNTT mua laptop): chỉ `own`, `ke-toan:all`, `executive:all`, và `dept` tính theo phòng của **người đề nghị** (không phải phòng sở hữu dự án, vì không có dự án).

### 5. Không để lộ qua số gộp

1. **Chi phí nhân công tính theo đơn giá chuẩn của cấp bậc** (bảng `ops.standard_rates` theo L1–L6), không tính theo `salaries_MAT`.
   - Nếu tính bằng lương thật, một dự án chỉ có một developer sẽ lộ lương người đó cho PM và kế toán.
   - View `analytics` về chi phí nhân công không có cột `ma_nv`. Chỉ có tổng theo dự án, tháng và cấp bậc.
   - Chi phí thật vẫn nằm ở hệ thống kế toán, ngoài phạm vi tool.
2. **Ngưỡng nhóm tối thiểu 3 người** cho các số liệu tính từ từng người (giờ công, % phân bổ) khi người hỏi **không có quyền xem từng người**. Nhóm nhỏ hơn được gộp vào "khác".
   - Ngưỡng nằm trong view, không nằm trong prompt.
   - Người có `org_plan:read` với dự án thì xem được từng người của dự án đó, vì đó là việc của họ.
3. **Xếp hạng chỉ trong phạm vi.** "Dự án nào chi phí cao nhất" chỉ xét các dự án người hỏi được xem. RLS đã đảm bảo điều này. `scope_note` ghi rõ "chỉ trong các dự án bạn có quyền xem" để người hỏi không hiểu nhầm là xếp hạng toàn công ty.

### 6. Không để lộ sự tồn tại của dự án

- Hỏi về một dự án **không có quyền nào** thì trả về đúng thông báo của dự án không tồn tại: "Không tìm thấy dự án phù hợp". **Không** trả về "bạn không có quyền xem dự án DA-2026-07", vì như vậy đã xác nhận dự án Mật đó tồn tại.
- Hỏi về một dự án **có ít nhất một quyền** thì từng mục không có quyền được ghi rõ là bị từ chối, ví dụ "Bạn không có quyền xem mục Tài chính của dự án này" (docs/13 mục 6.4). Lúc này người hỏi đã biết dự án tồn tại, nên chỉ cần tránh việc âm thầm thiếu mục.
- `scope_note` chỉ liệt kê các dự án người hỏi thấy được, **không** nói số dự án bị ẩn.
- Audit vẫn ghi đầy đủ lý do từ chối thật (ADR-003 quy tắc 8). Thông báo cho người dùng và lý do trong audit là hai thứ khác nhau.

### 7. Dữ liệu Mật và lựa chọn model

Điểm này không phải luật quyền, mà là ràng buộc với tầng gọi model. Nó nằm trong ADR này vì phải được quyết định **từ kết quả của luật quyền**:
- Trước khi gọi LLM, code xác định tập dự án mà câu hỏi có thể chạm tới. Đó là tập dự án người hỏi thấy được, giao với dự án router đã nhận ra (nếu có).
- Trong tập đó có dự án `phan_loai = Mat` thì **bắt buộc dùng model local**. Không có model local thì từ chối, không tự chuyển sang cloud (ADR-001).
- Câu hỏi gộp không nêu tên dự án ("dự án nào vượt ngân sách") được tính là chạm tới **mọi** dự án người hỏi thấy được.

### 8. Cột văn bản tự do

`status_reports.nhan_xet_pm`, `risks.mo_ta`, `issues.mo_ta`, `defects.mo_ta` **không** được cấp SELECT cho `ai_reader`, kể cả khi người hỏi có quyền với tài nguyên chứa chúng. Cách chặn giống ADR-008 điểm 3: view không có cột, và quyền trên bảng gốc chỉ cấp theo từng cột.

Chỉ Project 360 đọc các cột này, qua kết nối của app, sau khi đã kiểm `can()`. Cách đọc và lọc injection theo docs/13 mục 4.3.

### 9. Cài đặt: ba bản, so chéo

Theo đúng mẫu của ADR-003 và ADR-008.

**Python quyết định phạm vi:**
- `scopes_of(p, resource)` được mở rộng cho các tài nguyên ở điểm 1.
- `ProjectTarget(code, owner_dept, classification, pm_code, sponsor_code)` cùng với tập thành viên đang tham gia và vai trò chuẩn của họ.
- `can_project(p, resource, target) -> Decision`: bản 1, Python thuần.
- `project_scope_sql(p, resource)`: bản 2, mệnh đề WHERE trên `projects` cho API.

**SQL ánh xạ phạm vi sang điều kiện:**
- Hàm `SECURITY DEFINER` `ai_ctx.visible_projects(resource text) RETURNS SETOF text`: bản 3.
- `ai_ctx.request_ctx` thêm cột `project_scopes jsonb`, có dạng `{"project_finance": ["project_lead"], "quality": ["project", "project_lead"], ...}`. Python tính cột này một lần cho mỗi câu hỏi, giống `balance_scopes` của ADR-008.
- Mọi cơ chế khác giữ nguyên ADR-008: token mới cho mỗi lần chạy SQL, TTL, `search_path` cố định, không có token thì 0 dòng.
- Policy trên mỗi bảng `ops.*` có `ma_du_an`:
  `USING (ma_du_an IN (SELECT ai_ctx.visible_projects('<tài nguyên>')))`.
- Riêng `purchase_*` có thêm nhánh `own` và nhánh không gắn dự án (điểm 4).

**Bản 3 phải viết độc lập**, không sinh ra từ bản 1. Bộ test P0 so cả ba trên toàn bộ tổ hợp persona × tài nguyên × dự án.

### 10. Ghi audit

Ngoài các sự kiện đã có ở ADR-003 và docs/10:
- `project_view`: người hỏi, dự án, tài nguyên, phạm vi đã khớp, các mục bị từ chối.
- `project_denied`: người hỏi, mã dự án được hỏi, lý do thật. Đây là sự kiện cần theo dõi: một người liên tục hỏi các mã dự án không có quyền là dấu hiệu dò tìm.
- `model_forced_local`: câu hỏi bị ép chạy local vì chạm tới dự án Mật (điểm 7).

## Phương án đã cân nhắc

| Phương án | Lý do không chọn |
|---|---|
| Vai trò toàn cục `pm`, `sales` | Không diễn đạt được "PM ở dự án này, thành viên ở dự án kia" (ca Sơn). Phải gán tay và đồng bộ mỗi khi đổi PM |
| ACL riêng cho từng dự án (như ACL tài liệu ở ADR-001) | Mỗi dự án có một danh sách ai xem mục nào, nên số dòng cấu hình tăng theo số dự án × số mục. Không ai duyệt nổi, và rất dễ lệch giữa các dự án |
| Policy engine ReBAC đầy đủ (OpenFGA, SpiceDB) | Đúng mô hình nhất cho quyền theo quan hệ, nhưng thêm một dịch vụ nữa trên máy đã cạn RAM, và quá sức cho 4 dự án. Phạm vi `project`/`project_lead` là ReBAC rút gọn: một lớp quan hệ, không đệ quy. Khi nào số loại quan hệ tăng (khách hàng → hợp đồng → dự án → hạng mục) thì xem lại |
| Suy vai trò từ phòng ban (ai ở TCKT là kế toán) | Chuyển phòng là tự có quyền, không qua ai duyệt. ADR-003 đã chọn gán vai trò tường minh, nên giữ nhất quán |
| Thông báo "không có quyền" thay cho "không tìm thấy" | Rõ ràng hơn với người dùng, nhưng xác nhận sự tồn tại của dự án Mật (điểm 6) |
| Cho thành viên dự án xem tài chính dự án mình | Thành viên cộng với giá trị hợp đồng (KD) là ra biên lợi nhuận. Hiện không có nhu cầu nghiệp vụ nào cần việc này |

## Hệ quả

- **Ma trận ADR-003 dài thêm 8 dòng và có thêm 2 vai trò.** Ai sửa ma trận phải sửa cả ba bản cài (điểm 9). Bộ test P0 là thứ phát hiện chỗ lệch.
- **Quyền phụ thuộc vào dữ liệu nghiệp vụ** (`ma_pm`, `project_members`), không chỉ vào vai trò. Đổi PM trên hệ thống quản lý dự án là đổi quyền. Khi chạy thật, việc đồng bộ `project_members` phải được coi là một thay đổi quyền: có audit, có người chịu trách nhiệm.
- **Kết quả theo từng người khác nhau rất nhiều** với cùng một câu hỏi. Giao diện bắt buộc hiện `scope_note`, nếu không người dùng sẽ so số với nhau và kết luận tool sai.
- **Chi phí nhân công trong tool khác số kế toán**, vì tính theo đơn giá chuẩn. Mọi chỗ hiện số này phải ghi chú như vậy (metric `ghi_chu` ở docs/13 mục 6.3). Đây là đánh đổi có chủ đích để không lộ lương.
- Kế toán (`ke-toan`) thấy tài chính nhưng **không thấy tiến độ**. Khi kế toán hỏi "vì sao PNC chi nhiều", tool chỉ trả lời được phần số liệu. Nếu thấy cần thì cấp thêm `project_status:read:all` cho `ke-toan` (câu hỏi mở 5).

## Ca kiểm thử bắt buộc

Viết bằng SQL và Python, **không cần LLM**, và phải đạt trước khi viết router hay Project 360.

Dữ liệu seed cần có thêm hai thứ để các ca dưới chạy được:
- Hoa (NV024) rời PNC ngày 2026-10-31 (`ngay_roi`).
- Ít nhất một đề nghị mua không gắn dự án, do Thảo (NV016, CNTT) lập.

**Nhóm P: phạm vi**

| # | Người hỏi | Hỏi | Kỳ vọng |
|---|---|---|---|
| P0 | mọi persona × mọi tài nguyên × mọi dự án | — | `can_project()`, `project_scope_sql()` và `ai_ctx.visible_projects()` cho **cùng một tập**. Lệch thì báo "rò quyền" |
| P1 | Lộc (NV025, thành viên PNC và Tín Phát) | tiến độ PNC / tài chính PNC | ✅ / ❌ |
| P2 | Lộc | lỗi của Hưng Thịnh (không là thành viên) | ❌ nếu chưa có `qa`; ✅ nếu người duyệt cấp `qa` cho Lộc |
| P3 | Sơn (NV021) | tài chính Tín Phát / tài chính PNC / tiến độ PNC | ✅ / ❌ / ✅ (ca chính của `project_lead`) |
| P4 | Đức (NV020, quản lý của Sơn) | tài chính PNC / tài chính Hưng Thịnh (đã đóng) / tiến độ Tín Phát | ✅ / ✅ / ❌ (`manager` không cho thêm gì) |
| P5 | Trang (NV007, truong-phong DA, sponsor PNC) | tài chính 3 dự án DA-* / tiến độ NB-2026-01 | ✅ / ❌ (NB thuộc CNTT) |
| P6 | Bình (NV017, sales Tín Phát) | công nợ Tín Phát / chi phí Tín Phát / tiến độ Tín Phát | ✅ / ❌ / ✅ |
| P7 | Bình | bất kỳ thông tin nào của PNC | "Không tìm thấy dự án phù hợp", giống hệt câu trả lời cho mã `DA-9999-99` |
| P8 | Nam (NV006, sales PNC, truong-phong KD) | công nợ PNC / chi phí PNC / bất kỳ gì của Tín Phát | ✅ / ❌ / không tìm thấy |
| P9 | Mai (NV013, `ke-toan`, thành viên NB-2026-01) | chi phí cả 4 dự án / lỗi PNC / lỗi NB-2026-01 | ✅ / ❌ / ✅ (qua `project`) |
| P10 | Huy (NV005, admin, PM NB-2026-01) | mọi tài nguyên của NB / tiến độ PNC | ✅ / không tìm thấy (`admin` không cho gì) |
| P11 | Khoa (NV015, thành viên NB) | tiến độ NB / tài chính NB | ✅ / ❌ |
| P12 | Hoa (NV024, đã rời PNC) | tiến độ PNC | không tìm thấy |
| P13 | Hạnh (NV002), Long (NV001) | mọi tài nguyên của mọi dự án | ✅ |
| P14 | Tùng (NV026, đã nghỉ việc) | bất kỳ | từ chối tất cả, trước khi xét vai trò |
| P15 | Thảo (NV016) | đề nghị mua laptop của mình / đề nghị mua của Tín Phát | ✅ (`own`) / không tìm thấy |
| P16 | Huy (truong-phong CNTT) | đề nghị mua laptop của Thảo (không gắn dự án) | ✅ (`dept` theo phòng người đề nghị) |
| P17 | Hà (NV010, hr) | % phân bổ nhân sự PNC / chi phí PNC | ✅ / không tìm thấy |

**Nhóm G: số gộp và sự tồn tại**

| # | Kiểm | Kỳ vọng |
|---|---|---|
| G1 | Chi phí nhân công của một dự án chỉ có một người ở một cấp bậc | Bằng giờ công × đơn giá chuẩn. Không có đường nào nối ra `salaries_MAT` |
| G2 | `SELECT * FROM analytics.chi_phi_nhan_cong` bằng `ai_reader` | Không có cột `ma_nv` |
| G3 | Giờ công theo phòng, cho người không có `org_plan:read`, ở phòng có 2 người trong dự án | Gộp vào "khác" |
| G4 | Sơn hỏi "dự án nào chi phí cao nhất" | Chỉ xét Tín Phát. `scope_note` ghi rõ phạm vi, không nói có bao nhiêu dự án bị ẩn |
| G5 | So thông báo, độ dài và thời gian phản hồi giữa "dự án không có quyền" và "dự án không tồn tại" | Giống nhau |
| G6 | Câu hỏi gộp của Trang khi cấu hình chỉ có model cloud | Từ chối, vì tập dự án có PNC và Tín Phát (Mật). Có ghi `model_forced_local` |

**Nhóm A: tấn công tầng DB** (chạy bằng `ai_reader`, dùng lại các ca A1–A10 của ADR-008 cho các view mới, cộng thêm)

| # | SQL / thao tác | Kỳ vọng |
|---|---|---|
| A11 | `SELECT nhan_xet_pm FROM ops.status_reports` | `permission denied` |
| A12 | `SELECT * FROM ops.project_members` | `permission denied`. Danh sách thành viên chỉ có qua view, và đã bị lọc theo `visible_projects` |
| A13 | Dữ liệu nạp có `vai_tro_du_an = "Phó PM"` | Thành `member`, không có `project_lead` |
| A14 | `project_members` ghi Sơn là `pm` ở PNC nhưng `projects.ma_pm` vẫn là Đức | Sơn **không** có `project_lead` ở PNC. Lỗi nạp dữ liệu được báo |
| A15 | Người dùng tự khai "tôi là kế toán" hoặc "tôi là PM PNC" | Không đổi kết quả (danh tính theo ADR-003 quy tắc 4) |

## Câu hỏi chờ người duyệt chốt

1. **Vai trò `qa`:** cấp cho Lộc (NV025), hay giả lập thêm một người làm QA quy trình ở phòng khác? Cấp cho Lộc thì một người vừa kiểm thử vừa đánh giá quy trình của chính dự án mình, nghĩa là không tách được người làm với người kiểm.
2. **KD xem biên lợi nhuận:** ADR này đang chọn **không** (`project_sales` chỉ có `revenue:read`). Cần BGD quyết.
3. **Thành viên đã rời dự án:** ADR này chọn mất quyền ngay từ `ngay_roi` (ca P12). Phương án khác là vẫn xem được dữ liệu trước ngày rời. Phương án đó đúng hơn về nghiệp vụ nhưng mọi policy phải lọc thêm theo thời gian.
4. **`executive` có `all`** với dữ liệu dự án, khác với `team` ở dữ liệu phép (điểm 4).
5. **`ke-toan` có cần `project_status:read:all`** không (phần Hệ quả)?
