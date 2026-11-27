# Kế hoạch 4 tool xử lý văn bản (soạn, dịch, trích xuất, so sánh)

- Trạng thái: **kế hoạch** (viết 2026-11-24). Tool 7 (so sánh) đã code ngày 2026-11-25, xem [docs/12](12-so-sanh-phien-ban.md), kèm các chỗ làm khác kế hoạch ở mục 5 của file đó. Ba tool còn lại chưa làm.
- Các tool:
  - (3) Soạn văn bản hành chính
  - (5) Dịch giữ định dạng
  - (6) Trích xuất hoá đơn, hợp đồng
  - (7) So sánh phiên bản
- Quyết định liên quan:
  - ADR-001: phân quyền tài liệu.
  - ADR-005: dịch vụ OCR, mục 8 về trích xuất có cấu trúc.
  - ADR-006: hàng đợi job STT. Đây là khuôn mẫu cho job chạy lâu.
- Mỗi tool đi theo khuôn sẵn có:
  - Router đặt ở `app/api/<tool>.py`, schema Pydantic khai báo ngay trong file router.
  - Nghiệp vụ đặt ở `app/<tool>/service.py`, không phụ thuộc FastAPI.
  - Router gắn vào `main.py` bằng một dòng.
  - Giao diện đặt ở `portal/src/features/<tool>/`, gồm `api/http.ts` và `api/mock.ts`.
  - Thêm mục vào `shell/nav.ts`, nhóm `tools`.

## 1. Nguyên tắc chung cho cả 4 tool

Cả 4 tool lặp lại khuôn đã chứng minh hiệu quả ở `app/ocr/extract.py`:

> **LLM sinh → mã tất định kiểm → người duyệt.**

| Việc | Ai làm | Vì sao |
|---|---|---|
| Sinh nội dung (thân văn bản, bản dịch, JSON trích xuất, lời giải thích thay đổi) | LLM, đầu ra **ép theo schema** (`complete_json`) | LLM giỏi ngôn ngữ nhưng không đáng tin về con số và thể thức |
| Khung cố định (quốc hiệu, số ký hiệu, cấu trúc điều khoản, tìm chỗ khác nhau) | **Code** | Không để LLM bịa ra thứ quy tắc đã xác định được |
| Kiểm tra (thể thức, thuật ngữ, số học, con số phải có trong nguồn) | **Code**, trả về `Finding[]` + `needs_review` | Đo được, test được, không tốn token |
| Quyết định cuối (phát hành, dùng số liệu, gửi bản dịch) | **Người** | Hệ thống chỉ báo `needs_review`, không bao giờ nói "đã duyệt" |

Các quy định chung khác:
- **Riêng tư.** Tài liệu Mật chỉ chạy với `LLM_PROVIDER=local`. Nếu provider là cloud thì chặn tài liệu Mật ở tầng service, giống cách `extract.py` đang làm (CTA-CS-007 Điều 5).
- **Ghi nhận.**
  - Mọi lần gọi LLM đều ghi `UsageLog`, để trang Chi phí và Gateway Analytics tự thấy.
  - Mọi lần xuất file hoặc lưu kết quả đều ghi `audit_logs` với tên sự kiện `<tool>_<hành động>`.
- **Việc chạy lâu** (dịch file dài, hợp đồng nhiều trang, chạy nhiều file một lúc) dùng bảng job, tái dùng mẫu `OcrJob`/`SttJob`: tạo job, trả 202, client poll. Không giữ request HTTP mở.
- **Giới hạn model local (Qwen3-4B, GPU 8 GB).**
  - Ngữ cảnh ngắn, văn phong yếu hơn model lớn.
  - Vì vậy phải chia nhỏ đầu vào theo cấu trúc (đoạn, Điều) và chỉ đưa vào prompt phần liên quan, kể cả glossary.
  - Với tài liệu không Mật, có thể cho phép chọn model lớn qua Gateway.

### Nền móng dùng chung: `app/docio/` (làm một lần)

Ba tool (3, 5, 7) đều cần đọc và ghi docx theo **khối có cấu trúc**:

```
app/docio/
  model.py     Block(kind: heading|paragraph|table|list, level, text, runs[], style_id, path)
  read.py      docx -> Block[] (python-docx); md -> Block[]; pdf scan -> OCR -> Block[] (mất bố cục, ghi rõ)
  write.py     Block[] -> docx, ghi vào đúng XML gốc để giữ style; render từ template docx (docxtpl)
  structure.py tách Chương / Điều / Khoản theo heading + regex "Điều \d+"
```

- ADR-007 ([adr/ADR-007-docio-doc-ghi-van-ban.md](adr/ADR-007-docio-doc-ghi-van-ban.md)) đã viết ngày 2026-11-25 (đề xuất, chưa có mã); nó chốt hai điểm sau:
  - Thư viện dùng: python-docx + docxtpl, hay LibreOffice headless để chuyển định dạng.
  - Phạm vi định dạng giữ được ở bản đầu: docx và md. Để sau: pptx, xlsx, PDF giữ bố cục.
- **Lưu ý thật:** PDF scan dịch xong **không thể** trả lại đúng bố cục PDF. Bản đầu chỉ xuất docx hoặc md, và giao diện phải ghi rõ điều này.

## 2. Tool 3: Soạn và kiểm tra văn bản hành chính

**Mục tiêu.** Soạn công văn, tờ trình, quyết định đúng thể thức (CTA áp dụng theo Nghị định 30/2020/NĐ-CP), và kiểm tra thể thức một văn bản có sẵn.

> **Trước khi code:** đối chiếu Phụ lục I NĐ 30/2020 để chốt từng quy tắc: cách ghi số và ký hiệu theo từng loại, vị trí các thành phần, font và cỡ chữ, cách ghi nơi nhận.
> - Toàn bộ quy tắc đặt trong `rules/the_thuc.yaml`, không viết cứng trong code. Lý do: doanh nghiệp thường có quy định riêng. Ví dụ dữ liệu CTA đang ghi `01/2026/QĐ-CTA`, có kèm năm.

**Hai chế độ:**
1. **Soạn mới.**
   - Bước 1: người dùng chọn loại văn bản và điền form các trường bắt buộc: cơ quan ban hành, đơn vị soạn, người ký và chức vụ, nơi nhận. Sau đó mô tả nội dung bằng lời.
   - Bước 2: LLM trả JSON `{trich_yeu, can_cu[], noi_dung (đoạn hoặc các Điều), noi_nhan[]}`.
   - Bước 3: code ráp khung thể thức: quốc hiệu, tiêu ngữ, tên cơ quan, địa danh và ngày, "V/v" (với công văn), chữ ký.
   - Bước 4: chạy bộ kiểm tra.
   - Bước 5: render docx từ template.
   - Bước 6: người dùng sửa trên giao diện rồi xuất.
2. **Kiểm tra văn bản có sẵn.** Upload docx, `docio.read` đọc ra các khối, rồi chạy bộ kiểm tra. Kết quả là danh sách lỗi, mỗi lỗi kèm vị trí và cách sửa. Chế độ này **không cần LLM** cho phần thể thức.

**Những điểm thiết kế đáng nói:**
- **AI không cấp số văn bản.** Số chỉ có khi phát hành, do sổ văn bản cấp (bảng đếm theo loại và năm). Bản nháp để `Số:   /QĐ-CTA`.
- **Căn cứ lấy từ kho tri thức.**
  - Gợi ý căn cứ bằng RAG: gọi `query` với `as_of` là ngày soạn, nên **chỉ lấy văn bản còn hiệu lực**. Mỗi căn cứ kèm `doc_id` và `so_hieu`.
  - LLM không được tự thêm căn cứ. Code kiểm mỗi căn cứ phải khớp một văn bản trong kho.
- **Thư viện prompt.**
  - Thêm category `van-ban-hanh-chinh` vào `CATEGORIES`.
  - Mỗi loại văn bản có một mẫu `official=true`, chứa văn phong và một ví dụ few-shot.
  - Tool nạp mẫu theo loại văn bản, nên phòng HCNS sửa văn phong mà không cần sửa code.

**Bộ kiểm tra (tất định), mỗi quy tắc là một hàm, trả về `Finding`:**

| Nhóm | Ví dụ quy tắc |
|---|---|
| Thành phần bắt buộc | Có đủ quốc hiệu, tiêu ngữ, tên cơ quan, số ký hiệu, địa danh và ngày, trích yếu, chữ ký, nơi nhận |
| Số, ký hiệu | Đúng mẫu regex theo loại; chữ viết tắt loại văn bản đúng (QĐ, TTr, ...); mã đơn vị có trong danh mục |
| Trích yếu | Công văn bắt đầu "V/v"; không chấm câu cuối; độ dài trong ngưỡng |
| Nơi nhận | Có dòng "Lưu: VT, ..."; mỗi dòng bắt đầu "- " và kết thúc ";" (dòng cuối "."); quyết định có "Như Điều ..." khi có điều thi hành |
| Ngày tháng | Định dạng "ngày ... tháng ... năm ...", các ngày, tháng nhỏ hơn 10 ghi theo quy tắc trong YAML; ngày không ở tương lai xa |
| Trình bày (docx) | Font, cỡ chữ, lề trang theo YAML |

**API:** `POST /api/van-ban/drafts` (soạn), `POST /api/van-ban/check` (multipart, kiểm tra), `POST /api/van-ban/render` (JSON → docx).

**Đo chất lượng:**
- 15 yêu cầu soạn mẫu, chia đều ba loại văn bản.
- Chỉ số:
  - Tỉ lệ bản nháp qua bộ kiểm tra ngay lần đầu.
  - Số lỗi trung bình mỗi bản.
  - Điểm người chấm văn phong, thang 1–5.
- Bộ kiểm tra có unit test riêng: mỗi quy tắc có 1 văn bản đúng và 1 văn bản sai.

**Rủi ro:**
- Model 4B viết văn phong hành chính chưa chuẩn → dùng few-shot từ thư viện prompt, và người dùng luôn sửa trước khi xuất.
- Căn cứ pháp lý sai → căn cứ chỉ lấy từ kho tri thức, có kiểm tra khớp.

## 3. Tool 5: Dịch tài liệu Việt ↔ Anh, giữ định dạng, có glossary

**Phạm vi bản đầu:**
- Định dạng: docx và md, hai chiều Việt ↔ Anh.
- PDF scan: đi qua OCR, xuất docx (không giữ bố cục PDF).

**Luồng:**
1. `docio.read` tách văn bản thành các đoạn để dịch (segment).
2. Định dạng trong dòng (đậm, nghiêng, link) được thay bằng **thẻ giữ chỗ**, ví dụ `<b1>...</b1>`. LLM chỉ nhìn thấy chữ và thẻ, không thấy XML.
3. Dịch theo lô vài đoạn. Kèm 1–2 đoạn trước đó làm ngữ cảnh, để xưng hô và thuật ngữ nhất quán.
4. Chèn phần glossary liên quan (xem dưới).
5. Bộ kiểm tra chạy trên từng đoạn. Đoạn lỗi được dịch lại tối đa một lần, nếu vẫn lỗi thì gắn cờ.
6. Màn hình duyệt song ngữ, từng đoạn đặt cạnh nhau, có thể sửa.
7. `docio.write` ghi bản dịch vào đúng XML gốc, nên giữ nguyên style, bảng, header và footer.

**Glossary (khác `rag/tu_dien.yaml`).**
- `tu_dien.yaml` là bảng đồng nghĩa, viết không dấu, phục vụ tìm kiếm. Glossary dịch là cặp thuật ngữ có dấu, có người duyệt. Vì vậy không gộp hai thứ này.
- Bảng mới:
  ```
  glossary_terms(id, term_vi, term_en, domain, note,
                 do_not_translate bool, status: proposed|approved,
                 owner_dept, created_by, approved_by, updated_at)
  ```
- **Chỉ đưa vào prompt những thuật ngữ xuất hiện trong đoạn đang dịch.**
  - So khớp bỏ dấu, không phân biệt hoa thường, ưu tiên cụm dài nhất.
  - Lý do: giữ prompt ngắn cho model 4B. Nhồi cả glossary thì model vừa chậm vừa dễ bỏ qua.
- Danh sách không dịch: tên công ty, mã văn bản (`CTA-QC-003`), tên sản phẩm.
- Quản trị theo quy trình:
  - Người dùng *đề xuất* thuật ngữ ngay từ màn hình duyệt.
  - Phòng ban sở hữu duyệt thuật ngữ.
  - Admin xem toàn bộ.

**Bộ kiểm tra trên từng đoạn:**
- Số thẻ giữ chỗ đầu vào bằng đầu ra, đúng thứ tự lồng nhau. Mục tiêu 100%, vì sai ở đây là hỏng file.
- Con số, ngày, số hiệu văn bản, email, URL ở bản dịch giống bản gốc (so bằng regex, sau khi chuẩn hoá dấu thập phân).
- Thuật ngữ đã duyệt: nếu `term_vi` có trong nguồn thì `term_en` phải có trong đích.
- Độ dài bản dịch so với gốc nằm trong ngưỡng. Lệch quá thường là dịch thiếu hoặc model tự thêm.

**API (job):**
- `POST /api/translate/jobs` (multipart: file, `direction`, `domain?`) → 202.
- `GET /api/translate/jobs/{id}` (tiến độ và các đoạn).
- `PUT /api/translate/jobs/{id}/segments/{n}` (người sửa).
- `GET /api/translate/jobs/{id}/file` (docx đã dịch).
- `/api/glossary` CRUD.

**Đo chất lượng:**
- 30 đoạn mẫu lấy từ `data/knowledge`, có bản dịch chuẩn do người làm.
- Chỉ số:
  - chrF qua `sacrebleu`, rẻ và không cần GPU.
  - Tỉ lệ tuân thủ glossary.
  - Tỉ lệ giữ thẻ đúng.
  - Thời gian dịch mỗi trang.
- So sánh local 4B với model lớn qua Gateway trên tài liệu không Mật. Đây là số liệu để giải thích chọn model nào cho việc gì.

**Rủi ro:**
- Model 4B dịch câu dài, câu pháp lý kém → chia đoạn ngắn và cho người duyệt từng đoạn; tài liệu không Mật cho phép chọn model lớn.
- Docx phức tạp (track changes, textbox, công thức) → bản đầu từ chối và báo rõ, không dịch hỏng.

## 4. Tool 6: Trích xuất dữ liệu hoá đơn, hợp đồng

**Đã có, không làm lại:**
- Pipeline `app/ocr/extract.py`: OCR → LLM chép JSON theo schema → chuẩn hoá → đối chiếu từng con số với văn bản OCR → kiểm tra quy định.
- Registry schema ở `app/ocr/schemas/`, đã có `cong_tac_phi`.
- Endpoint `GET /api/ocr/schemas` và `POST /api/ocr/extract`.
- Giao diện `features/ocr/components/ExtractPanel.tsx`.

**Việc cần làm** gồm thêm schema, màn hình duyệt và sửa, lưu kết quả và xuất Excel.

### 4.1 Schema `hoa_don_gtgt`
- Các trường:
  - Thông tin chung: mẫu số, ký hiệu, số hoá đơn, ngày lập.
  - Bên bán và bên mua: tên, MST, địa chỉ.
  - Dòng hàng: tên, ĐVT, SL, đơn giá, thành tiền, thuế suất.
  - Tổng: cộng tiền hàng, tiền thuế, tổng thanh toán, số tiền bằng chữ.
- Kiểm tra tất định:
  - MST đúng độ dài (10 hoặc 13 số) và đúng chữ số kiểm tra.
  - SL × đơn giá = thành tiền, có dung sai làm tròn.
  - Tổng các dòng = cộng tiền hàng.
  - Tiền thuế khớp thuế suất. Tổng thanh toán = cộng tiền hàng + tiền thuế.
  - **Số tiền bằng chữ khớp số tiền bằng số.** Viết hàm đọc số tiếng Việt; hàm này có unit test riêng.
  - Mỗi con số đều phải xuất hiện trong văn bản OCR. Phần này đã có sẵn.
- **Kiến thức thực tế:** hoá đơn điện tử ở Việt Nam có **file XML gốc**.
  - Nếu người dùng có XML thì đọc thẳng XML: chính xác 100% và không cần OCR hay LLM.
  - OCR chỉ dành cho bản in, bản scan, ảnh chụp.
  - Thiết kế nhánh này ngay từ đầu. Đây là câu trả lời hay khi phỏng vấn: "không phải bài nào cũng cần AI".

### 4.2 Schema `hop_dong`
- Các trường:
  - Thông tin chung: số hợp đồng, ngày ký.
  - Các bên: tên, MST, người đại diện, chức vụ.
  - Giá trị và tiền tệ, thời hạn và ngày hết hạn.
  - Các đợt thanh toán: %, số tiền, mốc.
  - Phạt vi phạm, bảo hành, luật áp dụng và nơi giải quyết tranh chấp.
  - `dieu_khoan_can_luu_y[]`: các điều khoản bất thường, ví dụ phạt vượt mức thông thường hoặc tự động gia hạn.
- **Hợp đồng dài, không nhồi cả văn bản vào prompt:**
  1. `docio.structure` tách hợp đồng theo Điều.
  2. Mỗi nhóm trường (thanh toán, phạt, thời hạn) chỉ lấy những Điều liên quan. Tìm bằng tiêu đề Điều cộng embedding: đây là RAG trong phạm vi một tài liệu.
  3. **Mỗi trường trả kèm nguồn** (`trang`, `dieu`, câu trích) để giao diện bấm vào xem tận nơi.
- Kiểm tra:
  - Tổng % các đợt thanh toán = 100.
  - Ngày hết hạn sau ngày ký.
  - Giá trị bằng số khớp bằng chữ.
  - Các bên có MST hợp lệ.

### 4.3 Duyệt, lưu, xuất
- **Màn hình duyệt:**
  - Form sinh tự động từ JSON schema; các trường có `Finding` được tô màu và hiện lý do.
  - Bên cạnh là ảnh trang gốc. Nếu layout có toạ độ thì tô vùng tương ứng.
  - Người dùng sửa xong thì bấm "Đã kiểm tra".
- **Bảng mới:**
  ```
  extractions(id, ocr_job_id, schema_id, data_ai JSONB, data_reviewed JSONB,
              findings JSONB, status: draft|reviewed, created_by, reviewed_by, reviewed_at)
  ```
  Lưu **cả bản AI lẫn bản người sửa**. Chênh lệch giữa hai bản chính là số đo độ chính xác theo từng trường, có liên tục từ dữ liệu thật mà không phải gán nhãn riêng.
- **Xuất Excel** bằng openpyxl:
  - Sheet "Tổng hợp": mỗi tài liệu một dòng.
  - Sheet "Dòng hàng": mỗi dòng có khoá về tài liệu.
  - Cột trạng thái `reviewed` hoặc `needs_review`.
  - Hỗ trợ chọn nhiều file một lúc (batch qua job).

**API:**
- `POST /api/ocr/extract` có sẵn, thêm `save=true` để lưu bản nháp.
- `GET/PUT /api/extractions/{id}`.
- `POST /api/extractions/{id}:review`.
- `POST /api/extractions:export` `{ids}` → xlsx.

**Đo chất lượng:**
- 20 hoá đơn và 5 hợp đồng **giả lập**, với MST giả nhưng hợp lệ về định dạng. Không dùng chứng từ thật.
- Chỉ số:
  - Độ chính xác theo từng trường.
  - Tỉ lệ `needs_review` bắt đúng chỗ sai (recall của bộ kiểm tra).
  - Thời gian mỗi trang.

## 5. Tool 7: So sánh hai phiên bản văn bản

> **Đã làm** (2026-11-25): xem [docs/12](12-so-sanh-phien-ban.md). Mục dưới giữ nguyên là kế hoạch ban đầu; docs/12 ghi rõ chỗ khác (mức độ do code tính, ghép Điều không dùng embedding, chưa có đầu vào upload).

**Dữ liệu thử có sẵn:** `CTA-QC-002` (2024) → `CTA-QC-003` (2026). Có `thay_the: CTA-QC-002`, `hieu_luc_tu`, `phien_ban`, và cột `supersedes` / `effective_from` / `effective_to` trong bảng `documents`.

**Nguyên tắc chính: code tìm thay đổi, LLM chỉ giải thích.** Để LLM tự so hai văn bản thì nó sẽ bỏ sót hoặc bịa thay đổi. Phần tìm thay đổi là tất định, nên đo được gần 100%.

**Luồng:**
1. **Đầu vào:**
   - (a) Chọn văn bản trong kho. Hệ thống tự gợi ý cặp theo chuỗi `supersedes`.
   - (b) Upload hai file.
   - (c) Hỏi theo thời gian: "quy chế X khác nhau thế nào giữa ngày A và ngày B". Hệ thống dùng `effective_from/to` để tìm bản hiệu lực ở mỗi ngày.
2. **Kiểm quyền:** người dùng phải xem được *cả hai* bản (`rag/acl.py`). Nếu thiếu quyền một bản thì từ chối, không lộ ra là bản đó tồn tại.
3. **Tách cấu trúc:** `docio.structure` chia thành Chương / Điều / Khoản.
4. **Ghép cặp các Điều:**
   - Trước hết ghép theo số Điều và tiêu đề.
   - Sau đó ghép theo độ tương đồng embedding, để bắt Điều bị đánh số lại hoặc chuyển chỗ.
   - Kết quả là mỗi Điều được phân loại: `them | bo | sua | di_chuyen | giu_nguyen`.
5. **Diff mức từ** bằng `difflib` cho các cặp `sua`. Bỏ qua thay đổi chỉ về chính tả, khoảng trắng, định dạng (chuẩn hoá trước khi so).
6. **LLM giải thích từng thay đổi**, trả JSON:
   ```
   {tom_tat, muc_do: cao|trung_binh|thap, doi_tuong_anh_huong[], vi_sao_quan_trong}
   ```
   - Kiểm tra: mọi con số trong `tom_tat` phải có trong diff. Đây là cơ chế đối chiếu giống `extract.py`.
7. **Đầu ra:**
   - Bảng so sánh, sắp theo mức độ.
   - Xem hai bản cạnh nhau, có tô màu chỗ khác.
   - Xuất docx "Bảng so sánh sửa đổi". Phòng pháp chế, HCNS thường phải làm bảng này bằng tay.

**Tích hợp agent.** Thêm tool `compare_versions(doc_id, from_date?, to_date?)` vào `agent/tools.py` và `knowledge_mcp.py`. Khi đó trong LibreChat có thể hỏi "chế độ phép năm 2026 khác 2024 chỗ nào" và nhận câu trả lời có trích Điều. Tool này bổ sung cho `ask_knowledge` hiện chỉ trả lời theo một mốc `as_of`.

**API:**
- `POST /api/compare` `{left: {docId}|{upload}, right: ..., }` hoặc `{docId, fromDate, toDate}`.
- `GET /api/compare/{id}/export.docx`.

**Đo chất lượng:**
- Cặp thật QC-002/QC-003: người lập danh sách thay đổi chuẩn một lần.
- Thêm bản biến thể **tự tạo** từ QC-003, cài sẵn 10 thay đổi đã biết: sửa số ngày, xoá Khoản, thêm Điều, đổi thứ tự.
- Chỉ số:
  - Precision và recall của phần tìm thay đổi. Mục tiêu gần 100%, vì phần này tất định.
  - Điểm người chấm cho `muc_do` và lời giải thích.

## 6. Thứ tự làm và lý do

| Thứ tự | Tool | Lý do |
|---|---|---|
| 1 | **6. Trích xuất** | Đã có 60% nền. Doanh nghiệp hỏi nhiều nhất. Bảng `extractions` cho số đo chính xác ngay |
| 2 | **7. So sánh** | Dữ liệu có sẵn, phần lớn là code tất định. Thêm được một agent tool mới cho LibreChat/MCP |
| 3 | `docio` + ADR-007 | Nền chung cho 3 và 5. Làm sau 7 vì 7 đã cần phần `structure.py` |
| 4 | **3. Soạn văn bản** | Dùng `docio.write`, thư viện prompt và RAG `as_of` có sẵn. Chế độ "kiểm tra" làm trước vì không cần LLM |
| 5 | **5. Dịch** | Nặng nhất: giữ định dạng, glossary có quy trình duyệt, job dài. Cần `docio` chạy ổn trước |

Mỗi tool chia nhỏ theo nhịp của docs/08. Mỗi bước xong thì dừng lại cho người dùng xem:
1. Service và bộ kiểm tra, viết test thuần, chưa cần HTTP.
2. Router và test API.
3. Giao diện chạy với `mock.ts`.
4. Nối giao diện vào API thật.
5. Chạy bộ đo chất lượng và ghi kết quả vào nhật ký (docs/05).

## 7. Điểm để kể khi phỏng vấn

- **LLM sinh, code kiểm, người duyệt.** Cùng một khuôn dùng cho 4 bài toán khác nhau. Ranh giới là: phần nào xác định được bằng quy tắc thì không giao cho LLM.
- **Biết khi nào không cần AI:** XML hoá đơn điện tử, kiểm tra thể thức, tìm chỗ khác nhau giữa hai phiên bản.
- **Đưa vào ngữ cảnh đúng phần cần thiết:** glossary theo đoạn, Điều liên quan của hợp đồng. Đây là cách làm việc được với model nhỏ chạy on-prem.
- **Chất lượng đo được:** có bộ đo riêng cho từng tool. Riêng tool 6 còn có dữ liệu thật về độ chính xác từ bản người sửa.
- **Quản trị:**
  - Tài liệu Mật chỉ chạy model local.
  - Kiểm quyền cả hai bản khi so sánh.
  - Có audit trail.
  - AI không cấp số văn bản, không "duyệt".
