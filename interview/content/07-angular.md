---
title: Angular
description: Component, DI, change detection, RxJS, Signals, routing, form, hiệu năng và kiến trúc ứng dụng lớn.
group: Frontend
---

### [CB] Các khối xây dựng chính của một ứng dụng Angular?

- **Component**: class + template + style, là đơn vị giao diện.
- **Directive**: thay đổi hành vi hoặc hình thức phần tử (attribute directive như `ngClass`; structural như `@if`, `*ngFor`).
- **Pipe**: biến đổi dữ liệu khi hiển thị (`date`, `currency`, pipe tự viết).
- **Service** + **DI**: logic và dữ liệu dùng chung.
- **Router**: điều hướng giữa các màn hình.

Từ Angular 17+, **standalone component** là mặc định, không bắt buộc dùng `NgModule`.

### [CB] Standalone component khác NgModule-based component thế nào?

Trước đây mỗi component phải khai báo trong một `NgModule`, phụ thuộc được import ở cấp module. Standalone component tự khai báo `imports: [...]` của chính nó:

```ts
@Component({
  selector: 'app-user-card',
  standalone: true,   // mặc định từ Angular 19
  imports: [DatePipe, RouterLink],
  template: `...`
})
export class UserCardComponent {}
```
Lợi ích: ít boilerplate, phụ thuộc rõ ràng, lazy load từng component bằng `loadComponent`, tree-shaking tốt hơn.

### [CB] Các kiểu data binding trong Angular?

- **Interpolation**: `{{ user.name }}`.
- **Property binding**: `[disabled]="isSaving"`.
- **Event binding**: `(click)="save()"`.
- **Two-way binding**: `[(ngModel)]="name"` (= property binding + event binding), hoặc `model()` signal ở component con.
- Attribute / class / style binding: `[attr.aria-label]`, `[class.active]="isActive"`, `[style.width.px]="w"`.

### [CB] `@Input` và `@Output` dùng thế nào? Signal input khác gì?

```ts
export class ProductCard {
  @Input({ required: true }) product!: Product;
  @Output() addToCart = new EventEmitter<Product>();
}
// Cách mới (Angular 17.1+):
product = input.required<Product>();
addToCart = output<Product>();
```
Cha truyền dữ liệu xuống qua input, con báo lên qua output: `<app-product-card [product]="p" (addToCart)="add($event)" />`. Signal input là signal chỉ đọc, dùng được trong `computed` và không cần `ngOnChanges`.

### [CB] Các lifecycle hook quan trọng của component?

Thứ tự: `constructor` → `ngOnChanges` (input thay đổi) → `ngOnInit` (một lần) → `ngDoCheck` → `ngAfterContentInit/Checked` → `ngAfterViewInit/Checked` → `ngOnDestroy`.

- `constructor`: chỉ để inject phụ thuộc, input chưa có giá trị.
- `ngOnInit`: khởi tạo, gọi API lần đầu.
- `ngAfterViewInit`: truy cập `@ViewChild` (DOM con đã sẵn sàng).
- `ngOnDestroy`: dọn dẹp (unsubscribe, gỡ listener, clear timer). Có thể thay bằng `DestroyRef`/`takeUntilDestroyed()`.

### [CB] Control flow mới `@if`, `@for`, `@switch` khác `*ngIf`, `*ngFor` thế nào?

```html
@if (user(); as u) { <p>{{ u.name }}</p> } @else { <p>Đang tải…</p> }
@for (item of items(); track item.id) { <li>{{ item.name }}</li> } @empty { <li>Trống</li> }
```
Đây là cú pháp có sẵn trong template (Angular 17+), không cần import directive, nhanh hơn, có `@empty`. `track` là **bắt buộc**: giúp Angular giữ lại DOM của phần tử cũ thay vì vẽ lại toàn bộ danh sách khi dữ liệu thay đổi (tương đương `trackBy`).

### [CB] Service và Dependency Injection trong Angular hoạt động thế nào?

```ts
@Injectable({ providedIn: 'root' })
export class OrderService {
  private http = inject(HttpClient);
  getOrders() { return this.http.get<Order[]>('/api/orders'); }
}
```
- `providedIn: 'root'`: singleton cho toàn app, tree-shake được nếu không dùng.
- Provider khai báo ở component (`providers: [...]`) → mỗi instance component có một bản service riêng.
- Provider ở route → dùng chung cho các route con.

Hàm `inject()` thay được constructor injection, dùng được trong functional guard/interceptor.

### [TB] Cây injector hoạt động thế nào? Vì sao service có thể bị tạo hai lần?

Angular có hai cây: **Environment injector** (root, route lazy-loaded) và **Element injector** (theo cây component). Khi resolve, Angular đi từ element injector lên cha, rồi tới environment injector.

Service bị tạo hai lần khi: khai báo cả ở `providers` của component lẫn `providedIn: 'root'`; hoặc khai báo trong `providers` của một route lazy-loaded (tạo injector con riêng). Đây là lỗi hay gặp khi muốn một store dùng chung nhưng mỗi màn hình lại có một bản.

Modifier: `inject(X, { optional: true, self: true, skipSelf: true, host: true })`.

### [TB] Change detection trong Angular hoạt động thế nào? `OnPush` là gì?

Mặc định, sau mỗi sự kiện bất đồng bộ (click, HTTP, timer — được **Zone.js** bắt lại), Angular kiểm tra **toàn bộ** cây component từ gốc để cập nhật DOM.

`ChangeDetectionStrategy.OnPush`: component chỉ được kiểm tra khi:
- Một input nhận **tham chiếu mới** (không phải sửa thuộc tính bên trong object);
- Có sự kiện phát ra từ trong component;
- `async` pipe nhận giá trị mới, hoặc signal được đọc trong template thay đổi;
- Gọi `markForCheck()`.

OnPush + dữ liệu bất biến giảm đáng kể số lần kiểm tra. Lỗi hay gặp: sửa trực tiếp `this.items.push(x)` mà màn hình không cập nhật.

### [TB] Zoneless Angular là gì?

Zone.js "vá" (monkey-patch) mọi API bất đồng bộ để báo Angular chạy change detection. Nhược điểm: tốn kích thước bundle, chạy kiểm tra thừa, stack trace khó đọc.

**Zoneless** (`provideZonelessChangeDetection()`, ổn định từ Angular 20): Angular chỉ cập nhật khi có tín hiệu rõ ràng: **signal** thay đổi, event trong template, `async` pipe, `markForCheck`. Muốn chuyển sang zoneless, component nên dùng signal và OnPush.

### [TB] Signals là gì? `signal`, `computed`, `effect` dùng thế nào?

```ts
count = signal(0);
double = computed(() => this.count() * 2);   // tự tính lại khi count đổi, có cache
constructor() {
  effect(() => console.log('count =', this.count()));  // tác dụng phụ
}
inc() { this.count.update(c => c + 1); }
```
Signal là giá trị phản ứng (reactive) đồng bộ, Angular biết chính xác chỗ nào phụ thuộc nó để cập nhật hẹp. `effect` chỉ dùng cho tác dụng phụ (log, đồng bộ localStorage), **không** dùng để gán signal khác (dùng `computed` hoặc `linkedSignal`).

### [TB] Signals và RxJS: khi nào dùng cái nào?

- **Signal**: trạng thái đồng bộ của UI (giá trị hiện tại, giá trị suy ra). Đơn giản, không cần unsubscribe.
- **RxJS Observable**: luồng **sự kiện theo thời gian** và điều phối bất đồng bộ: debounce ô tìm kiếm, hủy request cũ, retry, kết hợp nhiều nguồn, WebSocket.

Cầu nối: `toSignal(obs$)` và `toObservable(sig)`. Angular 19+ có `resource()`/`httpResource()` để tải dữ liệu bất đồng bộ trực tiếp thành signal.

### [TB] Observable khác Promise thế nào? Cold và hot observable?

| Promise | Observable |
|---|---|
| Một giá trị | Nhiều giá trị theo thời gian |
| Chạy ngay khi tạo (eager) | Chỉ chạy khi subscribe (lazy) |
| Không hủy được | Hủy bằng unsubscribe |
| Ít toán tử | Nhiều toán tử (`map`, `switchMap`, `retry`…) |

- **Cold**: mỗi subscriber kích hoạt một lần thực thi riêng (`HttpClient.get` → subscribe hai lần là gọi API hai lần).
- **Hot**: dùng chung một nguồn (`Subject`, sự kiện DOM). Biến cold thành dùng chung bằng `shareReplay({ bufferSize: 1, refCount: true })`.

### [TB] `switchMap`, `mergeMap`, `concatMap` và `exhaustMap` khác nhau thế nào?

Cả bốn đều ánh xạ mỗi giá trị thành một observable bên trong; khác nhau ở cách xử lý khi có giá trị mới đến:
- `switchMap`: **hủy** cái đang chạy, chuyển sang cái mới → ô tìm kiếm (chỉ quan tâm kết quả mới nhất).
- `mergeMap`: chạy **song song** tất cả → tải nhiều file độc lập.
- `concatMap`: **xếp hàng**, chạy lần lượt theo thứ tự → lưu các thay đổi theo đúng trình tự.
- `exhaustMap`: **bỏ qua** giá trị mới khi cái cũ chưa xong → nút đăng nhập/lưu bị bấm liên tục.

```ts
this.search.valueChanges.pipe(debounceTime(300), distinctUntilChanged(),
  switchMap(q => this.api.search(q))).subscribe(...)
```

### [TB] Subject, BehaviorSubject, ReplaySubject khác nhau thế nào?

- `Subject`: không giữ giá trị; subscriber chỉ nhận các giá trị phát ra **sau** khi đăng ký.
- `BehaviorSubject`: cần giá trị khởi tạo, luôn giữ **giá trị hiện tại** và phát ngay cho subscriber mới; có `.value`. Hay dùng làm store đơn giản trong service.
- `ReplaySubject(n)`: phát lại `n` giá trị gần nhất cho subscriber mới.
- `AsyncSubject`: chỉ phát giá trị cuối cùng khi hoàn tất.

Nên phơi ra ngoài dạng `asObservable()` để bên ngoài không tự `next()` được.

### [TB] Làm sao tránh rò rỉ bộ nhớ do subscription trong Angular?

- Dùng `async` pipe trong template: tự subscribe và unsubscribe.
- `takeUntilDestroyed()` (Angular 16+): `obs$.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(...)`.
- Chuyển sang signal bằng `toSignal()`.
- Cách cũ: `Subject destroy$` + `takeUntil` trong `ngOnDestroy`.

`HttpClient` tự complete sau một response nên ít khi gây rò rỉ, nhưng vẫn nên hủy khi người dùng rời trang để không cập nhật component đã bị hủy.

### [TB] Template-driven form và Reactive form khác nhau thế nào?

- **Template-driven** (`ngModel`): logic nằm trong template, nhanh cho form đơn giản, khó test.
- **Reactive form** (`FormGroup`, `FormControl`, `FormBuilder`): mô hình form nằm trong code, đồng bộ, **typed forms** (Angular 14+), dễ test, hợp với form động hoặc phức tạp, validator tùy biến, validator bất đồng bộ (kiểm tra email trùng).

```ts
form = this.fb.nonNullable.group({
  email: ['', [Validators.required, Validators.email]],
  items: this.fb.array<FormGroup>([]),
});
```
Angular 21 giới thiệu thêm **Signal Forms** (thử nghiệm).

### [TB] Routing: lazy loading, guard và resolver dùng thế nào?

```ts
export const routes: Routes = [
  { path: 'admin', canMatch: [adminGuard],
    loadChildren: () => import('./admin/admin.routes').then(m => m.ADMIN_ROUTES) },
  { path: 'orders/:id', loadComponent: () => import('./order-detail'),
    resolve: { order: orderResolver } },
];
```
- **Lazy loading**: chỉ tải code của khu vực khi người dùng vào → bundle ban đầu nhỏ.
- **Guard** (`canActivate`, `canMatch`, `canDeactivate`): kiểm soát vào/rời route (đăng nhập, quyền, cảnh báo chưa lưu). Guard ở client chỉ để trải nghiệm người dùng; **API vẫn phải tự kiểm tra quyền**.
- **Resolver**: tải dữ liệu trước khi hiển thị route.
- `withComponentInputBinding()`: bind tham số route thẳng vào input của component.

### [TB] HTTP interceptor dùng để làm gì?

Chặn mọi request/response của `HttpClient` để xử lý chung:
```ts
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const token = inject(AuthService).token();
  return next(token ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : req);
};
provideHttpClient(withInterceptors([authInterceptor, errorInterceptor]));
```
Ứng dụng: gắn token, refresh token khi gặp 401, xử lý lỗi toàn cục, hiển thị loading, log, retry. Request là **bất biến**, phải `clone()` để sửa.

### [NC] Tối ưu hiệu năng một ứng dụng Angular lớn thế nào?

- `OnPush` (hoặc zoneless + signal) cho toàn bộ component.
- `track` đúng trong `@for`; danh sách dài dùng **virtual scroll** (CDK).
- Lazy loading route; **`@defer`** để trì hoãn tải các khối nặng (`@defer (on viewport)`).
- Không gọi hàm trong template (chạy lại ở mỗi lần kiểm tra) → dùng `computed` hoặc pure pipe.
- Phân tích bundle (`ng build --stats-json`, source-map-explorer), bỏ thư viện nặng, import đúng phần cần dùng.
- SSR + hydration để cải thiện tốc độ hiển thị lần đầu.
- Chạy việc ngoài Angular (`runOutsideAngular`) cho sự kiện tần suất cao khi còn dùng Zone.js.

### [NC] `@defer` là gì?

Khối **deferrable view** (Angular 17+) tách nội dung bên trong thành chunk riêng và chỉ tải khi có điều kiện kích hoạt:
```html
@defer (on viewport; prefetch on idle) {
  <app-heavy-chart [data]="data()" />
} @placeholder { <div class="skeleton"></div> }
  @loading (minimum 300ms) { <spinner /> }
  @error { <p>Không tải được biểu đồ</p> }
```
Trigger: `on idle`, `on viewport`, `on interaction`, `on hover`, `on timer(2s)`, `when điều_kiện`. Giảm kích thước bundle ban đầu mà không phải tách route. Kết hợp với SSR thì có **incremental hydration**.

### [NC] Quản lý state trong Angular: service + signal, NgRx Store hay NgRx SignalStore?

- **Service + signal/BehaviorSubject**: đủ cho phần lớn ứng dụng vừa và nhỏ, đơn giản.
- **NgRx Store** (Redux: action → reducer → selector, effect cho tác dụng phụ): luồng dữ liệu một chiều, có DevTools xem lại lịch sử, hợp với ứng dụng lớn nhiều team; nhưng nhiều boilerplate.
- **NgRx SignalStore**: nhẹ hơn, dựa trên signal, dễ mở rộng bằng feature.

Nguyên tắc: phân biệt **server state** (dữ liệu từ API, cần cache và làm mới) với **UI state** (đang mở tab nào); đừng nhét mọi thứ vào global store.

### [NC] Content projection, `ViewChild` và `ContentChild` khác nhau thế nào?

- **Content projection**: component cha truyền nội dung HTML vào con qua `<ng-content>`, có thể nhiều vị trí bằng `select`. Dùng để làm component khung (card, dialog, layout).
- `ViewChild`/`viewChild()`: truy cập phần tử hoặc component nằm **trong template của chính nó**.
- `ContentChild`/`contentChild()`: truy cập phần tử **được cha chiếu vào** qua `ng-content`.

`ng-template` + `ngTemplateOutlet` cho phép cha truyền vào một template có tham số (ví dụ cách hiển thị từng ô trong component bảng dùng chung).

### [NC] SSR và hydration trong Angular mang lại gì? Lưu ý khi viết code?

SSR (`@angular/ssr`) render HTML ở server → hiển thị nhanh hơn, SEO tốt hơn. **Hydration** tái sử dụng DOM do server render thay vì vẽ lại từ đầu; **incremental hydration** chỉ hydrate dần từng khối `@defer` khi cần.

Lưu ý: code không được truy cập trực tiếp `window`, `document`, `localStorage` khi chạy trên server → dùng `isPlatformBrowser`, `afterNextRender`. Dùng `HttpClient` với transfer cache để không gọi API hai lần (server và client).

### [NC] Tổ chức cấu trúc thư mục và kiến trúc cho ứng dụng Angular lớn?

- Chia theo **tính năng/domain** (`features/orders`, `features/customers`), không chia theo loại file (`components/`, `services/`).
- Mỗi feature: route riêng (lazy load), component trang (smart, nói chuyện với service/store) và component trình bày (dumb, chỉ nhận input và phát output).
- `core/`: service toàn cục (auth, interceptor); `shared/`: UI component, pipe dùng chung.
- Ràng buộc phụ thuộc giữa các khu vực bằng lint rule; monorepo lớn dùng **Nx** để quản lý thư viện.
- Micro-frontend (Module Federation, Native Federation) chỉ khi thực sự có nhiều team triển khai độc lập.

### [NC] Viết unit test cho component và service Angular thế nào?

- Service: inject qua `TestBed`, giả lập HTTP bằng `provideHttpClientTesting()` và `HttpTestingController` (`expectOne('/api/orders').flush(data)`).
- Component: `TestBed.createComponent`, set input bằng `fixture.componentRef.setInput()`, gọi `fixture.detectChanges()`, truy vấn DOM và kiểm tra.
- Mock phụ thuộc bằng `{ provide: OrderService, useValue: mock }`.
- Code bất đồng bộ: `fakeAsync` + `tick`, hoặc `await fixture.whenStable()`.

Angular mới chuyển dần từ Karma sang **Vitest**/Jest; kiểm thử đầu-cuối dùng Playwright hoặc Cypress.
