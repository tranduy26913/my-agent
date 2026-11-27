# ADR-007: `docio`, lớp đọc và ghi văn bản theo khối có cấu trúc

- Trạng thái: **Đã có mã cho cả bốn bước (a) đến (d)** (2026-11-25, 2026-11-26): `app/docio/` có `model`, `limits`, `runs`, `read_docx`, `find_paragraph`, `apply`, `to_tagged`, `from_tagged`, `unsafe_paragraphs`, `read_md`, `to_markdown`, `apply_blocks`, `read_pdf`, `read`, `ocr_adapter`, `structure` (`parse_blocks`); 128 test và 1 test chạy tuỳ chọn (ca 1 đến 11). **Chưa nối vào tool nào** (đầu vào upload của tool 7, dịch, soạn). Chưa thử trên docx thật của công ty (ca 13). Các điểm "đã thử" ở mục Bối cảnh là thử nghiệm bằng python-docx 1.2.0 trên tệp tự dựng.
- Liên quan: `docs/09-ke-hoach-tools-van-ban.md` mục 1 ("Nền móng dùng chung") và mục 6 (thứ tự làm), `docs/12-so-sanh-phien-ban.md` mục 5 (đầu vào upload còn thiếu), ADR-005 (OCR: nguồn của PDF scan), ADR-001 (phân quyền tài liệu), CTA-CS-007 Điều 5.
- Phạm vi: **chỉ đọc tệp thành khối và ghi khối ngược vào tệp.** Dịch, soạn, so sánh, kiểm thể thức là việc của từng tool; ADR này không quyết gì về chúng ngoài cách chúng dùng `docio`.

## Bối cảnh

1. Ba tool cần xử lý tệp văn bản theo **cấu trúc**, không phải theo chuỗi chữ: tool 3 (soạn và kiểm thể thức: đọc font, lề, vị trí các thành phần, ghi docx từ mẫu), tool 5 (dịch giữ định dạng: đọc từng đoạn, ghi bản dịch vào đúng chỗ), tool 7 (so sánh: đầu vào upload hai tệp). Mỗi tool tự đọc tệp sẽ lặp công và lệch nhau ở các ca khó.
2. Tool 7 đã xong nhưng **chỉ so được văn bản đã nạp vào kho**: nó dựng Điều từ bảng `chunks` (`app/compare/structure.py`). Đầu vào (b) "upload hai tệp" của docs/09 bị hoãn vì chưa có chỗ đọc tệp lên khối.
3. Chỗ đọc docx duy nhất hiện có là `extract_pages` trong `app/rag/ingest.py` (nạp kho): `"\n\n".join(p.text for p in d.paragraphs)`.
4. **Thử nghiệm (đã chạy), với một docx có bảng, hyperlink, chèn/xoá theo dõi, trường ngày, hộp văn bản:**

   | Nội dung trong tệp | Có nằm trong `paragraphs[].text` không |
   |---|---|
   | Chữ trong **bảng** | **Không** (`doc.paragraphs` không chứa bảng) |
   | Chữ trong hyperlink | Có |
   | Chữ đang **chèn** theo dõi thay đổi (`w:ins`) | **Không** |
   | Chữ đã **xoá** theo dõi thay đổi (`w:del`) | Không (đúng), nhưng đọc "bản hiện tại" mà không biết có theo dõi thay đổi là sai lặng lẽ |
   | Chữ trong hộp văn bản (`w:txbxContent`) | **Không** |

   Nghĩa là đường nạp kho hiện nay **bỏ sót mọi chữ trong bảng** của tệp docx (ví dụ bảng "thâm niên → số ngày phép") mà không báo gì. Đây là lỗi có thật ở code đang chạy, độc lập với ADR này (xem "Việc còn lại" mục 1).
5. Cũng đã thử: ghi bản dịch giả lập (cả đoạn có chữ đậm và nghiêng đi qua thẻ `<b>`, `<i>`) vào đúng đoạn gốc rồi lưu lại. Kiểu đoạn (Heading 2, List Bullet), bảng, header, footer, hyperlink và nội dung theo dõi thay đổi **còn nguyên**. Mới thử ở mức đoạn; chưa thử sao chép định dạng cấp run (font, cỡ, màu) vào run mới, nên đó là việc phải kiểm ở bước làm (ca 7).
6. Điều kiện môi trường: `python-docx` đã có trong `pyproject.toml`; `docxtpl`, `openpyxl`, `python-pptx` **chưa cài**; **LibreOffice chưa cài** trên máy demo. python-docx tạo parser XML với `resolve_entities=False` (đã thử: thực thể ngoài trong `document.xml` không bị nạp, không có XXE). Nó **không** giới hạn dung lượng sau giải nén: một tệp zip 200 MB toàn số 0 nén còn khoảng 190 KB (tỉ lệ cỡ 1000 lần), nên phải tự kiểm trước khi mở.

## Quyết định

### 1. Package `app/docio/` thuần: không DB, không FastAPI, không LLM, không mạng
```
app/docio/
  model.py      Document, Block, Run, ReadReport
  limits.py     kiểm tệp trước khi mở (mục 5)
  read.py       docx -> Document ; md -> Document ; pdf (text-layer hoặc OCR) -> Document
  write.py      ghi lại vào docx gốc ; xuất md
  structure.py  Block[] -> Unit[] (Chương / Điều / Khoản)
```
- Tool gọi `docio`; `docio` không biết tool nào gọi nó. Test chạy không cần Postgres hay LocalAI, giống `app/compare/diff.py`.
- Không lưu tệp gốc (cùng quy tắc ADR-005): nhận `bytes`, trả kết quả, tool lo phần lưu.

### 2. Mô hình khối
```
Document:  blocks: list[Block]   header_footer: list[Block]   report: ReadReport
           source: "docx" | "md" | "pdf-text" | "pdf-ocr"
Block:     kind: heading | paragraph | list_item | table
           level: int | None            (heading, list_item)
           text: str                    (chữ thuần của khối)
           runs: list[Run]              (Run = text + b/i/u + link; để dịch giữ định dạng)
           style: str | None            (styleId của docx)
           loc: str                     (định vị ổn định, cú pháp ngay dưới)
           rows: list[list[list[Block]]] | None   (chỉ với table: ô -> các đoạn trong ô)
```
- Cú pháp `loc` (đã cài): `gốc ("/" bước)*`; gốc = `body:N` | `hdr S:N` | `ftr S:N` (N = thứ tự trong các đoạn/bảng cùng cấp **kể cả đoạn rỗng**, S = số section); bước = `r R/c C:N` (ô vật lý, gộp ô không nhân đôi). Ví dụ `body:12`, `body:5/r1/c0:2`, `hdr0:1`. Đoạn rỗng không thành khối nhưng vẫn chiếm một chỉ số, nên `loc` không đổi khi bỏ đoạn rỗng. Với Markdown: `md:N` (N = thứ tự khối cấp cao nhất; ô bảng dùng cùng bước `r R/c C:N`, ví dụ `md:3/r1/c0:0`); với PDF: `pdf P:N` (P = số trang từ 1, N = thứ tự khối trong trang), ví dụ `pdf2:5`.
- `loc` là **khoá ghi ngược**: `write` tìm lại đúng đoạn bằng `loc`, không bằng nội dung. Bảng đi theo cấu trúc thật, mỗi đoạn trong ô có `loc` riêng, để tool dịch được chữ trong bảng.
- Phần đọc: thân văn bản (`Document.blocks`), bảng (lồng nhau tới 3 cấp; sâu hơn thì báo `deep_table`), header và footer của từng section nếu không "nối với section trước" (`Document.header_footer`, tách riêng để so sánh chỉ lấy thân). Footnote/endnote: nếu có nội dung thì ghi vào `report`, chưa đọc ở bản đầu.
- `walk()` trả mọi đoạn có thể dịch/so sánh theo thứ tự đọc, kể cả trong bảng (thêm `header_footer=True` để lấy cả header/footer).

### 3. Chính sách tính năng không hỗ trợ: **báo rõ, không đoán**
`ReadReport.unsupported` liệt kê từng tính năng phát hiện được (bằng XPath trên `document.xml`) cùng mức độ:

| Tính năng | Mức | Vì sao |
|---|---|---|
| Theo dõi thay đổi (`w:ins`, `w:del`) | **chặn** | Chữ đọc ra sai lặng lẽ (đã thử); ghi ngược vào trong `w:ins` phức tạp |
| Hộp văn bản, hình có chữ (`w:txbxContent`, `w:pict`, DrawingML) | **chặn** với dịch và kiểm thể thức; **cảnh báo** với so sánh | Chữ nằm ngoài luồng đoạn nên bị bỏ sót |
| Trường (`w:fldSimple`, `w:instrText`), mục lục | cảnh báo | Đọc phần chữ đã tính, không sửa trường |
| Công thức (`m:oMath`) | **chặn** với dịch; cảnh báo với so sánh | Dịch hỏng công thức |
| Content control (`w:sdt`), footnote, comment | cảnh báo | Đọc phần thân, ghi rõ phần bị bỏ |
| `.doc`, `.docm`, `.rtf`, `.odt` | **từ chối** từ đầu | Không đọc được hoặc có macro |

- Mỗi tool tự quyết "chặn" nghĩa là gì với nó: tool dịch trả 422 kèm danh sách, không dịch hỏng; tool so sánh hiện cảnh báo trên giao diện. `docio` chỉ cung cấp sự thật, không quyết thay tool.
- Cách đọc "bản đã chấp nhận thay đổi" (lấy `w:ins`, bỏ `w:del`) là hữu ích cho so sánh (hai bản thường chính là hai tệp theo dõi thay đổi), nhưng **chưa làm ở bản đầu**: ghi vào "Việc còn lại".

### 4. Ghi ngược: sửa đúng XML gốc, không dựng tệp mới
- `write.apply(data, edits)` với `edits = {loc: chữ có thẻ giữ chỗ}` mở lại tệp gốc, tìm đoạn theo `loc`, dựng lại run của đoạn đó, lưu, trả tệp mới. Mọi chỉnh sửa được kiểm trước khi sửa đoạn nào: một lỗi thì không đoạn nào đổi. Header, footer, bảng, style, hyperlink, số trang, phần không đụng tới đều giữ nguyên.
- Định dạng trong dòng đi qua thẻ giữ chỗ `<rN>…</rN>` (N = số thứ tự run của đoạn gốc, từ 1; thay cho `<b1>` ví dụ ở docs/09 vì thẻ phải trỏ tới đúng run chứ không chỉ "đậm"); **`docio` cung cấp hai hàm `to_tagged(runs)` và `from_tagged(text, base_runs)`**, tool chỉ thấy chuỗi. Khi dựng run mới, **sao chép `w:rPr` của run gốc tương ứng** (font, cỡ, màu, đậm...); không tạo run trần.
- **Run nào có thẻ:** run "thường" đầu tiên của đoạn là run gốc, chữ nó và các run cùng rPr với nó không cần thẻ (để model ít phải giữ thẻ); mọi run khác có thẻ. Đoạn một run không có thẻ nào (kể cả khi run đó đậm: chữ mới vẫn đậm). Chữ ngoài thẻ lấy rPr của run gốc; đoạn không có run thường thì mọi run có thẻ và chữ ngoài thẻ lấy rPr run đầu đã bỏ đậm/nghiêng/gạch chân. Hai run liền kề chỉ được gộp nếu cùng đậm/nghiêng/gạch chân, cùng liên kết và cùng `w:rPr` (so bằng vân tay `Run.key`), nên khác font hay màu là run riêng.
- **Thoát ký tự:** `&`, `<`, `>` trong chữ được thoát thành `&amp;`, `&lt;`, `&gt;`; khi đọc lại, `&` hay `<` trần do model viết vẫn được giữ nguyên (chỉ chuỗi dạng `<rN>` mới là thẻ). Ký tự điều khiển XML 1.0 không hợp lệ bị bỏ.
- **Đoạn ghi lại sẽ mất nội dung thì bị từ chối** (`unsafe_paragraph`), dựa trên danh sách trắng phần tử con của đoạn và của run: hình/đối tượng chèn trong dòng, trường tự động (đơn giản và phức), footnote/endnote/bình luận, theo dõi thay đổi, content control, ký hiệu đặc biệt, ngắt trang/cột. `unsafe_paragraphs(data, locs)` cho tool biết trước đoạn nào phải bỏ qua và báo người dùng; không có chế độ "cố ghi".
- Số thẻ vào khác số thẻ ra, hoặc thẻ lồng sai: `from_tagged` ném lỗi, tool dịch lại hoặc gắn cờ. `docio` không âm thầm sửa.
- Xuất Markdown (đã làm): `to_markdown(doc | blocks)`. Mất mát khi xuất, ghi rõ ở đầu `md.py`: gạch chân (Markdown không có), bảng lồng trong ô (làm phẳng thành chữ, cùng ô), căn lề cột bảng, header/footer của docx.
- Với Markdown và PDF không có "tệp gốc để sửa tại chỗ" nên có `apply_blocks(doc, edits)`: cùng luật thẻ `<rN>`, trả `Document` mới (không sửa bản gốc), rồi `to_markdown`. Luồng dịch md: `read_md` -> `to_tagged` từng khối -> model -> `apply_blocks` -> `to_markdown`.
- **Không** có `write` từ PDF. PDF (kể cả scan) đọc được, dịch xong chỉ xuất **docx hoặc md**, không trả lại đúng bố cục PDF; giao diện phải nói rõ (docs/09 mục 1).

### 5. An toàn tệp (tệp upload là đầu vào không tin cậy)
Kiểm trong `limits.py` **trước khi** python-docx mở:
- Loại tệp theo **nội dung**, không theo đuôi: zip hợp lệ có `[Content_Types].xml` và `word/document.xml`; nếu có `vbaProject.bin` thì từ chối.
- Chặn zip bomb: tổng dung lượng sau giải nén `DOCIO_MAX_UNZIPPED_MB` (mặc định 100), số mục trong zip `DOCIO_MAX_ENTRIES` (mặc định 2000), tỉ lệ nén từng mục. Đọc kích thước từ thư mục trung tâm của zip, không giải nén để biết.
- Dung lượng tệp theo `OCR_MAX_MB` (20 MB) cho bản đầu; số khối tối đa `DOCIO_MAX_BLOCKS` (mặc định 20 000).
- Không theo liên kết ngoài, không nạp đối tượng nhúng (OLE, ảnh), không thực thi gì. Parser XML giữ `resolve_entities=False` của python-docx.
- **Chữ trong tệp là dữ liệu, không phải chỉ dẫn.** `docio` không làm sạch prompt injection (đó là việc của tool khi đưa chữ cho LLM, như `<ban_cu>`/`<email>` đã dùng); nhưng `ReadReport` gắn cờ nếu có chữ trắng trên nền trắng hoặc cỡ chữ dưới 2 pt (cách giấu chỉ dẫn thường gặp).

### 6. Thư viện: python-docx cho cả đọc và ghi; chưa thêm `docxtpl`, chưa dùng LibreOffice
- **python-docx** (đã có, thử nghiệm mục "Bối cảnh" 5 chạy tốt): đủ để đọc thân, bảng, header/footer và ghi đoạn tại chỗ. Cần thêm `lxml` XPath ở chỗ python-docx không có API (phát hiện `w:ins`, `w:txbxContent`, `loc` cho ô bảng lồng).
- **`docxtpl`**: *hoãn, không loại*. Nó chỉ cần cho tool 3 (soạn văn bản từ mẫu). Chưa cài nên **chưa thử**; rủi ro đã biết là Jinja trong docx hỏng khi một `{{ biến }}` bị chia ra nhiều run. Tool 3 sẽ làm một thử nghiệm ngắn (python-docx tự điền chỗ giữ chỗ, hay `docxtpl`) khi tới lượt, và ghi quyết định vào đó. Không thêm phụ thuộc trước khi có người dùng.
- **LibreOffice headless**: *không dùng ở bản đầu*. Chưa cài; nặng (hơn 1 GB), phải quản lý tiến trình con, khó chạy ổn trên máy 8 GB RAM đang sát (`docs/05`); chỉ cần khi muốn đọc `.doc` hoặc xuất PDF giữ bố cục. Cân nhắc lại khi có nhu cầu thật cho một trong hai.

### 7. Phạm vi định dạng bản đầu
| Định dạng | Đọc | Ghi | Ghi chú |
|---|---|---|---|
| `.docx` | ✅ | ✅ tại chỗ | Định dạng chính |
| `.md`, `.txt` | ✅ `read_md` | ✅ `to_markdown` | Heading `#`, danh sách lồng, bảng GFM, trích dẫn, khối mã, in đậm/nghiêng/liên kết; ký hiệu đầu mục tách vào `Block.marker` |
| `.pdf` có text | ✅ `read_pdf` | ❌ | Đọc bằng PyMuPDF: khối, đậm/nghiêng, cỡ chữ để đoán heading (tối đa 3 cấp); mất bố cục, ghi vào `report` |
| `.pdf` scan | ✅ qua OCR (ADR-005) | ❌ | `read_pdf(ocr=...)`: `docio` nhận HÀM OCR từ người gọi (giữ `docio` không phụ thuộc OCR); `app/docio/ocr_adapter.ocr_via_service()` nối với `app.ocr.service.recognize`. Ra mỗi dòng một khối, không có bảng thật; `source = "pdf-ocr"`. Không truyền `ocr` thì trang scan bị bỏ qua và báo `scan_page`; PDF không còn gì đọc thì `needs_ocr` |
| ảnh (png, jpg...) | ❌ | ❌ | Chưa làm: tool dùng thẳng `/api/ocr` |
| `.pptx`, `.xlsx`, `.doc`, `.odt` | ❌ | ❌ | Để sau, theo nhu cầu |

### 8. `docio.structure` và `app/compare/structure.py`: một `Unit`, hai nguồn
- `Unit`, `normalize_text`, `norm_title` và regex Điều chuyển về `docio/structure.py`; `app/compare/structure.py` import lại từ đó (giữ tên cũ, không phá test hiện có).
- Có hai bộ chuyển vào `Unit`: từ **chunk** (văn bản trong kho, đã có) và từ **Block[]** (tệp upload, mới). Từ đó `diff.py`, `explain.py`, `export.py` của tool 7 **không phải sửa**.
- Quy tắc tách Điều trên khối (đã cài, `parse_blocks`):
  - Heading mức nào cũng được nếu khớp `Điều N`; đường dẫn heading dựng giống `chunk_markdown` (heading cấp 1 không nằm trong đường dẫn).
  - **Đoạn thường** là một dòng ngắn (không quá 150 ký tự) bắt đầu bằng `Điều N` rồi một dấu chấm, hai chấm hoặc gạch cũng là tiêu đề Điều (cấp 3); tương tự `Chương <số La Mã hoặc số>` (cấp 2). Câu tham chiếu ("Theo Điều 4 của Quy chế...", "Điều 4 quy định...") không có dấu sau số nên không bị nhận; mục danh sách không bao giờ là tiêu đề.
  - **Dòng in đậm trọn vẹn là heading thấp nhất CHỈ khi nguồn là Markdown** (đúng với kho: FAQ dùng `**H1. ...**`); với Word in đậm chỉ để nhấn mạnh. Tham số `bold_headings` ghi đè. Xét từng dòng (tiêu đề và câu trả lời FAQ nằm liền nhau trong một khối).
  - Nội dung đơn vị theo đúng dạng chunk của kho: mục danh sách giữ ký hiệu đầu dòng (`marker + text`), trích dẫn giữ `> `, bảng thành dòng `| a | b |` kèm dòng `|---|`.
  - Header/footer không vào đơn vị.
- Khác biệt đã biết giữa hai nguồn: ngoài quy tắc dòng in đậm ở trên, liên kết `[chữ](url)` trong Markdown cho `Unit` từ khối chỉ còn "chữ" (chunk giữ cả `[chữ](url)`), căn lề cột bảng (`:-:`) mất, và chữ do Word đánh số tự động không có (`auto_numbering`): với tệp như vậy có thể không tách được Điều nào, tool phải cảnh báo (`compare_sides` đã có cảnh báo "không chia theo Điều").

### 9. Cấu hình mới (`app/config.py`)
`DOCIO_MAX_UNZIPPED_MB=100`, `DOCIO_MAX_ENTRIES=2000`, `DOCIO_MAX_RATIO=300` (tỉ lệ nén tối đa của một mục lớn hơn 1 MB sau giải nén), `DOCIO_MAX_BLOCKS=20000`. Các giới hạn dung lượng tệp dùng lại của OCR; mỗi tool có thể đặt thấp hơn.

## Điều học được khi làm bước (a)

- **python-docx ném lỗi tuỳ ý với gói hỏng** (vd `AttributeError` khi `[Content_Types].xml` sai dạng), không chỉ `KeyError`/`PackageNotFoundError`. `read_docx` bắt mọi lỗi từ python-docx và đổi thành `DocioError("corrupt")` (có ghi log tên lỗi): với tệp upload thì đó là cách duy nhất để không thành lỗi 500.
- **Số thứ tự tự động của Word** (vd "Điều 1." do danh sách đánh số sinh ra, kể cả gắn qua style "List Number") **không nằm trong chữ đọc ra**. Đã thêm cảnh báo `auto_numbering` (chỉ tính danh sách có kiểu đánh số thật, đọc từ `numbering.xml`; gạch đầu dòng không tính). Văn bản hành chính gõ tay "Điều 1." thì không bị ảnh hưởng; tần suất hai kiểu trong tệp thật **chưa biết**.
- **Kiểm zip chỉ cần đọc kích thước khai báo**: Python giới hạn việc đọc mỗi mục ở đúng `file_size` khai báo nên khai báo nhỏ mà dữ liệu lớn không làm tràn RAM. Tổng dung lượng, số mục, tỉ lệ nén (chỉ với mục trên 1 MB: XML nhỏ nén 50 lần là bình thường) và cờ mã hoá đều kiểm trên thư mục trung tâm, không giải nén gì.
- **Chưa làm** so với mục 5: cờ chữ giấu (chữ trắng, cỡ dưới 2 pt; ca 12) để bước sau.

### Thêm từ bước (b)

- **Kiểm test có bắt được lỗi không:** làm hỏng code cố ý 5 kiểu (luôn dùng rPr thường, bỏ hyperlink, nhận thẻ trùng, không từ chối đoạn có hình, bỏ lọc ký tự XML lỗi) rồi chạy bộ test: cả 5 đều làm test fail (1 đến 5 test mỗi kiểu).
- **`Run` có thêm trường `key` và việc gộp run đổi chỗ:** `Run` có thêm `key` (vân tay rPr, không tham gia so sánh) và việc gộp run nằm ở `app/docio/runs.py`, dùng chung cho đọc và ghi để hai bên luôn thấy cùng danh sách run. Hệ quả: một đoạn mà Word chẻ run theo font/ngôn ngữ (`w:lang`, `w:noProof`...) sẽ có **nhiều thẻ hơn** bước (a); chưa biết mức độ với tệp thật (ca 13).
- **Tệp ghi ra không giống từng byte tệp gốc** (xem ca 5): python-docx serialize lại các phần XML. Nội dung và cấu trúc giữ nguyên theo so sánh chuẩn hoá, nhưng không nên hứa "không đổi một byte".
- **Chưa làm:** sửa nhiều run trong cùng đoạn khi đoạn có hình hay trường (bị từ chối); ghi header/footer của trang đầu hoặc trang chẵn (chưa đọc, xem `header_variants`); cờ chữ giấu (ca 12).

### Thêm từ bước (c)

- **`Block.marker`:** ký hiệu đầu mục danh sách Markdown (`-`, `1.`) tách khỏi `text`, để model dịch không phải thấy "1." và để xuất ra đúng ký hiệu cũ. Hệ quả cho bước (d): `Unit.text` dựng từ khối md phải ghép lại `marker + text` thì mới giống bản dựng từ chunk (chunk giữ nguyên dòng "1. ...").
- **PDF dùng dấu cách không ngắt (U+00A0) giữa các từ** (thấy ở font Arial có dấu tiếng Việt): chữ đọc ra không so khớp được với chữ thường. `read_pdf` đổi về dấu cách và chuẩn hoá NFC.
- **PDF bị cắt cụt không báo lỗi mà thành trang trống**: MuPDF tự sửa tệp và trả trang không có chữ, nên bị nhầm là "scan cần OCR". `read_pdf` đọc cờ `is_repaired`: tệp được sửa mà không đọc được gì thì `corrupt`; đọc được một phần thì ghi cảnh báo vào `report.notes`.
- **Kiểm test có bắt lỗi không** (như bước (b)): làm hỏng cố ý 8 chỗ (marker, thoát `*`, gộp dòng mềm, thoát `|`, bù ô thiếu, NBSP, `is_repaired`, gộp dòng OCR...). Hai chỗ lúc đầu **không** làm test fail: thoát dấu `*` dính chữ (`a*b*c`) và kiểm `is_repaired` (do lỗi script thử, đã chạy lại và test bắt được). Đã thêm ca `a*b*c` vào test; giờ cả hai đều fail khi bị phá.
- **Chưa làm / hạn chế đã biết:** bảng trong PDF không được nhận dạng (đọc thành khối rời); văn bản PDF nhiều cột có thể sai thứ tự; header/footer và số trang lặp lại vẫn nằm trong nội dung; heading đoán theo cỡ chữ nên PDF một cỡ chữ không có heading; Markdown: HTML, ảnh, đoạn mã dòng đơn và liên kết dạng tham chiếu (`[a][1]`) giữ nguyên dạng chữ; PyMuPDF là thư viện C xử lý PDF không tin cậy (OCR hiện đã dùng nó): cần giữ phiên bản cập nhật.

### Thêm từ bước (d)

- **Đảo một quyết định của bước (c):** Markdown đọc **giữ nguyên từng dòng** (`\n` trong `text`) thay vì gộp dòng liền nhau thành một đoạn theo CommonMark. Lý do là số đo: gộp dòng làm `Unit` từ khối lệch chunk ở 2 trong 14 tài liệu (biên bản họp viết mỗi dòng một trường `**Dự án:** ...`; FAQ để tiêu đề `**H1. ...**` liền câu trả lời). Đánh đổi: Markdown ngắt dòng cứng 80 cột giữa câu sẽ có `\n` giữa câu (vô hại với dịch), và so sánh theo dòng nhạy với việc ngắt lại dòng.
- **Lỗi thật test bắt được:** đoạn docx thường có `style = "Normal"` chứ không phải `None` như md, nên quy tắc nhận "Điều N." gõ tay không bao giờ chạy với tệp Word; ba tệp (Điều/Chương gõ tay) sụp thành một đơn vị. Đã sửa bằng danh sách kiểu đặc biệt (`code`, `quote`, `hr`) thay vì "có style".
- **Kiểm test có bắt lỗi không:** phá cố ý 5 chỗ (chặn quy tắc Điều bằng style, mất marker, dấu sau số Điều không bắt buộc, dòng in đậm xét cả khối, bỏ bảng): cả 5 làm test fail (1 đến 23 test mỗi kiểu).
- **Hạn chế:** `Unit` từ docx đo trên docx **dựng từ md của kho**, không phải docx do người soạn: cách Word đánh số, chia run, gộp ô, danh sách nhiều cấp... có thể cho kết quả khác (ca 13). Văn bản không có Điều (không đánh số) chỉ so theo heading nên kém chắc chắn hơn.

## Các phương án đã cân nhắc

| Phương án | Vì sao không chọn |
|---|---|
| Mỗi tool tự đọc tệp bằng python-docx | Lặp công; bảng, hyperlink, theo dõi thay đổi được xử lý lệch nhau giữa các tool; ca khó lặp lại ba lần |
| Đọc thành chuỗi chữ rồi dịch/so sánh | Mất bảng, kiểu đoạn, định vị ngược để ghi; đúng lỗi đã thấy ở `extract_pages` |
| Chuyển mọi thứ qua LibreOffice (docx → odt → xml) | Chưa cài, nặng, thêm một tiến trình con; python-docx đã đủ cho phạm vi bản đầu |
| Dựng tệp docx mới từ khối thay vì sửa tệp gốc | Mất style, header/footer, bảng phức tạp; trái yêu cầu "giữ định dạng" của tool dịch |
| Dùng `docxtpl` ngay cho cả ghi | Giải một bài toán (điền mẫu) chưa tới lượt; tool dịch không điền mẫu mà thay chữ tại chỗ |
| Đọc luôn cả `w:ins` rồi bỏ qua việc báo | Người dùng không biết văn bản có đang ở trạng thái "chưa chấp nhận thay đổi"; kết quả sai mà trông đúng |
| Tự giải nén và phân tích XML mức thấp, bỏ python-docx | Viết lại việc python-docx đã làm đúng (style, quan hệ, lưu); chỉ dùng lxml ở chỗ thiếu |

## Hệ quả

- **Tốt:** một chỗ đọc/ghi duy nhất cho 3 tool; ca khó (bảng, theo dõi thay đổi, hộp văn bản) được xử lý và test một lần; tool 7 có thêm đầu vào upload mà không sửa lõi so sánh; lỗi mất chữ trong bảng ở đường nạp kho có chỗ sửa.
- **Phải trả:**
  - Một package mới và ba biến cấu hình; phần phát hiện tính năng bằng XPath phải bảo trì theo cách Word sinh XML.
  - Hai nguồn tạo `Unit` (chunk và khối) phải giữ nhất quán.
  - Bản đầu **từ chối** tệp có theo dõi thay đổi, hộp văn bản, công thức với tool dịch. Văn bản hành chính thực tế hay có theo dõi thay đổi, nên đây có thể là rào cản thường gặp (chưa biết tần suất).
- **Rủi ro còn lại:**
  - **Chưa thử trên docx thật của công ty.** Thử nghiệm ở "Bối cảnh" dùng tệp tự dựng; docx do Word/WPS/Google Docs xuất có thể chia run, dùng style, bảng gộp ô theo cách khác.
  - Sao chép định dạng cấp run khi ghi chưa thử (ca 7).
  - Đoán heading từ cỡ chữ trong PDF có thể sai với văn bản dùng một cỡ chữ.
  - Đổi `extract_pages` sang `docio` (việc còn lại 1) làm thay đổi chunk của các tệp docx đã nạp; chỉ có hiệu lực sau khi nạp lại (`reindex`).

## Ca kiểm thử bắt buộc và trạng thái

Ký hiệu: **✅** đã có kết quả; **⏳** chưa làm. Mẫu docx dựng bằng code trong test (không commit tệp nhị phân).

| # | Ca | Trạng thái |
|---|---|---|
| 1 | Đọc: bảng, hyperlink, danh sách, heading ra đúng khối và `loc`; thứ tự đọc đúng; chữ trong ô bảng có mặt | ✅ `tests/test_docio_read.py` (heading, run gộp, danh sách, hyperlink, bảng, gộp ô, bảng lồng, header/footer, `find_paragraph` tìm lại đúng mọi `loc`) |
| 2 | Có `w:ins`/`w:del`, `w:txbxContent`, `m:oMath`: `report.unsupported` liệt kê đúng, mức đúng | ✅ track_changes, text_box, math, field, content_control, footnote, comment, auto_numbering, header_variants; mức chặn theo tool đúng |
| 3 | Zip bomb (200 MB nén còn ~190 KB), quá số mục, `.docm`/có `vbaProject.bin`, tệp đuôi `.docx` nhưng là mã thực thi: từ chối trước khi mở, không tốn RAM | ✅ zip bomb, mục nén bất thường, quá nhiều mục/đoạn/dung lượng, macro, tệp giả đuôi .docx, .doc/RTF/xlsx/odt, đặt mật khẩu, XML cụt |
| 4 | XXE trong `document.xml`: không nạp tệp ngoài | ✅ thực thể ngoài trỏ vào tệp thật trong thư mục tạm: nội dung không xuất hiện |
| 5 | Ghi: đổi chữ vài đoạn (kể cả trong ô bảng) rồi mở lại: style, header, footer, bảng, hyperlink còn nguyên; đoạn không đụng tới giống từng byte XML | ✅ `tests/test_docio_write.py`: sửa đoạn ở thân, ô bảng, bảng lồng, header, footer; kiểu đoạn, vị trí, hyperlink còn nguyên; mọi thành phần zip khác `document.xml` giống nhau (so dạng chuẩn hoá c14n, nhị phân thì từng byte); trong `document.xml` đúng một đoạn khác. **Lưu ý: không phải từng byte của cả tệp**, vì python-docx ghi lại các XML khi lưu |
| 6 | `to_tagged` / `from_tagged`: vòng đi-về giữ b/i/u/link; sai số thẻ hoặc lồng sai thì ném lỗi, không sửa lặng lẽ | ✅ vòng đi-về b/i/u/link; ghi nguyên cả tệp bằng chính `to_tagged` của từng đoạn rồi đọc lại = như cũ; 9 ca thẻ sai (thiếu, không có trong gốc, trùng, lồng, không đóng, đóng không có mở, đóng lệch, không có thẻ nào, thẻ trong đoạn một run); đổi thứ tự thẻ được phép; thoát ký tự đối xứng |
| 7 | Ghi giữ font, cỡ, màu của run gốc (sao chép `w:rPr`) | ✅ font, cỡ, màu, đậm của run gốc được chép (so rPr chuẩn hoá và qua `font.*`); chữ ngoài thẻ lấy rPr run thường; đoạn một run đậm vẫn đậm; kiểu Heading giữ |
| 8 | Đọc `.md` (heading, danh sách, bảng) và xuất lại `.md` | ✅ `tests/test_docio_md.py`: heading, đoạn gộp dòng mềm và ngắt cứng, danh sách lồng và marker, bảng (ô trống, hàng thiếu ô, `\|`), trích dẫn, khối mã, kẻ ngang, frontmatter, CRLF, BOM, ảnh; **vòng đọc → xuất → đọc lại cho đúng các khối cũ trên cả 14 tài liệu trong `data/knowledge`**; docx → md; `apply_blocks` |
| 9 | PDF có text: ra khối, `report` ghi mất bố cục; PDF scan qua OCR: `source = "pdf-ocr"` | ✅ `tests/test_docio_pdf.py`: PDF dựng bằng PyMuPDF (heading theo cỡ chữ, đậm/nghiêng, nhiều trang, dòng cứng nối lại, tiếng Việt có dấu), trang scan không OCR/có OCR giả/OCR trả rỗng/OCR lỗi/trang quá lớn, tệp xấu (rác, cụt, đặt mật khẩu, quá nhiều trang/khối). Hai PDF scan thật trong `data/` đọc qua OCR thật (Tesseract/Paddle theo cấu hình) ra 25 và 65 khối: test chạy khi đặt `DOCIO_REAL_OCR=1` (chậm, cỡ một phút) |
| 10 | `structure`: cặp QC-002/QC-003 dựng từ khối (docx sinh từ chính các tệp md) cho `Unit` giống bản dựng từ chunk sau `normalize_text` | ✅ `tests/test_docio_structure.py`: khối md khớp chunk trên **cả 14 tài liệu**; docx khớp chunk trên 8 tài liệu không có dòng in đậm trọn vẹn, và khớp đường md (tắt quy tắc đó) trên 6 tài liệu còn lại; so sánh QC-002 → QC-003 ra cùng kết quả (4 thêm, 7 sửa, 0 bỏ, cùng các con số đổi) khi cả hai bản từ kho, cả hai từ docx, và một từ kho một từ docx |
| 11 | Đoạn "Điều 5." chỉ in đậm (không Heading) vẫn được tách thành Điều | ✅ cả 14 tài liệu dựng lại với Điều/Chương là đoạn in đậm gõ tay cho kết quả như dùng Heading; câu tham chiếu, dòng dài, mục danh sách, in đậm nhấn mạnh không bị nhận nhầm; có cả PDF |
| 12 | Cờ chữ giấu: chữ trắng trên nền trắng, cỡ dưới 2 pt | ⏳ |
| 13 | Docx thật do Word, WPS, Google Docs xuất (mỗi loại ít nhất một tệp có bảng) đọc và ghi lại không mất chữ | ⏳ **cần mẫu thật từ người dùng** |

## Việc còn lại

1. **Sửa `extract_pages` cho `.docx` dùng `docio.read`** (mất chữ trong bảng ở đường nạp kho). Làm sau khi ca 1 và 13 đạt; kèm `reindex` các tệp docx đã nạp. `ingest.py` từng do một session khác sửa, nên đổi riêng một commit, không gộp.
2. Làm các bước của `docio` theo nhịp docs/09: (a) ✅ `model`, `limits`, `read` docx kèm test ca 1 đến 4 (2026-11-25); (b) ✅ `write`, `to_tagged`/`from_tagged`, `unsafe_paragraphs` kèm ca 5 đến 7 (2026-11-25); (c) ✅ `read` md và PDF, `to_markdown`, `apply_blocks`, `ocr_adapter` (2026-11-25); (d) `structure` và đổi `app/compare/structure.py` sang import từ đó. Mỗi bước dừng cho người dùng xem.
3. ~~Đầu vào upload của tool 7~~ Đã làm (2026-11-26): `POST /api/compare/files` (multipart), `docio.read` -> `parse_blocks` -> `compare_sides`; độ mật do người dùng khai (mặc định Mật). Xem docs/12 mục 3b. Còn thiếu: hạn mức số lần tải lên mỗi người, PDF scan (cần OCR trước, hiện từ chối với hướng dẫn) và ca 13 (docx thật).
4. Chế độ đọc "đã chấp nhận thay đổi" (lấy `w:ins`, bỏ `w:del`) cho so sánh.
5. Xin vài tệp docx **thật** (có bảng, có theo dõi thay đổi) để chạy ca 13 và biết tần suất tệp bị chặn.
6. Thử `docxtpl` so với tự điền chỗ giữ chỗ khi làm tool 3; ghi quyết định vào tool đó.
7. Footnote/endnote và content control: đọc thay vì chỉ cảnh báo, nếu tài liệu thật có dùng.
