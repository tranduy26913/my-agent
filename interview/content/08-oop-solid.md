---
title: OOP, SOLID & Clean Code
description: Bốn tính chất OOP, SOLID, DRY/KISS/YAGNI, composition, Clean Architecture, DDD cơ bản và kiểm thử.
group: Kiến trúc & thiết kế
---

### [CB] Bốn tính chất của lập trình hướng đối tượng là gì?

- **Đóng gói** (encapsulation): giấu trạng thái bên trong, chỉ cho thay đổi qua method có kiểm soát, để object luôn hợp lệ.
- **Kế thừa** (inheritance): lớp con dùng lại và mở rộng lớp cha.
- **Đa hình** (polymorphism): cùng một lời gọi, mỗi kiểu xử lý theo cách riêng (override, interface).
- **Trừu tượng** (abstraction): chỉ phơi ra những gì cần thiết, giấu chi tiết cài đặt.

Ăn điểm khi cho ví dụ thực tế: `Order.AddItem()` kiểm tra số lượng thay vì để `public List<Item> Items` cho ai cũng sửa.

### [CB] SOLID là gì? Giải thích ngắn từng nguyên tắc.

- **S**ingle Responsibility: mỗi class chỉ có **một lý do để thay đổi**.
- **O**pen/Closed: mở để mở rộng, đóng để sửa đổi (thêm hành vi mới bằng class mới, không sửa code cũ đã chạy ổn).
- **L**iskov Substitution: lớp con thay được cho lớp cha mà không phá vỡ đúng đắn của chương trình.
- **I**nterface Segregation: nhiều interface nhỏ, chuyên biệt tốt hơn một interface "béo".
- **D**ependency Inversion: module cấp cao và cấp thấp đều phụ thuộc vào **abstraction**; abstraction do phía sử dụng định nghĩa.

### [TB] Cho ví dụ vi phạm Single Responsibility và cách sửa.

```csharp
public class InvoiceService {
    public void Create(Invoice i) { /* validate + tính thuế + lưu DB + tạo PDF + gửi email */ }
}
```
Class này thay đổi khi luật thuế đổi, khi đổi DB, khi đổi mẫu PDF, khi đổi nhà cung cấp email → bốn lý do.

Sửa: tách `TaxCalculator`, `InvoiceRepository`, `InvoicePdfRenderer`, `IEmailSender`; `InvoiceService` chỉ điều phối. "Một trách nhiệm" không có nghĩa là "một method", mà là gắn với **một nhóm người có thể yêu cầu thay đổi**.

### [TB] Cho ví dụ Open/Closed với bài toán tính phí vận chuyển.

Vi phạm: `switch (method) { case "GHN": ... case "GHTK": ... }`, mỗi lần thêm hãng phải sửa method này.

Sửa bằng **Strategy**:
```csharp
public interface IShippingFeeCalculator { string Carrier { get; } decimal Calc(Order o); }
public class GhnCalculator : IShippingFeeCalculator { ... }
// Đăng ký nhiều cài đặt vào DI, chọn theo Carrier
var calc = calculators.Single(c => c.Carrier == order.Carrier);
```
Thêm hãng mới = thêm class mới + đăng ký DI, không sửa code cũ.

### [TB] Vi phạm Liskov Substitution trông như thế nào?

Ví dụ kinh điển: `Square : Rectangle`. Đặt `Width = 5` rồi `Height = 10` thì hình vuông phải đổi cả hai cạnh → code dùng `Rectangle` tính diện tích ra 100 thay vì 50.

Ví dụ thực tế: `ReadOnlyRepository : Repository` mà `Save()` ném `NotSupportedException`. Dấu hiệu vi phạm: lớp con ném exception cho method kế thừa, kiểm tra kiểu (`if (x is Square)`), làm yếu đi điều kiện đầu ra hoặc làm chặt hơn điều kiện đầu vào. Cách sửa: tách interface (`IReadRepository`, `IWriteRepository`).

### [TB] Dependency Inversion khác Dependency Injection thế nào?

- **Dependency Inversion** (nguyên tắc thiết kế): tầng nghiệp vụ không phụ thuộc chi tiết hạ tầng; cả hai cùng phụ thuộc vào interface, và interface **thuộc về** tầng nghiệp vụ (ví dụ `IOrderRepository` nằm trong Domain/Application, cài đặt nằm ở Infrastructure).
- **Dependency Injection** (kỹ thuật): đưa phụ thuộc vào từ bên ngoài (constructor) thay vì tự `new`.
- **IoC container** (công cụ): tự động tạo và nối các phụ thuộc.

DI là cách phổ biến để hiện thực DIP, nhưng dùng DI mà interface nằm cạnh cài đặt ở tầng hạ tầng thì vẫn chưa đạt DIP.

### [CB] DRY, KISS và YAGNI là gì? Có khi nào DRY gây hại?

- **DRY**: mỗi tri thức chỉ nên có một nơi thể hiện.
- **KISS**: giữ đơn giản.
- **YAGNI**: đừng làm tính năng hoặc tầng trừu tượng "để dành sau này".

DRY gây hại khi gộp hai đoạn code **trông giống nhau nhưng đại diện cho hai nghiệp vụ khác nhau** → về sau mỗi bên cần thay đổi khác nhau, hàm chung đầy tham số cờ `if (isForAdmin)`. Quy tắc thực tế: chấp nhận trùng lặp tới lần thứ ba rồi mới trừu tượng hóa (rule of three).

### [TB] Composition over inheritance nghĩa là gì?

Kế thừa tạo liên kết chặt nhất có thể: lớp con phụ thuộc chi tiết lớp cha, cây kế thừa sâu khó thay đổi, và không kết hợp được nhiều hành vi (C# không đa kế thừa class).

Composition: object **chứa** các object khác (thường qua interface) và ủy quyền cho chúng. Ví dụ thay vì `LoggingFileRepository : FileRepository`, dùng `LoggingRepository(IRepository inner)` (decorator). Chỉ dùng kế thừa khi thực sự là quan hệ "là một" và cần đa hình.

### [TB] Coupling và cohesion là gì?

- **Coupling** (độ phụ thuộc giữa module): càng **thấp** càng tốt → sửa module này ít ảnh hưởng module khác.
- **Cohesion** (độ gắn kết bên trong module): càng **cao** càng tốt → các thành phần trong module cùng phục vụ một mục đích.

Biểu hiện coupling cao: thay đổi một chỗ phải sửa dây chuyền nhiều nơi ("shotgun surgery"), class biết quá nhiều về nội bộ class khác. Đây cũng là tiêu chí để vạch ranh giới module/microservice.

### [CB] Code smell phổ biến bạn hay gặp và cách refactor?

- **Long method** → Extract Method.
- **God class** → tách theo trách nhiệm.
- **Primitive obsession** (`string email`, `decimal money` ở khắp nơi) → value object `Email`, `Money`.
- **Magic number/string** → hằng số có tên, enum.
- **Feature envy** (method dùng dữ liệu của class khác nhiều hơn của chính nó) → chuyển method sang class đó.
- **Long parameter list** → gom thành object tham số.
- Lồng `if` sâu → guard clause (return sớm).

Refactor an toàn khi có test bao quanh, làm từng bước nhỏ.

### [CB] Đặt tên và viết hàm "sạch" theo bạn là thế nào?

- Tên nói lên **ý định**: `GetActiveCustomers()` thay vì `GetData2()`; boolean dạng `isExpired`, `hasPermission`.
- Hàm ngắn, làm **một việc**, cùng một mức trừu tượng.
- Ít tham số; tránh tham số cờ `bool` làm hàm làm hai việc.
- Không có tác dụng phụ bất ngờ (hàm `Check...` mà lại ghi DB).
- Comment giải thích **vì sao**, còn code tự nói **làm gì**.
- Xử lý lỗi rõ ràng, không trả `null` tùy tiện.

### [TB] Clean Architecture (hoặc Onion/Hexagonal) gồm những tầng nào? Quy tắc phụ thuộc là gì?

- **Domain**: entity, value object, quy tắc nghiệp vụ cốt lõi; không phụ thuộc framework.
- **Application**: use case (command/query handler), interface cho hạ tầng (`IOrderRepository`, `IEmailSender`).
- **Infrastructure**: EF Core, gọi API ngoài, gửi email (cài đặt các interface).
- **Presentation**: Web API, UI.

**Quy tắc phụ thuộc**: mũi tên phụ thuộc chỉ hướng **vào trong** (về Domain). Lợi ích: nghiệp vụ test được mà không cần DB, thay hạ tầng không ảnh hưởng nghiệp vụ. Nhược: nhiều tầng và mapping, có thể quá nặng cho ứng dụng CRUD đơn giản.

### [TB] Vertical Slice Architecture khác Clean Architecture thế nào?

Clean Architecture chia theo **tầng kỹ thuật**; một tính năng trải trên nhiều project/thư mục. **Vertical Slice** chia theo **tính năng**: mỗi use case (ví dụ `CreateOrder`) gói request, handler, validator, truy cập dữ liệu trong một chỗ.

Lợi ích: thêm hoặc sửa tính năng chỉ chạm một nơi, mỗi slice tự chọn cách làm phù hợp (slice đơn giản dùng EF trực tiếp, slice phức tạp dùng domain model). Rủi ro: trùng lặp logic giữa các slice nếu không có domain dùng chung. Hai cách thường được kết hợp.

### [TB] Anemic domain model và rich domain model khác nhau thế nào?

- **Anemic**: entity chỉ có getter/setter, mọi logic nằm trong service. Dễ hiểu với CRUD, nhưng quy tắc nghiệp vụ bị rải rác, ai cũng có thể đặt object về trạng thái sai.
- **Rich**: entity chứa hành vi và tự bảo vệ bất biến:

```csharp
public class Order {
    private readonly List<OrderLine> _lines = new();
    public OrderStatus Status { get; private set; }
    public void AddLine(Product p, int qty) {
        if (Status != OrderStatus.Draft) throw new DomainException("Đơn đã chốt");
        if (qty <= 0) throw new DomainException("Số lượng phải > 0");
        _lines.Add(new OrderLine(p.Id, p.Price, qty));
    }
}
```
Nghiệp vụ phức tạp nên dùng rich model; CRUD đơn giản dùng anemic là đủ.

### [NC] Các khái niệm DDD: Entity, Value Object, Aggregate, Domain Event là gì?

- **Entity**: có định danh, thay đổi theo thời gian (`Customer`).
- **Value Object**: không có định danh, so sánh theo giá trị, bất biến (`Money`, `Address`) → dùng `record`.
- **Aggregate**: cụm entity được đối xử như một khối nhất quán, truy cập qua **aggregate root** (`Order` chứa `OrderLine`). Mỗi transaction chỉ nên sửa **một** aggregate; giữa các aggregate tham chiếu nhau bằng Id.
- **Domain Event**: điều đã xảy ra trong nghiệp vụ (`OrderPlaced`), dùng để kích hoạt xử lý ở nơi khác mà không ghép chặt.
- **Bounded Context**: ranh giới mà trong đó một mô hình và thuật ngữ có nghĩa nhất quán; thường là ứng viên để tách microservice.

### [NC] Ubiquitous language trong DDD là gì? Vì sao quan trọng?

Là **ngôn ngữ chung** giữa người làm nghiệp vụ và lập trình viên trong một bounded context, và được dùng **trực tiếp trong code** (tên class, method, event).

Ví dụ: nghiệp vụ nói "duyệt đơn" thì code có `order.Approve()`, không phải `order.SetStatus(2)`. Cùng một từ có thể mang nghĩa khác nhau ở context khác nhau ("Khách hàng" ở bán hàng khác "Khách hàng" ở chăm sóc khách hàng) → đó là dấu hiệu cho ranh giới context.

### [CB] Unit test, integration test và end-to-end test khác nhau thế nào? Kim tự tháp kiểm thử là gì?

- **Unit test**: kiểm tra một đơn vị logic tách biệt, phụ thuộc được giả lập; chạy rất nhanh.
- **Integration test**: kiểm tra phối hợp với thành phần thật (DB, HTTP pipeline).
- **E2E test**: đi qua toàn hệ thống như người dùng thật; chậm, dễ chập chờn.

Kim tự tháp: nhiều unit test, ít integration hơn, rất ít E2E. Một số team chọn mô hình "testing trophy" coi trọng integration test hơn vì nó phản ánh hành vi thật tốt hơn.

### [TB] Mock, stub và fake khác nhau thế nào?

- **Stub**: trả về dữ liệu dựng sẵn để test chạy được (`repo.GetById` trả về một đơn hàng).
- **Mock**: dùng để **kiểm tra tương tác** (đã gọi `emailSender.Send` đúng một lần chưa).
- **Fake**: một cài đặt đơn giản nhưng chạy thật (repository lưu trong bộ nhớ, `FakeTimeProvider`).

Mock quá nhiều làm test bám vào chi tiết cài đặt, refactor là gãy test. Nên ưu tiên kiểm tra **kết quả đầu ra/trạng thái** hơn là kiểm tra đã gọi method nào. Thư viện .NET: Moq, NSubstitute, FakeItEasy.

### [TB] TDD là gì? Bạn có áp dụng không?

Chu trình **Red → Green → Refactor**: viết test thất bại trước, viết code tối thiểu để test qua, rồi dọn dẹp code.

Lợi ích: thiết kế hướng tới khả năng test (phụ thuộc rõ ràng), có lưới an toàn khi refactor, test đóng vai trò tài liệu hành vi. Thực tế không cần áp dụng cứng nhắc: rất hợp cho logic nghiệp vụ và sửa bug (viết test tái hiện bug trước), ít hợp cho UI hoặc khi đang thử nghiệm ý tưởng.

### [TB] Một unit test tốt có những đặc điểm gì?

- Theo mẫu **Arrange – Act – Assert**, mỗi test kiểm tra một hành vi.
- Tên mô tả hành vi: `Withdraw_WhenBalanceInsufficient_ThrowsException`.
- **FIRST**: Fast, Isolated (độc lập thứ tự), Repeatable (không phụ thuộc giờ hệ thống, mạng → inject `TimeProvider`), Self-validating, Timely.
- Không chứa logic rẽ nhánh; dùng `[Theory]`/`[InlineData]` cho nhiều bộ dữ liệu.
- Kiểm tra qua API công khai, không test method private.

### [NC] Code coverage cao có đồng nghĩa với chất lượng tốt không?

Không. Coverage chỉ cho biết dòng code **đã được chạy**, không cho biết đã được **kiểm tra đúng** hay chưa: test không có assert vẫn đạt 100%.

Dùng coverage để tìm **vùng chưa được test**, không dùng làm mục tiêu tuyệt đối (đuổi theo con số dẫn tới test vô nghĩa). Đánh giá chất lượng test tốt hơn bằng **mutation testing** (Stryker.NET): cố ý sửa sai code, test tốt phải phát hiện được.

### [NC] Làm sao đưa một codebase legacy rối rắm về trạng thái dễ bảo trì?

1. Hiểu trước, sửa sau: đo đạc (lỗi tập trung ở đâu, file nào hay thay đổi — "hotspot").
2. Viết **characterization test** quanh vùng sẽ sửa.
3. Tìm "seam" để chèn phụ thuộc (tách interface, constructor injection) theo kỹ thuật trong *Working Effectively with Legacy Code*.
4. Refactor từng bước nhỏ, có test bảo vệ, đi kèm công việc nghiệp vụ thực tế.
5. Tính năng mới đặt ở module sạch bên cạnh (Strangler Fig).
6. Thống nhất quy ước, bật analyzer/lint trong CI để không thêm nợ mới.

Không đề xuất viết lại toàn bộ khi chưa hiểu hết nghiệp vụ ẩn trong code cũ.

### [NC] Technical debt là gì? Bạn thuyết phục quản lý dành thời gian xử lý nó thế nào?

Technical debt là các đánh đổi (có chủ đích hoặc vô tình) làm việc thay đổi về sau tốn kém hơn. Giống nợ thật: có "lãi" là thời gian phát triển chậm dần và lỗi tăng dần.

Thuyết phục bằng **ngôn ngữ kinh doanh và số liệu**: thời gian ra mắt tính năng chậm dần, tỉ lệ lỗi sau phát hành, thời gian onboarding người mới. Đề xuất cụ thể: dành một tỉ lệ cố định mỗi sprint (ví dụ 15–20%), gắn việc trả nợ với tính năng sắp làm ở cùng khu vực, ghi nợ thành hạng mục trong backlog có mức ưu tiên.

### [NC] CQS và CQRS khác nhau thế nào?

- **CQS** (Command Query Separation, cấp method): method hoặc **thay đổi trạng thái** (command, không trả dữ liệu) hoặc **trả dữ liệu** (query, không có tác dụng phụ), không làm cả hai.
- **CQRS** (cấp kiến trúc): tách hẳn **mô hình ghi** và **mô hình đọc**. Mô hình ghi giàu nghiệp vụ, đảm bảo nhất quán; mô hình đọc tối ưu cho hiển thị (DTO phẳng, có thể dùng Dapper, view, thậm chí DB riêng được cập nhật qua event).

CQRS không bắt buộc đi kèm Event Sourcing hay hai database. Mức nhẹ (handler đọc/ghi riêng trên cùng DB) đã mang lại nhiều lợi ích.

### [CB] Interface Segregation: cho ví dụ vi phạm và cách sửa.

```csharp
public interface IWorker { void Work(); void Eat(); void AttendMeeting(); }
public class Robot : IWorker { public void Eat() => throw new NotSupportedException(); ... }
```
`Robot` bị ép cài method không dùng tới. Sửa: tách thành `IWorkable`, `IFeedable`, `IMeetingAttendee`; mỗi class chỉ cài phần cần.

Trong thực tế: tách `IReadRepository` / `IWriteRepository`, hoặc interface theo nhu cầu của **phía sử dụng** (role interface) thay vì một interface lớn mô tả mọi thứ class có thể làm.

### [TB] Law of Demeter (nguyên tắc ít hiểu biết nhất) là gì?

Một method chỉ nên gọi tới: chính object đó, tham số của nó, object nó tạo ra, và các thành phần trực tiếp của nó — "chỉ nói chuyện với bạn thân, không nói chuyện với người lạ".

Vi phạm: `order.Customer.Address.City.Name` — nơi gọi phụ thuộc vào cả chuỗi cấu trúc bên trong; đổi cấu trúc `Address` là vỡ nhiều nơi. Sửa: `order.ShippingCityName()` hoặc truyền đúng dữ liệu cần thiết. Nguyên tắc này đi cùng "Tell, don't ask": bảo object làm việc thay vì lấy dữ liệu của nó ra để tự quyết định.

### [TB] Immutability (bất biến) mang lại lợi ích gì? Áp dụng trong C# thế nào?

Object bất biến không đổi sau khi tạo → an toàn khi dùng chung giữa nhiều thread, dễ suy luận (không bị sửa "sau lưng"), dùng làm key cho dictionary an toàn, dễ test.

Trong C#: `record` + `init` property, biểu thức `with` để tạo bản sao đã sửa, `readonly struct`, field `readonly`, collection bất biến (`ImmutableList<T>`, `FrozenDictionary` cho dữ liệu chỉ đọc), phơi ra `IReadOnlyList<T>` thay vì `List<T>`. Đánh đổi: tạo nhiều object hơn; với entity có vòng đời và trạng thái thay đổi thì dùng đóng gói thay vì bất biến hoàn toàn.
