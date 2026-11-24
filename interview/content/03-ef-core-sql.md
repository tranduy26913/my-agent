---
title: Entity Framework Core & SQL Server
description: ORM, tracking, N+1, migration, transaction, index, isolation level và tối ưu truy vấn.
group: .NET Backend
---

### [CB] ORM là gì? Ưu nhược điểm của EF Core so với Dapper hoặc ADO.NET?

ORM ánh xạ bảng ↔ object, sinh SQL từ LINQ, theo dõi thay đổi để tự tạo câu `UPDATE`.

- **EF Core**: năng suất cao, có migration, change tracking, LINQ an toàn kiểu. Nhược: dễ sinh SQL kém nếu không hiểu nó làm gì, tốn tài nguyên hơn.
- **Dapper**: micro-ORM, tự viết SQL, ánh xạ kết quả rất nhanh. Hợp với truy vấn báo cáo phức tạp, đường nóng.
- **ADO.NET**: thấp nhất, kiểm soát toàn bộ, nhiều code thủ công.

Thực tế hay kết hợp: EF Core cho phần ghi (command), Dapper hoặc SQL thuần cho phần đọc phức tạp.

### [CB] Code First và Database First khác nhau thế nào?

- **Code First**: viết entity C# → sinh migration → cập nhật DB. Lịch sử schema nằm trong source control. Hợp với dự án mới.
- **Database First**: DB có sẵn (thường do DBA quản lý) → `dotnet ef dbcontext scaffold` sinh entity. Hợp với hệ thống cũ.

Hai cách có thể chuyển đổi: scaffold một lần rồi chuyển sang quản lý bằng migration.

### [CB] DbContext là gì? Vì sao không nên dùng chung một DbContext giữa nhiều thread?

DbContext đại diện cho một **unit of work**: giữ kết nối, change tracker, cache entity đã tải. Nó **không thread-safe**. Hai thao tác đồng thời trên cùng context sẽ ném lỗi "A second operation was started on this context".

Vòng đời chuẩn: **scoped** theo request. Khi cần context trong singleton hoặc chạy song song, dùng `IDbContextFactory<T>` để tạo context riêng cho từng việc. `AddDbContextPool` tái sử dụng instance để giảm chi phí khởi tạo.

### [CB] Migration hoạt động thế nào? Triển khai migration lên production ra sao?

`dotnet ef migrations add AddOrderStatus` so sánh model hiện tại với snapshot → sinh file `Up`/`Down`. Bảng `__EFMigrationsHistory` lưu các migration đã áp dụng.

Lên production **không** nên gọi `Database.Migrate()` lúc app khởi động (nhiều instance chạy cùng lúc, app cần quyền DDL). Nên:
- Sinh script idempotent: `dotnet ef migrations script --idempotent`, cho DBA xem và chạy trong pipeline; hoặc
- Dùng migration bundle (`dotnet ef migrations bundle`).

Thay đổi phá vỡ (đổi tên cột) làm theo kiểu expand/contract để không có downtime.

### [CB] Các loại JOIN trong SQL?

- `INNER JOIN`: chỉ các dòng khớp ở cả hai bảng.
- `LEFT JOIN`: mọi dòng bảng trái, bảng phải không khớp thì là `NULL`.
- `RIGHT JOIN`: ngược lại.
- `FULL OUTER JOIN`: tất cả, phía nào không khớp thì `NULL`.
- `CROSS JOIN`: tích Đề-các.

Câu kinh điển: tìm khách hàng chưa có đơn hàng → `LEFT JOIN Orders o ... WHERE o.Id IS NULL` (hoặc `NOT EXISTS`).

### [CB] `WHERE` và `HAVING` khác nhau thế nào? Thứ tự thực thi logic của câu SELECT?

Thứ tự logic: `FROM/JOIN` → `WHERE` → `GROUP BY` → `HAVING` → `SELECT` → `DISTINCT` → `ORDER BY` → `OFFSET/FETCH`.

- `WHERE` lọc **dòng** trước khi gom nhóm, không dùng được hàm tổng hợp.
- `HAVING` lọc **nhóm** sau khi gom, dùng được `COUNT`, `SUM`…

Cũng vì thứ tự này mà alias đặt ở `SELECT` không dùng được trong `WHERE`, nhưng dùng được trong `ORDER BY`.

### [CB] Primary key, foreign key, unique constraint và index khác nhau thế nào?

- **Primary key**: định danh duy nhất, không null. Trong SQL Server mặc định tạo **clustered index**.
- **Foreign key**: ràng buộc toàn vẹn tham chiếu sang bảng khác (có thể `CASCADE` khi xóa). SQL Server **không tự tạo index** cho cột FK → nên tự tạo để JOIN và xóa nhanh.
- **Unique constraint**: không trùng, cho phép một giá trị `NULL` (SQL Server).
- **Index**: cấu trúc tăng tốc tìm kiếm, đổi lại ghi chậm hơn và tốn dung lượng.

### [TB] Clustered index và non-clustered index khác nhau thế nào?

- **Clustered**: dữ liệu của bảng được **sắp xếp vật lý** theo khóa này; mỗi bảng chỉ có một. Khóa tốt: hẹp, tăng dần, ít thay đổi (ví dụ `INT IDENTITY`). Dùng GUID ngẫu nhiên làm khóa clustered gây **phân mảnh** (page split) → nên dùng GUID tuần tự.
- **Non-clustered**: cấu trúc riêng chứa cột khóa + con trỏ tới dòng (clustered key). Nếu truy vấn cần thêm cột không có trong index thì phải tra ngược (**key lookup**).
- **Covering index**: thêm `INCLUDE (cột)` để index đủ đáp ứng truy vấn, bỏ được key lookup.

### [TB] Vì sao một truy vấn có index mà vẫn chậm? (SARGable)

Index không được dùng khi điều kiện **không SARGable**:
- Bọc cột trong hàm: `WHERE YEAR(CreatedAt) = 2025` → sửa thành `CreatedAt >= '2025-01-01' AND CreatedAt < '2026-01-01'`.
- `LIKE '%abc'` (ký tự đại diện ở đầu).
- Chuyển đổi kiểu ngầm định (so cột `VARCHAR` với tham số `NVARCHAR`).
- Thứ tự cột trong index ghép không khớp (index `(A,B)` không giúp `WHERE B = ...`).

Ngoài ra: thống kê (statistics) cũ, **parameter sniffing**, độ chọn lọc thấp. Luôn xem **execution plan** (Index Seek tốt, Scan trên bảng lớn thì đáng ngờ).

### [TB] Vấn đề N+1 query là gì? Khắc phục trong EF Core thế nào?

Tải danh sách 1 lần, rồi mỗi phần tử lại truy vấn thêm 1 lần cho dữ liệu liên quan → N+1 lượt về DB. Thường do lazy loading, hoặc truy cập navigation trong vòng lặp.

Khắc phục:
- **Eager loading**: `.Include(o => o.Items)`.
- **Projection**: `.Select(o => new OrderDto { ..., ItemCount = o.Items.Count })` → một câu SQL chỉ lấy cột cần dùng (thường là cách tốt nhất).
- `AsSplitQuery()` khi `Include` nhiều collection gây bùng nổ tích Đề-các.

Phát hiện bằng cách log SQL (`LogTo`, MiniProfiler) hoặc đếm số query trong integration test.

### [TB] Tracking và `AsNoTracking` khác nhau thế nào?

Mặc định EF Core **theo dõi** entity đã tải để phát hiện thay đổi khi gọi `SaveChanges`. Việc này tốn bộ nhớ và CPU.

- Truy vấn chỉ đọc (API GET, báo cáo): `AsNoTracking()` nhanh hơn rõ rệt.
- `AsNoTrackingWithIdentityResolution()`: không track nhưng vẫn gộp các entity trùng khóa.
- Có thể đặt mặc định ở cấp context: `QueryTrackingBehavior.NoTracking`.

Projection sang DTO bằng `Select` thì vốn đã không bị track.

### [TB] Eager, Lazy và Explicit loading khác nhau thế nào?

- **Eager**: `Include/ThenInclude`, tải cùng lúc trong truy vấn chính.
- **Lazy**: tải khi truy cập navigation lần đầu (cần proxy và navigation `virtual`). Tiện nhưng dễ gây N+1 ngầm, và lỗi khi context đã dispose.
- **Explicit**: `context.Entry(order).Collection(o => o.Items).LoadAsync()`, chủ động tải sau.

Với Web API, nên tắt lazy loading và dùng eager loading hoặc projection.

### [TB] `SaveChanges` có chạy trong transaction không? Khi nào cần transaction tường minh?

Có: mỗi lần `SaveChanges` gói mọi thay đổi trong **một transaction**, lỗi thì rollback toàn bộ.

Cần transaction tường minh khi gọi `SaveChanges` nhiều lần, hoặc trộn với SQL thuần/Dapper:
```csharp
await using var tx = await db.Database.BeginTransactionAsync();
// ... nhiều lần SaveChanges / ExecuteSql
await tx.CommitAsync();
```
Khi bật retry (`EnableRetryOnFailure`), phải bọc cả khối trong `db.Database.CreateExecutionStrategy().ExecuteAsync(...)`.

### [TB] ACID là gì?

- **Atomicity**: tất cả hoặc không có gì.
- **Consistency**: transaction đưa DB từ trạng thái hợp lệ sang trạng thái hợp lệ (ràng buộc được giữ).
- **Isolation**: các transaction đồng thời không thấy trạng thái dở dang của nhau (mức độ tùy isolation level).
- **Durability**: đã commit thì không mất kể cả khi sập nguồn (nhờ transaction log).

### [TB] Các isolation level trong SQL Server và hiện tượng mỗi mức ngăn được?

| Mức | Dirty read | Non-repeatable read | Phantom |
|---|---|---|---|
| Read Uncommitted | có thể | có thể | có thể |
| Read Committed (mặc định) | không | có thể | có thể |
| Repeatable Read | không | không | có thể |
| Serializable | không | không | không |
| Snapshot | không | không | không (dùng versioning) |

**RCSI** (Read Committed Snapshot Isolation) giúp thao tác đọc không chặn thao tác ghi bằng cách đọc phiên bản dòng trong tempdb, rất hữu ích cho ứng dụng OLTP. `NOLOCK` đọc dữ liệu chưa commit, có thể đọc trùng hoặc sót dòng → tránh dùng.

### [TB] Optimistic concurrency trong EF Core cài đặt thế nào?

Thêm cột phiên bản:
```csharp
[Timestamp] public byte[] RowVersion { get; set; }
```
EF đưa `RowVersion` vào điều kiện `WHERE` của `UPDATE`. Nếu 0 dòng bị ảnh hưởng (người khác đã sửa trước) thì ném `DbUpdateConcurrencyException`. Xử lý: báo client tải lại (HTTP 409) hoặc tự gộp thay đổi.

Hợp với dữ liệu ít xung đột. Ngược lại, **pessimistic** (khóa dòng, `UPDLOCK`) dùng khi xung đột thường xuyên và chi phí retry cao.

### [TB] Stored procedure, view và function trong SQL Server: khi nào dùng?

- **View**: đóng gói một truy vấn để dùng lại hoặc giới hạn quyền xem. Indexed view lưu sẵn kết quả.
- **Stored procedure**: logic nhiều bước gần dữ liệu, phân quyền theo thủ tục, giảm số lượt đi về. Nhược: logic nghiệp vụ bị phân tán, khó test và khó version.
- **Function**: scalar function cũ chạy theo từng dòng nên rất chậm; inline table-valued function hiệu năng tốt hơn.

Gọi từ EF Core: `FromSql($"EXEC GetOrders {id}")` (tự tham số hóa khi dùng interpolation).

### [TB] Deadlock là gì? Phòng tránh thế nào?

Hai transaction mỗi bên giữ một khóa mà bên kia cần → chờ nhau. SQL Server tự chọn một "nạn nhân" để rollback (lỗi 1205).

Phòng tránh:
- Truy cập các bảng/dòng theo **cùng một thứ tự**.
- Giữ transaction ngắn, không gọi API bên ngoài khi đang trong transaction.
- Có index phù hợp để khóa ít dòng hơn.
- Dùng RCSI để đọc không bị chặn bởi ghi.
- Ứng dụng nên **retry** khi gặp lỗi deadlock.

Phân tích bằng deadlock graph (Extended Events, `system_health`).

### [NC] Parameter sniffing là gì? Xử lý thế nào?

SQL Server biên dịch kế hoạch thực thi dựa trên **giá trị tham số của lần chạy đầu** rồi cache lại. Nếu lần đầu là một giá trị hiếm (ít dòng), kế hoạch chọn Nested Loop; về sau gặp giá trị phổ biến (hàng triệu dòng) thì rất chậm.

Xử lý: `OPTION (RECOMPILE)` cho truy vấn ít chạy, `OPTIMIZE FOR`, tách truy vấn theo nhánh, cập nhật statistics, hoặc dùng **Query Store** để ép kế hoạch tốt. SQL Server 2022 có Parameter Sensitive Plan optimization tự giữ nhiều kế hoạch.

### [NC] Bulk insert/update với EF Core thế nào cho nhanh?

- `AddRange` + một lần `SaveChanges` (EF Core tự gom batch câu lệnh).
- EF Core 7+: `ExecuteUpdateAsync` và `ExecuteDeleteAsync` chạy một câu SQL set-based, không tải entity về.
```csharp
await db.Orders.Where(o => o.Status == "Draft" && o.CreatedAt < cutoff).ExecuteDeleteAsync();
```
- Hàng trăm nghìn dòng trở lên: `SqlBulkCopy` hoặc thư viện EFCore.BulkExtensions.
- Chia lô, tắt change tracking khi import, cân nhắc ảnh hưởng tới khóa và transaction log.

### [NC] Global query filter, owned type và value converter dùng để làm gì?

- **Global query filter**: tự thêm điều kiện cho mọi truy vấn, ví dụ soft delete `HasQueryFilter(x => !x.IsDeleted)` hoặc đa tenant `x => x.TenantId == _tenantId`. Bỏ qua bằng `IgnoreQueryFilters()`.
- **Owned type**: value object không có định danh riêng (`Address` trong `Customer`), lưu trong cùng bảng hoặc dạng JSON (EF Core 7+).
- **Value converter**: chuyển kiểu khi lưu/đọc, ví dụ enum ↔ string, strongly-typed id ↔ int, mã hóa cột.

### [NC] Compiled query và các tối ưu hiệu năng EF Core khác?

- `EF.CompileAsyncQuery(...)`: bỏ qua bước dịch LINQ → SQL ở mỗi lần gọi, có ích cho truy vấn chạy cực nhiều.
- `AddDbContextPool`: giảm chi phí tạo context.
- Chỉ lấy cột cần (projection), `AsNoTracking`, phân trang ở DB.
- Tránh **client evaluation**: logic không dịch được sang SQL sẽ lỗi; đừng chữa bằng `AsEnumerable()` sớm.
- Xem SQL sinh ra bằng `ToQueryString()`.
- EF Core 8+ có compiled model, raw SQL trả về kiểu không phải entity (`SqlQuery<T>`).

### [NC] Thiết kế DB cho hệ thống nhiều tenant (multi-tenant) có những mô hình nào?

1. **Chung DB, chung schema**, cột `TenantId`: rẻ, dễ vận hành; rủi ro rò rỉ dữ liệu nếu quên lọc → dùng global query filter và Row-Level Security của SQL Server.
2. **Chung DB, mỗi tenant một schema**: cách ly vừa phải, migration phức tạp hơn.
3. **Mỗi tenant một DB**: cách ly mạnh nhất, backup/khôi phục riêng, đáp ứng yêu cầu pháp lý; tốn chi phí, cần tự động hóa migration cho nhiều DB.

Hay dùng kết hợp: tenant nhỏ dùng chung, tenant lớn có DB riêng.

### [NC] Window function trong SQL là gì? Cho ví dụ.

Tính toán trên một "cửa sổ" các dòng liên quan mà **không gộp** dòng như `GROUP BY`.

```sql
-- Đơn hàng gần nhất của mỗi khách
SELECT * FROM (
  SELECT o.*, ROW_NUMBER() OVER (PARTITION BY CustomerId ORDER BY CreatedAt DESC) AS rn
  FROM Orders o
) t WHERE rn = 1;

-- Doanh thu cộng dồn theo ngày
SELECT Day, SUM(Amount) OVER (ORDER BY Day) AS Running FROM DailySales;
```
Các hàm hay dùng: `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LAG`/`LEAD`, `SUM() OVER`.

### [NC] CTE và temp table / table variable khác nhau thế nào?

- **CTE** (`WITH x AS (...)`): chỉ là truy vấn có tên, sống trong một câu lệnh, **không được lưu lại kết quả**; tham chiếu hai lần thì có thể chạy hai lần. Dùng cho dễ đọc và truy vấn đệ quy (cây danh mục, sơ đồ tổ chức).
- **Temp table** (`#t`): lưu thật trong tempdb, có statistics, tạo index được → hợp với tập trung gian lớn.
- **Table variable** (`@t`): ước lượng số dòng kém (cải thiện từ SQL 2019), hợp với tập nhỏ.

### [NC] Khi một bảng lên tới hàng trăm triệu dòng, bạn xử lý thế nào?

- Kiểm tra truy vấn và index trước (covering index, filtered index).
- **Partitioning** theo thời gian để chuyển/xóa dữ liệu cũ nhanh (partition switching) và có partition elimination khi truy vấn.
- **Archive** dữ liệu cũ sang bảng/kho lưu trữ khác.
- **Columnstore index** cho truy vấn phân tích, tổng hợp.
- Tách đọc/ghi: read replica cho báo cáo, CQRS với bảng đọc đã phi chuẩn hóa.
- Cuối cùng mới tính **sharding** (phức tạp: truy vấn xuyên shard, cân bằng lại dữ liệu).
