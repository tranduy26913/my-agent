# Tool Chuyển văn bản scan, PDF sang Word và Excel giữ định dạng (tiếng Việt)

- Trạng thái (2026-11-28): **thí nghiệm E1–E4 xong, có mã bộ dựng `backend/app/convert/` nhưng CHƯA commit, chưa có API, giao diện, test**. Đường 1 (PDF có chữ) giữ nguyên 72% dòng khi Word dựng lại; đường 2 (scan giả) 65–71%. Bàn giao và việc tiếp theo: **mục 12**.
- Phạm vi: chỉ văn bản tiếng Việt. Đầu vào là PDF có lớp chữ, PDF scan, ảnh chụp/scan (PNG, JPG). Đầu ra là `.docx` (mọi loại văn bản) và `.xlsx` (chỉ phần bảng).
- Nền đã có:
  - ADR-005: dịch vụ OCR. PaddleOCR-VL-1.6 chạy ở `ocr-engine/`, Tesseract dự phòng, PDF chạy thành job (`ocr_jobs`).
  - ADR-007: `docio`. Đã có mô hình khối (`Block`, `Run`, bảng lồng ô), ghi docx bằng python-docx, `read_pdf` và `ocr_adapter`.
  - `app/ocr/layout.py`: bộ cắt vùng bảng tự viết, dùng ngưỡng đặt tay.
- Cần quyết định mới: **ADR-013** (phương án dựng bố cục và mở rộng mô hình khối của `docio`). Xem mục 9.

## 1. "Giữ đúng định dạng" nghĩa là gì: phải chốt trước khi làm

Với bản scan, không công cụ nào khôi phục được 100% định dạng gốc. Ảnh không chứa tên font, không chứa style, không chứa công thức Excel. Vì vậy phải định nghĩa "đúng" thành những điều **đo được**:

| Mức | Nội dung | Scan làm được? | Cách đo |
|---|---|---|---|
| **A. Chữ** | Đúng từng chữ, đủ dấu tiếng Việt, đúng thứ tự đọc | ✅ đây là mức bắt buộc | CER/WER so với bản gõ tay |
| **B. Cấu trúc** | Heading, đoạn, danh sách, bảng (kể cả ô gộp), thứ tự các khối | ✅ | F1 theo loại khối; TEDS cho bảng |
| **C. Bố cục trang** | Khổ giấy, hướng trang, lề, căn trái/giữa/phải/đều, thụt đầu dòng, khoảng cách đoạn, ngắt trang | ✅ gần đúng | So vị trí khối sau khi render docx thành ảnh |
| **D. Kiểu chữ** | Đậm, nghiêng, gạch chân, IN HOA, cỡ chữ tương đối | ⚠️ một phần | So từng run trên bộ mẫu |
| **E. Font chính xác, màu, con dấu, chữ ký** | | ❌ không khôi phục. Font quy về Times New Roman. Con dấu và chữ ký giữ dưới dạng **ảnh cắt ra** từ bản gốc | |
| **F. Excel: công thức** | `=SUM(...)` | ❌ chỉ có giá trị. Dòng "Tổng cộng" được **kiểm** chứ không dựng lại thành công thức | |

Đề xuất mục tiêu bản đầu: **A + B + C đạt ngưỡng; D tốt nhất có thể; E và F báo rõ là không có.**

Hai kiểu đầu ra docx, chỉ chọn **một** kiểu làm mặc định:

- **Luồng chảy (flow), đề xuất làm mặc định.** Đoạn văn là đoạn thật, bảng là bảng thật. Mở ra sửa được ngay. Nhìn gần giống bản gốc, nhưng dòng có thể xuống khác chỗ.
- **Đặt chỗ tuyệt đối (exact).** Mỗi dòng là một text box ở đúng toạ độ. Nhìn giống hệt, nhưng gần như không sửa được. Người dùng chuyển sang Word là để sửa, nên kiểu này chỉ làm khi thật sự có người cần.

## 2. Lợi thế riêng của tiếng Việt và văn bản hành chính

Đây là chỗ tool này hơn được công cụ chung (Adobe, ABBYY, các trang chuyển đổi online):

1. **Thể thức theo Nghị định 30/2020/NĐ-CP.** Văn bản hành chính có khung cố định: quốc hiệu, tiêu ngữ, tên cơ quan, số và ký hiệu, địa danh và ngày, trích yếu, nơi nhận, khối chữ ký. Khung này nằm trong bảng không viền hai cột.
   - Code nhận ra từng thành phần bằng mẫu chữ và vị trí, ví dụ `CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM`, `Số:`, `Nơi nhận:`.
   - Sau đó code **dựng lại đúng thể thức chuẩn**: font, cỡ, đậm, gạch dưới tiêu ngữ, lề 20–25/15–20 mm. Không cố chép từng pixel.
   - Kết quả "đúng format" hơn chép theo ảnh, vì bản scan thường lệch và méo.
   - Quy tắc viết một lần, dùng chung với tool 3 "Soạn văn bản hành chính" của docs/09.
2. **Tiếng Việt có số âm tiết hữu hạn**, khoảng 7.000 âm tiết có nghĩa. Mỗi từ OCR đọc ra được kiểm có phải âm tiết hợp lệ không, ví dụ `nghiã` sai, `nghĩa` đúng.
   - Từ không hợp lệ được **tô vàng và gắn comment** trong docx để người duyệt xem.
   - Không tự sửa, đúng nguyên tắc "code kiểm, người duyệt" của docs/09.
3. **Chuẩn hoá Unicode NFC và kiểu bỏ dấu** (`hoà`/`hòa`). Đã làm ở `ocr/service._nfc` và `read_pdf`, dùng lại.
4. **Số kiểu Việt Nam trong bảng**: `1.234.567` là một triệu, `0,5` là số thập phân, ngày viết `dd/mm/yyyy`.
   - Khi ghi Excel phải đổi thành **số thật**, kèm định dạng hiển thị `#,##0`.
   - Không được để thành chuỗi, cũng không được để Excel hiểu nhầm `1.234` là 1,234.

## 3. Hai đường xử lý theo loại đầu vào

Bước đầu tiên luôn là phân loại tệp. `read_pdf` đã có sẵn cờ `needs_ocr` và `scan_page` để làm việc này.

### Đường 1: PDF có lớp chữ (xuất từ Word, phần mềm kế toán)

Không cần OCR. Chữ, font, cỡ, toạ độ đều đã nằm trong PDF.

- **docx**: thử `pdf2docx`, thư viện dựng trên PyMuPDF có sẵn trong dự án. Nó dựng đoạn và bảng từ toạ độ.
  - **Cần đo** trên PDF tiếng Việt: lỗi dấu cách không ngắt U+00A0 (đã gặp ở ADR-007), font nhúng thiếu bảng mã, bảng không viền.
  - Nếu kết quả kém thì tự dựng từ `page.get_text("dict")` cùng bước dựng chung ở mục 4.
- **xlsx**: dùng `page.find_tables()` của PyMuPDF để lấy ô và ô gộp.
- **Giấy phép**: `pdf2docx` 0.5.13 theo **MIT** (kiểm ngày 2026-11-27 từ metadata gói; ghi "GPL-3.0" trước đây là sai), PyMuPDF theo AGPL-3.0 (đã dùng). Dùng nội bộ thì không vướng; nếu đem bán thì phải xem lại AGPL của PyMuPDF.

### Đường 2: scan hoặc ảnh

Đây là phần khó và là phần chính của tool.

```
ảnh trang
  → tiền xử lý: xoay thẳng, khử nghiêng, khử bóng (preprocess.py đã có một phần)
  → PHÂN TÍCH BỐ CỤC: tìm các vùng tiêu đề, đoạn, bảng, con dấu, chữ ký, header/footer kèm toạ độ, rồi THỨ TỰ ĐỌC
  → mỗi vùng gọi đúng câu lệnh OCR:
        đoạn, tiêu đề → "OCR:"
        bảng          → "Table Recognition:"   (ra bảng có cấu trúc: hàng, ô, ô gộp)
        con dấu       → "Seal Recognition:"     (lấy chữ trên dấu; ảnh dấu vẫn cắt ra để chèn)
  → DỰNG KHỐI: vùng + chữ + toạ độ → Block (mục 4)
  → KIỂM: âm tiết, số học bảng, thể thức (mục 5)
  → GHI docx / xlsx
```

Chỗ yếu nhất hiện nay là **phân tích bố cục**. `layout.py` chỉ tìm **một** khung bảng có viền bằng ngưỡng đặt tay, và ADR-005 đã ghi rõ là có thể hỏng với ảnh thật. Hai phương án thay thế, quyết định ở ADR-013:

| Phương án | Ưu | Nhược |
|---|---|---|
| **(a) PP-DocLayout** (mô hình dò bố cục đi kèm pipeline đầy đủ của PaddleOCR-VL) | Cùng hệ với model đang dùng. Ra hơn 20 loại vùng kèm thứ tự đọc. Nhỏ, có thể chạy CPU | Thêm một model và một phụ thuộc; phải đo RAM, vì RAM máy đang sát (xem ram-budget) |
| (b) Tự mở rộng `layout.py`: dùng hình chiếu ngang/dọc và đường kẻ | Không thêm model | Mỗi kiểu trang mới lại phải chỉnh tay; bảng không viền và bố cục hai cột rất khó |

Đề xuất chọn **(a)**: đo trước, rồi giữ (b) làm dự phòng khi model không chạy được.

Cỡ chữ, căn lề và thụt dòng **không lấy từ OCR** mà tính từ **toạ độ hộp chữ**:

- Chiều cao dòng quy ra cỡ chữ: lấy cỡ phổ biến nhất trên trang làm 13–14 pt, các dòng khác tính tương đối theo đó.
- Mép trái và mép phải của dòng so với lề trang quy ra căn trái, giữa, phải hoặc đều.
- Đậm và nghiêng: PaddleOCR-VL không báo. Tạm ước lượng đậm bằng độ dày nét (tỉ lệ điểm đen trong hộp chữ). Đây là chỗ cần đo; nếu không đạt thì ghi `report` là không có.

## 4. Mở rộng mô hình khối của `docio`

Mô hình `Block` hiện có đủ chữ, run (đậm, nghiêng, gạch chân) và bảng lồng ô. Tool này cần thêm các trường sau. Đây là thay đổi của ADR-007 nên ghi vào ADR-013:

| Thêm | Ở đâu | Để làm gì |
|---|---|---|
| `align`, `indent_first`, `space_before/after` | `Block` | Mức C |
| `font_size` (pt, tương đối) | `Run` | Mức D |
| `colspan`, `rowspan` | ô bảng | Ô gộp: docx `merge`, xlsx `merge_cells` |
| `bbox`, `page`, `confidence` | `Block` | Đối chiếu với ảnh gốc trên màn duyệt; tô chỗ nghi ngờ |
| `kind = "image"` (con dấu, chữ ký, hình) | `Block` | Chèn ảnh cắt từ bản gốc |
| `PageSetup` (khổ, hướng, 4 lề) | `Document` | Section của docx |
| `role` (quoc_hieu, tieu_ngu, so_ky_hieu, trich_yeu, noi_nhan, chu_ky...) | `Block` | Dựng thể thức NĐ30 |

Giữ nguyên nguyên tắc của ADR-007: `docio` **không biết gì về OCR**. Bước dựng khối nhận danh sách `(vùng, chữ, bbox)` từ người gọi.

## 5. Kiểm tra (code tất định, ra `Finding[]`)

| Kiểm | Cách | Khi sai |
|---|---|---|
| Âm tiết tiếng Việt | Tra từng âm tiết trong danh sách âm tiết hợp lệ; bỏ qua số, mã, chữ viết tắt IN HOA | Tô vàng và gắn comment docx |
| Độ tin cậy OCR thấp | Điểm của engine, nếu có, hoặc đọc lại vùng bằng Tesseract và so hai bản | Tô vàng |
| Số học bảng | Cộng cột so với dòng "Tổng cộng"/"Cộng"; cột thành tiền so với số lượng × đơn giá | Cảnh báo trên màn duyệt và trong sheet `_kiem_tra` của xlsx |
| Số tiền bằng chữ | "Bằng chữ: ..." đổi ra số rồi so với số tổng (`extract.py` có thể đã có một phần) | Cảnh báo |
| Thể thức | Đủ thành phần bắt buộc; số ký hiệu đúng mẫu `số/năm/viết tắt` | Ghi vào báo cáo; **không tự thêm** thành phần còn thiếu |
| Mất mát | Vùng không đọc được, trang trắng, chữ viết tay | Ghi `report.notes`, hiện ở đầu kết quả |

Nguyên tắc: **không tự sửa chữ.** Mọi chỗ nghi ngờ đều để người duyệt quyết.

## 6. Luồng người dùng trên portal (`/tools/convert`)

1. Tải tệp lên, chọn đầu ra (Word, Excel, hoặc cả hai), đánh dấu "Tài liệu Mật" nếu có.
2. Chạy thành **job**, dùng lại hàng đợi `ocr_jobs`. Mỗi trang mất 16–25 giây, nên văn bản 10 trang mất vài phút. Hiện tiến độ theo trang.
3. **Màn duyệt hai cột**: trái là ảnh trang gốc, phải là bản dựng. Bấm một khối ở bên này thì bên kia tô khung tương ứng (nhờ `bbox`). Chỗ nghi ngờ tô vàng, có danh sách để nhảy tới. Sửa chữ ngay tại chỗ.
4. Xuất docx/xlsx từ bản đã duyệt. Bản xuất **không** ghi là "đã kiểm".
5. Tệp và kết quả có hạn lưu (TTL như `compare_runs`). Chỉ chủ job xem được. Tài liệu Mật bị xoá ngay khi xuất xong và ghi audit.

Tool MCP cho LibreChat (giống tool 7): để sau. Tệp lớn và có bước duyệt bằng tay nên hợp với portal hơn là khung chat.

## 7. Đo lường: làm trước khi viết mã dựng

Không có bộ đo thì không biết "giữ format" đã đạt hay chưa. `data/scan` hiện chỉ có ảnh tổng hợp sạch.

1. **Bộ mẫu**: 15–20 trang **thật**, nhiều loại:
   - công văn, quyết định, thông báo theo NĐ30;
   - bảng kê, đề nghị thanh toán, hoá đơn;
   - hợp đồng nhiều trang;
   - bảng nhiều trang, bảng không viền;
   - ảnh chụp điện thoại bị nghiêng hoặc có bóng.
   Mỗi trang có một bản docx/xlsx "chuẩn" do người gõ lại làm đáp án.
   **Nguồn công khai đã tìm (2026-11-27), chưa tải, chưa biết tệp nào là scan và tệp nào có lớp chữ.**
   - Đây là văn bản do cơ quan nhà nước ban hành, đăng công khai. Văn bản hành chính không thuộc đối tượng được bảo hộ quyền tác giả (Luật SHTT, Điều 15), nên dùng làm bộ đo được.
   - Không tìm thấy bộ dữ liệu OCR công khai nào dành riêng cho văn bản hành chính tiếng Việt. Một khảo sát năm 2025 (arXiv 2506.05061) cũng ghi nhận khoảng trống này.
   - Những tệp có `signed` trong tên là bản ký số. Trong đó có thể là bản scan có dấu đỏ, cũng có thể là PDF xuất thẳng từ Word; phải mở ra mới biết.

   | Loại | Cơ quan | Tệp | Kích thước |
   |---|---|---|---|
   | Công văn | UBND tỉnh Đồng Nai | [7053-cv.pdf](https://dongnai.gov.vn/uploads/binhphuoc/news/2025_10/7053-cv.pdf) | 1,0 MB |
   | Công văn | Văn phòng Chính phủ | [7795_vpcp-cds](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/8/7795_vpcp-cds_06082026_3-signed.signed.pdf) | 0,7 MB |
   | Công văn | Văn phòng Chính phủ | [11814_vpcp-qhdp](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/11/11814_vpcp-qhdp_16112026_2-signed.signed.pdf) | 0,3 MB |
   | Công văn | VKS Đồng Nai | [cv4252005vtltnn.pdf](https://vks.dongnai.gov.vn/Lists/VanBan/Attachments/52/cv4252005vtltnn.pdf) | chưa rõ |
   | Công văn | Tân Yên, Bắc Giang | [cv-1008a-2019](https://tanyen.bacgiang.gov.vn/documents/22783/6627223/cv-1008a-2019-1-pdf-315307064202845.pdf/1cd9c9bd-dc45-43cc-8d5e-3b6c544be6d4) | chưa rõ |
   | Thông báo kết luận | Văn phòng Chính phủ | [487_tb-vpcp](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/9/487_tb-vpcp_15092026_1-signed.signed.pdf) | 0,3 MB |
   | Thông báo | Sở Công Thương Khánh Hoà | [TB 160.pdf](https://sct.khanhhoa.gov.vn/Portals/0/VB2025/Thang12/TB%20160.pdf) | 0,4 MB |
   | Thông báo | Sở Xây dựng Quảng Ngãi | [490_TB-SXD](https://sxd.quangngai.gov.vn/upload/2006772/20260824/490_TB-SXD_77a6c.pdf) | 0,6 MB |
   | Thông báo | Bộ Xây dựng | [BXD_33-TB-BXD](https://moc.gov.vn/Images/editor/files/QLVB/2026/BXD_33-TB-BXD_30012026.pdf) | 0,5 MB |
   | Quyết định | Phước Long, Bình Phước | [qd-1930](https://longphuoc.phuoclong.binhphuoc.gov.vn/uploads/longphuoc/news/2023_12/qd-1930-ngay-27112023.pdf) | chưa rõ |
   | Quyết định | Tân Yên, Bắc Giang | [220231031152247.pdf](https://tanyen.bacgiang.gov.vn/documents/22783/18199183/220231031152247.pdf/af01df4d-dcb1-414b-8ce2-b17f1caaec71) | chưa rõ |
   | Quyết định | Việt Yên, Bắc Giang | [120231029170710.pdf](https://vietyen.bacgiang.gov.vn/documents/22791/18259458/120231029170710.pdf/ebe88e7e-ce44-44b7-887c-ebe31b648d0e) | chưa rõ |
   | Quyết định | Lộc Ninh, Bình Phước | [01-2024-1_1.pdf](https://locninh.binhphuoc.gov.vn/uploads/locninh/about/01-2024-1_1.pdf) | chưa rõ |
   | Tờ trình | Lai Châu | [7_7e4c2.pdf](https://laichau.gov.vn/upload/2000066/20250418/7_7e4c2.pdf) | 1,8 MB |
   | Tờ trình | Quảng Điền, Thừa Thiên Huế | [Tờ trình ... chủ trương đầu tư](https://quangdien.thuathienhue.gov.vn/UploadFiles/TinTuc/Tờ%20trình%20về%20việc%20đề%20nghị%20giao%20UBND%20huyện%20quyết%20định%20chủ%20trương%20đầu%20tư%20dự%20án%20sử%20dụng%20ngân%20sách%20cấp%20huyện%20quản%20lý.pdf) | chưa rõ |
   | Tờ trình | Bình Phước | [document-30.pdf](https://binhphuoc.gov.vn/uploads/binhphuoc/news/2023_09/document-30.pdf) | chưa rõ |
   | Tờ trình | Sơn Động, Bắc Giang | [TTr TNMT xử phạt](https://sondong.bacgiang.gov.vn/documents/22803/21057107/1715072233027_TTr%20TNMT%20x%E1%BB%AD%20ph%E1%BA%A1t%20%C3%B4ng%20%C4%90%E1%BB%8Bnh(vannd_sondong).pdf/3976b854-2b3f-4c86-8115-2b5a458f5ef2) | chưa rõ |

   - Có hai link đã chết (404), nên không đưa vào bảng.
   - "Chưa rõ" nghĩa là máy chủ không trả lời yêu cầu chỉ hỏi kích thước tệp.
   - Tờ trình ở Sơn Động có tên một cá nhân trong tiêu đề ("xử phạt ông Định"). Văn bản này đã đăng công khai, nhưng chỉ nên dùng nội bộ để đo, không đưa lên demo.
   **Kết quả tải (2026-11-27)** vào `data/eval/nd30/` (đã đưa vào `.gitignore`):
   - **Tải được 8/17 tệp, tổng 5,6 MB, 50 trang:** `02-cv`, `03-cv`, `04-cv`, `06-tb`, `07-tb`, `08-tb`, `09-tb`, `15-tt`.
   - **9 tệp không tải được:** 01, 05, 10–14, 16, 17, gồm cả 4 quyết định cấp huyện. Máy chủ không có tên miền hoặc không nhận kết nối. Có thể cổng cũ của huyện đã đóng sau đợt sắp xếp đơn vị hành chính năm 2025; mình chưa kiểm chứng điều này.
   - **Cả 8 tệp đều là PDF có lớp chữ, không tệp nào là bản scan.** Mỗi trang có 2.000–3.000 ký tự. Ảnh chỉ chiếm khoảng 4% diện tích trang và có ở trang cuối, nhiều khả năng là con dấu và chữ ký.
   - `15-tt` thực ra là một Kế hoạch (`/KH-UBND`), không phải Tờ trình.
   - `03-cv` và `09-tb` có dòng "Số:" để trống (`Số:   /VPCP-CĐS`).
   - **Đợt 2 (2026-11-27), quyết định:** tải được 6/9 tệp (`18-qd` đến `23-qd`, 5,0 MB, 93 trang).
     - Cả 6 tệp đều có lớp chữ.
     - Quyết định đủ thể thức có 4 tệp:
       - `19-qd`: 1756/QĐ-TTg (Thủ tướng);
       - `20-qd`: 88/QĐ-BCĐCP (Ban Chỉ đạo của Chính phủ);
       - `21-qd`: 127/2026, UBND tỉnh Đắk Lắk;
       - `23-qd`: 01/2025, UBND tỉnh Đắk Lắk.
     - Hai tệp chỉ có phụ lục, không có phần đầu theo thể thức: `18-qd` (phụ lục của 1266/QĐ-TTg) và `22-qd` (phụ lục 2247/QĐ-UBND Huế, 47 trang). Hai tệp này dùng được cho bước bảng (bước 5).
     - 3 tệp ở vbpl.moj.gov.vn không tải được vì không phân giải được tên miền, trong đó có bản 2460/2004, khả năng cao là bản scan thật.
   - **Tổng bộ mẫu hiện có: 14 tệp, 143 trang, tất cả đều có lớp chữ.** Vẫn chưa có bản scan thật nào.

   **Hệ quả: cách dựng bộ đo cho đường scan.** Vì các PDF này có lớp chữ, có thể dùng chúng làm **đáp án tự động**:
   1. Render từng trang ra ảnh ở 200–300 dpi.
   2. Làm giả lỗi scan: xoay nghiêng 0,5–3°, thêm nhiễu, giảm độ tương phản, nén JPEG.
   3. Ảnh thu được là "bản scan" của đường 2.
   4. Lớp chữ và toạ độ trong PDF gốc là đáp án cho mức A, B, C.
   5. Bản thân tệp PDF gốc là đầu vào cho đường 1.

   **Đã làm (2026-11-27): `python -m app.ocr.fakescan`** (`backend/app/ocr/fakescan.py`).
   - Đầu vào: 14 PDF, 143 trang.
   - Đầu ra ở `data/eval/nd30-scan/` (424 MB, đã đưa vào `.gitignore`, chạy mất 2,5 phút). Mỗi văn bản gồm:
     - 3 mức làm giả, mỗi mức có một PDF chỉ chứa ảnh (đã kiểm: cả 42 tệp không có lớp chữ) và ảnh JPG từng trang;
     - `gt/pNNN.json`: đáp án bố cục, toạ độ tính bằng pt;
     - `gt/pNNN.txt`: chữ thuần.

   | Mức | dpi | Nghiêng | Mô phỏng |
   |---|---|---|---|
   | `sach` | 300 | 0–0,6° | Máy scan văn phòng chỉnh tốt |
   | `vua` | 200 | 0,8–2° | Scan nhanh, mực nhạt, mép tối, JPEG nén mạnh |
   | `xau` | 150 | 2–3,5° | Photo nhiều đời rồi mới scan: nhoè, nhiễu dày, nhiều đốm |

   - **Chạy lại ra đúng kết quả cũ:** mỗi trang có hạt giống ngẫu nhiên riêng, lấy từ `--seed`, tên tệp, số trang và mức.
   - **Toạ độ đáp án khớp ảnh đã xoay.** Hàm `to_image_box(bbox, meta)` đổi hộp từ pt sang px theo dpi và góc của từng ảnh. Đã kiểm bằng mắt: vẽ hộp lên ảnh mức `xau` nghiêng 2,5°, hộp nằm đúng chỗ chữ.
   - **Đáp án có cả kiểu chữ:** cỡ, đậm, nghiêng, tên font của từng span. Nhờ vậy đo được cả mức D.
   - **Ba giới hạn của đáp án:**
     - **Thứ tự khối là thứ tự trong tệp PDF**, không nhất thiết là thứ tự người đọc.
     - **Ô chữ ký số** ("Người ký: ..., Thời gian ký: ...") nằm trong đáp án như chữ thường. Ô này không thuộc thể thức NĐ30, nên bước 4 cần một vai trò riêng cho nó (`chu_ky_so`).
     - **Số văn bản và ngày cấp lúc ký số** (ví dụ `7795`, `06`, `8`) là những dòng riêng trong đáp án. Phải ghép chúng vào dòng "Số:" và dòng ngày trước khi so.

   Một văn bản như vậy phục vụ được cả hai đường.

   **Điểm mốc, bước 0 (2026-11-27)**: `python -m app.ocr.eval_convert --path 1|2` (`backend/app/ocr/eval_convert.py`).
   - Báo cáo đầy đủ: `data/eval/reports/convert-path1-2026-11-27.md` và `convert-path2-2026-11-27.md`.
   - Bộ chuyển đổi được đo là **hiện trạng**: `docio.read_pdf` (đường 2 thêm OCR PaddleOCR-VL qua `app.ocr.service`), rồi ghi mỗi khối thành một đoạn bằng python-docx với mẫu mặc định. docio chưa có hàm dựng docx mới.
   - Đo trên tệp docx ghi ra.
   - Đường 1 đo cả 14 văn bản (143 trang). Đường 2 đo trang 1 của 14 văn bản × 3 mức = 42 trang, mỗi trang 20–70 giây. GPU lúc đo đang nạp sẵn qwen3-4b, OCR vẫn chạy được.

   | | Đường 1: PDF có chữ | Scan `sach` | Scan `vua` | Scan `xau` |
   |---|---|---|---|---|
   | CER (theo thứ tự) | 0,058 | 0,118 | 0,260 (0,127 nếu bỏ 1 trang hỏng) | 0,114 |
   | CER bỏ dấu | 0,057 | 0,110 | 0,247 | 0,102 |
   | F1 theo từ, không xét thứ tự | **1,000** | 0,936 | 0,856 (0,920 nếu bỏ trang hỏng) | 0,895 |
   | Chữ đậm giữ được (recall) | 100% | 0% | 0% | 0% |
   | Thành phần NĐ30 nằm trong đoạn riêng | 55/59 | 38/47 | 33/47 | 30/47 |
   | Khổ giấy đúng A4 | 0/14 (ra Letter 612×792) | 0/14 | 0/14 | 0/14 |
   | Đoạn có căn lề | 0% | 0% | 0% | 0% |
   | Font đúng (Times New Roman) | 0% | 0% | 0% | 0% |
   | Bảng hai cột phần đầu thể thức | không có (xếp chồng) | không có | không có | không có |

   **Đọc kết quả:**
   1. **Đường 1 giữ đủ chữ nhưng mất hết định dạng.** F1 bằng 1, đậm 100%. CER khoảng 0,06 chỉ do thứ tự khối (`sort=True` của `read_pdf` khác thứ tự trong tệp).
      - Khổ giấy, lề, căn lề, font, bảng thể thức đều mất. Đây đúng là phần bước 1 và bước 4 phải làm.
      - Vì chữ đã đúng, đường 1 nên ưu tiên dựng bố cục từ toạ độ có sẵn, không cần OCR.
   2. **Đường 2: OCR đọc chữ khá tốt, phần lớn lỗi là dấu và thứ tự.**
      - F1 theo từ đạt 0,90–0,94. CER bỏ dấu chỉ thấp hơn CER có dấu khoảng 0,01, nghĩa là lỗi dấu chiếm phần nhỏ trong CER.
      - Phần còn lại của CER là thứ tự đọc: phần đầu hai cột và ô chữ ký số đọc theo hàng ngang. Đây là việc của bước dựng bố cục (bước 3).
      - Lỗi dấu hay gặp nhất ở chữ IN HOA: `CHÍNH PHÚ` (đúng là PHỦ), `CÔNG HOÀ` (đúng là CỘNG), `CUC` (đúng là CỤC). Cột "quốc hiệu tách riêng" bị ❌ nhiều phần vì lỗi này (mẫu chữ không khớp), chứ không phải vì dính đoạn. Khi đo bước 4 phải tách hai loại lỗi này ra.
      - Ý nghĩa cho bước 4: nhận quốc hiệu và tiêu ngữ phải chịu được lỗi dấu (so khớp mờ hoặc so bản bỏ dấu), rồi **thay bằng chữ chuẩn**. Quốc hiệu và tiêu ngữ là chữ cố định, nên đây là chỗ hiếm hoi được phép sửa chữ OCR.
   3. **Mức `vua` không kém `xau` đều đặn như dự kiến.** Một trang (`04-cv`, mức `vua`) bị OCR đọc hỏng: 7.017 ký tự, 5 đoạn, trong khi trang gốc khoảng 2.900 ký tự, F1 chỉ 0,027. Nhiều khả năng model sinh lặp đến giới hạn token (trang này mất 70 giây so với 30–40 giây thường lệ). Cần thêm bước **phát hiện đầu ra hỏng**: độ dài bất thường, dòng lặp lại; khi gặp thì cắt vùng và đọc lại, hoặc chuyển sang Tesseract.
   4. **Mất kiểu chữ trên scan.** Đậm 0% vì OCR trả về chữ thuần. Muốn có mức D thì phải ước lượng từ ảnh (mục 3).
   5. **Thời gian:** 20–70 giây mỗi trang. Văn bản 5 trang mất khoảng 3 phút, nên bắt buộc phải chạy thành job.

   **Giới hạn của lần đo này:**
   - Đường 2 mới đo trang 1, không có trang chứa "Nơi nhận".
   - Thứ tự khối của đáp án là thứ tự trong PDF, nên CER phạt cả những thứ tự "đúng theo người đọc".
   - Chỉ số căn lề và bảng hiện chỉ đếm có hay không, chưa so với đáp án. Phải làm thêm khi tool bắt đầu đặt căn lề (bước 1). Cách này **không thay được** ảnh scan và ảnh chụp thật. Lỗi làm giả không giống bóng tay, giấy cong hay mực nhoè, nên vẫn cần một nhóm ảnh thật, nhỏ cũng được.

   - Đề xuất thêm bản **ảnh chụp điện thoại** của vài văn bản trên, in ra rồi chụp nghiêng, có bóng. Loại ảnh này trên mạng không có sẵn.

2. **Chỉ số**:
   - Mức A: CER.
   - Mức B: F1 theo loại khối, TEDS cho bảng.
   - Mức C: render docx ra ảnh, so vị trí khối với bản gốc (IoU trung bình).
   - Excel: tỉ lệ ô đúng giá trị **và** đúng kiểu (số hay chữ).
3. **Render docx ra ảnh để so** cần LibreOffice headless. ADR-007 mục 6 đã ghi là chưa dùng LibreOffice, nên chỉ dùng nó trong bước đo (eval), không dùng trong luồng chạy thật.
4. Đưa vào eval CI của docs/15 khi đã có.

## 8. Thứ tự làm đề xuất (mỗi bước dừng cho người dùng xem)

| Bước | Việc | Xong khi |
|---|---|---|
| 0 ✅ | Bộ mẫu và đáp án; đo **hiện trạng** (`read_pdf` + OCR hiện có → docx) để có mốc so | Có bảng điểm mốc (mục 7, 2026-11-27) |
| 1 | Đường 1: PDF có chữ → docx (thử pdf2docx) và xlsx (`find_tables`) | Điểm A, B, C trên PDF có chữ đạt ngưỡng chốt ở bước 0 |
| 2 | ADR-013 và đo PP-DocLayout (VRAM, RAM, thời gian, độ đúng vùng) | ADR được chốt |
| 3 | Đường 2: bố cục → OCR từng vùng → khối → docx dạng luồng chảy | Điểm A, B trên scan |
| 4 | Thể thức NĐ30: nhận vai trò khối, dựng lại; con dấu và chữ ký thành ảnh | Bộ công văn/quyết định qua kiểm thể thức |
| 5 | Bảng: `Table Recognition:` → ô gộp → docx table và xlsx (kiểu số VN) | TEDS, tỉ lệ ô đúng kiểu |
| 6 | Kiểm âm tiết, số học bảng, số tiền bằng chữ → tô vàng/comment | Có `Finding[]` trên bộ mẫu |
| 7 | API job, màn duyệt hai cột, xuất tệp, TTL và audit | Chạy được trên demo |

## 9. Câu hỏi cần chốt trước bước 0

1. ✅ **Đã chốt (2026-11-27): ưu tiên công văn hành chính theo NĐ30.** Hệ quả:
   - Bước 4 (thể thức) làm trước bước 5 (bảng).
   - Bộ mẫu ở bước 0 nghiêng về công văn, quyết định, thông báo, tờ trình (khoảng 2/3 số trang); bảng biểu và chứng từ chiếm phần còn lại.
   - Ở bản đầu, đầu ra chính là docx; xlsx làm sau cùng với bước bảng.
   - Bảng trong công văn thường là bảng thể thức không viền (tên cơ quan và quốc hiệu; nơi nhận và chữ ký). Bước 4 phải dựng được loại bảng này **trước** khi có bước bảng tổng quát. Bảng có viền nằm trong thân công văn tạm để nguyên dạng do OCR đọc ra.
2. Có lấy được văn bản **thật** của công ty để làm bộ mẫu không, hay phải tự dựng bản giả?
3. Đầu ra mặc định là luồng chảy (sửa được) như đề xuất, hay có người thật sự cần bản giống hệt từng pixel?
4. Văn bản Mật có được đi qua tool này không? Nếu có, áp ADR-001 và quy tắc audit giống kb-admin.

## 10. Rủi ro đã biết

- **VRAM 8 GB dùng chung với qwen3-4b.** OCR nhả VRAM sau 30 giây rảnh, nhưng một job 10 trang sẽ giữ GPU vài phút, và trong lúc đó chat chậm hoặc lỗi. Cần xếp hàng hoặc giới hạn số trang mỗi job.
- **Bảng kéo sang nhiều trang**: phải nối lại theo dòng tiêu đề lặp lại. Chưa có bộ mẫu.
- **Chữ viết tay và bút phê** trên văn bản: không đọc. Cắt thành ảnh và báo trong `report`.
- **Ước lượng đậm/nghiêng từ ảnh** có thể không đạt. Khi đó mức D chỉ còn IN HOA và cỡ chữ tương đối, và phải nói rõ điều này với người dùng.

## 11. Phương pháp giữ bố cục (tìm hiểu ngày 2026-11-27)

### 11.1 Các công cụ hiện có làm được đến đâu

| Nhóm | Ví dụ | Làm được | Thiếu với tool này |
|---|---|---|---|
| **Dựng lại theo luật từ toạ độ PDF** | `pdf2docx` (PyMuPDF + luật: section, cột, đoạn, bảng có viền và không viền); chế độ `recovery` của PaddleOCR 2.x (dựng docx bằng python-docx) | Ra docx thật: lề, 1–2 cột, bảng, đoạn | Chỉ dùng được cho PDF có chữ. Theo README, chỉ hỗ trợ 1–2 cột và nói rõ "không thể chuyển đúng 100%". PaddleOCR 3.x không còn xuất docx |
| **Mô hình tìm bố cục** | **PP-DocLayoutV3**: 33M tham số, khoảng 133 MB, Apache-2.0, có trong `transformers`. Ra 25 loại vùng dạng **mặt nạ** (chịu được trang nghiêng) **kèm thứ tự đọc**. Đi cùng PaddleOCR-VL từ bản 1.5. Ngoài ra có PP-DocLayoutV2 và layout của Docling (RT-DETR) | Vùng tiêu đề, đoạn, bảng, con dấu, header/footer và **thứ tự đọc** | Chỉ ra vùng, không ra định dạng. Không biết thể thức NĐ30 |
| **Đọc cả trang ra Markdown/JSON** | PP-StructureV3, pipeline đầy đủ PaddleOCR-VL, MinerU2.5 (OmniDocBench 90,67; sai thứ tự đọc 0,044), dots.ocr, Docling, Marker | Chữ, bảng, thứ tự rất tốt | **Bỏ hình học**: Markdown không có lề, căn lề, cỡ chữ, cột. Không ra docx giữ bố cục được |
| Thương mại | ABBYY FineReader, Adobe Acrobat, Azure Document Intelligence | Bố cục tốt nhất | Gửi tài liệu ra ngoài (không được với tài liệu Mật), tốn phí, không biết NĐ30 |

**Kết luận:** chưa có công cụ mở nào làm trọn "scan tiếng Việt → docx giữ thể thức". Các công cụ mạnh nhất (MinerU, PaddleOCR-VL pipeline) đi theo hướng Markdown, tức là bỏ đúng phần ta cần. Chỉ nên **lấy từng mảnh**: mô hình tìm bố cục và thứ tự đọc, cách dựng docx theo luật của pdf2docx. Phần dựng docx và khuôn NĐ30 phải tự làm.

### 11.2 Phương pháp đề xuất: hai đường gặp nhau ở một dạng trung gian

```
Đường 1 (PDF có chữ)                    Đường 2 (scan / ảnh)
PyMuPDF get_text("dict")                1. khử nghiêng cả trang (ước lượng góc từ các dòng chữ)
  → dòng + bbox + font/cỡ/đậm           2. PP-DocLayoutV3 → vùng + loại vùng + thứ tự đọc
                                        3. hộp từng dòng (Tesseract image_to_data hoặc PP-OCR det)
                                        4. PaddleOCR-VL đọc chữ từng vùng (bảng: "Table Recognition:")
              \                          /
               ▼                        ▼
      DẠNG TRUNG GIAN: trang = khổ + [vùng {loại, thứ tự, bbox, [dòng {bbox, chữ, cỡ?, đậm?}]}]
                               │
          A. suy định dạng từ hình học    B. khớp khuôn NĐ30 (vai trò + kiểu chuẩn)
                               │
          C. ghi docx dạng luồng chảy: section A4 và lề, bảng không viền cho phần đầu và
             phần chữ ký, đoạn có căn lề/thụt/khoảng cách, ảnh con dấu và chữ ký cắt từ bản gốc
```

**Vì sao chọn cách này:**
- Đường 1 có hình học và chữ **đúng tuyệt đối**. Vì vậy dựng bộ dựng (A, B, C) trên đường 1 trước: mọi lỗi đo được là lỗi dựng bố cục, không lẫn lỗi OCR.
- Khi đã đạt trên đường 1, đường 2 chỉ phải sinh ra cùng dạng trung gian.
- Bước 0 đã cho thấy chữ của đường 1 đã đúng (F1 1,000). Còn thiếu đúng phần A, B, C.

**A. Suy định dạng từ hình học** (code tất định, không model):

| Thuộc tính | Cách suy | Ghi chú |
|---|---|---|
| Khổ, hướng | Tỉ lệ cạnh trang → A4 dọc/ngang | Scan: tính theo dpi |
| Lề | Mép ngoài cùng của chữ trên nhiều trang, **làm tròn về khoảng NĐ30** (trên/dưới 20–25 mm, trái 30–35 mm, phải 15–20 mm) | Scan bị lệch thì vẫn ra lề chuẩn |
| Cột ở phần đầu và phần chữ ký | **XY-cut** đệ quy: tìm khe dọc trống trong vùng đầu trang → bảng 2 cột không viền, độ rộng cột theo khe | PP-DocLayoutV3 cho thứ tự, XY-cut cho khe chia cột |
| Căn lề | So mép trái, mép phải, tâm của dòng với cột chứa nó: lệch tâm nhỏ thì **giữa**; khối nhiều dòng chạm cả hai mép (trừ dòng cuối) thì **đều**; chỉ chạm mép phải thì **phải**; còn lại **trái** | Ngưỡng theo cỡ chữ |
| Thụt dòng đầu | x của dòng đầu trừ x của các dòng sau | NĐ30: 1–1,27 cm |
| Cỡ chữ | Chiều cao dòng so với cỡ thân phổ biến nhất, **làm tròn về 12/13/14** | Đường 1 có sẵn cỡ |
| Giãn dòng, khoảng cách đoạn | Bước giữa các dòng; khe giữa các khối | |
| Đậm, nghiêng | Đường 1: cờ font. Đường 2: **lấy từ khuôn NĐ30** cho các thành phần thể thức; phần thân thử ước lượng độ dày nét | Mục 3 đã ghi đây là chỗ khó |

**B. Khớp khuôn NĐ30:** đây là chỗ tool vượt công cụ chung.
- Nhận vai trò (quốc hiệu, tiêu ngữ, tên cơ quan, số ký hiệu, địa danh và ngày, tên loại, trích yếu, nơi nhận, chức vụ và người ký, ô chữ ký số) bằng **vị trí** (góc trên trái, trên phải, dưới trái...) cộng **so khớp mờ trên chữ bỏ dấu**. Bước 0 cho thấy OCR hay ra `CÔNG HOÀ`, `CHÍNH PHÚ`.
- Áp kiểu chuẩn theo Phụ lục I của NĐ30: chữ, cỡ, đậm, nghiêng, gạch dưới tiêu ngữ, vị trí.
- Chữ cố định (quốc hiệu, tiêu ngữ, "Nơi nhận:") **thay bằng chữ chuẩn**. Phần còn lại không sửa chữ, chỉ đánh dấu.

**C. Ghi docx dạng luồng chảy.** Không dùng text box đặt toạ độ (mục 1). Cần **hàm dựng docx mới** trong `docio`, vì ADR-007 hiện chỉ có ghi ngược vào tệp có sẵn. Quyết định này ghi vào ADR-013.

### 11.3 Kiểm phương pháp bằng thí nghiệm trước khi viết tool

| # | Thí nghiệm | Trả lời câu hỏi |
|---|---|---|
| E1 | Chạy `pdf2docx` trên 14 PDF có chữ, đo bằng `eval_convert` | Dùng được thẳng cho đường 1 không, hay chỉ để tham khảo cách làm? |
| E2 | Bộ dựng A + B + C trên dạng trung gian lấy từ PyMuPDF | Đạt ngưỡng C (khổ, lề, căn lề, bảng phần đầu) trên dữ liệu sạch không? |
| E3 | PP-DocLayoutV3 trên scan giả: vùng tìm được so với khối đáp án, thứ tự đọc, thời gian, RAM | Có thay được `layout.py` không? |
| E4 | Đường 2 đầy đủ, cùng bộ dựng | CER theo thứ tự giảm bao nhiêu nhờ thứ tự đọc; chỉ số C trên scan |

**Phải làm thêm cho bộ đo:** chỉ số căn lề và lề hiện chỉ đếm "có hay không".
- Đáp án căn lề **không được** suy bằng chính luật ở mục A, vì như vậy là tự chấm bài mình.
- Cách đúng: chuyển docx ra ảnh bằng LibreOffice headless (chỉ dùng khi đo), rồi so vị trí từng khối với trang gốc (IoU trung bình), như mục 7 đã ghi.
- Cách bổ sung: gán nhãn tay căn lề cho khoảng 100 khối của 4 quyết định có đủ thể thức.

**Những gì phải tải hoặc thêm** (đều cần hỏi trước khi làm):
- `pdf2docx` cho E1 (giấy phép MIT, đã kiểm). Chạy bằng `uv run --with pdf2docx`, không thêm vào `pyproject.toml`.
- Trọng số PP-DocLayoutV3 (`PaddlePaddle/PP-DocLayoutV3_safetensors`, khoảng 133 MB) cho E3.
  - Container OCR đang có `transformers` 5.12.1. Tài liệu `pp_doclayout_v3` mới thấy ở bản 5.14, nên **có thể phải nâng cấp** image.
  - Chạy trên CPU được; trên GPU thì chiếm ít VRAM.
- LibreOffice headless, chỉ dùng cho bộ đo.

Nguồn:
- [pdf2docx](https://pypi.python.org/pypi/pdf2docx)
- [PaddleOCR 2.x layout recovery](https://www.paddleocr.ai/main/en/version2.x/ppstructure/model_train/recovery_to_doc.html)
- [PP-StructureV3](https://paddlepaddle.github.io/PaddleOCR/main/en/version3.x/pipeline_usage/PP-StructureV3.html)
- [PaddleOCR-VL (arXiv 2510.14528)](https://arxiv.org/html/2510.14528v3)
- [PaddleOCR-VL-1.5 (arXiv 2601.21957)](https://arxiv.org/pdf/2601.21957)
- [PP-DocLayoutV3 trong Transformers](https://huggingface.co/docs/transformers/model_doc/pp_doclayout_v3)
- [PP-DocLayoutV3 safetensors](https://huggingface.co/PaddlePaddle/PP-DocLayoutV3_safetensors)
- [Docling (arXiv 2501.17887)](https://arxiv.org/pdf/2501.17887)
- [MinerU2.5 (arXiv 2509.22186)](https://arxiv.org/pdf/2509.22186)
- [dots.ocr (arXiv 2512.02498)](https://arxiv.org/html/2512.02498v4)

### 11.4 Kết quả E1 và E3 (2026-11-27)

#### E1: `pdf2docx` trên 14 PDF có chữ

Chạy bằng `uv run --with pdf2docx python -m app.ocr.eval_convert --path 1 --converter pdf2docx`. Báo cáo: `data/eval/reports/convert-path1-2026-11-27-pdf2docx.md`.

| | Hiện trạng (docio) | pdf2docx |
|---|---|---|
| F1 theo từ | 1,000 | 0,977 |
| CER | 0,058 | 0,037 |
| Font đúng (Times New Roman) | 0% | 99% |
| Khổ giấy đúng | 0/14 | 13/14* |
| Đoạn có căn lề | 0% | 100% (đặt căn lề cho mọi đoạn; mẫu xem tay hợp lý: trích yếu giữa, thân đều) |
| Phần đầu hai cột thành bảng | 0/13 | 2/13 |
| Thành phần NĐ30 nằm trong đoạn riêng | 55/59 | **36/59** |
| Lề trên | — | **1–10 mm** (NĐ30: 20–25 mm) |
| Thời gian | < 1 s | 47 trang mất 15 s |

\* `04-cv` bị tính sai vì trang cuối nằm ngang; đây là lỗi của chỉ số, không phải của pdf2docx.

**Kết luận E1: không dùng thẳng được. Chỉ tham khảo cách nó suy căn lề và font.**
1. **Làm mất chữ quan trọng.** pdf2docx bỏ các dòng chồng lên dòng khác (log báo `Ignore Line "88" due to overlap`). Đó chính là **số văn bản và ngày** được điền lúc ký số, đè lên dòng "Số:   /QĐ-..." để trống. Mất số ký hiệu là lỗi không chấp nhận được.
2. **Dính từ.** Với PDF dùng span khoảng trắng riêng (`07-tb`, Khánh Hoà), F1 chỉ còn 0,714: `CăncứKếhoạchsố44...`. Đây đúng là lỗi mình đã gặp và sửa trong `fakescan`.
3. **Phần đầu hai cột thành một đoạn có tab** (`VĂN PHÒNG CHÍNH PHỦ\tCỘNG HOÀ XÃ HỘI...\t____`). Hai cột bị trộn theo từng dòng, nên sửa một bên là lệch bên kia. Vì vậy chỉ còn 36/59 thành phần thể thức nằm trong đoạn riêng.
4. **Lề lấy theo mép chữ ngoài cùng.** Ô chữ ký số nằm sát mép trên nên lề trên chỉ còn 1–10 mm. Lề phải làm tròn về khoảng NĐ30 như mục 11.2 đã đề xuất.

Từ E1 chốt luôn: **đường 1 tự dựng** từ PyMuPDF bằng bộ dựng A, B, C của mục 11.2. Bộ dựng phải xử lý ba ca vừa gặp: dòng ký số đè lên nhau thì **ghép** vào dòng "Số:" và dòng ngày, không bỏ; span khoảng trắng; lề theo NĐ30.

#### E3: PP-DocLayoutV3 trên scan giả (trang 1, 14 văn bản × 3 mức)

- Chạy bằng `ocr-engine/probe_layout.py` trong container tạm dựng từ `svt-ocr-engine:dev`, chỉ dùng CPU (4 lõi).
- Không cần nâng `transformers`: bản 5.12.1 đã có `pp_doclayout_v3`. Chỉ thiếu `opencv-python-headless`, cài vào container tạm.
- Trọng số ở `ocr-engine/models/pp-doclayout-v3/` (133 MB, Apache-2.0).
- Chấm bằng `python -m app.ocr.eval_layout`. Báo cáo: `data/eval/reports/layout-e3-2026-11-27.md`.

| Mức | Phủ dòng | Dòng nằm ở >1 vùng | Tách cột phần đầu | Thứ tự (quốc hiệu → tiêu ngữ → ngày) | Thời gian/trang |
|---|---|---|---|---|---|
| `sach` | 98,7% | 10,3% | 21/21 | 20/20 | ~2,5 s |
| `vua` | 99,3% | 11,3% | 21/21 | 20/20 | ~2,1 s |
| `xau` (nghiêng 2–3,5°) | 99,5% | 22,2% | 20/21 | 20/20 | ~2,0 s |

**Kết luận E3: dùng được, thay được `layout.py`.**
1. **Gần như không sót chữ.** Các vùng phủ 99% số dòng.
2. **Tách đúng hai cột phần đầu** ở 62/63 lượt kiểm, kể cả trang nghiêng 3,5°. Vùng là đa giác ôm theo độ nghiêng, đã xem bằng mắt.
3. **Thứ tự đọc đúng** ở mọi cặp đã kiểm.
4. **Ô chữ ký số được gán nhãn riêng `header`.** Như vậy tách được nó khỏi thể thức (vai trò `chu_ky_so` của bước 4).
5. **Nhẹ:** 2 giây/trang trên CPU, không cần GPU. So với 30–40 giây/trang của OCR thì không đáng kể.

**Phải xử lý trước khi nối vào đường 2:**
- **Vùng lồng và chồng nhau.** 10–22% số dòng nằm trong từ 2 vùng trở lên. Ví dụ ở `03-cv`: một vùng `text` lớn trùm lên cả vùng "Số:" và vùng trích yếu. Nếu OCR từng vùng như vậy, chữ sẽ bị đọc lặp. Cần lọc vùng: bỏ vùng chứa trọn vùng khác cùng loại chữ, hoặc giao các vùng với hộp dòng.
  - Một phần con số 22% ở mức `xau` là do cách chấm: chấm bằng hộp chữ nhật thẳng trên trang nghiêng. Lần sau chấm bằng đa giác.
- **Chỉ số tách cột còn thô.** Hiện chỉ kiểm hai dòng có nằm ở hai vùng khác nhau không. Khi dựng bảng thật ở bước 4 thì chấm bằng ô bảng.
- **Mới đo trang 1.** Chưa đo trang có "Nơi nhận" và chữ ký, nơi có con dấu (`seal`).

### 11.5 Kết quả E2: bộ dựng `app/convert` trên 14 PDF có chữ (2026-11-27)

**Mã** (`backend/app/convert/`, chưa nối API hay giao diện):
- `model.py`: dạng trung gian (dòng, ký tự có kiểu, ảnh, bảng lưới, đường kẻ) và cây bố cục (section, đoạn, bảng, ảnh).
- `from_pdf.py`: đọc PyMuPDF theo ký tự. Ở bước này xử lý luôn ba ca đã gặp ở E1:
  - **Ghép số và ngày điền lúc ký số** vào chỗ trống của dòng "Số:" và dòng ngày, kể cả năm điền sát sau chữ "năm".
  - **Chèn dấu cách** khi hai chữ cách nhau hơn 0,18 cỡ chữ mà không có ký tự cách.
  - **Ghép ảnh con dấu và chữ ký chồng nhau** thành một ảnh. Ảnh nhúng trực tiếp thì chụp trên bản sao trang đã xoá chữ, để không dính họ tên in đè.
  - Đọc thêm đường kẻ vẽ bằng nét và bảng có kẻ.
- `layout.py`: tách phần đầu hai cột bằng khe dọc; khối ký sau "Nơi nhận:"; ô chữ ký số thành bảng [quốc huy | dòng chữ]; ghép dòng thành đoạn; suy căn lề, thụt dòng, khoảng cách, bước dòng; số trang thành trường PAGE (bỏ trang đầu); mỗi hướng trang một section.
- `docx_writer.py`: ghi docx dạng luồng chảy.
  - Bảng không viền có độ rộng cột sao cho **tâm cột trùng trục căn giữa** của chữ trong cột.
  - Đường kẻ dựng thành viền dưới của một đoạn rỗng, đúng chiều dài và vị trí.
  - Bước dòng đặt "ít nhất", để chữ IN HOA có dấu không bị cắt.
  - Các phần tử con trong thuộc tính bảng phải đúng thứ tự schema, nếu không Word 2007 bị sập.
- Bộ đo:
  - `app/ocr/eval_convert.py --converter e2`: so chữ và cấu trúc với đáp án.
  - `app/ocr/eval_render.py` cùng `app/convert/render_word.ps1`: dùng Word dựng docx thành PDF rồi so với PDF gốc. Cách này **không dùng luật của bộ dựng để chấm bộ dựng**.

**Đổi chính sách lề so với mục 11.2:** đường 1 **giữ lề đo được**, vì phải giữ đúng bản gốc; ví dụ văn bản Khánh Hoà có lề trái 25 mm, không phải 30 mm. Chỉ khi số đo vô lý mới dùng mặc định NĐ30. Đường 2 (scan) vẫn làm tròn về khoảng NĐ30, vì số đo trên ảnh có nhiễu.

**Chữ và cấu trúc** (báo cáo `convert-path1-2026-11-27*.md`):

| | Hiện trạng | pdf2docx | **E2** |
|---|---|---|---|
| F1 theo từ | 0,991* | 0,972 | **0,998** |
| CER | 0,059 | 0,038 | **0,035** |
| Đậm giữ được | 99% | 99% | **100%** |
| Font đúng | 0% | 99% | **100%** |
| Khổ giấy đúng | 0/14 | 13/14 | 13/14** |
| Phần đầu hai cột thành bảng | 0/13 | 2/13 | **13/13** |
| Thành phần NĐ30 nằm trong đoạn riêng | 55/59 | 36/59 | **59/59** |

\* Giảm so với 1,000 ở bước 0 vì đáp án nay có thêm dấu cách theo khe chữ (mục 11.5, `fakescan`), còn `read_pdf` của docio thì không chèn.
\*\* `04-cv` có trang cuối nằm ngang: E2 tách đúng thành section ngang, nhưng chỉ số khổ giấy chỉ so section đầu với trang cuối.

**Bố cục do Word dựng lại** (báo cáo `render-2026-11-27.md`):

| | Hiện trạng | pdf2docx | **E2** |
|---|---|---|---|
| Dòng giữ nguyên y hệt bản gốc | 13% | 56% | **72%** |
| Số trang khớp | 7/14 | 5/14 | **10/14** |
| Lệch ngang của dòng (trung vị) | 11,0 mm | 0,0 mm | **0,0 mm** |
| Lệch ngang phần đầu (trung vị) | 15,2 mm | 0,0 mm | **0,0 mm** |

Xem bằng mắt `03-cv`, `07-tb`, `08-tb`, `19-qd` (đặt trang gốc cạnh trang Word):
- Phần đầu, tên loại, trích yếu và đường kẻ đúng chỗ.
- Khối ký có con dấu và chữ ký đúng chỗ.
- Ô chữ ký số ở đầu trang giữ được.
- Thân văn bản căn đều, thụt dòng đúng.

**Hằng số độ rộng `WIDTH_SLACK` = 8 pt** (biến môi trường `CONVERT_WIDTH_SLACK`):
- Word 2007 đo chữ Times New Roman rộng hơn trình tạo PDF khoảng 1,7%, nên dòng vừa khít bị đẩy chữ cuối xuống dòng.
- Quét trên 4 văn bản, tỉ lệ dòng giữ nguyên theo mức nới: 0 pt → 70%, 4 pt → 80%, **8 pt → 85%**, 13 pt → 74%.
- **Giới hạn:** hằng số này gắn với Word 2007 trên máy đo và với trình tạo PDF.
  - Văn bản Quảng Ngãi (`08-tb`) có số đo chữ khớp Word, nên nới 8 pt lại làm dòng dài hơn bản gốc: chỉ 55% số dòng giữ nguyên.
  - Hướng sửa: ước lượng hệ số này **cho từng tệp**, bằng cách so độ rộng ký tự trong PDF với bảng số đo của font. Phải đo lại bằng Word bản mới, vì người dùng không dùng Word 2007.

**Còn yếu, để bước sau:**
1. **Bảng dữ liệu nhiều trang** (`22-qd`, 47 trang thành 57). Lý do:
   - mỗi trang là một bảng riêng, có lặp hàng tiêu đề;
   - cột hẹp cộng lề trong ô làm chữ xuống dòng nhiều hơn.
   
   Cần ghép các bảng nối trang thành một bảng, đánh dấu hàng tiêu đề lặp (`w:tblHeader`), và lấy độ rộng cột theo chữ thật. Đây là việc của bước 5.
2. **Lệch ngang khoảng 1,9 mm ở section nằm ngang** (`04-cv`, `18-qd`, `22-qd`): chưa tìm nguyên nhân.
3. **Ngắt trang:** 4/14 văn bản lệch số trang (thừa hoặc thiếu 1 trang, trừ `22-qd`). Bản Word không ngắt trang cứng theo bản gốc, vì như vậy dễ sinh trang trắng khi Word dàn chữ dài hơn.
4. **Chưa có test tự động** cho `app/convert`. Các ca trên mới kiểm bằng bộ đo và bằng mắt.

### 11.6 Kết quả E4: đường scan dùng chung bộ dựng E2 (2026-11-27, trang 1 × 14 văn bản × 3 mức = 42 trang)

**Luồng** (`backend/app/convert/from_scan.py`):
1. Khử nghiêng: tìm góc làm hình chiếu ngang của điểm mực "nhọn" nhất. Sai lệch lớn nhất 0,10°, trung vị 0,03° trên 42 trang (nghiêng thật đến 3,5°).
2. Chạy PP-DocLayoutV3 trên ảnh đã thẳng: `probe_layout.py --ext png` trong container tạm.
3. Lọc vùng:
   - **bỏ vùng lồng trước** (vùng chứa từ 2 vùng con trở lên);
   - **sau đó mới bỏ vùng trùng** (IoU > 0,5, giữ vùng điểm cao).
   
   Thứ tự này quan trọng: trên ảnh xấu, model trả thêm một vùng rộng ôm cả hai cột phần đầu. Nếu lọc trùng trước, vùng rộng thắng vùng quốc hiệu và hai cột bị gộp.
4. Tesseract chỉ dùng để lấy **hộp từng từ**. Gán **từ**, không phải dòng, vào vùng nhỏ nhất chứa nó, vì Tesseract hay gộp tên cơ quan và quốc hiệu cùng hàng thành một dòng.
5. PaddleOCR-VL đọc chữ của **từng vùng**. Chữ của vùng được chia vào các dòng của vùng: bằng số dòng thì ghép 1-1, không thì chia theo tỉ lệ ký tự.
6. **Làm sạch chữ OCR cho tiếng Việt:**
   - bỏ dòng có chữ Hán/Nhật/Hàn: model **bịa** `中华人民共和国国徽` ("quốc huy CHND Trung Hoa") ở vùng có quốc huy; số dòng bỏ được ghi vào ghi chú cho người duyệt;
   - đổi chữ Kirin trông giống chữ Latinh về chữ Latinh;
   - gỡ ký hiệu LaTeX (`Kinh\(^{g}\)i`).
7. Bộ dựng E2 ở chế độ `scan=True`:
   - lề làm tròn về khoảng NĐ30;
   - cỡ chữ ước **theo cả vùng**, rồi làm tròn về 12/13/14;
   - mỗi vùng là ranh giới đoạn;
   - nhận thành phần thể thức **không cần đúng dấu**: so trên chữ bỏ dấu, quốc hiệu và tiêu ngữ so độ giống ≥ 0,85, số ký hiệu nhận cả `Sб:` do OCR đọc sai chữ "ố";
   - áp kiểu NĐ30 cho quốc hiệu, tiêu ngữ, tên cơ quan (chủ quản thường, ban hành đậm), số ký hiệu, địa danh-ngày, tên loại, nơi nhận;
   - **thay quốc hiệu và tiêu ngữ bằng chữ chuẩn.**

**Chữ và cấu trúc** (`convert-path2-2026-11-27-e4.md`, so với điểm mốc bước 0):

| Mức | F1 theo từ: mốc → **E4** | Thành phần NĐ30 tách riêng: mốc → **E4** | Phần đầu thành bảng | Đậm (recall) | Font đúng |
|---|---|---|---|---|---|
| `sach` | 0,936 → **0,971** | 38/47 → **47/47** | 0 → **11/12** | 0% → 53% | 0% → 93% |
| `vua` | 0,856 → **0,971** | 33/47 → **47/47** | 0 → **11/12** | 0% → 54% | 0% → 93% |
| `xau` | 0,895 → **0,905** | 30/47 → **43/47** | 0 → **9/12** | 0% → 43% | 0% → 93% |

- CER theo thứ tự vẫn khoảng 0,10–0,13. Phần lớn là do thứ tự khối của đáp án (thứ tự trong PDF) và ô chữ ký số cỡ 5pt mà OCR đọc sai nhiều. F1 theo từ phản ánh đúng chất lượng chữ hơn.
- Trang hỏng của bước 0 (`04-cv` mức `vua`: model sinh lặp ra 7.017 ký tự) **không còn xảy ra**: đọc theo vùng nhỏ thì model không sinh lặp nữa (F1 0,973).
- Thời gian: 20–60 giây/trang, gần bằng bước 0. Có nhiều lần gọi OCR hơn, nhưng mỗi lần đọc một vùng nhỏ.

**Bố cục do Word dựng lại, trang 1** (`render-scan-2026-11-27.md`; dòng "giữ nguyên" khi giống ≥ 90% một dòng của bản Word):

| Mức | Dòng giữ nguyên: mốc → **E4** | Lệch ngang trung vị (mm): mốc → **E4** | Phần đầu lệch (mm): mốc → **E4** |
|---|---|---|---|
| `sach` | 39% → **71%** | 10,9 → **0,1** | 36,6 → **0,2** |
| `vua` | 28% → **71%** | 11,0 → **0,1** | 40,1 → **0,3** |
| `xau` | 26% → **61%** | 10,9 → **0,8** | 39,3 → **1,5** |

Với scan mức `sach` và `vua`, kết quả gần bằng đường 1 trên PDF có chữ (72%, mục 11.5).

**Còn yếu** (xem bằng mắt `21-qd` mức `xau`):
1. **Chia chữ OCR vào dòng.** Khi số dòng OCR khác số hộp dòng của Tesseract, cách chia theo tỉ lệ ký tự đặt nhầm chữ, làm đoạn văn vỡ thành mẩu, có mẩu bị căn phải. Đây là nguồn lỗi chính của mức `xau`.
   - Hướng sửa: căn chuỗi từ OCR với chuỗi từ Tesseract (độ giống không dấu), thay vì chia theo tỉ lệ.
2. **Đậm, nghiêng ở thân văn bản chưa đọc được từ ảnh.**
   - Đậm hiện chỉ có ở tiêu đề (theo loại vùng) và các thành phần thể thức (theo NĐ30).
   - Nghiêng của "Căn cứ...", trích yếu đậm của quyết định đều mất.
   - Hướng sửa: ước lượng độ dày nét; dùng khuôn NĐ30 cho trích yếu và phần căn cứ.
3. **Ô chữ ký số cỡ 5pt** đọc sai nhiều ở mức `vua`/`xau`. Phần này không thuộc thể thức, có thể chỉ giữ dạng ảnh.
4. **Văn bản phụ lục và bảng ở mức `xau`** còn thấp: F1 của `18-qd` là 0,776, `22-qd` là 0,834. Bảng chưa đọc bằng "Table Recognition:" (bước 5).
5. **Đường kẻ vẽ bằng nét trên ảnh** chưa dò. Chú thích cuối trang chưa kiểm.
6. **Mới đo trang 1, mới thử trên scan giả.** Chưa có ảnh chụp điện thoại thật.

**Để đưa vào chạy thật, còn thiếu:**
- PP-DocLayoutV3 hiện chạy trong container tạm. Cần đưa vào server OCR (thêm `/layout` và `opencv-python-headless` vào image) hoặc tạo một dịch vụ riêng.
- Ghi quyết định vào ADR-013.

#### 11.6.1 Thử sửa lỗi chia chữ vào dòng (2026-11-27/28): chưa có cách nào tốt hơn hẳn

Ba bản được so trên cùng 42 trang (báo cáo `render-scan-2026-11-28-ablation.md`):
- **v1:** hộp dòng lấy từ Tesseract, chữ chia theo tỉ lệ ký tự. Đây là kết quả đầu tiên của mục 11.6.
- **v2:** hộp dòng lấy từ **hình chiếu điểm mực**, chữ được **căn từng từ** OCR với từ Tesseract (quy hoạch động, so không dấu). Hệ số cỡ chữ được hiệu chỉnh lại bằng đáp án: chiều cao dải ≈ 0,92 × cỡ chữ, bước dòng ≈ 1,18 × cỡ chữ.
- **v3:** hộp dòng lấy từ Tesseract, chữ được căn từng từ (`CONVERT_SCAN_LINES=tesseract`).

v2 và v3 có thêm hai thay đổi chung:
- cỡ chữ đoạn thân kéo về cỡ thân phổ biến của văn bản;
- trích yếu sau tên loại được áp kiểu đậm, cỡ 14.

| Dòng giữ nguyên | v1 | v2 | v3 |
|---|---|---|---|
| `sach` | **71%** | 68% | 65% |
| `vua` | **71%** | 68% | 69% |
| `xau` | 61% | 58% | **66%** |
| Trung bình | **67,7%** | 64,7% | 66,7% |

F1 theo từ của ba bản gần như bằng nhau (0,971 / 0,971 / 0,904). Đậm (recall) ở mức `xau` tăng từ 43% lên 48%, nhờ áp kiểu cho trích yếu.

**Kết luận:**
- Không bản nào trội hơn ở cả ba mức.
- Phép căn từ giúp mức `xau` (+5 điểm so với v1), nhưng làm `sach` giảm (−6 điểm).
- Bằng mắt, v2 sửa được các đoạn vỡ vụn ở `21-qd` mức `xau`, nhưng chỉ số không đổi (53%).
- Chênh lệch vài điểm trên khoảng 450 dòng mỗi mức là có thật nhưng nhỏ. Đây chưa phải nút thắt chính.
- **Chưa tách được** phần sụt ở mức `sach` là do phép căn từ hay do việc kéo cỡ chữ thân, vì hai thay đổi được đưa vào cùng lúc.

**Đang để mặc định v3**, vì scan xấu là ca khó và giống thực tế hơn. Bản v2 vẫn chọn được bằng `CONVERT_SCAN_LINES=bands`.

**Bài học:** mỗi lần chỉ nên đổi một thứ. Lần sửa thứ hai đổi cùng lúc nguồn hộp dòng, cách chia chữ và hệ số cỡ chữ; một trong số đó làm cỡ thân tụt từ 14 xuống 12 trên mọi trang, và phải tốn thêm một lượt chạy 42 trang mới tìm ra.

## 12. Bàn giao (2026-11-28): đã có gì, chạy thế nào, làm gì tiếp

### 12.1 Đã có (CHƯA commit, nằm trên nhánh `feat/portal-shadcn`)

| Tệp | Vai trò |
|---|---|
| `backend/app/convert/model.py` | Dạng trung gian (dòng, ký tự có kiểu, ảnh, bảng lưới, đường kẻ) và cây bố cục |
| `backend/app/convert/from_pdf.py` | Đường 1: PDF có chữ → dạng trung gian (ghép số và ngày ký số, chèn dấu cách theo khe, ghép ảnh con dấu, đường kẻ, bảng) |
| `backend/app/convert/from_scan.py` | Đường 2: khử nghiêng, vùng PP-DocLayoutV3, hộp dòng, OCR từng vùng, làm sạch chữ OCR tiếng Việt |
| `backend/app/convert/layout.py` | Bộ dựng chung: phần đầu hai cột, khối ký, ô chữ ký số, ghép đoạn, căn lề, NĐ30 (`scan=True`) |
| `backend/app/convert/docx_writer.py` | Ghi docx dạng luồng chảy; `convert_pdf(bytes)` cho đường 1 |
| `backend/app/convert/render_word.ps1` | Chỉ dùng cho bộ đo: docx → PDF bằng Word (COM) |
| `backend/app/ocr/fakescan.py` | Tạo scan giả 3 mức kèm đáp án |
| `backend/app/ocr/eval_convert.py` | Chấm chữ và cấu trúc: `--path 1 --converter docio\|pdf2docx\|e2`, `--path 2 --converter e4` |
| `backend/app/ocr/eval_render.py` | Chấm bố cục bằng bản Word dựng lại (`--scan` cho đường 2) |
| `backend/app/ocr/eval_layout.py`, `ocr-engine/probe_layout.py` | E3: chạy và chấm PP-DocLayoutV3 |
| `data/eval/reports/*.md` | Báo cáo đo (ngày 27, 28) |
| `docs/18`, `.gitignore` | Kế hoạch, kết quả; bỏ qua `data/eval/nd30*` |

Ngoài ra còn `backend/uv.lock`, do lần chạy `uv` đầu tiên tạo ra. Phải quyết định commit kèm hay xoá.

**Dữ liệu (đã gitignore, nằm trên máy):**
- `data/eval/nd30/`: 14 PDF thật.
- `nd30-scan/`: scan giả và đáp án.
- `nd30-e4/`: ảnh đã khử nghiêng.
- `nd30-e4-layout/`: vùng PP-DocLayoutV3.
- `nd30-out/`: docx và PDF do Word dựng lại.
- Trọng số `ocr-engine/models/pp-doclayout-v3/`.

### 12.2 Cách chạy lại (từ `backend/`)

```
python -m app.ocr.fakescan                                        # scan giả + đáp án (~2,5 phút)
python -m app.ocr.eval_convert --path 1 --converter e2            # đường 1
powershell -File app/convert/render_word.ps1 -Dir D:\Project\AI\data\eval\nd30-out\path1-e2
python -m app.ocr.eval_render --dirs path1-e2
python -m app.convert.from_scan deskew                            # đường 2, bước 1
docker run --rm --cpus 4 -v D:/Project/AI/ocr-engine/models:/models:ro -v D:/Project/AI/ocr-engine:/work:ro \
  -v D:/Project/AI/data/eval:/eval svt-ocr-engine:dev sh -c "uv pip install -q --python /srv/.venv/bin/python \
  opencv-python-headless; /srv/.venv/bin/python /work/probe_layout.py --scan /eval/nd30-e4 --out /eval/nd30-e4-layout --ext png"
python -m app.ocr.eval_convert --path 2 --converter e4            # ~35 phút cho 42 trang (cần container svt-ocr-paddle)
python -m app.ocr.eval_render --scan --dirs path2,path2-e4
```

**Lưu ý khi chạy:**
- Đặt `MSYS_NO_PATHCONV=1` khi gọi `docker` từ Git Bash.
- Word trên máy là bản 2007; mỗi tệp mở một phiên Word riêng.
- Các biến môi trường dùng cho thí nghiệm: `CONVERT_WIDTH_SLACK` (mặc định 8), `CONVERT_SCAN_LINES` (mặc định `tesseract`).

### 12.3 Việc tiếp theo, theo thứ tự đề xuất

1. **Commit** phần đã làm (quyết định `uv.lock`). Viết **test** cho `app/convert`, dùng chính các ca đã gặp:
   - ghép số và ngày ký số;
   - năm điền sát sau chữ "năm";
   - span khoảng trắng và khe chữ;
   - vùng lồng và trùng;
   - `Sб:`;
   - dòng chữ Hán bị bỏ;
   - căn từ.
2. **Đọc đậm và nghiêng từ ảnh** cho thân văn bản (lỗi lớn nhất còn lại của đường 2). **ĐÃ LÀM ở mục 13** (còn mục áp khuôn "Căn cứ..." chưa làm):
   - ước lượng độ dày nét cho đậm, độ nghiêng nét cho nghiêng;
   - áp khuôn NĐ30 cho phần "Căn cứ..." (nghiêng).
3. **Bảng (bước 5):**
   - ghép các bảng nối trang thành một bảng, đánh dấu hàng tiêu đề lặp (`w:tblHeader`);
   - lấy độ rộng cột theo chữ;
   - đường 2 đọc bảng bằng `Table Recognition:`;
   - xuất xlsx với kiểu số Việt Nam.
4. **Tách nguyên nhân scan sạch giảm 6 điểm** ở mục 11.6.1 (phép căn từ hay việc kéo cỡ thân). Mỗi lượt chạy 42 trang chỉ đổi **một** thứ.
5. **Hiệu chỉnh độ rộng theo từng tệp** thay cho `WIDTH_SLACK` cố định, và đo lại bằng Word bản mới. Hằng số hiện tại chỉ chỉnh trên Word 2007.
6. **Đưa PP-DocLayoutV3 vào server OCR:** thêm `/layout` và `opencv-python-headless` vào image. Viết **ADR-013** (bố cục, mở rộng mô hình khối, nơi đặt hàm ghi docx).
7. **API job và màn duyệt hai cột** `/tools/convert` (mục 6), có TTL và audit cho tài liệu Mật.
8. **Đo trên dữ liệu thật:**
   - ảnh chụp điện thoại thật;
   - các trang sau trang 1 (nơi nhận, con dấu);
   - văn bản năm 2004 trên vbpl.moj.gov.vn (khi tên miền này truy cập lại được).
9. **Các việc phụ:**
   - kiểm tra lệch 1,9 mm ở section ngang;
   - 4/14 văn bản lệch 1 trang ở đường 1;
   - dò đường kẻ trên ảnh scan;
   - chú thích cuối trang.

### 12.4 Ngưỡng "đạt" đề xuất (CHƯA chốt với người dùng)

| Mức | PDF có chữ | Scan `sach` | Scan `vua` | Scan `xau` |
|---|---|---|---|---|
| A: F1 theo từ | ≥ 0,999 | ≥ 0,97 | ≥ 0,95 | ≥ 0,92 |
| A: số trang bị đọc hỏng | 0 | 0 | 0 | 0 |
| B: thành phần thể thức tách riêng, đọc đúng | 100% | ≥ 95% | ≥ 90% | ≥ 85% |
| B: phần đầu hai cột thành bảng | 100% | ≥ 95% | ≥ 90% | ≥ 85% |
| C: khổ A4, lề đúng | 100% | 100% | 100% | 100% |
| C: căn lề đúng (theo đoạn) | ≥ 95% | ≥ 90% | ≥ 85% | ≥ 80% |
| C: font Times New Roman | 100% | 100% | 100% | 100% |
| D: giữ chữ đậm (recall) | ≥ 95% | ≥ 70% | — | — |

Hiện trạng so với ngưỡng (2026-11-28):
- **Đường 1:** đạt B, C (khổ, font) và D; F1 0,998 sát ngưỡng.
- **Đường 2:** chưa đạt A ở mức `xau` (0,904), phần đầu thành bảng 10–11/12. D (đậm): trước mục 13 là 48–58%; sau mục 13: 87–89% ở `sach`/`vua` và 74% ở `xau` trên docx hoàn chỉnh với model OCR thật (mục 13.3); 98–100% / 92% khi chấm riêng việc đọc kiểu chữ (mục 13.2).
- "Căn lề đúng" chưa có cách đo trực tiếp; đang dùng "dòng giữ nguyên khi Word dựng lại" làm số đo thay thế.

## 13. Đọc đậm và nghiêng từ ảnh (2026-11-28)

### 13.1 Cách làm (`backend/app/convert/ink_style.py`, chỉ dùng numpy)

Mỗi **từ Tesseract** (hộp từ đã có sẵn trong `from_scan`) được đo trên ảnh xám đã khử nghiêng:
- **Đậm:** hai số đo, mỗi số chia cho trung vị của chính trang đó rồi lấy trung bình.
  - *Khối mực* = tổng (giấy − điểm ảnh) / (rộng × cỡ chữ × độ đậm mực chuẩn của trang). Làm mờ không đổi tổng mực nên số này đứng vững ở scan nhoè, nơi đo bằng ngưỡng thì mất.
  - *Độ dài đoạn mực ngang*, **bỏ 25% đoạn dài nhất** (thanh ngang của chữ hoa làm chữ hoa đậm bị lệch; bỏ chúng nâng F1 `xau` từ 0,83 lên 0,91).
  - Đậm khi điểm > 1,17. Từ đứng riêng giữa chữ thường phải > 1,30 (nhiễu của chữ thường ở scan xấu lên tới ~1,25 còn chữ đậm thật hầu như thành cụm). Dòng có ≥ 85% chữ đậm thì cả dòng đậm.
- **Nghiêng:** góc cắt làm các nét đứng thẳng nhất. Quyết cho **cả dòng**: cộng đường cong độ nét của mọi từ trong dòng (một từ ngắn như "Nội," không đủ nét đứng).
- Từ dưới 3 chữ nhận kiểu của từ đáng tin liền trước. Từ OCR (model) đi theo từ Tesseract nó khớp (căn không dấu, sẵn có từ phép căn từ).
- Tắt bằng `CONVERT_INK_STYLE=0`. Thay đổi ở `from_scan.py`: `read_page` tách thành `plan_page` (không cần OCR) + OCR + kiểu chữ.

### 13.2 Chấm riêng việc đọc kiểu chữ (`python -m app.ocr.eval_style`, báo cáo `style-2026-11-28.md`)

Không cần OCR bằng model: ghép từ Tesseract với từ của PDF gốc, lấy đậm/nghiêng của PDF làm đáp án (18.915 từ, 14 văn bản × 3 mức, trang 1).

| Mức | Đậm recall / precision | Nghiêng recall / precision |
|---|---|---|
| `sach` | 99,8% / 99,6% | 99,6% / 99,0% |
| `vua` | 98,0% / 98,9% | 99,6% / 98,9% |
| `xau` | 92,1% / 90,6% | 87,9% / 98,7% |

Bốn lần chỉnh làm số này tốt lên, mỗi lần đo lại: sửa dấu của góc cắt (nghiêng ra 0), luật "từ đậm đứng riêng" (precision `xau` 74% → 84%), cộng đường cong theo dòng (nghiêng `xau` 56% → 88%), bỏ đoạn mực dài (đậm `xau` F1 0,83 → 0,91). Ngưỡng chỉnh trên chính bộ này nên có nguy cơ khớp quá với 14 văn bản và phông Times New Roman.

### 13.3 Trên docx hoàn chỉnh, với model OCR thật (E4, 42 trang; `convert-path2-2026-11-28-vlm-{off,on}.md`)

Chữ OCR do PaddleOCR-VL đọc, lưu ở bộ nhớ đệm `data/eval/nd30-ocr-cache/vlm/` (chạy lại thí nghiệm kiểu chữ không phải gọi model nữa).

| Mức | Đậm R/P tắt | Đậm R/P bật | Nghiêng R/P tắt | Nghiêng R/P bật |
|---|---|---|---|---|
| `sach` | 58% / 87% | **87% / 92%** | 39% / 64% | **96% / 92%** |
| `vua` | 59% / 84% | **89% / 90%** | 39% / 64% | **96% / 92%** |
| `xau` | 47% / 81% | **74% / 74%** | 39% / 64% | **81% / 86%** |

CER, F1 theo từ, khổ giấy, phần đầu thành bảng và thành phần NĐ30 tách riêng giống hệt giữa hai lượt (F1 0,971 / 0,971 / 0,905). Số đoạn và căn lề chưa so. Trên Tesseract (lượt thử trước đó, `tess-{off,on}`) kết quả cùng hướng nhưng thấp hơn: đậm 80% ở `sach`, nghiêng 79%.

Đối chiếu ngưỡng D ở mục 12.4: đậm recall ≥ 70% ở `sach` đã đạt (87%); `vua`/`xau` không có ngưỡng nhưng 89%/74%.

### 13.4 Còn thiếu và cần nhớ

- Chưa đo trên ảnh chụp thật. Ngưỡng nghiêng (độ nét ≥ 1,01) khá mỏng; ảnh chụp có phối cảnh hoặc cong giấy có thể tạo nghiêng giả.
- Chưa áp khuôn NĐ30 cho "Căn cứ..." (nghiêng) và chưa tách đoạn khi kiểu nghiêng đổi giữa hai dòng (chỉ tách khi đậm đổi).
- Chưa đo lại bố cục bằng Word (`eval_render`) sau thay đổi; kiểu chữ có thể làm đổi cách tách đoạn.
- Phụ thuộc: bộ nhớ đệm OCR ở `data/eval/nd30-ocr-cache/` (đã gitignore).

### 13.5 Tách khoảng cách giữa 13.2 (đọc kiểu chữ riêng: 98–100%) và 13.3 (docx: 87–89% đậm)

Đếm từ đáp án đậm theo từng giai đoạn trên 42 trang (cùng chữ OCR, gộp mọi văn bản; mỗi cột là phần trăm tổng số từ đậm của đáp án):

| Mức | Đáp án không có trong chữ OCR | Đọc ra đậm ở bước đọc ảnh | Mất ở bộ dựng (khuôn NĐ30 ghi đè) | Có chữ nhưng không đọc ra đậm | Đậm trên docx |
|---|---|---|---|---|---|
| `sach` | 7,7% | 91,4% | **3,9%** → 0,8% sau sửa | 1,4% | 87,6% → **90,6%** |
| `vua` | 7,4% | 91,3% | **4,0%** → 1,0% | 2,1% | 88,3% → **91,3%** |
| `xau` | 13,4% | 73,6% | 2,9% → 0,6% | 13,4% | 73,9% → **76,2%** |

Kết luận cho `sach`/`vua` (khoảng cách ~12 điểm):
1. **~8 điểm là chữ OCR không khớp đáp án**, không phải lỗi kiểu chữ: chữ HOA đậm có dấu bị model đọc sai (`ỦY`, `SỞ`, `TƯỚNG`), dòng gạch `_____` vẽ bằng ký tự trong PDF gốc, và ô tiêu đề bảng (18-qd). Không sửa được bằng đọc kiểu chữ.
2. **~4 điểm là bộ dựng ghi đè kiểu đọc từ ảnh bằng khuôn NĐ30**: `_style_agency` ép dòng cơ quan chủ quản không đậm (nhiều văn bản UBND in cả hai dòng đậm), và `ROLE_STYLE` ép `Số:` không đậm. **Đã sửa**: giữ đậm nếu ảnh cho thấy đậm; dòng cuối (cơ quan ban hành) vẫn ép đậm. Thí nghiệm đối chứng bằng `CONVERT_TEMPLATE_BOLD=1`.
3. ~1–2 điểm là thật sự không đọc ra đậm.

Kết quả sau sửa (`convert-path2-2026-11-28-vlm-on2.md`): đậm R/P `sach` **90% / 91%**, `vua` **92% / 90%**, `xau` **77% / 75%**; nghiêng R/P 96/92, 96/92, **87/90** (nghiêng `xau` tăng vì `so_ky_hieu` không còn bị ép không nghiêng). CER, F1, khổ giấy, đầu hai cột và NĐ30 tách riêng không đổi.

**`xau` còn hai nguồn mất ngang nhau (~13% mỗi nguồn):** chữ OCR không khớp (13,4%) và kiểu không đọc ra (13,4%). Phần sau không phải do ngưỡng (13.2 cho 92% ở từ đã khớp) mà do **11,6% từ OCR không khớp được từ Tesseract** (sach 2,6%, vua 3,3%) nên không có số đo và chỉ nhận kiểu từ từ bên cạnh; thêm ước cỡ chữ của vùng sai (kẹp ở 16 pt) ở vài văn bản. Thử chuẩn hoá khối mực theo chiều cao hộp từ của dòng thay vì cỡ vùng: **kém hơn** (đậm `sach` F1 0,997 → 0,967), đã bỏ.

**Việc tiếp theo cho `xau` (chưa làm):** đo mực cho từ OCR không khớp bằng cách nội suy vị trí giữa hai từ đã khớp, hoặc gom dòng theo hình chiếu thay vì chỉ tin hộp Tesseract.
