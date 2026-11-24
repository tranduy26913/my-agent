---
title: VB.NET
description: Cú pháp và khác biệt so với C#, Option Strict, xử lý lỗi, bảo trì và chuyển đổi hệ thống VB6/VB.NET cũ.
group: .NET Backend
---

### [CB] VB.NET và C# khác nhau thế nào? Có chạy chung được không?

Cả hai biên dịch ra cùng **IL** và chạy trên cùng CLR, dùng chung thư viện .NET. Một solution có thể có project VB.NET tham chiếu project C# và ngược lại (nhưng mỗi project chỉ một ngôn ngữ).

Khác biệt chủ yếu là cú pháp: VB **không phân biệt hoa thường**, dùng từ khóa thay cho ký hiệu (`End If`, `AndAlso`), có namespace `My`, XML literal, late binding khi `Option Strict Off`. Microsoft đã tuyên bố VB.NET chỉ duy trì ổn định, không thêm tính năng ngôn ngữ mới; C# là lựa chọn cho dự án mới.

### [CB] `Option Strict`, `Option Explicit` và `Option Infer` là gì? Vì sao nên bật `Option Strict On`?

- `Option Explicit On`: bắt buộc khai báo biến trước khi dùng (mặc định bật).
- `Option Strict On`: cấm chuyển kiểu thu hẹp ngầm định (ví dụ `Double` → `Integer`) và cấm **late binding** trên `Object`.
- `Option Infer On`: cho phép suy luận kiểu `Dim x = 5`.

Mặc định `Option Strict` **tắt** → code biên dịch được nhưng lỗi ép kiểu chỉ lộ lúc chạy, và chậm hơn do late binding. Nên bật ở cấp project, sửa dần trong code cũ.

### [CB] Phân biệt `And`/`AndAlso` và `Or`/`OrElse`?

- `And`, `Or`: **luôn** đánh giá cả hai vế (cũng là toán tử bit).
- `AndAlso`, `OrElse`: đánh giá **ngắn mạch** (short-circuit), giống `&&`, `||` của C#.

```vb
If obj IsNot Nothing AndAlso obj.Count > 0 Then ...
' Dùng And ở đây sẽ ném NullReferenceException khi obj là Nothing
```

### [CB] `Nothing` trong VB.NET khác `null` của C# ở điểm nào?

`Nothing` là **giá trị mặc định** của kiểu, không hẳn là null:
- Reference type: `Nothing` = null.
- Value type: `Dim i As Integer = Nothing` → `0`.

So sánh với `Nothing`: dùng `Is Nothing` / `IsNot Nothing` cho reference type. Viết `If s = Nothing` với `String` là đúng khi `s` rỗng **hoặc** null (vì `""` = `Nothing` trong phép so sánh chuỗi), khác hành vi của C#. Kiểu nullable: `Integer?` hoặc `Nullable(Of Integer)`.

### [CB] Khai báo biến, mảng và generic trong VB.NET thế nào?

```vb
Dim name As String = "An"
Dim nums() As Integer = {1, 2, 3}
Dim arr(4) As Integer          ' 5 phần tử: chỉ số 0..4 (cận trên, không phải độ dài)
Dim list As New List(Of String)
Dim dict As New Dictionary(Of Integer, String)
Const MaxItems As Integer = 100
```
Bẫy hay gặp với người từ C#: `Dim arr(4)` tạo **5** phần tử. `ReDim Preserve` đổi kích thước mảng nhưng copy toàn bộ dữ liệu, nên dùng `List(Of T)`.

### [CB] `Sub` và `Function` khác nhau thế nào? `ByVal` và `ByRef`?

- `Sub`: không trả về giá trị (như `void`).
- `Function`: trả về giá trị qua `Return` (hoặc gán vào tên hàm theo kiểu cũ).
- `ByVal` (mặc định): truyền bản sao giá trị (với reference type là bản sao tham chiếu).
- `ByRef`: truyền tham chiếu tới biến, tương đương `ref` của C#.

```vb
Function Add(ByVal a As Integer, ByVal b As Integer) As Integer
    Return a + b
End Function
```

### [CB] Xử lý lỗi trong VB.NET: `Try/Catch` và `On Error` khác nhau thế nào?

- `Try ... Catch ex As Exception When điều_kiện ... Finally ... End Try`: xử lý lỗi có cấu trúc, giống C#. VB có **exception filter** (`When`) từ rất lâu.
- `On Error GoTo` / `On Error Resume Next`: kiểu cũ từ VB6. `Resume Next` **bỏ qua lỗi im lặng** → dữ liệu sai mà không ai biết.

Khi bảo trì code cũ: thay dần `On Error` bằng `Try/Catch`, không được nuốt exception mà không log.

### [TB] Module trong VB.NET là gì? Tương đương gì trong C#?

`Module` là kiểu mà mọi thành viên đều tự động là `Shared` (static), không tạo instance được. Tương đương `static class` trong C#.

Điểm khác: thành viên của module được **import ngầm** vào toàn bộ project, gọi `Helper()` mà không cần `ModuleName.Helper()` → dễ trùng tên và khó tìm nguồn gốc. Code cũ hay lạm dụng module làm nơi chứa biến toàn cục (global state), gây khó test và lỗi đa luồng.

### [TB] `Shared` trong VB.NET là gì?

`Shared` = `static` của C#: thành viên thuộc về **kiểu**, không thuộc về instance.

```vb
Public Class Counter
    Public Shared Count As Integer
    Public Shared Function NextId() As Integer
        Count += 1
        Return Count
    End Function
End Class
```
Trong ứng dụng web, biến `Shared` dùng chung cho **mọi request và mọi user** → không được lưu dữ liệu của người dùng vào đó, và phải đảm bảo thread-safe.

### [TB] Sự kiện trong VB.NET: `WithEvents`/`Handles` và `AddHandler` khác nhau thế nào?

- **Tĩnh**: khai báo biến `WithEvents`, method xử lý gắn `Handles`:
```vb
Private WithEvents btnSave As Button
Private Sub btnSave_Click(sender As Object, e As EventArgs) Handles btnSave.Click
```
- **Động**: `AddHandler btn.Click, AddressOf OnClick` và gỡ bằng `RemoveHandler`. Dùng cho control tạo lúc chạy.

Khai báo event riêng: `Public Event Saved As EventHandler` và phát bằng `RaiseEvent Saved(Me, EventArgs.Empty)` (tự kiểm tra null giúp bạn).

### [TB] LINQ và lambda trong VB.NET viết thế nào?

```vb
Dim adults = From p In people
             Where p.Age >= 18
             Order By p.Name
             Select p.Name

Dim names = people.Where(Function(p) p.Age >= 18).Select(Function(p) p.Name).ToList()
people.ForEach(Sub(p) Console.WriteLine(p.Name))
```
`Function(...)` là lambda có giá trị trả về, `Sub(...)` là lambda không trả về. Cú pháp truy vấn của VB phong phú hơn C# (có `Aggregate`, `Skip While`, `Distinct` ngay trong cú pháp truy vấn).

### [TB] Async/Await trong VB.NET viết thế nào?

```vb
Private Async Function LoadAsync() As Task(Of List(Of Order))
    Dim json = Await _http.GetStringAsync(url)
    Return JsonSerializer.Deserialize(Of List(Of Order))(json)
End Function

Private Async Sub btnLoad_Click(sender As Object, e As EventArgs) Handles btnLoad.Click
    grid.DataSource = Await LoadAsync()
End Sub
```
Quy tắc giống C#: chỉ `Async Sub` cho event handler; còn lại trả về `Task`. Không dùng `.Result`/`.Wait()` trên thread UI (gây deadlock).

### [TB] Namespace `My` là gì?

Một lối tắt chỉ có trong VB tới các chức năng hay dùng:
- `My.Settings`: cấu hình người dùng/ứng dụng.
- `My.Computer.FileSystem`: thao tác file.
- `My.Application`: thông tin ứng dụng, sự kiện khởi động/tắt.
- `My.Resources`: tài nguyên nhúng.
- `My.User`: thông tin người dùng Windows.

Tiện cho WinForms nhưng gắn chặt với VB và một phần chỉ dùng được trên Windows; khi chuyển sang C# hoặc .NET hiện đại cần thay bằng API chuẩn.

### [TB] Late binding trong VB.NET là gì? Rủi ro?

Khi `Option Strict Off`, gọi thành viên trên biến kiểu `Object` được phân giải **lúc chạy**:
```vb
Dim excel As Object = CreateObject("Excel.Application")
excel.Visible = True
```
Hay dùng cho tự động hóa COM/Office. Rủi ro: gõ sai tên chỉ lỗi lúc chạy, không có IntelliSense, chậm. Thay thế: tham chiếu Primary Interop Assembly (có kiểu), hoặc gói late binding vào một lớp nhỏ duy nhất, phần còn lại của project bật `Option Strict On`.

### [TB] Bạn được giao bảo trì một hệ thống VB.NET cũ không có test. Bắt đầu thế nào?

1. Dựng được môi trường build và chạy trên máy local; ghi lại các bước.
2. Đưa code vào source control (nếu chưa có), thiết lập CI build.
3. Đọc luồng nghiệp vụ chính, vẽ sơ đồ module và phụ thuộc DB.
4. Viết **characterization test** (test ghi nhận hành vi hiện tại) quanh vùng sắp sửa.
5. Bật dần `Option Strict` theo từng file, sửa cảnh báo.
6. Sửa theo nguyên tắc "boy scout": cải thiện nhỏ ở nơi đang động vào, không viết lại toàn bộ.

### [NC] Chiến lược chuyển một ứng dụng VB.NET (.NET Framework) sang C#/.NET hiện đại?

- **Không viết lại toàn bộ cùng lúc** (big bang rất rủi ro).
- Dùng **.NET Upgrade Assistant** để nâng cấp project VB lên .NET 8 trước (VB.NET vẫn được hỗ trợ trên .NET 8 cho WinForms, thư viện, console). Đây là bước rẻ nhất.
- Áp dụng **Strangler Fig**: tính năng mới viết bằng C# (service hoặc thư viện mới), dần thay thế module cũ.
- Vì cùng IL, project VB và C# tham chiếu nhau được → chuyển dần từng project.
- Công cụ chuyển đổi tự động (Code Converter của ICSharpCode, Telerik) chỉ là điểm khởi đầu, phải review và test lại.
- Phần khó: WebForms (không có trên .NET Core) → phải viết lại UI; `My` namespace; late binding COM.

### [NC] Những khác biệt ngữ nghĩa nào giữa VB.NET và C# dễ gây bug khi chuyển đổi code?

- Chia số nguyên: `/` của VB luôn cho số thực, `\` mới là chia nguyên; C# `5/2 = 2`.
- Kích thước mảng: `Dim a(4)` là 5 phần tử, `new int[4]` là 4.
- So sánh chuỗi: `""` = `Nothing` trong VB; `Option Compare Text` làm so sánh không phân biệt hoa thường.
- `And`/`Or` không ngắn mạch.
- Hàm `CInt` **làm tròn kiểu ngân hàng** (2.5 → 2), còn `(int)` của C# **cắt bỏ** phần thập phân.
- `Mid`, `Left`, `InStr` dùng chỉ số bắt đầu từ 1.
- Tham số tùy chọn (`Optional`), thuộc tính có tham số (parameterized property) không có tương đương trực tiếp.

### [NC] VB6 khác VB.NET thế nào? Gặp hệ thống VB6 thì xử lý ra sao?

VB6 là ngôn ngữ dựa trên COM, chạy trên runtime riêng, không phải .NET: không có kế thừa đầy đủ, không có exception có cấu trúc, mảng có thể bắt đầu từ 1, dùng `Variant`. Microsoft đã ngừng hỗ trợ IDE từ lâu (runtime vẫn chạy trên Windows).

Hướng xử lý: đóng gói phần VB6 sau một ranh giới rõ ràng (COM interop hoặc một API), viết phần mới bằng .NET, chuyển dần theo nghiệp vụ. Ưu tiên ghi lại **quy tắc nghiệp vụ** ẩn trong code VB6, vì đó là tài sản thật sự cần giữ.

### [NC] COM Interop trong .NET là gì? Lưu ý gì khi làm việc với Office/COM?

.NET gọi COM thông qua **RCW** (Runtime Callable Wrapper); COM gọi .NET qua **CCW**.

Lưu ý:
- Phải giải phóng object COM (`Marshal.ReleaseComObject` hoặc `FinalReleaseComObject`), nếu không tiến trình Excel/Word bị treo lại trong Task Manager.
- Quy tắc "không dùng hai dấu chấm" (`xl.Workbooks.Open(...)` tạo RCW trung gian không giải phóng được).
- COM thường yêu cầu thread **STA**.
- Tự động hóa Office **không được hỗ trợ trên server**; dùng thư viện như OpenXML SDK, ClosedXML, EPPlus thay thế.

### [CB] Vòng lặp và rẽ nhánh trong VB.NET viết thế nào?

```vb
For i As Integer = 0 To list.Count - 1   ' To là cận trên BAO GỒM
Next
For Each item In list
    If item Is Nothing Then Continue For
    If item.Done Then Exit For
Next
Do While queue.Count > 0
Loop
Select Case score
    Case Is >= 90 : grade = "A"
    Case 70 To 89 : grade = "B"
    Case Else : grade = "C"
End Select
```
`Select Case` của VB linh hoạt hơn `switch` cổ điển của C# (có khoảng giá trị, phép so sánh). Lưu ý `For i = 0 To n` chạy cả `i = n`.

### [CB] Class, property và constructor trong VB.NET khai báo thế nào?

```vb
Public Class Customer
    Public Property Id As Integer
    Public Property Name As String = ""
    Public ReadOnly Property Display As String
        Get
            Return $"{Id} - {Name}"
        End Get
    End Property

    Public Sub New(id As Integer, name As String)
        Me.Id = id : Me.Name = name
    End Sub
End Class
```
`Me` = `this`, `MyBase` = `base`, `New` là constructor. Kế thừa: `Inherits`, cài interface: `Implements` (mỗi thành viên phải ghi rõ `Implements IFoo.Bar`).

### [TB] Từ khóa kế thừa trong VB.NET tương ứng với C# thế nào?

| VB.NET | C# |
|---|---|
| `Inherits` | `: BaseClass` |
| `Implements` | `: IInterface` |
| `MustInherit` | `abstract class` |
| `MustOverride` | `abstract` method |
| `Overridable` | `virtual` |
| `Overrides` | `override` |
| `NotInheritable` | `sealed class` |
| `NotOverridable` | `sealed override` |
| `Shadows` | `new` (che thành viên) |
| `Friend` | `internal` |

### [TB] `CType`, `DirectCast` và `TryCast` khác nhau thế nào?

- `CType(x, T)`: chuyển đổi tổng quát, kể cả chuyển đổi giá trị (`String` → `Integer`) và toán tử chuyển đổi tự định nghĩa. Lỗi thì ném exception.
- `DirectCast(x, T)`: chỉ ép kiểu khi có quan hệ kế thừa/cài đặt, nhanh hơn, tương đương `(T)x` trong C#.
- `TryCast(x, T)`: trả `Nothing` nếu không ép được, tương đương `as` trong C#; chỉ dùng với reference type.

Các hàm ngắn `CInt`, `CStr`, `CDate` là dạng đặc biệt của `CType` (chú ý `CInt` làm tròn kiểu ngân hàng).

### [TB] `Using` và `IDisposable` trong VB.NET viết thế nào?

```vb
Using conn As New SqlConnection(cs), cmd As New SqlCommand("SELECT ...", conn)
    conn.Open()
    Using reader = cmd.ExecuteReader()
        While reader.Read()
        End While
    End Using
End Using
```
Cài `IDisposable` trong VB: `Implements IDisposable` và method `Public Sub Dispose() Implements IDisposable.Dispose`. Visual Studio sinh sẵn đủ mẫu Dispose khi bấm Enter sau `Implements IDisposable`.

### [TB] Truy cập dữ liệu trong code VB.NET cũ thường gặp những vấn đề gì?

- **Nối chuỗi SQL** từ input → SQL injection. Sửa bằng `SqlParameter`:
```vb
cmd.CommandText = "SELECT * FROM Users WHERE Email = @email"
cmd.Parameters.Add("@email", SqlDbType.NVarChar, 256).Value = email
```
- Kết nối không đóng (thiếu `Using`) → cạn connection pool.
- `DataSet`/`DataTable` không có kiểu, truy cập cột bằng chuỗi `row("Name")` → lỗi lúc chạy, phải kiểm tra `DBNull.Value`.
- Logic nghiệp vụ nằm trong event của form.

Cải thiện dần: tham số hóa toàn bộ, đưa truy cập dữ liệu về lớp repository, cân nhắc Dapper/EF Core.
