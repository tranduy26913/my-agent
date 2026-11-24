---
title: C# & .NET
description: Kiểu dữ liệu, bộ nhớ, generic, LINQ, async/await, GC, các tính năng C# hiện đại.
group: .NET Backend
---

### [CB] Phân biệt .NET Framework, .NET Core và .NET (5+)?

- **.NET Framework** (1.0–4.8.x): chỉ chạy Windows, gắn với hệ điều hành, hiện chỉ còn bảo trì. Có WebForms, WCF server, WinForms/WPF.
- **.NET Core** (1.0–3.1): viết lại, mã nguồn mở, chạy đa nền tảng, hiệu năng cao, triển khai side-by-side.
- **.NET 5+** (5, 6, 7, 8, 9…): hợp nhất dòng Core thành một nền tảng duy nhất. Bản số chẵn là **LTS** (3 năm hỗ trợ), bản lẻ là STS.

Câu trả lời ăn điểm: nêu được lý do chọn .NET 8 (LTS) cho dự án mới, và khi nào vẫn phải giữ .NET Framework (phụ thuộc WebForms, WCF server, thư viện COM cũ).

### [CB] CLR, IL và JIT là gì?

- Code C# được biên dịch thành **IL** (Intermediate Language) nằm trong assembly (.dll/.exe).
- **CLR** (Common Language Runtime) nạp assembly, quản lý bộ nhớ (GC), kiểm tra kiểu, xử lý exception, bảo mật.
- **JIT** dịch IL sang mã máy lúc chạy, theo từng method khi gọi lần đầu. .NET hiện đại có **tiered compilation** (dịch nhanh trước, tối ưu sau) và **Native AOT** (biên dịch sẵn ra mã máy, khởi động nhanh, không cần JIT).

Vì mọi ngôn ngữ .NET (C#, VB.NET, F#) đều ra IL nên chúng dùng chung thư viện với nhau được.

### [CB] Value type và reference type khác nhau thế nào?

| | Value type | Reference type |
|---|---|---|
| Ví dụ | `int`, `double`, `bool`, `struct`, `enum` | `class`, `string`, `array`, `delegate`, `record` |
| Biến chứa | Chính giá trị | Tham chiếu tới object trên heap |
| Gán `a = b` | Sao chép giá trị | Sao chép tham chiếu (cùng trỏ một object) |
| Mặc định | `0`/`false` | `null` |

Lưu ý: "value type nằm trên stack" chỉ đúng với biến cục bộ. Value type là field của một class thì nằm trên heap cùng object đó.

### [CB] Boxing và unboxing là gì? Vì sao nên tránh?

- **Boxing**: chuyển value type thành `object` (hoặc interface) → cấp phát object mới trên heap và copy giá trị vào.
- **Unboxing**: ép ngược từ `object` về value type → kiểm tra kiểu và copy ra.

```csharp
int x = 42;
object o = x;      // boxing
int y = (int)o;    // unboxing
```

Tốn cấp phát và tạo áp lực cho GC. Hay gặp khi dùng collection không generic (`ArrayList`), `string.Format` với value type, hoặc gọi method interface trên struct. Dùng generic (`List<int>`) để tránh.

### [CB] `string` là immutable nghĩa là gì? Khi nào dùng `StringBuilder`?

Mọi thao tác "sửa" `string` (nối, `Replace`, `ToUpper`) đều tạo ra chuỗi mới, chuỗi cũ không đổi. Nhờ vậy string an toàn khi chia sẻ giữa các thread và dùng làm key cho dictionary được.

Nối chuỗi trong vòng lặp bằng `+` tạo ra rất nhiều object rác → dùng `StringBuilder` (bộ đệm có thể thay đổi). Với vài phép nối cố định thì `+` hoặc interpolation `$"..."` là đủ, compiler đã tối ưu.

### [CB] Phân biệt `const`, `readonly` và `static readonly`?

- `const`: hằng lúc biên dịch, phải là kiểu nguyên thủy hoặc string, giá trị được **chép thẳng vào assembly gọi nó**. Đổi giá trị mà không build lại assembly gọi thì nó vẫn dùng giá trị cũ.
- `readonly`: gán ở khai báo hoặc trong constructor, mỗi instance một giá trị.
- `static readonly`: gán một lần cho cả kiểu, lúc chạy, dùng được với mọi kiểu (ví dụ `static readonly HttpClient`).

Quy tắc: giá trị public có thể đổi theo phiên bản thì dùng `static readonly` thay cho `const`.

### [CB] `ref`, `out` và `in` khác nhau thế nào?

Cả ba đều truyền **tham chiếu tới biến**, không copy.

- `ref`: biến phải được gán trước khi truyền; method có thể đọc và sửa.
- `out`: không cần gán trước; method **bắt buộc** gán trước khi return. Mẫu thường gặp: `int.TryParse(s, out var n)`.
- `in`: chỉ đọc, dùng để truyền struct lớn mà không phải copy.

### [CB] Abstract class và interface khác nhau thế nào? Khi nào dùng cái nào?

- **Abstract class**: có state (field), constructor, code dùng chung; một class chỉ kế thừa **một** abstract class. Dùng khi các lớp con có quan hệ "là một" và chia sẻ cài đặt.
- **Interface**: hợp đồng hành vi; một class cài **nhiều** interface. Từ C# 8 có default implementation, nhưng vẫn không có field instance.

Thực tế: ưu tiên interface cho các phụ thuộc (để DI và mock khi test); dùng abstract class làm base có sẵn logic chung (ví dụ `BaseRepository<T>`).

### [CB] `virtual`, `override`, `new` và `sealed` dùng để làm gì?

- `virtual`: cho phép lớp con ghi đè method.
- `override`: ghi đè thật sự, gọi qua tham chiếu kiểu cha vẫn chạy bản của con (đa hình).
- `new`: **che** method cha (method hiding). Gọi qua kiểu cha sẽ chạy bản của cha → dễ gây bug, nên tránh.
- `sealed`: chặn kế thừa class, hoặc chặn override tiếp một method.

```csharp
Base b = new Derived();
b.Run(); // override → Derived.Run; new → Base.Run
```

### [CB] `==` và `Equals` khác nhau thế nào?

- Với reference type, mặc định cả hai đều so sánh **tham chiếu**.
- `string` overload cả hai để so sánh **nội dung**.
- `record` tự sinh `Equals`/`==` so sánh theo giá trị các thuộc tính.
- `==` được quyết định lúc biên dịch theo kiểu khai báo, còn `Equals` là virtual (quyết định lúc chạy). Ví dụ `object a = "x"; object b = new string('x',1); a == b` cho `false`, còn `a.Equals(b)` cho `true`.

Khi override `Equals` thì phải override cả `GetHashCode`, nếu không object sẽ bị sai khi làm key trong `Dictionary`/`HashSet`.

### [CB] `IEnumerable<T>`, `ICollection<T>`, `IList<T>` và `IQueryable<T>` khác nhau thế nào?

- `IEnumerable<T>`: chỉ duyệt tuần tự (`foreach`), chạy trì hoãn (lazy).
- `ICollection<T>`: thêm `Count`, `Add`, `Remove`.
- `IList<T>`: thêm truy cập theo chỉ số `[i]`, `Insert`.
- `IQueryable<T>`: giữ **expression tree**, để provider (EF Core) dịch thành SQL. Lọc trên `IQueryable` thì chạy ở database; lỡ gọi `AsEnumerable()`/`ToList()` trước rồi mới lọc thì cả bảng bị kéo về RAM.

Nguyên tắc cho tham số: nhận kiểu hẹp nhất đủ dùng, thường là `IEnumerable<T>` hoặc `IReadOnlyList<T>`.

### [CB] Generic là gì? `where T : ...` dùng để làm gì?

Generic cho phép viết code an toàn kiểu, dùng lại cho nhiều kiểu mà không cần ép kiểu hay boxing: `List<T>`, `Repository<T>`.

Constraint giới hạn `T` để dùng được các thành viên của nó:

```csharp
public T Create<T>() where T : class, IEntity, new() => new T();
```

Các constraint hay dùng: `class`, `struct`, `new()`, `notnull`, `unmanaged`, tên base class hoặc interface.

### [TB] Deferred execution trong LINQ là gì? Nêu một lỗi hay gặp.

Truy vấn LINQ chỉ là **mô tả**, chưa chạy cho tới khi bị duyệt (`foreach`, `ToList`, `Count`, `First`…).

Lỗi hay gặp:
- **Duyệt nhiều lần**: gọi `query.Count()` rồi `foreach` → chạy truy vấn (hoặc gọi DB) hai lần. Cách sửa: `ToList()` một lần.
- **Biến bị capture đổi giá trị** sau khi định nghĩa truy vấn mà trước khi chạy → kết quả khác với dự định.
- **DbContext đã dispose** khi truy vấn mới thực sự chạy.

### [TB] `Select` và `SelectMany` khác nhau thế nào?

- `Select`: mỗi phần tử ra một kết quả → `IEnumerable<List<Order>>` nếu chọn danh sách con.
- `SelectMany`: làm phẳng → `IEnumerable<Order>`.

```csharp
var allOrders = customers.SelectMany(c => c.Orders);
```

Câu hỏi kèm hay gặp: `First` và `FirstOrDefault` và `Single`. `Single` ném lỗi nếu có hơn một phần tử, dùng khi dữ liệu bắt buộc phải là duy nhất.

### [TB] Delegate, `Func`, `Action` và `event` là gì?

- **Delegate**: kiểu đại diện cho tham chiếu tới method (giống con trỏ hàm nhưng an toàn kiểu), có thể multicast.
- `Func<T1, TResult>`: delegate có giá trị trả về; `Action<T>`: không trả về; `Predicate<T>`: trả về `bool`.
- `event`: bọc delegate lại để **bên ngoài chỉ được `+=`/`-=`**, không gán đè hay tự gọi (invoke) được. Đây là nền của mô hình publisher/subscriber trong WinForms.

Rò rỉ bộ nhớ kinh điển: subscriber có vòng đời ngắn đăng ký event của publisher sống lâu mà không `-=` → publisher giữ subscriber mãi.

### [TB] Lambda và closure là gì? Có bẫy gì?

Lambda là hàm ẩn danh. Khi lambda dùng biến bên ngoài, compiler tạo một class ẩn chứa biến đó (**closure**). Biến bị capture **theo tham chiếu**, không phải giá trị.

```csharp
var actions = new List<Action>();
for (int i = 0; i < 3; i++) actions.Add(() => Console.Write(i));
actions.ForEach(a => a()); // in "333"
```

Cách sửa: copy ra biến cục bộ trong vòng lặp. (`foreach` từ C# 5 đã tạo biến mới mỗi vòng nên không bị.) Closure cũng gây cấp phát, nên trong code nóng có thể dùng `static` lambda để compiler báo lỗi nếu lỡ capture.

### [TB] Garbage Collector hoạt động thế nào? Generation 0, 1, 2 và LOH là gì?

- GC dọn các object không còn được tham chiếu tới từ "root" (biến stack, static, handle).
- **Generational**: object mới vào Gen 0; sống sót qua một lần dọn thì lên Gen 1, rồi Gen 2. Dựa trên giả định phần lớn object chết trẻ, nên Gen 0 được dọn thường xuyên và rẻ.
- **LOH** (Large Object Heap): object ≥ 85.000 byte, chỉ dọn cùng Gen 2, mặc định không nén → dễ phân mảnh. Dùng `ArrayPool<T>` để tái sử dụng mảng lớn.
- Có hai chế độ Workstation/Server GC, và background GC.

Không nên gọi `GC.Collect()` thủ công trừ trường hợp rất đặc biệt.

### [TB] `IDisposable` và `using` dùng để làm gì? Finalizer khác gì?

GC chỉ quản lý bộ nhớ managed. Tài nguyên **unmanaged** (file handle, socket, kết nối DB) phải được giải phóng chủ động qua `Dispose()`.

```csharp
using var conn = new SqlConnection(cs); // tự Dispose khi ra khỏi scope
```

- `using` = `try/finally` gọi `Dispose()`.
- **Finalizer** (`~ClassName`) là lưới an toàn do GC gọi, không biết lúc nào chạy, và làm object sống thêm một chu kỳ GC.
- Mẫu Dispose chuẩn: `Dispose()` gọi `GC.SuppressFinalize(this)`. Bất đồng bộ thì dùng `IAsyncDisposable` với `await using`.

### [TB] `async`/`await` hoạt động thế nào bên dưới?

- Compiler biến method `async` thành một **state machine**. Gặp `await` một task chưa xong, method trả quyền điều khiển cho nơi gọi, đăng ký phần còn lại làm continuation.
- Với I/O (gọi HTTP, DB), **không có thread nào bị chặn** trong lúc chờ → server xử lý được nhiều request hơn với ít thread.
- Khi task xong, continuation chạy tiếp trên `SynchronizationContext` đã capture (luồng UI trong WinForms) hoặc trên thread pool (ASP.NET Core không có SynchronizationContext).

async giúp **mở rộng (scalability)**, không tự làm một thao tác chạy nhanh hơn.

### [TB] Vì sao `.Result` hoặc `.Wait()` có thể gây deadlock?

Trong môi trường có `SynchronizationContext` (WinForms, WPF, ASP.NET cũ):
1. Thread UI gọi `GetDataAsync().Result` → bị chặn chờ.
2. Bên trong, sau `await`, continuation muốn quay về đúng thread UI.
3. Thread UI đang bị chặn → hai bên chờ nhau mãi.

Cách sửa: **async xuyên suốt** (async all the way). Trong code thư viện dùng `ConfigureAwait(false)` để không capture context. ASP.NET Core không có context này nên không deadlock, nhưng `.Result` vẫn chiếm thread và gây thread pool starvation.

### [TB] `Task.WhenAll`, `Task.WhenAny` và `Parallel.ForEach` khác nhau thế nào?

- `Task.WhenAll`: chạy **đồng thời** nhiều tác vụ I/O và chờ tất cả xong. Nếu có lỗi, `await` ném exception đầu tiên; xem `task.Exception` để có đủ.
- `Task.WhenAny`: chờ tác vụ đầu tiên xong (dùng cho timeout, lấy kết quả nhanh nhất).
- `Parallel.ForEach`: cho việc **nặng CPU**, chia cho nhiều thread. Không dùng cho I/O async; khi đó dùng `Parallel.ForEachAsync` (.NET 6+) có `MaxDegreeOfParallelism`.

### [TB] `Task` và `ValueTask` khác nhau thế nào?

- `Task` là class → mỗi lần trả về là một lần cấp phát (trừ một số task được cache sẵn).
- `ValueTask` là struct → không cấp phát nếu kết quả đã có ngay (ví dụ trúng cache).

Hạn chế của `ValueTask`: chỉ được `await` **một lần**, không được await đồng thời, không gọi `.Result` khi chưa xong. Mặc định dùng `Task`; chỉ dùng `ValueTask` ở đường nóng đã đo đạc.

### [TB] `CancellationToken` dùng thế nào cho đúng?

- Truyền token xuyên suốt từ controller (`HttpContext.RequestAborted` được bind tự động) xuống service, repository, `HttpClient`, EF Core.
- Code dài chạy vòng lặp thì gọi `token.ThrowIfCancellationRequested()`.
- Hủy theo thời gian: `new CancellationTokenSource(TimeSpan.FromSeconds(5))`, hoặc gộp nhiều nguồn bằng `CreateLinkedTokenSource`.
- Bắt `OperationCanceledException` ở tầng trên, không nuốt im lặng ở tầng dưới.

### [TB] `record`, `class` và `struct` khác nhau thế nào? `record struct` là gì?

- `class`: reference type, so sánh theo tham chiếu.
- `record` (class): reference type nhưng **so sánh theo giá trị**, có `with` để copy-sửa, sinh sẵn `ToString`. Hợp cho DTO, value object, message.
- `struct`: value type, nên nhỏ (khoảng ≤ 16 byte) và bất biến.
- `record struct`: value type có các tiện ích của record.

```csharp
public record Money(decimal Amount, string Currency);
var b = a with { Amount = 20 };
```

### [TB] Nullable reference types (C# 8) giải quyết vấn đề gì?

Bật `<Nullable>enable</Nullable>` thì `string` nghĩa là "không null", còn `string?` là "có thể null". Compiler phân tích luồng code và **cảnh báo** khi dereference giá trị có thể null.

Đây chỉ là phân tích lúc biên dịch, runtime không kiểm tra. Toán tử `!` (null-forgiving) bảo compiler im lặng, nên dùng hạn chế. Giúp giảm `NullReferenceException`, lỗi phổ biến nhất trong .NET.

### [TB] Pattern matching trong C# hiện đại gồm những gì?

```csharp
string Describe(object o) => o switch
{
    null => "null",
    int n when n < 0 => "số âm",
    int => "số",
    string { Length: 0 } => "chuỗi rỗng",
    Point(var x, var y) => $"điểm {x},{y}",
    int[] [1, .., var last] => $"mảng bắt đầu bằng 1, kết thúc {last}",
    _ => "khác"
};
```

Gồm: type pattern, property pattern, positional pattern (deconstruct), relational (`< 0`), logical (`and`/`or`/`not`), list pattern (C# 11). Giúp thay chuỗi `if/else` dài và ép kiểu thủ công.

### [TB] Extension method là gì? Có giới hạn gì?

Static method trong static class, tham số đầu có `this`, cho phép "thêm" method vào một kiểu sẵn có mà không sửa hay kế thừa nó. LINQ được xây dựng hoàn toàn bằng extension method.

Giới hạn: không truy cập được thành viên private; nếu kiểu có method instance trùng chữ ký thì method instance thắng; không override được. Không nên lạm dụng để nhét logic nghiệp vụ.

### [NC] `Span<T>` và `Memory<T>` là gì? Dùng khi nào?

- `Span<T>`: một "cửa sổ" nhìn vào vùng nhớ liên tục (mảng, stack, vùng unmanaged) **không cấp phát**. Cắt (`Slice`) chuỗi hay mảng mà không copy.
- `Span<T>` là `ref struct` → chỉ sống trên stack, không làm field của class, không dùng qua `await`.
- `Memory<T>`: tương tự nhưng lưu được trên heap, dùng được trong async; khi cần thì gọi `.Span`.

Dùng cho parser, xử lý chuỗi/byte hiệu năng cao. Ví dụ `int.Parse(line.AsSpan(0, 4))` không tạo substring.

### [NC] Thread-safety: `lock`, `Interlocked`, `SemaphoreSlim` và concurrent collections, chọn cái nào?

- `lock` (Monitor): bảo vệ đoạn code đồng bộ ngắn. **Không được `await` trong `lock`**.
- `Interlocked`: thao tác nguyên tử trên một biến (`Increment`, `CompareExchange`), nhanh nhất.
- `SemaphoreSlim(1,1)` + `await WaitAsync()`: khóa trong code async; cũng dùng để giới hạn số request đồng thời.
- `ConcurrentDictionary`, `Channel<T>`: cấu trúc dữ liệu an toàn luồng, ưu tiên dùng thay vì tự khóa.

Lưu ý `ConcurrentDictionary.GetOrAdd` có thể gọi factory nhiều lần; dùng `Lazy<T>` làm value nếu factory đắt.

### [NC] Reflection là gì? Ảnh hưởng hiệu năng ra sao và có cách nào thay thế?

Reflection đọc metadata kiểu lúc chạy và gọi thành viên động (`GetType().GetProperty("Name").GetValue(obj)`). Đây là nền của DI container, serializer, ORM, test framework.

Nhược điểm: chậm, mất kiểm tra kiểu lúc biên dịch, không thân thiện với trimming/Native AOT.

Thay thế: cache `PropertyInfo`/delegate đã biên dịch (`Expression.Compile`), hoặc **Source Generator** sinh code lúc biên dịch (System.Text.Json source gen, `LoggerMessage`, Mapperly).

### [NC] Expression tree là gì? Khác gì delegate?

`Func<User,bool>` là code đã biên dịch, chỉ chạy được. `Expression<Func<User,bool>>` là **cấu trúc dữ liệu mô tả code**, có thể phân tích hoặc dịch sang ngôn ngữ khác.

EF Core nhận `Expression` từ `Where(u => u.Age > 18)` rồi dịch thành `WHERE Age > 18`. Đó là lý do một method C# tùy ý đặt trong `Where` sẽ lỗi "could not be translated". Expression cũng dùng để dựng truy vấn động (bộ lọc tìm kiếm động).

### [NC] Source Generator là gì? Lợi ích so với reflection?

Là thành phần chạy **trong lúc biên dịch**, đọc code (cây cú pháp) và sinh thêm file C#. Ví dụ: `System.Text.Json` source gen, `[LoggerMessage]`, `[GeneratedRegex]`, Mapperly, CommunityToolkit.Mvvm.

Lợi ích: không tốn chi phí reflection lúc chạy, lỗi lộ ra khi build, tương thích Native AOT và trimming. Nên viết dạng **incremental generator** để không làm chậm IDE.

### [NC] Thread pool starvation là gì? Nhận biết và xử lý thế nào?

Thread pool cạn thread rảnh vì nhiều thread bị **chặn đồng bộ** (`.Result`, `Thread.Sleep`, I/O đồng bộ). Thread pool chỉ thêm thread từ từ (khoảng vài thread mỗi giây), nên request xếp hàng, độ trễ tăng vọt dù CPU thấp.

Nhận biết: `dotnet-counters` thấy thread pool queue length tăng, số thread tăng dần; dump cho thấy nhiều thread kẹt ở `Wait`.

Xử lý: async xuyên suốt, bỏ sync-over-async. `ThreadPool.SetMinThreads` chỉ là biện pháp tạm.

### [NC] `IAsyncEnumerable<T>` dùng để làm gì?

Cho phép trả về một dãy dữ liệu **bất đồng bộ từng phần**, duyệt bằng `await foreach`. Hợp cho đọc dữ liệu lớn theo trang, stream bản ghi từ DB, hoặc stream token từ LLM.

```csharp
async IAsyncEnumerable<Order> ReadAsync([EnumeratorCancellation] CancellationToken ct)
{
    await foreach (var o in db.Orders.AsAsyncEnumerable().WithCancellation(ct))
        yield return o;
}
```

ASP.NET Core trả trực tiếp `IAsyncEnumerable` thì JSON được ghi dần ra response, không phải giữ cả danh sách trong RAM.

### [NC] Làm sao chẩn đoán memory leak trong ứng dụng .NET?

1. Theo dõi bằng `dotnet-counters` (GC heap size, Gen 2 tăng mãi không giảm).
2. Chụp dump bằng `dotnet-gcdump` hoặc `dotnet-dump`, so sánh hai thời điểm trong Visual Studio/PerfView để tìm kiểu object tăng bất thường.
3. Xem đường "GC root" giữ object.

Nguyên nhân thường gặp: event không hủy đăng ký, cache static không giới hạn, `HttpClient` tạo mới liên tục, timer không dispose, closure giữ object lớn, DbContext sống quá lâu.
