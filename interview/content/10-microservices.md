---
title: Microservices & DevOps
description: Tách service, giao tiếp đồng bộ/bất đồng bộ, Saga, API Gateway, nhất quán dữ liệu, Docker, Kubernetes, CI/CD và observability.
group: Kiến trúc & thiết kế
---

### [CB] Microservices là gì? So sánh với kiến trúc monolith.

Microservices chia hệ thống thành nhiều **service nhỏ, triển khai độc lập**, mỗi service sở hữu một năng lực nghiệp vụ và **dữ liệu riêng**, giao tiếp qua mạng.

| | Monolith | Microservices |
|---|---|---|
| Triển khai | Một khối | Từng service độc lập |
| Mở rộng | Cả khối | Từng service theo nhu cầu |
| Công nghệ | Thống nhất | Mỗi service chọn riêng được |
| Độ phức tạp vận hành | Thấp | Cao (mạng, giám sát, dữ liệu phân tán) |
| Giao dịch | ACID dễ dàng | Nhất quán cuối cùng, Saga |

Microservices giải quyết bài toán **tổ chức nhiều team** và **mở rộng độc lập**, đổi lại độ phức tạp phân tán.

### [CB] Khi nào **không** nên dùng microservices?

- Team nhỏ, sản phẩm đang giai đoạn đầu, nghiệp vụ còn thay đổi liên tục (ranh giới chưa rõ thì cắt sai, sau sửa rất tốn kém).
- Không có năng lực DevOps: CI/CD tự động, giám sát, container hóa.
- Không có nhu cầu mở rộng hoặc triển khai độc lập thật sự.

Lựa chọn hợp lý thường là **modular monolith**: một khối triển khai nhưng chia module rõ ràng theo bounded context, giao tiếp qua interface/event nội bộ; sau này tách module thành service khi cần.

### [CB] Làm sao xác định ranh giới (boundary) để tách service?

- Theo **bounded context** của DDD và năng lực nghiệp vụ (đơn hàng, thanh toán, kho, thông báo), không theo tầng kỹ thuật (không có "service DB", "service validate").
- **Event Storming** với người làm nghiệp vụ để tìm các domain event và ranh giới.
- Tiêu chí: cohesion cao bên trong, ít gọi qua lại; một tính năng thông thường chỉ nên chạm một service.
- Cân nhắc cấu trúc team (định luật Conway): mỗi service có một team sở hữu.

Dấu hiệu cắt sai: hai service luôn phải triển khai cùng lúc, gọi qua lại liên tục, chia sẻ bảng dữ liệu.

### [CB] Giao tiếp đồng bộ và bất đồng bộ giữa các service khác nhau thế nào?

- **Đồng bộ** (REST, gRPC): bên gọi chờ phản hồi. Đơn giản, hợp với truy vấn cần kết quả ngay. Nhược: **phụ thuộc thời gian chạy** — service B chết thì A lỗi theo; chuỗi gọi dài làm cộng dồn độ trễ và xác suất lỗi.
- **Bất đồng bộ** (message/event qua RabbitMQ, Kafka, Azure Service Bus): bên gửi không chờ. Ghép lỏng, chịu lỗi tốt (message nằm chờ trong queue), dễ mở rộng. Nhược: nhất quán cuối cùng, khó debug và theo dõi luồng.

Nguyên tắc: command/truy vấn cần câu trả lời ngay → đồng bộ (kèm timeout, retry, circuit breaker); thông báo "đã xảy ra việc gì" → event bất đồng bộ.

### [CB] REST và gRPC khác nhau thế nào?

- **REST/JSON trên HTTP/1.1**: phổ biến, dễ đọc, dễ debug, trình duyệt gọi trực tiếp được, cache bằng HTTP.
- **gRPC**: HTTP/2 + Protocol Buffers (nhị phân), **hợp đồng chặt** qua file `.proto`, sinh code client/server, nhanh và nhỏ gọn hơn, hỗ trợ streaming hai chiều. Nhược: trình duyệt không gọi trực tiếp được (cần gRPC-Web), khó đọc khi debug.

Thường dùng gRPC cho giao tiếp nội bộ giữa các service có yêu cầu hiệu năng, REST cho API công khai.

### [CB] API Gateway là gì? Có vai trò gì?

Điểm vào duy nhất đứng trước các service, đảm nhiệm:
- Định tuyến request tới service phù hợp.
- Xác thực (kiểm tra token), rate limiting, CORS, TLS termination.
- Gộp kết quả từ nhiều service (aggregation), chuyển đổi giao thức.
- Log, tracing tập trung.

Công cụ .NET: **YARP**, Ocelot; ngoài ra Kong, NGINX, Azure API Management. Mẫu **BFF** (Backend for Frontend): mỗi loại client (web, mobile) có một gateway riêng phù hợp nhu cầu. Tránh đưa logic nghiệp vụ vào gateway.

### [TB] Vì sao mỗi service nên có database riêng? Truy vấn dữ liệu từ nhiều service thế nào?

**Database per service** đảm bảo service độc lập: đổi schema không làm vỡ service khác, chọn loại DB phù hợp, mở rộng riêng. Dùng chung database tạo ra **ghép chặt ẩn**, biến hệ thống thành distributed monolith.

Lấy dữ liệu của service khác:
- Gọi API của service sở hữu (đơn giản, nhưng phụ thuộc thời gian chạy).
- **Sao lưu cục bộ dữ liệu cần dùng** bằng cách lắng nghe event (service Đơn hàng giữ bản sao tên và giá sản phẩm).
- **API Composition** ở gateway hoặc BFF.
- **CQRS read model**: một service tổng hợp dữ liệu từ event để phục vụ truy vấn và báo cáo.

### [TB] Saga pattern là gì? Choreography và Orchestration khác nhau thế nào?

Không có transaction ACID xuyên service → **Saga** chia giao dịch nghiệp vụ thành chuỗi transaction cục bộ; nếu một bước thất bại thì chạy các **giao dịch bù trừ** (compensating transaction) cho các bước đã xong (hoàn tiền, trả lại hàng vào kho).

- **Choreography**: mỗi service phát event, service khác lắng nghe và phản ứng. Không có điều phối trung tâm, ghép lỏng; nhưng khó nhìn thấy toàn bộ luồng, dễ thành vòng lặp event.
- **Orchestration**: một orchestrator (state machine) ra lệnh cho từng service và quyết định bước tiếp theo. Luồng rõ ràng, dễ theo dõi; orchestrator có thể thành điểm tập trung logic.

Công cụ .NET: MassTransit state machine, NServiceBus Saga, Temporal, Dapr Workflow.

### [TB] Nhất quán cuối cùng (eventual consistency) là gì? Xử lý trải nghiệm người dùng thế nào?

Sau khi cập nhật, các service/bản sao **sẽ** nhất quán sau một khoảng thời gian ngắn, không phải ngay lập tức.

Xử lý về trải nghiệm: hiển thị trạng thái trung gian ("Đơn hàng đang được xử lý"), cập nhật lạc quan trên UI, đẩy thông báo khi hoàn tất (SignalR, WebSocket), cho phép người dùng đọc lại dữ liệu chính mình vừa ghi (read-your-writes) từ nguồn chính.

Về nghiệp vụ: hỏi người làm nghiệp vụ mức độ trễ chấp nhận được; nhiều quy trình thực tế vốn đã là bất đồng bộ (thanh toán chuyển khoản, giao hàng).

### [TB] Định lý CAP là gì?

Khi xảy ra **phân vùng mạng** (Partition), hệ phân tán chỉ chọn được một trong hai:
- **Consistency**: mọi node trả về dữ liệu mới nhất (hoặc báo lỗi).
- **Availability**: mọi request đều nhận được phản hồi (có thể là dữ liệu cũ).

Vì phân vùng mạng là điều không tránh khỏi, thực chất là lựa chọn CP hay AP **khi có sự cố**. Mở rộng **PACELC**: kể cả khi không có phân vùng, vẫn phải đánh đổi giữa độ trễ (Latency) và tính nhất quán. Ví dụ: thanh toán, số dư → ưu tiên nhất quán; danh sách sản phẩm, lượt thích → ưu tiên sẵn sàng.

### [TB] Message broker: queue và pub/sub khác nhau thế nào? RabbitMQ và Kafka khác nhau ra sao?

- **Queue** (point-to-point): mỗi message chỉ được **một** consumer xử lý → chia việc cho nhiều worker.
- **Pub/Sub** (topic): mỗi message được gửi tới **mọi** subscriber → phát event cho nhiều service.

| RabbitMQ | Kafka |
|---|---|
| Broker thông minh, định tuyến linh hoạt (exchange) | Log phân tán, chỉ ghi nối tiếp |
| Message bị xóa sau khi xác nhận xử lý | Giữ message theo thời gian cấu hình, đọc lại (replay) được |
| Hợp với task queue, command | Hợp với event streaming, lưu lượng rất lớn, event sourcing |
| Thứ tự theo queue | Thứ tự theo partition |

### [TB] Đảm bảo giao nhận message: at-most-once, at-least-once, exactly-once?

- **At-most-once**: có thể mất message, không bao giờ trùng.
- **At-least-once**: không mất, nhưng **có thể trùng** (consumer xử lý xong nhưng chưa kịp xác nhận thì sập → message được giao lại). Đây là mức phổ biến nhất.
- **Exactly-once**: rất khó đạt được xuyên hệ thống; thực tế đạt "exactly-once **về hiệu quả**" = at-least-once + **consumer idempotent**.

Cách làm idempotent: lưu `MessageId` đã xử lý (bảng Inbox, có ràng buộc unique) trong cùng transaction với thay đổi dữ liệu; hoặc thiết kế thao tác vốn idempotent (`SET status = 'Paid'` thay vì `balance += x`). Message lỗi lặp lại nhiều lần thì chuyển vào **dead-letter queue** để xem xét.

### [TB] Service discovery là gì?

Trong môi trường động (container được tạo và hủy liên tục, IP thay đổi), service cần tìm địa chỉ của nhau:
- **Client-side discovery**: client hỏi registry (Consul, Eureka) rồi tự cân bằng tải.
- **Server-side discovery**: client gọi một tên cố định, nền tảng định tuyến hộ.

Trên **Kubernetes**, `Service` có tên DNS ổn định (`http://order-service`) và tự cân bằng tải tới các pod → thường không cần registry riêng. .NET Aspire cũng có service discovery tích hợp cho môi trường dev.

### [CB] Docker là gì? Container khác máy ảo thế nào?

Docker đóng gói ứng dụng cùng toàn bộ phụ thuộc thành **image**; chạy image tạo ra **container**.

- **Máy ảo**: ảo hóa phần cứng, mỗi VM có cả hệ điều hành riêng → nặng (GB), khởi động chậm.
- **Container**: dùng chung kernel của máy chủ, cách ly bằng namespace và cgroup → nhẹ (MB), khởi động trong vài giây. Cách ly kém hơn VM.

Lợi ích: "chạy được trên máy tôi thì chạy được ở mọi nơi", môi trường nhất quán từ dev tới production, nền tảng cho Kubernetes.

### [TB] Viết Dockerfile cho ứng dụng .NET thế nào cho tối ưu?

```dockerfile
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY *.csproj .
RUN dotnet restore                 # cache layer: chỉ chạy lại khi csproj đổi
COPY . .
RUN dotnet publish -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS final
WORKDIR /app
COPY --from=build /app .
USER app                           # không chạy bằng root
ENTRYPOINT ["dotnet", "Api.dll"]
```
- **Multi-stage build**: image cuối chỉ chứa runtime, không có SDK.
- Sắp xếp lệnh để tận dụng **layer cache**; có `.dockerignore` (bỏ `bin/`, `obj/`, `.git`).
- Image nhỏ hơn: chiseled/Alpine; không chạy bằng root; không đưa bí mật vào image.
- .NET 8 còn hỗ trợ `dotnet publish /t:PublishContainer` không cần Dockerfile.

### [TB] Kubernetes giải quyết vấn đề gì? Các khái niệm Pod, Deployment, Service, Ingress?

Kubernetes là nền tảng **điều phối container**: tự triển khai, mở rộng, tự phục hồi (restart container lỗi), cân bằng tải, rolling update.

- **Pod**: đơn vị nhỏ nhất, gồm một hoặc vài container dùng chung mạng.
- **Deployment**: khai báo số bản sao và phiên bản image mong muốn; quản lý rolling update và rollback.
- **Service**: địa chỉ ổn định và cân bằng tải tới các pod.
- **Ingress**: định tuyến HTTP từ bên ngoài vào các Service (theo domain, path).
- **ConfigMap/Secret**: cấu hình và bí mật. **HPA**: tự mở rộng theo CPU hoặc chỉ số tùy chọn.
- Probe: `liveness`, `readiness`, `startup` (ánh xạ tới health check của ASP.NET Core).

### [TB] CI/CD là gì? Một pipeline tốt cho dịch vụ .NET gồm những bước nào?

- **CI**: mỗi lần push/PR → build, chạy test, phân tích code tự động.
- **CD**: tự động triển khai lên các môi trường (Continuous Delivery cần bấm duyệt để lên production; Continuous Deployment thì tự động hoàn toàn).

Pipeline điển hình: restore → build → unit test → integration test (Testcontainers) → phân tích tĩnh và quét bảo mật (SAST, kiểm tra thư viện có lỗ hổng) → build và push image (gắn tag theo commit) → deploy lên staging → smoke test → duyệt → deploy production (rolling/blue-green/canary) → theo dõi chỉ số và tự rollback nếu xấu.

Công cụ: GitHub Actions, Azure DevOps, GitLab CI; GitOps với Argo CD.

### [TB] Blue-green, canary và rolling deployment khác nhau thế nào?

- **Rolling**: thay dần từng instance sang bản mới. Mặc định của Kubernetes, tiết kiệm tài nguyên; trong lúc chuyển có cả hai phiên bản cùng chạy.
- **Blue-green**: dựng toàn bộ môi trường mới (green) song song với bản cũ (blue), chuyển traffic một lần; rollback tức thì bằng cách chuyển ngược. Tốn gấp đôi tài nguyên.
- **Canary**: chuyển một phần nhỏ traffic (5%) sang bản mới, theo dõi chỉ số rồi tăng dần.

Cả ba đều yêu cầu **schema DB tương thích ngược** (hai phiên bản code cùng chạy với một DB) → thay đổi DB theo kiểu expand/contract. **Feature flag** giúp tách việc triển khai code khỏi việc bật tính năng.

### [NC] Observability trong microservices gồm những gì? Distributed tracing hoạt động thế nào?

Ba trụ cột:
- **Log** có cấu trúc, tập trung một nơi (ELK, Loki, Seq).
- **Metric**: RED (Rate, Errors, Duration) cho từng service; USE cho tài nguyên (Prometheus, Grafana).
- **Trace**: theo dõi một request đi qua nhiều service.

Distributed tracing: service đầu tiên tạo `TraceId`, mỗi bước tạo một **span** có `SpanId` và cha của nó; ngữ cảnh truyền qua header W3C `traceparent` (cả qua message broker). Công cụ thu thập và hiển thị: OpenTelemetry → Jaeger/Tempo/Zipkin/Application Insights. Đặt cảnh báo theo **SLO** (ví dụ 99,9% request < 300ms) thay vì cảnh báo mọi lỗi lẻ tẻ.

### [NC] Làm sao tránh lỗi dây chuyền (cascading failure) giữa các service?

- **Timeout** cho mọi lời gọi ra ngoài (không bao giờ chờ vô hạn).
- **Retry** có giới hạn, exponential backoff + jitter, chỉ cho lỗi tạm thời và thao tác idempotent (retry thiếu kiểm soát gây "retry storm").
- **Circuit breaker**, **bulkhead** (giới hạn số kết nối đồng thời cho mỗi phụ thuộc).
- **Fallback**: dữ liệu cache, tính năng giảm cấp (ẩn mục gợi ý thay vì lỗi cả trang).
- Ưu tiên giao tiếp bất đồng bộ cho những gì không cần kết quả ngay.
- **Load shedding** và rate limiting để bảo vệ service khi quá tải.
- Kiểm chứng bằng chaos engineering (cố ý làm hỏng một phụ thuộc trên staging).

### [NC] Bảo mật giao tiếp giữa các service thế nào?

- **Người dùng → hệ thống**: OAuth2/OpenID Connect, gateway kiểm tra token; truyền token người dùng xuống service (hoặc đổi sang token nội bộ có phạm vi hẹp — token exchange) để service vẫn biết "ai" đang gọi và tự kiểm tra quyền.
- **Service → service**: client credentials flow (service có danh tính riêng), hoặc **mTLS** (cả hai phía xác thực bằng chứng chỉ, thường do service mesh như Istio/Linkerd tự quản lý).
- Zero trust: không mặc định tin cậy mạng nội bộ; network policy giới hạn ai được gọi ai.
- Bí mật quản lý tập trung (Key Vault, HashiCorp Vault, Kubernetes Secret được mã hóa), xoay vòng định kỳ.

### [NC] Event Sourcing là gì? Ưu nhược điểm?

Thay vì lưu **trạng thái hiện tại**, lưu **chuỗi sự kiện** đã xảy ra (`AccountOpened`, `MoneyDeposited`, `MoneyWithdrawn`); trạng thái được tính lại bằng cách áp dụng lần lượt các event (kèm snapshot để tăng tốc).

Ưu: lịch sử kiểm toán đầy đủ, tái hiện trạng thái tại mọi thời điểm, dễ sinh thêm read model mới từ event cũ, hợp với CQRS.
Nhược: phức tạp, thay đổi cấu trúc event (versioning) khó, truy vấn phải qua read model (nhất quán cuối cùng), đội ngũ cần làm quen tư duy mới.

Chỉ nên dùng cho domain thực sự cần lịch sử (tài chính, kho, đặt chỗ), không áp dụng cho toàn hệ thống. Công cụ .NET: Marten, EventStoreDB.

### [NC] Bạn sẽ tách một monolith thành microservices theo các bước nào?

1. **Modular hóa trước** trong monolith: tách module theo bounded context, bỏ truy cập chéo bảng dữ liệu, giao tiếp qua interface/event nội bộ.
2. Chuẩn bị hạ tầng: CI/CD, container, giám sát tập trung, API gateway.
3. Chọn module đầu tiên để tách: ít phụ thuộc, có lợi ích rõ (cần mở rộng riêng, thay đổi thường xuyên) — ví dụ Thông báo.
4. **Strangler Fig**: gateway định tuyến dần các endpoint sang service mới; monolith vẫn phục vụ phần còn lại.
5. Tách dữ liệu: đồng bộ qua event/CDC trong giai đoạn chuyển tiếp, rồi chuyển hẳn quyền sở hữu dữ liệu.
6. Đo lường sau mỗi bước, có kế hoạch rollback; lặp lại cho module tiếp theo.

### [NC] .NET Aspire là gì? Dapr là gì?

- **.NET Aspire**: bộ công cụ cho ứng dụng phân tán trong .NET. Một project **AppHost** mô tả các service và tài nguyên (Postgres, Redis, RabbitMQ), chạy toàn bộ trên máy dev bằng một lệnh, có dashboard xem log/trace/metric, service discovery, các mặc định về resilience và OpenTelemetry; sinh được cấu hình triển khai.
- **Dapr**: runtime chạy cạnh ứng dụng (sidecar), cung cấp các khối xây dựng qua HTTP/gRPC: gọi service, pub/sub, quản lý state, secret, actor, workflow. Ứng dụng không phụ thuộc trực tiếp vào broker hay DB cụ thể → đổi hạ tầng bằng cấu hình.

### [CB] Twelve-Factor App là gì? Nêu vài nguyên tắc quan trọng.

Bộ 12 nguyên tắc xây dựng ứng dụng chạy tốt trên cloud:
- **Config** lấy từ môi trường (biến môi trường), không hard-code; cùng một bản build chạy được ở mọi môi trường.
- **Stateless processes**: không lưu trạng thái (session, file tải lên) trong bộ nhớ hay ổ đĩa cục bộ của instance → mở rộng ngang dễ dàng.
- **Backing services** (DB, cache, queue) là tài nguyên gắn vào qua cấu hình, thay được.
- **Logs** ghi ra stdout như luồng sự kiện, để nền tảng thu thập.
- **Disposability**: khởi động nhanh, tắt êm (xử lý xong request đang dở khi nhận SIGTERM).
- **Dev/prod parity**: môi trường dev giống production nhất có thể (container giúp việc này).

### [TB] Xử lý cấu hình và bí mật cho nhiều service, nhiều môi trường thế nào?

- Cấu hình không nhạy cảm: biến môi trường, ConfigMap, hoặc dịch vụ cấu hình tập trung (Azure App Configuration, Consul) — hỗ trợ đổi cấu hình không cần triển khai lại và feature flag.
- Bí mật: **Key Vault/HashiCorp Vault/AWS Secrets Manager**, hoặc Kubernetes Secret mã hóa (kết hợp External Secrets Operator).
- Ưu tiên **danh tính được quản lý** (managed identity, workload identity) để service truy cập tài nguyên mà không cần lưu mật khẩu.
- Không commit bí mật vào git (bật quét bí mật trong CI), xoay vòng bí mật định kỳ, phân quyền đọc bí mật theo từng service.

### [NC] Contract testing giữa các service là gì? Vì sao cần?

Khi service A (consumer) gọi service B (provider), thay đổi ở B có thể làm vỡ A mà test của từng bên không phát hiện được. E2E test toàn hệ thống thì chậm và dễ chập chờn.

**Consumer-driven contract testing** (Pact): consumer ghi lại các kỳ vọng về request/response thành **contract**; pipeline của provider chạy kiểm tra để đảm bảo vẫn thỏa mọi contract trước khi triển khai. Phát hiện breaking change sớm mà không cần dựng cả hệ thống. Với event/message cũng làm tương tự cho schema message; kết hợp **schema registry** (Avro, Protobuf) và quy tắc tương thích ngược.
