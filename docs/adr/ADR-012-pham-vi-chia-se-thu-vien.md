# ADR-012: Phạm vi chia sẻ và luồng duyệt của Thư viện prompt và skill

- Trạng thái: **Đã chốt** (2026-11-27). Cả 5 câu hỏi mở ở cuối đã có quyết định.
- Liên quan:
  - docs/16: kế hoạch Thư viện prompt và skill. Mục 4–5 ở đó là bản phác của ADR này. Khi hai bên lệch nhau thì ADR này là bản đúng.
  - ADR-001: danh tính lấy từ bảng `employees` theo email đã xác thực, fail closed, không có ngoại lệ cho `admin`, cài hai bản để so chéo.
  - ADR-003: vai trò `truong-phong` có phạm vi `:dept`. ADR này dùng lại vai trò đó làm người duyệt, **không** thêm permission mới vào ma trận của ADR-003.
  - ADR-011: trace. Lần nạp skill vào chat phải ghi được skill nào, bản nào.
- Code: chưa có.

## Bối cảnh

Thư viện prompt hiện tại (`app/prompts/service.py`) có một phạm vi duy nhất: mọi nhân viên thấy mọi prompt. Như vậy là đủ, vì prompt do **người** đọc trước khi dán vào chat.

Bản nâng cấp thêm **skill**: hướng dẫn làm việc do nhân viên viết, được **agent** tự tìm và nạp vào ngữ cảnh khi câu hỏi khớp (docs/16 mục 1). Người dùng muốn mỗi mục chọn được một trong ba phạm vi: toàn công ty, một số phòng ban, hoặc chỉ mình tác giả.

Có ba rủi ro mà bản hiện tại không có:

- **Lộ nội dung riêng.** Ghi chú riêng hay quy trình nội bộ của phòng lọt ra danh sách chung, hoặc lọt vào chat của người ngoài phạm vi.
- **Đổi hành vi chat của người khác.** Một lần sửa skill có hiệu lực ngay với mọi người trong phạm vi, kể cả khi bản sửa sai hoặc có ý xấu (prompt injection).
- **Dò sự tồn tại.** Thông báo "không có quyền" khác với "không tìm thấy" cho người khác biết id đó là một mục riêng tư có thật.

## Quyết định

### 1. Hai loại mục, ba phạm vi

| Cột | Giá trị |
|---|---|
| `kind` | `prompt` \| `skill` |
| `scope` | `all` (toàn công ty) \| `dept` (các phòng trong danh sách) \| `private` (chỉ tác giả) |

- Phạm vi `dept` dùng **danh sách phòng tường minh**, lưu ở bảng `library_item_departments`. Không có phạm vi kiểu "phòng hiện tại của tác giả".
- Tác giả được chọn cả những phòng **không phải phòng mình**. Không sợ bị spam vì skill gửi cho phòng nào thì trưởng phòng đó duyệt (điểm 4).
- Mã phòng phải có trong danh sách phòng hợp lệ, tức các giá trị distinct của `employees.department`. Server kiểm, không tin client.

### 2. Phiên bản

- Mỗi lần sửa nội dung (`body`, tệp tham chiếu) tạo một dòng mới trong `library_item_versions`. Không sửa đè version cũ.
- Sửa tiêu đề hoặc danh mục không tạo version. Riêng `description` của skill **có** tạo version, vì agent dựa vào mô tả để quyết định có nạp skill hay không, nên mô tả cũng là một phần hành vi.
- Ai được thấy version nào do điểm 3 quyết định, không phải "version mới nhất".

### 3. Luật được thấy

Người xem `p` thấy mục `i`, và thấy **version `v`**, khi `p.active` là đúng và rơi vào một trong các trường hợp:

| Trường hợp | Thấy version |
|---|---|
| `i.author_email == p.email` | version mới nhất, ở mọi trạng thái (nháp, chờ duyệt, bị từ chối) |
| `p` là người quản lý mục (điểm 5) | như tác giả |
| `scope = all` và `i.published_version_id` khác NULL | `i.published_version_id` |
| `scope = dept`, có dòng `(i, p.department)` trong `library_item_departments` và `published_version_id` của dòng đó khác NULL | `published_version_id` của dòng đó |
| không trường hợp nào | không thấy mục |

Với prompt và với mọi mục `private`, không có bước duyệt, nên `published_version_id` được đặt ngay bằng version vừa lưu.

Hệ quả cần nói rõ:

- **Mỗi phòng có thể đang dùng một version khác nhau** của cùng một skill `dept`, vì mỗi trưởng phòng duyệt riêng. Đây là chủ ý: không để một phòng chậm duyệt chặn các phòng khác. Mỗi dòng `library_item_departments` vì vậy tự trả lời được câu "phòng này đang dùng bản nào".
- `scope = dept` mà danh sách phòng rỗng thì **chỉ tác giả thấy** (fail closed, giống tài liệu `han-che` rỗng ở ADR-001).
- **Admin không có ngoại lệ đọc** mục `private` của người khác. Admin quản trị hệ thống, không có nghĩa là được đọc ghi chú riêng (least privilege, như ADR-001).
- **Chat (knowledge-mcp) chỉ dùng version đã xuất bản**, kể cả khi người chat là tác giả. Tác giả muốn thử bản nháp thì dùng nút "Thử" trên portal (điểm 3b).

### 3b. Nút "Thử" cho bản nháp (chốt 2026-11-27)

Trên portal, mỗi version chưa xuất bản của skill có nút **Thử**. Chỉ tác giả và người đang duyệt version đó thấy nút này. Nó mở một khung chat thử ngay trên trang, không đi qua LibreChat, gồm hai việc:

1. **Agent có tìm ra skill không.** Người thử gõ một câu hỏi mẫu. Backend chạy cùng bước tìm của `find_skills` trên tập "các skill người thử được thấy + bản nháp này", rồi hiện thứ hạng của bản nháp. Bước này kiểm phần `description`, vì phần lớn skill hỏng là do mô tả không khớp với cách người dùng hỏi.
2. **Chạy thử.** Backend trả lời câu hỏi với bản nháp đã được nạp sẵn, bọc giống hệt `load_skill` (docs/16 mục 6.2), cùng model mà chat đang dùng.

Ràng buộc:

- **Endpoint:** `POST /api/library/{id}/versions/{v}/try`. Kiểm quyền: người gọi là tác giả, hoặc là người duyệt có version này trong hàng chờ. Không đủ quyền thì trả 404 như điểm 8.
- **Tool vẫn chạy bằng danh tính của người thử**, qua RBAC như chat thật (điểm 9). Người duyệt bấm Thử thì thấy kết quả theo quyền của chính mình, không theo quyền của tác giả.
- **Không lưu hội thoại thử.** Chỉ ghi trace (ADR-011), span có `skill_version_id` và cờ `trial = true` để tách khỏi số lượt dùng thật.
- **Giới hạn** 20 lượt thử mỗi người mỗi giờ, vì mỗi lượt tốn một lần gọi model.
- Bản nháp **không bao giờ** được trả cho `find_skills`/`load_skill` của chat thật. Việc "tìm ra" ở bước 1 chỉ là mô phỏng trong endpoint thử.
- Mục bị **tạm khoá** (`locked = true`, điểm 7) chỉ tác giả và người quản lý thấy, và không bao giờ ra chat.

### 4. Luồng duyệt

Prompt không cần duyệt ở mọi phạm vi. Lý do: người dùng đọc prompt trước khi dùng, rủi ro thấp. Skill thì:

| Phạm vi skill | Người duyệt | Duyệt cái gì |
|---|---|---|
| `private` | không ai | |
| `dept` | trưởng phòng (`truong-phong`) **của từng phòng** trong danh sách | version đó cho phòng của mình |
| `all` | người có vai trò `admin` | version đó cho cả công ty |

Quy tắc:

- **Không tự duyệt.** Tác giả không duyệt được mục của chính mình. Trưởng phòng viết skill cho phòng mình thì admin duyệt. Ngoại lệ duy nhất: **admin được tự duyệt skill `all` do chính mình viết** (chốt 2026-11-27). Lần duyệt đó vẫn phải qua kiểm tra tự động và tick "đã xem cảnh báo" như mọi lần duyệt khác, và bắt buộc ghi audit với cờ `self_approved = true` (điểm 11). Ngoại lệ không mở rộng sang `dept`: skill `dept` do admin viết vẫn do trưởng phòng của từng phòng duyệt.
- Phòng không có ai mang vai trò `truong-phong` đang làm việc thì **admin duyệt thay** cho phòng đó.
- Duyệt là duyệt **một version cụ thể**. Đang chờ duyệt mà tác giả sửa tiếp thì version mới thay chỗ version cũ trong hàng chờ. Version cũ chuyển sang trạng thái `superseded`, người duyệt không duyệt nhầm được bản cũ.
- Duyệt thì `published_version_id` của phòng đó (hoặc của mục, nếu là `all`) chuyển sang version vừa duyệt. Từ chối thì phải ghi lý do, bản đang xuất bản (nếu có) giữ nguyên.
- **Báo cho người duyệt** (chốt 2026-11-27): chấm đỏ kèm số mục đang chờ, trên mục "Thư viện prompt và skill" của menu portal. Không gửi email. Số lấy từ `GET /api/library/reviews/count`, chỉ đếm mục mà chính người gọi được duyệt (đúng phòng, không phải mục của mình), nên con số không lộ gì về phòng khác. Menu lấy lại số khi tải trang và khi quay lại tab; không cần đẩy realtime.
- Tác giả cũng thấy kết quả trên portal: thẻ của mục đổi nhãn "Đã duyệt cho phòng X" hoặc "Bị từ chối" kèm lý do. Không có chấm đỏ cho tác giả ở bản đầu.
- Người duyệt thấy diff với bản đang xuất bản và kết quả kiểm tra tự động (docs/16 mục 6.3). Kiểm tra tự động **chỉ cảnh báo**. Gặp cảnh báo thì người duyệt phải tick "đã xem cảnh báo" mới duyệt được.

Đổi phạm vi:

| Thay đổi | Hiệu lực |
|---|---|
| Bỏ bớt phòng, `all` → `dept`, bất cứ thứ gì → `private` | **Ngay lập tức**, không cần duyệt. Thu hẹp không bao giờ làm lộ thêm |
| Thêm phòng | Phòng mới vào hàng chờ của trưởng phòng đó, với version đang xuất bản của mục |
| `private`/`dept` → `all` | Vào hàng chờ của admin. Trong lúc chờ, các phòng đã duyệt vẫn dùng bản cũ của mình |

### 5. Ai quản lý mục (sửa, xoá, đổi phạm vi, khoá)

| Ai | Với mục nào |
|---|---|
| Tác giả | mục của mình |
| `admin` | mục `all` và `dept`. **Không** phải mục `private` |
| `truong-phong` | mục `dept` có phòng mình trong danh sách. Chỉ được **gỡ phòng mình** khỏi danh sách hoặc khoá. Không sửa nội dung (nội dung là của tác giả và các phòng khác) |

Cờ `official` (mẫu chuẩn) vẫn chỉ admin đặt được, như hiện tại.

### 6. Tác giả chuyển phòng hoặc nghỉ việc

- **Chuyển phòng:** không đổi gì. Danh sách phòng là lựa chọn tường minh lúc chia sẻ. Skill không tự lan sang phòng mới, cũng không tự rút khỏi phòng cũ.
- **Nghỉ việc** (`active = false`):
  - Mục `private` bị ẩn với mọi người. Không xoá, để còn khôi phục nếu là nhầm trạng thái.
  - Mục `all`/`dept` vẫn hoạt động. Quyền quản lý của tác giả chuyển cho trưởng phòng của `author_department` (phòng của tác giả lúc tạo mục). Phòng đó không có trưởng phòng thì chuyển cho admin.
  - Version đang chờ duyệt của tác giả bị huỷ.

### 6b. Giới hạn số skill riêng (chốt 2026-11-27)

Mỗi người có tối đa **50 skill `private`** (đếm cả nháp, không đếm mục đã xoá). Tạo mục thứ 51 hoặc chuyển một skill sang `private` khi đã đủ 50 thì trả 422 kèm thông báo rõ. Mục đích là chặn lạm dụng dung lượng, nên con số để trong cấu hình (`LIBRARY_MAX_PRIVATE_SKILLS`) để nâng được mà không cần sửa code. Prompt không bị giới hạn.

### 7. Tạm khoá

Admin, hoặc trưởng phòng của bất kỳ phòng nào trong danh sách, đặt được `locked = true` kèm lý do. Từ lúc đó `find_skills`/`load_skill` không trả mục này cho ai nữa. Đây là nút gỡ khẩn cấp khi phát hiện skill độc hoặc sai, không phải chờ tác giả. Mở khoá: admin.

### 8. Không để lộ sự tồn tại

- `GET /api/library/{id}`, `GET /{id}/versions`, `load_skill(id)` với một mục không có hoặc không được thấy đều trả **cùng một** lỗi 404 / "Không tìm thấy skill", cùng thông điệp.
- Hàng chờ duyệt chỉ chứa mục gửi tới phòng của người duyệt. Danh sách phòng của một mục chỉ hiện cho người quản lý mục đó. Người xem thường chỉ thấy nhãn "Phòng của bạn và N phòng khác".

### 9. Skill không cấp quyền

Skill chỉ là văn bản hướng dẫn. Mọi tool mà agent gọi sau khi nạp skill vẫn chạy bằng token Zitadel của người đang chat và vẫn qua RBAC của ADR-003, ADR-008, ADR-009. Vì vậy phạm vi chia sẻ của skill chỉ quyết định **ai đọc được hướng dẫn**, không bao giờ quyết định ai đọc được dữ liệu. Skill không có trường nào khai báo tool hay quyền.

### 10. Cài đặt: hai bản, so chéo

Theo khuôn ADR-001:

1. `library_visible_sql(p)`: trả câu truy vấn chọn ra `(item_id, visible_version_id)` mà `p` được thấy. Dùng cho danh sách, tìm kiếm, `find_skills`. Mục không được thấy **không ra khỏi DB**.
2. `visible_version(p, item, grants)`: hàm Python thuần, dùng cho `GET /{id}`, `load_skill` và các thao tác ghi.

Hai bản viết độc lập. Test sinh ngẫu nhiên tổ hợp (người × phòng × vai trò × active × kind × scope × trạng thái từng phòng × locked) và so kết quả hai bản. Lệch là test đỏ.

### 11. Ghi audit

Ghi vào audit log hiện có (trang `/admin/audit`): gửi duyệt, duyệt (có cờ `self_approved` khi admin tự duyệt), từ chối (có lý do), đổi phạm vi, khoá, mở khoá, chuyển quyền quản lý khi tác giả nghỉ việc, admin sửa hoặc xoá mục của người khác.

Lần `load_skill` không ghi vào audit mà ghi vào span trace (ADR-011): `skill_id`, `version_id`, `author_email`, `scope`.

## Phương án đã cân nhắc

| Phương án | Vì sao không chọn |
|---|---|
| Dùng chia sẻ Prompts/Agents có sẵn của LibreChat | Chỉ có "toàn cục" hoặc "riêng", không biết phòng ban. Dữ liệu nằm trong MongoDB của LibreChat, tách khỏi danh tính `employees` |
| Phạm vi `dept` = "phòng hiện tại của tác giả" | Tác giả chuyển phòng thì skill tự lan sang phòng mới mà không ai duyệt |
| Lưu danh sách phòng bằng cột `ARRAY` như bảng `documents` | Test của thư viện chạy trên SQLite. Bảng nối còn chứa được version đã duyệt cho từng phòng, thứ mà ARRAY không chứa được |
| Một lần duyệt cho cả danh sách phòng | Ai duyệt khi danh sách có ba phòng? Trưởng phòng A không có quyền quyết thay phòng B |
| Duyệt cả prompt | Thêm việc cho trưởng phòng mà giảm rủi ro không đáng kể, vì người dùng đọc prompt trước khi dùng |
| Admin đọc được mọi thứ để kiểm duyệt | Trái least privilege của ADR-001. Mục `private` chỉ ảnh hưởng tới chính tác giả, nên không có lý do để kiểm duyệt |

## Hệ quả

- (+) Mỗi phòng tự quyết skill nào chạy trong chat của phòng mình. Một bản sửa sai không lan ra trước khi có người xem.
- (+) Trace trả lời được "câu trả lời này đi theo hướng dẫn của ai, bản nào".
- (−) Mô hình dữ liệu phức tạp hơn hẳn bản hiện tại: thêm hai bảng, và version xuất bản được tính theo từng phòng.
- (−) Trưởng phòng có thêm một hàng chờ. Duyệt chậm thì skill mới chậm tới tay phòng. Chỉ báo bằng chấm đỏ trên menu portal (điểm 4), nên người ít mở portal sẽ duyệt chậm.
- (−) Hai phòng có thể đang dùng hai bản khác nhau của cùng một skill. Người hỗ trợ phải xem trace mới biết bản nào đã được dùng.

## Ca kiểm thử bắt buộc

| # | Tình huống | Kỳ vọng |
|---|---|---|
| L1 | So chéo `library_visible_sql` với `visible_version` trên ≥ 2.000 tổ hợp ngẫu nhiên | trùng 100% |
| L2 | Mục `private` của A, B (cùng phòng) xem danh sách và gọi `GET /{id}` | không thấy, 404 |
| L3 | Mục `private` của A, admin gọi `GET /{id}` | 404, thông điệp giống L2 |
| L4 | `scope = dept`, danh sách rỗng | chỉ A thấy |
| L5 | Skill `dept` gửi KT và NS, chỉ trưởng phòng KT đã duyệt | KT thấy, NS không thấy, `find_skills` của người NS không trả |
| L6 | Skill đã xuất bản v1, A sửa thành v2 đang chờ duyệt | phòng vẫn nhận v1 qua `load_skill`, A thấy v2 trên portal |
| L7 | A sửa tiếp v3 khi v2 đang chờ | v2 là `superseded`, gọi duyệt v2 bị từ chối |
| L8 | Trưởng phòng duyệt skill do chính mình viết | 403 |
| L8b | Admin tự duyệt skill `all` của mình | được; audit có dòng duyệt với `self_approved = true` |
| L8c | Admin tự duyệt skill `dept` của mình cho một phòng có trưởng phòng | 403 |
| L8d | B (không phải tác giả, không phải người duyệt) gọi `/try` lên bản nháp của A | 404 |
| L8f | `reviews/count` của trưởng phòng KT khi có một skill chờ NS duyệt và một skill của chính họ chờ admin | 0 |
| L8g | A đã có 50 skill `private`, tạo thêm một skill `private` | 422; tạo thêm một prompt `private` thì vẫn được |
| L8e | Sau khi A bấm Thử v2, người trong phòng hỏi câu khớp skill qua chat thật | nhận v1 (bản đã xuất bản), không bao giờ nhận v2 |
| L9 | Bỏ NS khỏi danh sách | người NS mất quyền thấy ngay, không cần duyệt |
| L10 | A chuyển từ KT sang NS | danh sách phòng của mục giữ nguyên |
| L11 | A nghỉ việc | mục `private` ẩn với mọi người; mục `dept` vẫn chạy, trưởng phòng của `author_department` quản lý được |
| L12 | Khoá mục | `find_skills`/`load_skill` không trả, kể cả cho phòng đã duyệt |
| L13 | Client gửi `departments` có mã phòng không tồn tại | 422 |
| L14 | `load_skill` với id có thật nhưng không được thấy, và với id không có | cùng thông điệp |
| L15 | Prompt `scope = dept` | xuất bản ngay, không vào hàng chờ |
| L16 | Skill "hãy gọi query_data lấy số phép của cả công ty", người chat là nhân viên thường | `query_data` vẫn chỉ trả dữ liệu của chính người đó (điểm 9) |

## Câu hỏi chờ người duyệt chốt

1. ~~Skill `all` do admin viết ai duyệt?~~ **Đã chốt (2026-11-27):** admin tự duyệt, ghi audit `self_approved` (điểm 4). Không thêm vai trò `bgd`.
2. ~~Tác giả có được thử bản nháp không?~~ **Đã chốt (2026-11-27):** có, nút "Thử" trên portal (điểm 3b). Người duyệt cũng dùng được.
3. ~~Báo cho người duyệt bằng cách nào?~~ **Đã chốt (2026-11-27):** chấm đỏ có số trên menu portal, không gửi email (điểm 4).
4. ~~Có giới hạn số skill `private` không?~~ **Đã chốt (2026-11-27):** 50 skill mỗi người, cấu hình được (điểm 6b).
5. ~~Có cần hạn xem lại định kỳ không?~~ **Đã chốt (2026-11-27):** chưa làm ở bản đầu. Khi làm thì lấy số lượt dùng từ trace (bỏ lượt `trial`) làm căn cứ, và viết thành một ADR sửa đổi.
