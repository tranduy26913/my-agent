---
title: WinForms & Desktop
description: Vòng đời form, luồng UI, data binding, async, MVP, triển khai và hiện đại hóa ứng dụng desktop.
group: .NET Backend
---

### [CB] WinForms hoạt động dựa trên cơ chế gì?

WinForms là lớp bọc quanh **Win32 API/GDI+**. Mỗi control là một cửa sổ Win32 có handle (`HWND`). Ứng dụng chạy một **vòng lặp thông điệp** (message loop) trên thread UI qua `Application.Run(new MainForm())`: Windows gửi thông điệp (click, phím, vẽ lại), vòng lặp chuyển chúng thành event .NET.

Hệ quả: nếu chặn thread UI, vòng lặp ngừng xử lý → cửa sổ "Not Responding".

### [CB] Vòng đời của một Form gồm những event nào?

Thứ tự chính: constructor → `Load` → `Shown` → (`Activated`/`Deactivate`) → `FormClosing` (có thể hủy bằng `e.Cancel = true`) → `FormClosed` → `Dispose`.

- `Load`: khởi tạo dữ liệu, form chưa hiện.
- `Shown`: chạy một lần khi form đã hiện, hợp để bắt đầu tải dữ liệu chậm mà không làm trễ việc hiển thị.
- `FormClosing`: hỏi lưu thay đổi.

### [CB] `Show()` và `ShowDialog()` khác nhau thế nào?

- `Show()`: **non-modal**, trả về ngay, người dùng vẫn thao tác được form khác. Form tự dispose khi đóng.
- `ShowDialog()`: **modal**, chặn form cha cho tới khi đóng, trả về `DialogResult`. **Không** tự dispose → dùng `using`:

```csharp
using var dlg = new EditCustomerForm(customer);
if (dlg.ShowDialog(this) == DialogResult.OK) Save(dlg.Result);
```

### [CB] Anchor và Dock khác nhau thế nào? Làm sao cho form co giãn đẹp?

- **Anchor**: giữ khoảng cách cố định tới các cạnh đã chọn; neo trái + phải thì control giãn theo chiều ngang.
- **Dock**: dán control vào một cạnh (`Top`, `Fill`…), chiếm hết chiều đó.

Layout phức tạp: dùng `TableLayoutPanel`, `FlowLayoutPanel`, `SplitContainer`. Đặt `AutoScaleMode = Dpi` và khai báo DPI awareness (PerMonitorV2 trên .NET 6+) để hiển thị đúng trên màn hình độ phân giải cao.

### [CB] Các control hay dùng và khi nào chọn chúng?

- Nhập liệu: `TextBox`, `MaskedTextBox`, `NumericUpDown`, `DateTimePicker`, `ComboBox` (`DropDownList` để chỉ chọn).
- Danh sách: `ListBox`, `ListView` (nhiều chế độ xem), `DataGridView` (bảng sửa được), `TreeView` (cây phân cấp).
- Bố cục: `Panel`, `GroupBox`, `TabControl`, `SplitContainer`.
- Hỗ trợ: `ErrorProvider` (báo lỗi validation cạnh control), `ToolTip`, `StatusStrip`, `MenuStrip`, `ContextMenuStrip`.

### [CB] Validation trên form WinForms làm thế nào?

- Event `Validating` của control (đặt `e.Cancel = true` để giữ focus) kết hợp `ErrorProvider.SetError(control, "thông báo")`.
- Gọi `ValidateChildren()` trước khi lưu.
- `CausesValidation = false` cho nút Hủy để thoát không bị chặn.

Gọn hơn: đặt rule ở ViewModel/model (DataAnnotations, FluentValidation, `IDataErrorInfo`) và hiển thị qua binding, để rule test được mà không cần UI.

### [TB] Vì sao không được cập nhật control từ thread khác? Xử lý thế nào?

Control WinForms chỉ được truy cập từ **thread đã tạo ra nó**. Gọi từ thread khác ném `InvalidOperationException` (cross-thread operation).

Cách xử lý:
- Dùng `async/await` (tốt nhất): sau `await`, code tự quay lại thread UI.
- `control.Invoke(...)` (đồng bộ) hoặc `BeginInvoke(...)` (bất đồng bộ) khi `InvokeRequired`.
- `IProgress<T>`/`Progress<T>` để báo tiến độ từ tác vụ nền.
- `SynchronizationContext.Post`.

### [TB] Làm sao giữ UI không bị treo khi xử lý tác vụ lâu?

```csharp
private async void btnImport_Click(object s, EventArgs e)
{
    btnImport.Enabled = false;
    var progress = new Progress<int>(p => progressBar.Value = p);
    try {
        var count = await Task.Run(() => importer.Import(file, progress, _cts.Token));
        lblStatus.Text = $"Đã nhập {count} dòng";
    }
    catch (OperationCanceledException) { lblStatus.Text = "Đã hủy"; }
    finally { btnImport.Enabled = true; }
}
```
- Việc I/O: `await` trực tiếp API async.
- Việc nặng CPU: `Task.Run`.
- Có nút Hủy dùng `CancellationTokenSource`, vô hiệu hóa nút để tránh bấm hai lần.

`BackgroundWorker` là cách cũ, vẫn gặp trong code bảo trì.

### [TB] Vì sao `async void` chỉ nên dùng cho event handler?

`async void` không trả về `Task` nên nơi gọi không `await` được, không biết khi nào xong, và **exception không bắt được** bởi nơi gọi: nó được ném lên `SynchronizationContext` và có thể làm sập ứng dụng.

Event handler bắt buộc có chữ ký `void` nên là ngoại lệ hợp lệ, nhưng phải tự bọc `try/catch` bên trong. Mọi method async khác trả về `Task`.

### [TB] Data binding trong WinForms hoạt động thế nào?

- **Simple binding**: `txtName.DataBindings.Add("Text", customer, nameof(Customer.Name))`.
- **Complex binding**: `grid.DataSource = list`.
- `BindingSource` làm trung gian: điều hướng, lọc, sắp xếp, gom thông báo thay đổi.
- Để UI tự cập nhật khi dữ liệu đổi: model cài `INotifyPropertyChanged`, danh sách dùng `BindingList<T>` (phát `ListChanged`).

Binding giúp tách logic khỏi code gán giá trị tay, là nền để áp dụng MVP/MVVM.

### [TB] Tối ưu `DataGridView` khi hiển thị hàng chục nghìn dòng?

- Bật **VirtualMode** và cấp dữ liệu qua `CellValueNeeded`: chỉ tạo dữ liệu cho các ô đang nhìn thấy.
- Phân trang hoặc tải dần từ DB thay vì đổ toàn bộ.
- Tắt `AutoSizeColumnsMode`/`AutoSizeRowsMode` (tính kích thước rất tốn).
- Gán `DataSource` một lần thay vì thêm từng dòng; gọi `SuspendLayout`/`ResumeLayout` khi cập nhật hàng loạt.
- Bật double buffering để giảm nhấp nháy.

### [TB] Áp dụng MVP (Model-View-Presenter) trong WinForms thế nào? Vì sao?

Logic trong code-behind (`Form1.cs`) khó test và khó tái sử dụng. MVP tách ra:
- **View**: Form cài interface `ICustomerView` (thuộc tính, event `SaveClicked`), không chứa logic.
- **Presenter**: nhận `ICustomerView` + service, xử lý event, gọi nghiệp vụ, cập nhật view.
- **Model**: dữ liệu và nghiệp vụ.

Presenter chỉ phụ thuộc interface nên unit test được với view giả. .NET 7+ còn hỗ trợ **Command binding** cho WinForms, mở đường áp dụng MVVM.

### [TB] Dùng Dependency Injection trong ứng dụng WinForms thế nào?

```csharp
var host = Host.CreateDefaultBuilder()
    .ConfigureServices(s => {
        s.AddDbContextFactory<AppDb>(o => o.UseSqlServer(cs));
        s.AddTransient<MainForm>();
        s.AddTransient<IOrderService, OrderService>();
    }).Build();
Application.Run(host.Services.GetRequiredService<MainForm>());
```
Lưu ý: ứng dụng desktop không có "request scope" → dùng `IDbContextFactory` để tạo DbContext ngắn hạn cho từng thao tác, thay vì một DbContext sống suốt đời form (dữ liệu cũ, bộ nhớ phình to). Form con tạo qua factory để vẫn nhận được DI.

### [TB] Vì sao ứng dụng WinForms bị rò rỉ bộ nhớ hoặc GDI handle?

- Form/control tạo ra mà không dispose (đặc biệt `ShowDialog`).
- Đăng ký event của object sống lâu (service singleton, static event) mà không gỡ.
- `Font`, `Brush`, `Pen`, `Bitmap` không dispose → cạn **GDI handle** (giới hạn mặc định 10.000/tiến trình) → lỗi "A generic error occurred in GDI+".
- Tạo control động liên tục mà không xóa.

Theo dõi cột GDI Objects và USER Objects trong Task Manager, dùng memory profiler.

### [TB] Một ứng dụng desktop nên kết nối DB trực tiếp hay qua API?

**Kết nối trực tiếp** (2 tầng): đơn giản, nhanh làm; nhưng connection string (có thể kèm mật khẩu) nằm ở máy người dùng, khó kiểm soát quyền, khó cập nhật schema, không chạy được qua internet một cách an toàn.

**Qua Web API** (3 tầng): bảo mật tốt hơn (xác thực theo user, DB không lộ ra ngoài), logic nghiệp vụ tập trung, dùng lại cho web/mobile. Đây là hướng nên chọn cho hệ thống mới hoặc khi hiện đại hóa.

### [NC] Triển khai và cập nhật ứng dụng WinForms có những cách nào?

- **ClickOnce**: cài từ web/share, tự kiểm tra cập nhật, không cần quyền admin. Đã hỗ trợ trên .NET 6+.
- **MSIX**: đóng gói hiện đại, cài/gỡ sạch, cập nhật qua App Installer hoặc Intune.
- **MSI** (WiX), Squirrel/Velopack: tự kiểm soát luồng cập nhật.
- **Self-contained** / **single-file**: kèm runtime, máy khách không cần cài .NET.

Doanh nghiệp thường phân phối qua Intune/SCCM. Nhớ ký số (code signing) để tránh cảnh báo SmartScreen.

### [NC] Chuyển ứng dụng WinForms từ .NET Framework lên .NET 8 cần lưu ý gì?

- Chạy **.NET Upgrade Assistant** để chuyển project sang SDK-style.
- Kiểm tra thư viện bên thứ ba (bộ control của DevExpress, Telerik, Infragistics) đã có bản cho .NET mới chưa.
- API không còn: `AppDomain` nhiều miền, .NET Remoting, WCF server (dùng CoreWCF/gRPC), một số control cũ (`DataGrid`, `ContextMenu` cũ đã bị bỏ).
- `app.config` vẫn dùng được cho connection string, nhưng nên chuyển sang `appsettings.json`.
- Designer chạy ngoài tiến trình Visual Studio, control tùy biến có thể cần chỉnh lại.
- Kiểm thử kỹ hiển thị theo DPI, font mặc định đã đổi sang Segoe UI 9pt.

### [NC] WinForms, WPF, WinUI 3, MAUI và Blazor Hybrid: chọn thế nào cho ứng dụng desktop mới?

- **WinForms**: nhanh làm ứng dụng nghiệp vụ dạng form/lưới, team quen, chỉ chạy Windows, giao diện kém linh hoạt.
- **WPF**: XAML, binding mạnh, MVVM, giao diện tùy biến cao; chỉ chạy Windows, rất trưởng thành.
- **WinUI 3**: giao diện Windows hiện đại (Fluent), hệ sinh thái còn non.
- **.NET MAUI**: đa nền tảng (Windows, macOS, iOS, Android), một code base.
- **Blazor Hybrid** (trong WPF/WinForms/MAUI): dùng lại component web; hợp khi đã có web Blazor.

Ứng dụng nghiệp vụ nội bộ chỉ chạy Windows: WinForms/WPF vẫn hợp lý. Cần web và đa nền tảng thì cân nhắc làm web app trước.

### [NC] Làm sao hiện đại hóa dần một ứng dụng WinForms lớn thay vì viết lại?

1. Nâng lên .NET 8 trước (hiệu năng, bảo mật, hỗ trợ dài hạn).
2. Tách logic nghiệp vụ khỏi code-behind sang thư viện riêng (MVP/MVVM), thêm unit test.
3. Đưa truy cập dữ liệu ra sau một Web API → logic dùng chung được cho web.
4. Nhúng UI web vào ứng dụng desktop qua **WebView2** hoặc Blazor Hybrid cho các màn hình mới.
5. Chuyển dần từng màn hình hoặc nghiệp vụ sang web (Strangler Fig), đo mức sử dụng để ưu tiên.

### [NC] Xử lý exception toàn cục trong WinForms thế nào?

```csharp
Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
Application.ThreadException += (s, e) => { log.Error(e.Exception); ShowFriendlyError(); };
AppDomain.CurrentDomain.UnhandledException += (s, e) => log.Fatal((Exception)e.ExceptionObject);
TaskScheduler.UnobservedTaskException += (s, e) => { log.Error(e.Exception); e.SetObserved(); };
```
- `ThreadException`: lỗi trên thread UI, ứng dụng có thể chạy tiếp.
- `UnhandledException`: lỗi trên thread khác, tiến trình vẫn sẽ bị tắt; chỉ kịp ghi log.
- Gửi log về server (Sentry, Application Insights) để biết lỗi trên máy người dùng.

### [CB] Truyền dữ liệu giữa các form có những cách nào?

- Qua **constructor**: `new EditForm(customer)`.
- Qua **thuộc tính** công khai: đọc `dlg.Result` sau khi `ShowDialog()` trả về `OK`.
- Qua **event**: form con phát `CustomerSaved`, form cha đăng ký để làm mới danh sách (hợp với form non-modal).
- Qua một service/state dùng chung được inject.

Tránh: truy cập thẳng control của form khác (`mainForm.txtName.Text = ...`) hoặc biến static toàn cục, vì tạo phụ thuộc chặt và khó bảo trì.

### [CB] Phân biệt `Click` và `DoubleClick`, `KeyDown`, `KeyPress` và `KeyUp`?

- `KeyDown`: nhấn phím, nhận được cả phím điều khiển (F1, mũi tên, Ctrl). Dùng `e.KeyCode`, `e.Control`; đặt `e.SuppressKeyPress = true` để chặn ký tự.
- `KeyPress`: chỉ ký tự đã được dịch (`e.KeyChar`), hợp để lọc ký tự nhập (chỉ cho nhập số).
- `KeyUp`: khi thả phím.
- Phím tắt cho cả form: đặt `KeyPreview = true` để form nhận phím trước control, hoặc override `ProcessCmdKey`.

### [TB] User control và custom control khác nhau thế nào?

- **UserControl**: ghép nhiều control có sẵn thành một khối dùng lại (ví dụ ô địa chỉ gồm tỉnh, huyện, xã), thiết kế bằng designer. Dễ làm.
- **Custom control**: kế thừa `Control` (hoặc một control có sẵn như `TextBox`) và tự vẽ trong `OnPaint`. Dùng khi cần hình thức hoặc hành vi mới hoàn toàn.

Nên phơi ra thuộc tính và event rõ ràng, thêm `[Category]`, `[Description]`, `[DefaultValue]` để dùng tốt trong designer, và kiểm tra `DesignMode` để không chạy code truy cập DB lúc đang thiết kế.

### [TB] Tự vẽ (owner draw) và giảm nhấp nháy trong WinForms thế nào?

- Override `OnPaint(PaintEventArgs e)` và vẽ bằng `e.Graphics`; không tự tạo `Graphics` bằng `CreateGraphics()` để vẽ lâu dài (mất khi cửa sổ vẽ lại).
- Gọi `Invalidate()` để yêu cầu vẽ lại, không gọi `OnPaint` trực tiếp.
- Giảm nhấp nháy: `DoubleBuffered = true` hoặc `SetStyle(ControlStyles.OptimizedDoubleBuffer | ControlStyles.AllPaintingInWmPaint, true)`.
- Dispose `Pen`, `Brush`, `Font` tự tạo (hoặc dùng `Pens.Black` có sẵn).
- `ListBox`/`ComboBox`/`TabControl` có chế độ `DrawMode.OwnerDrawFixed` để vẽ từng phần tử.

### [TB] Lưu cấu hình người dùng (kích thước cửa sổ, lựa chọn gần nhất) ở đâu?

- `Properties.Settings` (user scope): lưu vào `%LocalAppData%`, gọi `Settings.Default.Save()`.
- File JSON tự quản lý trong `Environment.SpecialFolder.ApplicationData`.
- **Không** ghi vào thư mục cài đặt (`Program Files` cần quyền admin) hay registry HKLM.

Cấu hình chung của ứng dụng (địa chỉ API) đặt ở `appsettings.json`; bí mật không nên lưu trên máy người dùng, hoặc nếu bắt buộc thì mã hóa bằng DPAPI (`ProtectedData`).
