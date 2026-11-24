---
title: Design Patterns
description: Nhóm creational, structural, behavioral theo GoF và các mẫu hay dùng trong .NET (Repository, Unit of Work, Mediator, Result).
group: Kiến trúc & thiết kế
---

### [CB] Design pattern là gì? Có những nhóm nào?

Design pattern là **giải pháp đã được kiểm chứng cho các vấn đề thiết kế lặp lại**, đồng thời là từ vựng chung giữa các lập trình viên. Theo sách GoF có 23 mẫu, chia ba nhóm:
- **Creational** (khởi tạo): Singleton, Factory Method, Abstract Factory, Builder, Prototype.
- **Structural** (cấu trúc): Adapter, Decorator, Facade, Proxy, Composite, Bridge, Flyweight.
- **Behavioral** (hành vi): Strategy, Observer, Command, Template Method, Chain of Responsibility, State, Mediator, Iterator, Visitor, Memento.

Phỏng vấn đánh giá cao việc nêu được **vấn đề** mà pattern giải quyết và nơi đã dùng nó trong thực tế (kể cả trong .NET), hơn là thuộc định nghĩa.

### [CB] Singleton là gì? Cài đặt thread-safe trong C# thế nào? Vì sao hay bị chê?

Đảm bảo một class chỉ có **một instance** và có điểm truy cập toàn cục.

```csharp
public sealed class AppClock {
    private static readonly Lazy<AppClock> _inst = new(() => new AppClock());
    public static AppClock Instance => _inst.Value;
    private AppClock() { }
}
```
Bị chê vì: là trạng thái toàn cục ẩn, phụ thuộc bị giấu, khó thay thế khi test. Trong ứng dụng hiện đại nên đăng ký **singleton lifetime trong DI container** thay vì tự cài pattern này.

### [CB] Factory Method và Abstract Factory khác nhau thế nào?

- **Simple Factory**: một method tạo object theo tham số (`NotificationFactory.Create("sms")`). Không phải mẫu GoF chính thức nhưng rất phổ biến.
- **Factory Method**: lớp cha định nghĩa method tạo object, **lớp con quyết định** tạo kiểu cụ thể nào.
- **Abstract Factory**: interface tạo ra **một họ** các object liên quan phải đi cùng nhau (ví dụ bộ control giao diện Windows và macOS; bộ `Connection`/`Command` của SQL Server và PostgreSQL — chính là `DbProviderFactory` trong ADO.NET).

Trong .NET, `IHttpClientFactory`, `ILoggerFactory` là các ví dụ của factory.

### [CB] Builder pattern dùng khi nào? Ví dụ trong .NET?

Dùng khi tạo object có **nhiều tham số tùy chọn** hoặc cần nhiều bước, thay cho constructor dài ("telescoping constructor").

Ví dụ trong .NET: `WebApplication.CreateBuilder()`, `StringBuilder`, `UriBuilder`, `ConfigurationBuilder`, `HostBuilder`, các API dạng fluent như `modelBuilder.Entity<T>().HasKey(...)`.

```csharp
var report = new ReportBuilder().WithTitle("Doanh thu").ForRange(from, to).IncludeChart().Build();
```
Trong test, **Test Data Builder** giúp tạo dữ liệu test gọn: chỉ ghi rõ các trường quan trọng với test đó.

### [CB] Strategy pattern là gì? Cho ví dụ thực tế.

Đóng gói các thuật toán có thể thay thế nhau sau một interface, chọn lúc chạy.

Ví dụ: tính khuyến mãi (theo %, theo số tiền, mua X tặng Y), cổng thanh toán (VNPay, MoMo, thẻ), xuất báo cáo (PDF, Excel, CSV). Trong .NET: `IComparer<T>` truyền vào `Sort`, các handler xác thực của ASP.NET Core.

Thay thế chuỗi `if/switch` theo loại, đáp ứng nguyên tắc Open/Closed. Với DI có thể inject `IEnumerable<IPaymentStrategy>` rồi chọn theo khóa, hoặc dùng keyed services của .NET 8.

### [CB] Observer pattern là gì? Trong .NET thể hiện ở đâu?

Một đối tượng (subject) thông báo cho nhiều đối tượng quan sát khi trạng thái thay đổi, mà không cần biết họ là ai.

Trong .NET: `event`/delegate, `IObservable<T>`/`IObserver<T>`, Reactive Extensions; `INotifyPropertyChanged` trong data binding. Trong Angular: RxJS. Ở cấp kiến trúc: domain event, pub/sub qua message broker.

Lưu ý: hủy đăng ký để tránh rò rỉ bộ nhớ; thứ tự thông báo không được đảm bảo; exception ở một observer có thể chặn các observer sau.

### [TB] Decorator pattern là gì? Áp dụng trong .NET thế nào?

Bọc một object bằng object khác **cùng interface** để thêm hành vi (log, cache, retry, kiểm tra quyền) mà không sửa class gốc, và có thể xếp chồng nhiều lớp.

```csharp
public class CachedProductRepo(IProductRepo inner, IMemoryCache cache) : IProductRepo {
    public Task<Product?> GetAsync(int id) =>
        cache.GetOrCreateAsync($"p:{id}", _ => inner.GetAsync(id));
}
```
Đăng ký bằng thư viện **Scrutor** (`services.Decorate<IProductRepo, CachedProductRepo>()`). Ví dụ có sẵn: `Stream` bọc `Stream` (`BufferedStream`, `GZipStream`), `DelegatingHandler` của `HttpClient`, middleware.

### [TB] Adapter pattern và Facade pattern khác nhau thế nào?

- **Adapter**: chuyển **interface** của một class sang interface mà phía dùng mong đợi. Ví dụ bọc SDK của nhà cung cấp SMS bên thứ ba thành `ISmsSender` của hệ thống; tích hợp hệ thống cũ.
- **Facade**: cung cấp một **interface đơn giản** cho một hệ thống con phức tạp. Ví dụ `CheckoutService.PlaceOrder()` gọi kho, thanh toán, giao hàng, email bên trong.

Adapter để **tương thích**, Facade để **đơn giản hóa**. Adapter còn là lớp chống "lây nhiễm" mô hình bên ngoài (anti-corruption layer).

### [TB] Proxy pattern là gì? Có những loại proxy nào?

Object đại diện kiểm soát truy cập tới object thật, cùng interface.
- **Virtual proxy**: trì hoãn tạo object tốn kém (lazy loading proxy của EF Core).
- **Protection proxy**: kiểm tra quyền trước khi gọi.
- **Remote proxy**: đại diện cho object ở xa (client sinh từ gRPC, WCF).
- **Caching proxy**.

Proxy về cấu trúc giống Decorator; khác ở **mục đích**: proxy kiểm soát truy cập, decorator bổ sung hành vi. `DispatchProxy`, Castle DynamicProxy cho phép tạo proxy động (nền của AOP, thư viện mock).

### [TB] Composite pattern dùng khi nào?

Biểu diễn cấu trúc **cây** cho phép xử lý phần tử đơn lẻ và nhóm phần tử theo **cùng một cách**.

Ví dụ: menu nhiều cấp, cây thư mục/tệp, sơ đồ tổ chức, bộ quy tắc phân quyền lồng nhau (AND/OR), biểu thức tính giá gồm nhiều thành phần. Cả `Folder` và `File` cài `IFileSystemItem.GetSize()`; `Folder` cộng kích thước của các con. Control trong WinForms (`Control.Controls`) cũng là composite.

### [TB] Command pattern là gì? Ứng dụng?

Đóng gói một **yêu cầu thành object**: có thể xếp hàng, ghi log, hoàn tác (undo), thực hiện lại, gửi qua mạng.

Ứng dụng: undo/redo trong ứng dụng soạn thảo, hàng đợi job, `ICommand` trong WPF/MVVM, macro. Ở cấp kiến trúc: các command trong CQRS (`CreateOrderCommand` + handler) chính là ý tưởng này, cho phép thêm hành vi chung (validate, log, transaction) quanh mọi command.

### [TB] Template Method pattern là gì? So sánh với Strategy.

Lớp cha định nghĩa **khung các bước** của thuật toán, lớp con ghi đè một số bước.

```csharp
public abstract class ImportJob {
    public void Run() { var rows = Read(); Validate(rows); Save(rows); } // khung cố định
    protected abstract IEnumerable<Row> Read();   // CSV, Excel tự cài
    protected virtual void Validate(IEnumerable<Row> rows) { }
}
```
- Template Method dùng **kế thừa**, chọn lúc biên dịch.
- Strategy dùng **composition**, đổi được lúc chạy.

Ví dụ trong .NET: `BackgroundService.ExecuteAsync`, `Stream`, các base class của ASP.NET Core.

### [TB] Chain of Responsibility là gì? Trong ASP.NET Core thể hiện thế nào?

Yêu cầu được chuyển qua một **chuỗi handler**; mỗi handler xử lý, chuyển tiếp cho handler kế tiếp, hoặc dừng chuỗi.

Trong ASP.NET Core: **middleware pipeline** (`next()`), `DelegatingHandler` của `HttpClient`, **pipeline behavior** của MediatR (validate → log → transaction → handler). Ứng dụng nghiệp vụ: quy trình duyệt nhiều cấp theo hạn mức (trưởng nhóm duyệt dưới 10 triệu, giám đốc duyệt phần trên), chuỗi quy tắc kiểm tra gian lận.

### [TB] State pattern là gì? Khi nào nên dùng thay cho `switch` trạng thái?

Object thay đổi hành vi theo trạng thái nội tại; mỗi trạng thái là một class xử lý các hành động hợp lệ với trạng thái đó.

Ví dụ đơn hàng: `Draft → Submitted → Approved → Shipped → Delivered`, `Cancelled`. Thay vì mọi method đều có `switch (Status)` kiểm tra hành động có được phép không, mỗi state class tự quyết định chuyển trạng thái nào là hợp lệ.

Dùng khi trạng thái và quy tắc chuyển đổi nhiều và phức tạp. Đơn giản hơn thì dùng một **bảng chuyển trạng thái** hoặc thư viện state machine (Stateless).

### [TB] Mediator pattern là gì? MediatR có phải là Mediator đúng nghĩa không?

Mediator là đối tượng trung gian điều phối giao tiếp giữa nhiều đối tượng, để chúng không tham chiếu trực tiếp lẫn nhau (ví dụ form điều phối các control phụ thuộc nhau).

**MediatR** thực chất giống một **in-process message dispatcher** hơn: gửi request tới đúng handler, cộng với pipeline behavior. Lợi ích: controller mỏng, thêm hành vi chung theo kiểu cắt ngang. Bị phê bình: thêm tầng gián tiếp làm khó lần theo code ("go to definition" không tới được handler). Lưu ý: MediatR từ bản 13 chuyển sang giấy phép thương mại, nhiều team đã thay bằng tự gọi handler hoặc thư viện khác.

### [TB] Repository và Unit of Work là gì? Có nên bọc EF Core bằng Repository không?

- **Repository**: trừu tượng hóa việc truy cập dữ liệu thành một "collection" các aggregate (`GetById`, `Add`), giấu chi tiết lưu trữ.
- **Unit of Work**: theo dõi các thay đổi trong một giao dịch nghiệp vụ và lưu tất cả một lần.

`DbContext` của EF Core **đã là** Unit of Work, còn `DbSet<T>` đã là repository. Bọc thêm **generic repository** (`IRepository<T>` với `GetAll`, `Find(Expression)`) thường chỉ làm mất tính năng của EF mà không đem lại gì.

Hợp lý khi: dùng repository **theo aggregate** với method có ý nghĩa nghiệp vụ (`GetPendingOrdersForCustomer`) trong mô hình DDD, hoặc cần thay nguồn dữ liệu. Ứng dụng CRUD đơn giản có thể dùng `DbContext` trực tiếp.

### [NC] Specification pattern là gì?

Đóng gói một **điều kiện nghiệp vụ** thành object có tên, dùng lại và kết hợp được (AND/OR/NOT):

```csharp
public class OverdueInvoiceSpec : Specification<Invoice> {
    public override Expression<Func<Invoice, bool>> ToExpression() =>
        i => i.DueDate < DateTime.UtcNow && i.Status != InvoiceStatus.Paid;
}
var overdue = await db.Invoices.Where(new OverdueInvoiceSpec().ToExpression()).ToListAsync();
```
Lợi ích: quy tắc nghiệp vụ nằm một chỗ, dùng được cả để truy vấn DB (vì là expression) lẫn kiểm tra trong bộ nhớ. Thư viện: Ardalis.Specification.

### [NC] Result pattern là gì? So sánh với ném exception.

Trả về một object biểu diễn thành công **hoặc** thất bại (kèm lỗi) thay vì ném exception cho các lỗi **dự kiến được** (không tìm thấy, sai nghiệp vụ, dữ liệu không hợp lệ).

```csharp
public Result<Order> Place(Cart cart) =>
    cart.IsEmpty ? Result.Failure<Order>(Errors.Cart.Empty) : Result.Success(new Order(cart));
```
Ưu: luồng lỗi hiện rõ trong chữ ký hàm, nơi gọi buộc phải xử lý, không tốn chi phí của exception. Nhược: code dài hơn, C# chưa có hỗ trợ cú pháp sẵn (discriminated union). Exception vẫn dành cho lỗi bất thường (mất kết nối DB, bug).

### [NC] Outbox pattern giải quyết vấn đề gì?

Vấn đề **dual write**: lưu đơn hàng vào DB rồi publish event lên message broker. Nếu DB commit thành công nhưng publish thất bại (hoặc ngược lại) thì hệ thống mất nhất quán.

Giải pháp: trong **cùng transaction** với dữ liệu nghiệp vụ, ghi event vào bảng `Outbox`. Một tiến trình nền đọc bảng Outbox và publish, đánh dấu đã gửi. Đảm bảo **at-least-once** → phía nhận phải **idempotent** (bảng Inbox lưu id message đã xử lý). Có sẵn trong MassTransit, NServiceBus, Wolverine; hoặc dùng CDC (Debezium).

### [NC] Circuit Breaker, Retry và Bulkhead là các mẫu gì?

Các mẫu **resilience** khi gọi dịch vụ khác:
- **Retry** (với exponential backoff + jitter): thử lại lỗi tạm thời. Chỉ retry thao tác idempotent.
- **Circuit Breaker**: khi lỗi vượt ngưỡng thì "ngắt mạch" (Open) → trả lỗi ngay không gọi nữa, sau một thời gian chuyển sang Half-Open thử vài request, ổn thì đóng lại. Tránh dồn thêm tải cho dịch vụ đang sập và tránh làm cạn tài nguyên bên gọi.
- **Bulkhead**: giới hạn tài nguyên (số request đồng thời) cho mỗi phụ thuộc, để một phụ thuộc chậm không kéo sập cả hệ thống.
- **Timeout**, **Fallback** (trả dữ liệu cache hoặc mặc định).

.NET: **Polly** v8, `Microsoft.Extensions.Http.Resilience` (`AddStandardResilienceHandler`).

### [NC] Visitor pattern là gì? Khi nào hữu ích?

Cho phép thêm **thao tác mới** trên một cấu trúc object gồm nhiều kiểu mà không sửa các class đó: mỗi phần tử có `Accept(visitor)`, visitor có `Visit` riêng cho từng kiểu (double dispatch).

Hữu ích khi tập kiểu ổn định nhưng thao tác hay thêm: trình biên dịch/cây cú pháp (Roslyn `CSharpSyntaxVisitor`, `ExpressionVisitor` của LINQ), xuất một cây tài liệu sang nhiều định dạng. Nhược: thêm kiểu phần tử mới thì phải sửa mọi visitor. Trong C# hiện đại, `switch` pattern matching thường thay được visitor đơn giản.

### [NC] Anti-pattern là gì? Kể vài anti-pattern bạn từng gặp.

Giải pháp phổ biến nhưng gây hại nhiều hơn lợi:
- **God object**: một class biết và làm mọi thứ.
- **Service Locator** thay vì DI.
- **Golden hammer**: dùng một công cụ/pattern cho mọi vấn đề.
- **Over-engineering**: áp pattern khi chưa cần (interface cho mọi class, factory cho mọi `new`).
- **Distributed monolith**: microservice nhưng phải triển khai cùng lúc và gọi đồng bộ dây chuyền.
- **Magic strings**, **copy-paste programming**.
- **Shared database** giữa nhiều service.

Câu trả lời tốt nêu một tình huống thật, hậu quả và cách đã xử lý.

### [NC] Làm sao để biết khi nào **không** nên dùng design pattern?

- Khi vấn đề mà pattern giải quyết **chưa tồn tại** (YAGNI): chỉ có một cách thanh toán thì chưa cần Strategy.
- Khi pattern thêm tầng gián tiếp làm code khó đọc hơn lợi ích nó mang lại.
- Khi ngôn ngữ đã có sẵn tính năng tương đương: delegate/lambda thay Strategy hoặc Command đơn giản; `event` thay Observer; `IEnumerable`/`yield` thay Iterator; record với `with` thay Prototype.

Nguyên tắc: viết đơn giản trước, **refactor sang pattern** khi sự phức tạp thực sự xuất hiện (refactoring to patterns).

### [NC] Prototype và Flyweight pattern là gì?

- **Prototype**: tạo object mới bằng cách **sao chép** một object mẫu thay vì khởi tạo từ đầu (khi khởi tạo tốn kém hoặc cấu hình phức tạp). Trong C#: `ICloneable` (mơ hồ nông/sâu, ít dùng), copy constructor, hoặc `record` với biểu thức `with`.
- **Flyweight**: dùng chung phần trạng thái **bất biến** giữa rất nhiều object để tiết kiệm bộ nhớ, phần thay đổi truyền từ bên ngoài. Ví dụ: string interning trong .NET, glyph ký tự trong trình soạn thảo, các tile dùng chung trong bản đồ/game.

### [TB] Iterator pattern trong C# được hỗ trợ thế nào?

Iterator cho phép duyệt tuần tự các phần tử của một tập hợp mà không phơi ra cấu trúc bên trong. Trong C#: `IEnumerable<T>`/`IEnumerator<T>` + `foreach`, và từ khóa **`yield return`** để compiler tự sinh iterator (state machine):

```csharp
IEnumerable<int> Evens(int max) {
    for (var i = 0; i <= max; i += 2) yield return i;   // sinh từng phần tử khi được yêu cầu
}
```
Lợi ích: lazy (chỉ tính khi cần), xử lý được dãy rất lớn hoặc vô hạn, là nền của LINQ. Phiên bản bất đồng bộ: `IAsyncEnumerable<T>` + `await foreach`.

### [TB] Memento pattern là gì?

Lưu lại **trạng thái nội bộ** của object tại một thời điểm để khôi phục sau này, mà không phá vỡ tính đóng gói (chỉ object gốc hiểu nội dung bên trong memento).

Ứng dụng: undo trong trình soạn thảo, lưu nháp form, checkpoint trong game hoặc trong agent chạy tác vụ dài. Thường kết hợp với Command (Command thực hiện, Memento lưu trạng thái để hoàn tác). Lưu ý bộ nhớ khi lưu nhiều trạng thái lớn → chỉ lưu phần thay đổi hoặc giới hạn số bước.

### [NC] Bridge pattern là gì? Khác Adapter thế nào?

Tách **phần trừu tượng** khỏi **phần cài đặt** để hai bên phát triển độc lập, tránh bùng nổ số class do kế thừa theo hai chiều.

Ví dụ: `Notification` (khẩn cấp, thông thường, nhắc lịch) × kênh gửi (Email, SMS, Zalo). Thay vì 9 lớp con, `Notification` giữ tham chiếu tới `IMessageSender`, hai cây phát triển riêng. `ILogger` (trừu tượng) với các provider (Console, Seq) cũng theo tinh thần này.

Khác Adapter: Bridge được **thiết kế từ đầu** để tách hai chiều biến đổi; Adapter là giải pháp **sau khi** đã có hai interface không khớp nhau.
