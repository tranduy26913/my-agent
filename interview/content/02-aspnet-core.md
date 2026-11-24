---
title: ASP.NET Core Web API
description: Middleware, DI, routing, filter, xác thực/phân quyền, cấu hình, hiệu năng và bảo mật API.
group: .NET Backend
---

### [CB] Pipeline xử lý request trong ASP.NET Core diễn ra thế nào?

Request đi qua **Kestrel** (web server tích hợp, có thể đứng sau IIS/Nginx/YARP) → chuỗi **middleware** theo thứ tự đăng ký trong `Program.cs` → **endpoint** (controller action hoặc minimal API) → response đi ngược lại qua các middleware.

Thứ tự điển hình:
```csharp
app.UseExceptionHandler();
app.UseHttpsRedirection();
app.UseStaticFiles();
app.UseRouting();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
```
Sai thứ tự (ví dụ `UseAuthorization` trước `UseAuthentication`) là lỗi phổ biến.

### [CB] Middleware là gì? Viết một middleware tùy chỉnh thế nào?

Middleware là một thành phần trong pipeline, nhận `HttpContext`, có thể xử lý trước, gọi `next()` để chuyển tiếp, xử lý sau, hoặc **chặn ngắn** (không gọi `next`).

```csharp
public class TimingMiddleware(RequestDelegate next, ILogger<TimingMiddleware> log)
{
    public async Task InvokeAsync(HttpContext ctx)
    {
        var sw = Stopwatch.StartNew();
        await next(ctx);
        log.LogInformation("{Path} {Ms}ms", ctx.Request.Path, sw.ElapsedMilliseconds);
    }
}
app.UseMiddleware<TimingMiddleware>();
```
Middleware là singleton theo vòng đời app, nên muốn dùng service scoped thì nhận nó làm tham số của `InvokeAsync`, không nhận qua constructor.

### [CB] Ba vòng đời service trong DI: Transient, Scoped, Singleton khác nhau thế nào?

- **Transient**: mỗi lần resolve tạo một instance mới. Hợp với service nhẹ, không có state.
- **Scoped**: một instance cho mỗi request HTTP. `DbContext` mặc định là scoped.
- **Singleton**: một instance cho cả ứng dụng. Phải thread-safe (cache, cấu hình, `HttpClient` factory).

Lỗi **captive dependency**: singleton nhận một service scoped qua constructor → service scoped bị giữ mãi, ví dụ DbContext dùng chung giữa nhiều request. Bật `ValidateScopes` (mặc định ở môi trường Development) để bắt lỗi này.

### [CB] Controller-based API và Minimal API khác nhau thế nào?

- **Controller**: class kế thừa `ControllerBase`, có `[ApiController]`, model binding, filter, convention. Hợp với API lớn, nhiều action, team quen MVC.
- **Minimal API**: `app.MapGet("/users/{id}", (int id, IUserService s) => ...)`, ít boilerplate, khởi động nhanh hơn, hợp với microservice nhỏ. Từ .NET 7 có `MapGroup`, endpoint filter, `TypedResults`.

Cả hai dùng chung routing, DI, auth. Chọn theo quy mô và quy ước của team.

### [CB] `[ApiController]` mang lại những gì?

- Tự trả **400 ValidationProblemDetails** khi `ModelState` không hợp lệ, không cần `if (!ModelState.IsValid)`.
- Suy luận nguồn binding: kiểu phức tạp lấy từ body, tham số trong route lấy từ route…
- Bắt buộc dùng attribute routing.
- Lỗi trả về theo chuẩn `ProblemDetails` (RFC 7807).

### [CB] Phân biệt route parameter, query string, body và header trong model binding?

- `[FromRoute]`: `/orders/{id}` → định danh tài nguyên.
- `[FromQuery]`: `/orders?status=paid&page=2` → lọc, phân trang, sắp xếp.
- `[FromBody]`: JSON gửi kèm POST/PUT. Mỗi action chỉ có **một** tham số từ body.
- `[FromHeader]`: ví dụ `Idempotency-Key`, `X-Correlation-Id`.
- `[FromServices]`: lấy từ DI.

### [CB] Các HTTP method và status code thường dùng trong REST API?

- `GET` (đọc, idempotent), `POST` (tạo), `PUT` (thay toàn bộ, idempotent), `PATCH` (sửa một phần), `DELETE` (xóa, idempotent).
- `200 OK`, `201 Created` (kèm header `Location`), `204 No Content`.
- `400` dữ liệu sai, `401` chưa xác thực, `403` không đủ quyền, `404` không tìm thấy, `409` xung đột (trùng, sai version), `422` sai nghiệp vụ, `429` vượt giới hạn tần suất.
- `500` lỗi server, `503` tạm không phục vụ được.

### [CB] Cấu hình trong ASP.NET Core được nạp từ đâu? Options pattern là gì?

Nguồn theo thứ tự ưu tiên tăng dần: `appsettings.json` → `appsettings.{Environment}.json` → User Secrets (dev) → biến môi trường → tham số dòng lệnh. Nguồn sau ghi đè nguồn trước. Biến môi trường dùng `__` cho cấp con: `ConnectionStrings__Default`.

**Options pattern**: bind một section vào class có kiểu:
```csharp
builder.Services.AddOptions<SmtpOptions>()
    .BindConfiguration("Smtp").ValidateDataAnnotations().ValidateOnStart();
```
- `IOptions<T>`: đọc một lần (singleton).
- `IOptionsSnapshot<T>`: đọc lại mỗi request (scoped).
- `IOptionsMonitor<T>`: nhận thông báo khi cấu hình đổi (singleton).

### [TB] Filter trong ASP.NET Core có những loại nào? Khác middleware ở đâu?

Thứ tự: **Authorization** → **Resource** → (model binding) → **Action** → **Exception** → **Result**.

Khác middleware: filter chạy **trong** MVC, biết action nào đang chạy, truy cập được tham số đã bind và `ModelState`. Middleware chạy cho mọi request, không biết controller.

Dùng filter cho: kiểm tra nghiệp vụ theo action, audit log theo action, chuẩn hóa response. Dùng middleware cho: log mọi request, correlation id, xử lý exception toàn cục.

### [TB] Xử lý exception toàn cục thế nào cho đúng?

- .NET 8: cài `IExceptionHandler`, đăng ký bằng `AddExceptionHandler<T>()` + `AddProblemDetails()` + `app.UseExceptionHandler()`.
- Ánh xạ exception nghiệp vụ sang status phù hợp (`NotFoundException` → 404, `ValidationException` → 400), còn lại trả 500.
- Trả về `ProblemDetails` kèm `traceId`; **không** lộ stack trace ra ngoài ở môi trường production.
- Log đầy đủ exception ở server.

Nhiều team ưu tiên dùng **Result pattern** cho lỗi nghiệp vụ dự kiến được, chỉ dùng exception cho tình huống bất thường.

### [TB] Authentication và Authorization khác nhau thế nào? Cấu hình JWT Bearer ra sao?

- **Authentication**: xác định *bạn là ai* (đọc token/cookie → tạo `ClaimsPrincipal`).
- **Authorization**: quyết định *bạn được làm gì*.

```csharp
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(o => {
        o.Authority = "https://idp.example.com";
        o.Audience = "orders-api";
    });
```
API kiểm tra chữ ký (qua JWKS của nhà cung cấp danh tính), `iss`, `aud`, `exp`. Đặt `[Authorize]` trên controller và `[AllowAnonymous]` cho ngoại lệ.

### [TB] Role-based, claims-based và policy-based authorization khác nhau thế nào?

- **Role**: `[Authorize(Roles = "Admin")]`, đơn giản nhưng thô.
- **Claims/Policy**: định nghĩa policy dùng lại được:
```csharp
builder.Services.AddAuthorization(o =>
    o.AddPolicy("CanApprove", p => p.RequireClaim("permission", "order.approve")));
```
- **Resource-based**: quyết định dựa trên chính dữ liệu (chỉ chủ đơn được sửa đơn) → cài `AuthorizationHandler<TRequirement, TResource>` và gọi `IAuthorizationService.AuthorizeAsync(user, order, "Owner")` trong action.

### [TB] JWT gồm những phần nào? Access token và refresh token khác nhau thế nào?

JWT = `header.payload.signature`, mã hóa Base64Url. Payload **chỉ được ký, không được mã hóa** → ai cũng đọc được, không bao giờ đặt bí mật trong đó.

- **Access token**: sống ngắn (5–15 phút), gửi kèm mỗi request, stateless.
- **Refresh token**: sống dài, chỉ dùng để xin access token mới, lưu an toàn (cookie HttpOnly), nên **xoay vòng** (rotation) và thu hồi được.

Thu hồi JWT trước hạn rất khó vì nó stateless → giữ thời hạn ngắn, hoặc kiểm tra một danh sách thu hồi.

### [TB] `HttpClient` nên dùng thế nào? Vì sao không `new HttpClient()` trong mỗi request?

Tạo mới và dispose liên tục gây **cạn socket** (socket nằm ở trạng thái TIME_WAIT). Dùng một instance static duy nhất thì lại không nhận thay đổi DNS.

Cách đúng: `IHttpClientFactory`:
```csharp
builder.Services.AddHttpClient<PaymentClient>(c => c.BaseAddress = new("https://pay.api/"))
    .AddStandardResilienceHandler(); // retry, timeout, circuit breaker (.NET 8)
```
Factory quản lý pool handler và xoay vòng chúng định kỳ.

### [TB] Validation dữ liệu đầu vào: DataAnnotations hay FluentValidation?

- **DataAnnotations** (`[Required]`, `[Range]`, `[EmailAddress]`): có sẵn, tích hợp với `[ApiController]`, hợp với rule đơn giản.
- **FluentValidation**: rule viết bằng code, dễ test, xử lý được rule phức tạp và có điều kiện, tách khỏi model.

Phân biệt **validation đầu vào** (định dạng, bắt buộc) đặt ở tầng API với **quy tắc nghiệp vụ** (số dư đủ không) đặt ở tầng domain/service.

### [TB] Phân trang, lọc và sắp xếp trong API nên thiết kế thế nào?

- **Offset** (`?page=3&size=20`): đơn giản, nhảy trang được, nhưng chậm ở trang sâu (`OFFSET` lớn) và bị trùng/sót bản ghi khi dữ liệu thay đổi.
- **Keyset/cursor** (`?after=12345&size=20` → `WHERE Id > 12345 ORDER BY Id`): nhanh và ổn định, hợp với cuộn vô hạn, nhưng không nhảy trang tùy ý.
- Luôn giới hạn `size` tối đa; chỉ cho sắp xếp theo whitelist các cột (tránh injection, tránh cột không có index).
- Trả về metadata: tổng số bản ghi (nếu cần) hoặc `nextCursor`.

### [TB] Versioning API có những cách nào?

- URL: `/api/v1/orders` (rõ ràng, dễ cache, phổ biến nhất).
- Query string: `?api-version=1.0`.
- Header: `api-version: 1.0` hoặc media type.

Dùng thư viện `Asp.Versioning`. Nguyên tắc: thêm field mới không phải là breaking change; đổi tên hoặc xóa field, đổi kiểu dữ liệu thì phải lên version; báo trước khi ngừng hỗ trợ (header `Deprecation`/`Sunset`).

### [TB] CORS là gì? Cấu hình thế nào cho an toàn?

Trình duyệt chặn JavaScript gọi API khác origin (scheme + host + port) trừ khi server trả header cho phép. Với request "không đơn giản", trình duyệt gửi **preflight** `OPTIONS` trước.

```csharp
builder.Services.AddCors(o => o.AddPolicy("spa", p =>
    p.WithOrigins("https://app.example.com").AllowAnyHeader().AllowAnyMethod().AllowCredentials()));
```
Không được dùng `AllowAnyOrigin()` cùng với `AllowCredentials()` (bị cấm). CORS **không** phải cơ chế bảo mật server: nó chỉ bảo vệ người dùng trên trình duyệt, còn curl hay Postman vẫn gọi được.

### [TB] Caching trong ASP.NET Core có những lựa chọn nào?

- **In-memory** (`IMemoryCache`): nhanh, nhưng mỗi instance một bản → không nhất quán khi chạy nhiều instance.
- **Distributed** (`IDistributedCache` với Redis): dùng chung giữa các instance.
- **HybridCache** (.NET 9): hai tầng L1 + L2, chống "cache stampede".
- **Output caching** (.NET 7+): cache cả response ở server, có tag để xóa theo nhóm.
- **Response caching / HTTP cache**: header `Cache-Control`, `ETag` để client/CDN cache.

Luôn có chiến lược làm mất hiệu lực: TTL, xóa khi dữ liệu thay đổi.

### [TB] Background job trong ASP.NET Core làm thế nào?

- `BackgroundService`/`IHostedService`: việc chạy nền đơn giản, sống cùng app. Muốn dùng DbContext thì tạo scope (`IServiceScopeFactory.CreateScope()`) vì hosted service là singleton.
- Hàng đợi trong RAM bằng `Channel<T>` cho việc nhẹ.
- Việc cần bền vững, retry, lập lịch, dashboard: **Hangfire**, **Quartz.NET**, hoặc đẩy message lên queue (RabbitMQ, Azure Service Bus) cho worker riêng xử lý.

Việc chỉ nằm trong RAM sẽ mất khi app restart hoặc deploy, nên việc quan trọng phải được lưu bền.

### [TB] Logging có cấu trúc (structured logging) là gì? Vì sao quan trọng?

```csharp
log.LogInformation("Order {OrderId} paid by {UserId}", orderId, userId);
```
Log ghi kèm các trường có tên (`OrderId`, `UserId`) thay vì chỉ một chuỗi đã nối sẵn → truy vấn và lọc được trên Seq, Elasticsearch, Application Insights.

Lưu ý: **không** dùng string interpolation trong message template (mất cấu trúc, tốn cấp phát); không log dữ liệu nhạy cảm (mật khẩu, token, số thẻ); gắn correlation id/trace id để nối log giữa các service.

### [TB] Health check dùng để làm gì?

`builder.Services.AddHealthChecks().AddSqlServer(cs).AddRedis(...)` và `app.MapHealthChecks("/health")`.

Tách hai loại:
- **Liveness** (`/health/live`): process còn sống không → orchestrator restart container nếu lỗi.
- **Readiness** (`/health/ready`): đã sẵn sàng nhận traffic chưa (DB, cache kết nối được) → load balancer ngừng gửi request nếu lỗi.

Không đưa phụ thuộc bên ngoài vào liveness, nếu không DB chập chờn sẽ khiến mọi pod bị restart dây chuyền.

### [NC] Rate limiting trong .NET 7+ cấu hình thế nào? Có những thuật toán nào?

```csharp
builder.Services.AddRateLimiter(o => o.AddFixedWindowLimiter("api", l => {
    l.PermitLimit = 100; l.Window = TimeSpan.FromMinutes(1);
}));
app.UseRateLimiter();
app.MapControllers().RequireRateLimiting("api");
```
Thuật toán: **Fixed window**, **Sliding window**, **Token bucket** (cho phép bùng nổ ngắn), **Concurrency** (giới hạn số request đồng thời). Có thể phân vùng theo user/IP/API key. Trả `429` kèm `Retry-After`.

Khi chạy nhiều instance, limiter trong RAM chỉ đếm cục bộ → cần giới hạn ở API gateway hoặc dùng Redis.

### [NC] Idempotency trong API là gì? Cài đặt cho POST thế nào?

Gọi một thao tác nhiều lần cho kết quả như gọi một lần. Rất quan trọng với thanh toán: client timeout rồi retry không được tạo hai giao dịch.

Cách làm: client gửi header `Idempotency-Key` (UUID). Server lưu `(key, hash request, response)`:
- Key mới → xử lý, lưu response.
- Key đã có và request giống → trả lại response cũ.
- Key đã có nhưng request khác → trả `422`/`409`.

Cần ràng buộc unique ở DB hoặc khóa phân tán để hai request trùng key đến cùng lúc không cùng được xử lý.

### [NC] Bảo vệ API khỏi các lỗ hổng OWASP phổ biến thế nào?

- **Injection**: dùng tham số hóa (EF/Dapper parameter), không nối chuỗi SQL.
- **Broken access control / IDOR**: luôn kiểm tra tài nguyên có thuộc về user không, không chỉ kiểm tra đã đăng nhập.
- **Mass assignment**: bind vào DTO riêng, không bind thẳng vào entity (tránh client gửi `IsAdmin=true`).
- Bí mật để trong Key Vault hoặc biến môi trường, không commit vào git.
- HTTPS + HSTS, giới hạn kích thước request, rate limit, header bảo mật.
- **SSRF**: kiểm soát URL mà server sẽ gọi ra ngoài.
- Log sự kiện bảo mật nhưng không log dữ liệu nhạy cảm.

### [NC] Làm sao tăng hiệu năng một API .NET đang chậm?

Đo trước, tối ưu sau:
1. Xác định chỗ chậm bằng tracing (OpenTelemetry, Application Insights), `dotnet-trace`, `dotnet-counters`.
2. Thường nằm ở DB: N+1 query, thiếu index, kéo dư cột → `AsNoTracking`, projection `Select`, index phù hợp.
3. Cache dữ liệu đọc nhiều, ít đổi.
4. Bỏ sync-over-async, gọi song song các phụ thuộc độc lập bằng `Task.WhenAll`.
5. Nén response, phân trang, tránh trả payload lớn.
6. Giảm cấp phát ở đường nóng (`Span`, pooling, System.Text.Json source gen).

Đo lại sau mỗi thay đổi bằng benchmark/load test (k6, NBomber).

### [NC] `IServiceProvider` và Service Locator: vì sao bị xem là anti-pattern?

Inject `IServiceProvider` rồi gọi `GetService<T>()` khắp nơi làm **phụ thuộc bị ẩn** (nhìn constructor không biết class cần gì), khó test, và lỗi thiếu đăng ký chỉ lộ ra lúc chạy.

Trường hợp hợp lệ: factory cần tạo service theo tham số runtime, singleton cần tạo scope (`IServiceScopeFactory`), code hạ tầng. .NET 8 có **keyed services** (`[FromKeyedServices("redis")]`) để chọn cài đặt theo khóa mà không cần service locator.

### [NC] Làm sao viết integration test cho Web API?

Dùng `WebApplicationFactory<Program>` để dựng toàn bộ app trong bộ nhớ và gọi bằng `HttpClient` thật:
```csharp
public class OrdersTests(WebApplicationFactory<Program> f) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact] public async Task Get_returns_200() {
        var res = await f.CreateClient().GetAsync("/api/orders/1");
        res.EnsureSuccessStatusCode();
    }
}
```
Thay phụ thuộc trong `ConfigureTestServices`. Dùng DB thật trong container (**Testcontainers**) thay vì InMemory provider, vì InMemory không giống SQL thật (không có transaction, ràng buộc). Dùng Respawn để dọn dữ liệu giữa các test.

### [NC] OpenTelemetry trong .NET: trace, metric, log nối với nhau thế nào?

- **Trace**: một request đi qua nhiều service tạo thành cây các **span**. .NET dùng `Activity`/`ActivitySource`.
- **Metric**: số đo tổng hợp (request/giây, độ trễ p95) qua `Meter`.
- **Log**: gắn `TraceId`/`SpanId` để từ một log nhảy tới đúng trace.

Ngữ cảnh truyền giữa service qua header W3C `traceparent`. Cấu hình `AddOpenTelemetry().WithTracing(...).WithMetrics(...)` cùng instrumentation cho ASP.NET Core, HttpClient, EF Core, rồi export qua OTLP tới Jaeger, Tempo, Grafana hoặc Azure Monitor.
