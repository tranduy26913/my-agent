---
title: JavaScript & TypeScript
description: Scope, closure, this, event loop, Promise, module, kiểu trong TypeScript, generic và utility types.
group: Frontend
---

### [CB] `var`, `let` và `const` khác nhau thế nào?

- `var`: phạm vi **hàm**, bị hoisting (khai báo được đưa lên đầu, giá trị là `undefined`), khai báo lại được.
- `let`: phạm vi **khối** `{}`, có "temporal dead zone" (dùng trước khai báo thì lỗi).
- `const`: phạm vi khối, **không gán lại** được; nhưng object/array bên trong vẫn sửa được (`const a = []; a.push(1)` hợp lệ).

Mặc định dùng `const`, cần gán lại thì `let`, tránh `var`.

### [CB] `==` và `===` khác nhau thế nào?

- `===`: so sánh nghiêm ngặt, không ép kiểu.
- `==`: ép kiểu trước khi so sánh, cho kết quả khó đoán: `0 == ''` là `true`, `null == undefined` là `true`, `'1' == 1` là `true`.

Luôn dùng `===`. Ngoại lệ hay được chấp nhận: `x == null` để bắt cả `null` lẫn `undefined`.

### [CB] Các kiểu dữ liệu trong JavaScript? `null` và `undefined` khác nhau thế nào?

Kiểu nguyên thủy: `string`, `number`, `bigint`, `boolean`, `undefined`, `null`, `symbol`. Còn lại là `object` (kể cả array, function, Date).

- `undefined`: biến đã khai báo nhưng chưa gán, thuộc tính không tồn tại, hàm không return.
- `null`: chủ động gán "không có giá trị".

Bẫy: `typeof null === 'object'` (lỗi lịch sử). Các giá trị falsy: `false, 0, -0, 0n, '', null, undefined, NaN`.

### [CB] Arrow function khác function thường ở điểm nào?

- Không có `this` riêng: dùng `this` của phạm vi bao quanh (lexical this) → rất tiện trong callback.
- Không có `arguments`, không dùng làm constructor (`new`) được, không có `prototype`.
- Cú pháp ngắn gọn, trả về ngầm định: `x => x * 2`.

Không nên dùng arrow function làm method của object khi method cần `this` trỏ tới chính object đó.

### [CB] Spread, rest và destructuring dùng thế nào?

```js
const { id, name: fullName, ...rest } = user;    // destructuring + rest
const [first, , third] = arr;
const copy = { ...user, name: 'Mới' };            // spread: copy nông rồi ghi đè
const merged = [...a, ...b];
function sum(...nums) { return nums.reduce((s, n) => s + n, 0); }
```
Lưu ý spread chỉ là **copy nông** (shallow copy): object lồng bên trong vẫn dùng chung tham chiếu. Copy sâu dùng `structuredClone(obj)`.

### [CB] Các method mảng hay dùng: `map`, `filter`, `reduce`, `find`, `some`, `every`?

- `map`: biến đổi từng phần tử → mảng mới cùng độ dài.
- `filter`: giữ phần tử thỏa điều kiện.
- `reduce`: gộp thành một giá trị.
- `find` / `findIndex`: phần tử đầu tiên thỏa điều kiện.
- `some` / `every`: có ít nhất một / tất cả thỏa điều kiện.
- `forEach`: chỉ duyệt, không trả về, không `break` được.

Các method này **không** sửa mảng gốc; còn `sort`, `reverse`, `splice` thì có (ES2023 có bản không sửa gốc: `toSorted`, `toReversed`).

### [TB] Closure là gì? Cho ví dụ ứng dụng.

Closure là hàm "nhớ" được các biến của phạm vi nơi nó được tạo ra, kể cả khi phạm vi đó đã kết thúc.

```js
function createCounter() {
  let count = 0;
  return { inc: () => ++count, get: () => count };
}
const c = createCounter(); c.inc(); c.get(); // 1
```
Ứng dụng: đóng gói dữ liệu riêng tư, hàm factory, `debounce`/`throttle`, memoization. Rủi ro: giữ tham chiếu tới dữ liệu lớn làm rò rỉ bộ nhớ.

### [TB] `this` trong JavaScript được xác định thế nào?

`this` phụ thuộc **cách gọi hàm**, không phụ thuộc nơi khai báo (trừ arrow function):
- `obj.method()` → `this = obj`.
- Gọi trơn `fn()` → `undefined` (strict mode) hoặc `window`.
- `new Fn()` → object mới.
- `fn.call(x)`, `fn.apply(x)`, `fn.bind(x)` → `x`.
- Arrow function → `this` của phạm vi bao quanh.

Lỗi kinh điển: truyền `obj.method` làm callback thì mất `this` → dùng arrow function hoặc `bind`.

### [TB] Event loop trong JavaScript hoạt động thế nào? Microtask và macrotask khác nhau ra sao?

JS chạy **đơn luồng**. Sau khi call stack trống:
1. Chạy **hết** hàng đợi microtask (`Promise.then`, `queueMicrotask`, `await`).
2. Trình duyệt có thể vẽ lại giao diện.
3. Lấy **một** macrotask (`setTimeout`, sự kiện I/O, sự kiện UI) rồi lặp lại.

```js
console.log(1);
setTimeout(() => console.log(2));
Promise.resolve().then(() => console.log(3));
console.log(4);   // in: 1 4 3 2
```
Code đồng bộ chạy lâu sẽ chặn cả việc vẽ lại giao diện → tách nhỏ việc hoặc dùng Web Worker.

### [TB] Promise và async/await: xử lý lỗi và chạy song song thế nào?

```js
try {
  const [user, orders] = await Promise.all([getUser(id), getOrders(id)]); // song song
} catch (e) { /* lỗi đầu tiên */ }
```
- `Promise.all`: thất bại ngay khi một promise lỗi.
- `Promise.allSettled`: chờ tất cả, trả về trạng thái từng cái.
- `Promise.race`: cái xong đầu tiên (dùng làm timeout).
- `Promise.any`: cái **thành công** đầu tiên.

Lỗi thường gặp: `await` tuần tự trong vòng lặp cho những việc độc lập (chậm), hoặc quên `await` khiến lỗi bị bỏ qua (unhandled rejection).

### [TB] Prototype và kế thừa trong JavaScript hoạt động thế nào?

Mỗi object có liên kết ẩn `[[Prototype]]` tới object khác. Khi truy cập thuộc tính không có, JS tìm ngược lên **chuỗi prototype**.

`class` của ES6 chỉ là cú pháp đẹp hơn trên cơ chế prototype: method được đặt ở `Class.prototype` và dùng chung cho mọi instance. `extends` nối chuỗi prototype giữa hai class.

### [TB] Debounce và throttle khác nhau thế nào?

- **Debounce**: chỉ chạy sau khi sự kiện **ngừng** xảy ra một khoảng thời gian. Ví dụ ô tìm kiếm: gõ xong 300ms mới gọi API.
- **Throttle**: chạy **tối đa một lần** mỗi khoảng thời gian. Ví dụ xử lý sự kiện cuộn trang, resize.

```js
function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}
```
Trong Angular, dùng toán tử RxJS `debounceTime`, `throttleTime`.

### [TB] ES Modules và CommonJS khác nhau thế nào?

- **CommonJS** (`require`, `module.exports`): Node.js truyền thống, nạp đồng bộ, lúc chạy.
- **ES Modules** (`import`/`export`): chuẩn của ngôn ngữ, phân tích tĩnh được → bundler làm **tree-shaking** (bỏ code không dùng), hỗ trợ `import()` động để tách bundle (lazy loading).

Frontend hiện đại và Angular dùng ES Modules.

### [CB] TypeScript mang lại lợi ích gì so với JavaScript?

- Kiểm tra kiểu **lúc biên dịch**, bắt lỗi trước khi chạy.
- IntelliSense, refactor an toàn trong dự án lớn.
- Kiểu đóng vai trò tài liệu cho API, model.

TypeScript biên dịch ra JavaScript; kiểu bị **xóa** khi chạy → dữ liệu từ API vẫn có thể sai kiểu, cần kiểm tra lúc chạy (ví dụ Zod) ở ranh giới hệ thống. Nên bật `strict: true`.

### [TB] `interface` và `type` trong TypeScript khác nhau thế nào?

- `interface`: mô tả hình dạng object, **gộp khai báo** được (khai báo hai lần sẽ gộp lại), `extends` được, thông báo lỗi dễ đọc.
- `type`: mô tả được mọi thứ: union (`'a' | 'b'`), tuple, mapped type, conditional type, kiểu nguyên thủy đặt tên lại.

Quy ước phổ biến: `interface` cho hình dạng object/hợp đồng public, `type` cho union và kiểu biến đổi phức tạp.

### [TB] `any`, `unknown` và `never` khác nhau thế nào?

- `any`: tắt kiểm tra kiểu → mất hết lợi ích của TS, nên tránh.
- `unknown`: nhận mọi giá trị nhưng **phải thu hẹp kiểu** (`typeof`, `instanceof`, type guard) trước khi dùng. Dùng cho dữ liệu từ ngoài vào, biến `catch (e)`.
- `never`: kiểu không bao giờ có giá trị: hàm luôn ném lỗi, hoặc nhánh không thể xảy ra. Dùng để kiểm tra `switch` đã xử lý **đủ mọi trường hợp**:

```ts
default: { const _exhaustive: never = action; }
```

### [TB] Union type, type narrowing và discriminated union là gì?

```ts
type Result =
  | { status: 'ok'; data: User }
  | { status: 'error'; message: string };

function show(r: Result) {
  if (r.status === 'ok') r.data.name;   // TS biết đây là nhánh ok
  else r.message;
}
```
Trường chung `status` là **discriminant**, giúp TS tự thu hẹp kiểu. Mẫu này hợp cho trạng thái UI (loading/success/error), action của state management, phản hồi API.

### [TB] Generic trong TypeScript dùng thế nào?

```ts
function first<T>(arr: T[]): T | undefined { return arr[0]; }

interface ApiResponse<T> { data: T; total: number; }
function getProp<T, K extends keyof T>(obj: T, key: K): T[K] { return obj[key]; }
```
`K extends keyof T` giới hạn `key` phải là tên thuộc tính có thật của `T` → gõ sai tên sẽ lỗi lúc biên dịch. Generic giúp viết service HTTP, component bảng dữ liệu dùng lại cho nhiều kiểu.

### [TB] Các utility type hay dùng trong TypeScript?

- `Partial<T>`: mọi thuộc tính thành tùy chọn (dùng cho form sửa, PATCH).
- `Required<T>`, `Readonly<T>`.
- `Pick<T, 'id' | 'name'>`, `Omit<T, 'password'>`.
- `Record<string, number>`: object dạng từ điển.
- `ReturnType<typeof fn>`, `Parameters<typeof fn>`, `Awaited<T>`.
- `NonNullable<T>`, `Exclude<U, X>`, `Extract<U, X>`.

Ví dụ: `type CreateUserDto = Omit<User, 'id' | 'createdAt'>`.

### [NC] Mapped type và conditional type là gì?

```ts
// Mapped type: biến đổi từng thuộc tính
type Nullable<T> = { [K in keyof T]: T[K] | null };

// Conditional type + infer
type ElementOf<T> = T extends (infer U)[] ? U : never;
type X = ElementOf<string[]>; // string
```
Các utility type có sẵn (`Partial`, `ReturnType`) được xây dựng từ hai cơ chế này. Dùng để giữ kiểu đồng bộ tự động, ví dụ sinh kiểu form từ kiểu model.

### [NC] Optional chaining và nullish coalescing khác `||` thế nào?

- `a?.b?.c`: trả `undefined` nếu gặp `null`/`undefined` giữa chừng thay vì ném lỗi.
- `a ?? b`: lấy `b` chỉ khi `a` là `null` hoặc `undefined`.
- `a || b`: lấy `b` khi `a` là **falsy** bất kỳ → sai với `0`, `''`, `false`.

```ts
const pageSize = input.pageSize ?? 20;   // 0 vẫn được giữ
const pageSize2 = input.pageSize || 20;  // 0 bị thay thành 20 (bug)
```

### [NC] Rò rỉ bộ nhớ trong ứng dụng frontend thường do đâu?

- Event listener, `setInterval` không gỡ khi component bị hủy.
- Subscription (RxJS, WebSocket) không unsubscribe.
- Closure giữ tham chiếu tới DOM đã bị gỡ.
- Cache, mảng toàn cục tăng mãi.

Phát hiện bằng Chrome DevTools → Memory: chụp heap snapshot trước và sau thao tác lặp lại, tìm "Detached DOM nodes" và kiểu object tăng dần.

### [NC] Làm sao để biết code JS/TS đang làm trang web chậm?

- Chrome DevTools **Performance**: tìm "long task" (> 50ms) chặn luồng chính, layout thrashing (đọc rồi ghi DOM xen kẽ liên tục).
- **Lighthouse** / Core Web Vitals: LCP (tốc độ hiển thị nội dung chính), INP (độ trễ tương tác), CLS (độ xô lệch bố cục).
- Phân tích bundle: bundle quá lớn → tách code, lazy loading, bỏ thư viện nặng.

Biện pháp: tách việc nặng sang Web Worker, virtual scroll cho danh sách dài, `requestAnimationFrame` cho animation, nén và cache tài nguyên tĩnh.

### [NC] Bảo mật frontend: XSS và CSRF là gì, phòng chống thế nào?

- **XSS**: kẻ tấn công chèn script vào trang. Phòng: framework tự escape khi hiển thị (Angular sanitize mặc định), tránh `innerHTML`/`bypassSecurityTrust...` với dữ liệu người dùng, đặt **Content-Security-Policy**, cookie `HttpOnly`.
- **CSRF**: trang khác lợi dụng cookie của người dùng để gửi request. Phòng: cookie `SameSite=Lax/Strict`, anti-forgery token, dùng header `Authorization` thay cho cookie.

Lưu token trong `localStorage` thì không bị CSRF nhưng dễ bị đánh cắp nếu dính XSS; mô hình **BFF** (token nằm ở server, trình duyệt chỉ giữ cookie HttpOnly) an toàn hơn.

### [NC] `structuredClone`, `JSON.parse(JSON.stringify())` và spread khác nhau thế nào khi copy object?

- Spread `{...obj}`: copy **nông**.
- `JSON.parse(JSON.stringify(obj))`: copy sâu nhưng làm mất `Date` (thành chuỗi), `undefined`, function, `Map`/`Set`, lỗi với tham chiếu vòng.
- `structuredClone(obj)`: copy sâu chuẩn, giữ `Date`, `Map`, `Set`, tham chiếu vòng; không copy được function và DOM node.

Trong state management bất biến (NgRx, signal), thường chỉ cần copy nông đúng nhánh bị thay đổi.

### [TB] Decorator trong TypeScript là gì? Angular dùng nó thế nào?

Decorator là hàm gắn vào class, method, property hoặc tham số bằng cú pháp `@ten` để thêm metadata hoặc thay đổi hành vi lúc định nghĩa.

Angular dùng decorator để khai báo: `@Component`, `@Injectable`, `@Input`, `@HostListener`… Angular compiler đọc metadata này lúc build để sinh code. TypeScript 5 hỗ trợ decorator theo chuẩn ECMAScript (khác với `experimentalDecorators` cũ mà Angular đang dùng). Xu hướng Angular mới chuyển dần sang hàm (`input()`, `output()`, `inject()`) thay cho decorator ở thành viên class.
