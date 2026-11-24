---
title: LLM, Prompt & RAG
description: Cách LLM hoạt động, token, tham số sinh, prompt engineering, embedding, vector DB, chunking, rerank, đánh giá RAG và fine-tuning.
group: AI
---

### [CB] LLM (Large Language Model) hoạt động thế nào ở mức khái niệm?

LLM là mạng neural **Transformer** được huấn luyện trên lượng văn bản khổng lồ để **dự đoán token tiếp theo**. Khi sinh văn bản, model lặp lại: tính phân phối xác suất cho token kế tiếp → chọn một token → nối vào đầu vào → tiếp tục.

Các giai đoạn: **pre-training** (học ngôn ngữ và kiến thức từ dữ liệu lớn) → **post-training** (instruction tuning, RLHF/RLAIF) để biết làm theo chỉ dẫn, hội thoại, từ chối yêu cầu có hại. Cơ chế **self-attention** cho phép mỗi token "nhìn" tới mọi token khác trong ngữ cảnh.

### [CB] Token là gì? Vì sao cần quan tâm tới số token?

Token là đơn vị văn bản model xử lý (một phần từ, một từ, dấu câu). Tiếng Anh trung bình khoảng 4 ký tự mỗi token; **tiếng Việt thường tốn nhiều token hơn** cho cùng nội dung.

Số token quyết định:
- **Chi phí** (tính theo token vào và token ra, token ra thường đắt hơn).
- **Độ trễ** (token ra được sinh tuần tự).
- **Giới hạn context window** (tổng token đầu vào + đầu ra mà model xử lý được một lần).

### [CB] Các tham số sinh văn bản: temperature, top_p, max_tokens có ý nghĩa gì?

- **temperature**: độ "ngẫu nhiên". Thấp (0–0.3) → ổn định, ít sáng tạo, hợp trích xuất dữ liệu, phân loại; cao hơn → đa dạng, hợp viết sáng tạo, brainstorm.
- **top_p** (nucleus sampling): chỉ chọn trong nhóm token có tổng xác suất đạt p. Thường chỉ chỉnh một trong hai (temperature hoặc top_p).
- **max_tokens**: giới hạn độ dài đầu ra (chạm giới hạn thì câu trả lời bị cắt giữa chừng).
- **stop sequences**: chuỗi khiến model dừng sinh.

Lưu ý: temperature = 0 vẫn không đảm bảo kết quả hoàn toàn giống nhau giữa các lần gọi; một số model có extended thinking giới hạn việc chỉnh các tham số này.

### [CB] Hallucination là gì? Giảm thiểu thế nào?

Model sinh ra thông tin **nghe hợp lý nhưng sai** hoặc bịa đặt (trích dẫn không tồn tại, số liệu sai), vì nó tối ưu cho văn bản hợp lý chứ không kiểm chứng sự thật.

Giảm thiểu:
- **RAG**: cung cấp tài liệu nguồn, yêu cầu chỉ trả lời dựa trên tài liệu, **bắt buộc trích dẫn**.
- Cho phép model nói "không biết" một cách tường minh trong prompt.
- Yêu cầu trích nguyên văn đoạn liên quan trước khi trả lời.
- Dùng tool cho tính toán và tra cứu dữ liệu chính xác (máy tính, truy vấn DB).
- Kiểm chứng đầu ra (so khớp trích dẫn với nguồn, LLM-as-judge kiểm tra tính bám nguồn).

### [CB] System prompt, user prompt và assistant message khác nhau thế nào?

- **System prompt**: chỉ dẫn nền cho toàn hội thoại — vai trò, phạm vi, quy tắc, định dạng đầu ra, kiến thức nền. Ổn định giữa các lượt → hợp để cache.
- **User message**: yêu cầu/đầu vào của người dùng (kèm dữ liệu, tài liệu).
- **Assistant message**: câu trả lời trước đó của model; cũng có thể **điền sẵn một phần** để định hướng định dạng (prefill) với một số API.

API thường là **stateless**: mỗi lần gọi phải gửi lại toàn bộ lịch sử cần thiết.

### [TB] Các kỹ thuật prompt engineering hiệu quả?

- **Rõ ràng và cụ thể**: nêu mục tiêu, đối tượng, định dạng, độ dài, tiêu chí thành công; giải thích **lý do** của yêu cầu.
- **Cung cấp ngữ cảnh** đầy đủ như giao việc cho một đồng nghiệp mới.
- **Few-shot**: vài ví dụ đầu vào → đầu ra mẫu, đa dạng, bao phủ trường hợp biên.
- **Cấu trúc bằng thẻ XML/Markdown** để tách chỉ dẫn, tài liệu, ví dụ (`<document>`, `<instructions>`).
- **Cho model suy nghĩ** trước khi trả lời (chain of thought hoặc extended thinking) với việc cần suy luận.
- **Chia nhỏ** việc phức tạp thành chuỗi prompt.
- Tài liệu dài đặt **trước**, câu hỏi đặt **sau** cùng.
- Lặp lại: đo bằng bộ eval, không đánh giá bằng cảm tính qua vài ví dụ.

### [TB] Chain-of-Thought là gì? Khi nào không cần?

Yêu cầu model **trình bày các bước suy luận** trước khi đưa ra kết luận → cải thiện rõ rệt với bài toán nhiều bước (toán, logic, phân tích, lập kế hoạch). Các model hiện đại có **extended/adaptive thinking**: suy luận nội bộ với ngân sách token có thể cấu hình.

Không cần (hoặc lãng phí) khi: việc đơn giản (phân loại, trích xuất, viết lại), cần độ trễ thấp. Nhớ rằng suy luận tốn token ra → tốn tiền và thời gian. Khi cần đầu ra máy đọc, tách phần suy luận và phần kết quả (ví dụ `<thinking>` và `<answer>`).

### [CB] RAG (Retrieval-Augmented Generation) là gì? Vì sao cần RAG?

RAG = **truy xuất** tài liệu liên quan từ kho tri thức rồi **đưa vào prompt** để model trả lời dựa trên đó.

Giải quyết:
- Model không biết dữ liệu **nội bộ/riêng tư** và dữ liệu **mới** sau thời điểm huấn luyện.
- Giảm bịa đặt, có **trích dẫn nguồn** để kiểm chứng.
- Cập nhật tri thức chỉ cần cập nhật kho tài liệu, không cần huấn luyện lại.
- Kiểm soát quyền: chỉ truy xuất tài liệu người dùng được phép xem.

### [CB] Pipeline RAG cơ bản gồm những bước nào?

**Giai đoạn nạp dữ liệu (ingestion/indexing)**:
1. Thu thập và trích xuất văn bản (PDF, Word, HTML; OCR với tài liệu scan).
2. Làm sạch, **chia nhỏ (chunking)**, gắn metadata (nguồn, phòng ban, mức mật, ngày).
3. Tính **embedding** cho mỗi chunk, lưu vào **vector database** (kèm chỉ mục từ khóa nếu dùng hybrid).

**Giai đoạn truy vấn**:
4. Biến đổi câu hỏi (viết lại, mở rộng) nếu cần, tính embedding câu hỏi.
5. Tìm top-k chunk tương tự (+ lọc metadata theo quyền) → **rerank**.
6. Đưa các chunk vào prompt cùng câu hỏi; model sinh câu trả lời có trích dẫn.

### [TB] Embedding là gì? Đo độ tương đồng thế nào?

Embedding là **vector số** (vài trăm tới vài nghìn chiều) biểu diễn ngữ nghĩa của văn bản: các đoạn có ý nghĩa gần nhau thì vector gần nhau, kể cả khi không trùng từ ("nghỉ phép" ~ "xin nghỉ").

Độ tương đồng: **cosine similarity** (phổ biến nhất), dot product (bằng cosine nếu vector đã chuẩn hóa), khoảng cách Euclid.

Chọn model embedding: hỗ trợ tốt **tiếng Việt** (đa ngôn ngữ như bge-m3, multilingual-e5, hoặc model thương mại), số chiều (ảnh hưởng dung lượng/tốc độ), độ dài tối đa đầu vào. Phải dùng **cùng một model** cho tài liệu và câu hỏi; đổi model thì phải tính lại embedding toàn bộ kho.

### [TB] Vector database là gì? Các lựa chọn phổ biến?

CSDL tối ưu cho tìm kiếm **láng giềng gần nhất xấp xỉ** (ANN) trên hàng triệu vector, dùng chỉ mục như **HNSW** (đồ thị nhiều tầng, nhanh, tốn RAM) hoặc IVF (phân cụm). ANN đánh đổi một chút độ chính xác lấy tốc độ.

Lựa chọn:
- **pgvector** (PostgreSQL): tận dụng DB sẵn có, giao dịch, JOIN và lọc metadata bằng SQL — rất hợp khi quy mô vừa phải.
- **Qdrant, Weaviate, Milvus**: chuyên dụng, lọc metadata mạnh, mở rộng tốt.
- **Elasticsearch/OpenSearch, Azure AI Search**: kết hợp tìm kiếm từ khóa + vector (hybrid).
- SQL Server 2025 cũng có kiểu dữ liệu vector.

Tiêu chí: quy mô dữ liệu, nhu cầu lọc theo quyền, hybrid search, vận hành (tự host hay dịch vụ).

### [TB] Chunking: chia tài liệu thế nào cho tốt?

- **Fixed-size** (ví dụ 500–1000 token, overlap 10–20%): đơn giản, nhưng dễ cắt ngang ý.
- **Theo cấu trúc**: tách theo heading, mục, điều khoản, đoạn văn — giữ được ngữ nghĩa trọn vẹn (rất hợp với văn bản quy trình, quy chế).
- **Recursive**: thử tách theo đoạn → câu → từ cho tới khi vừa kích thước.
- **Semantic chunking**: tách khi ngữ nghĩa giữa các câu thay đổi.

Mẹo: thêm **ngữ cảnh** vào mỗi chunk (tiêu đề tài liệu, đường dẫn mục: "Quy chế nhân sự > Điều 5 > Nghỉ phép năm") — kỹ thuật **contextual retrieval**; bảng biểu giữ nguyên khối; lưu vị trí để trích dẫn. Chunk quá nhỏ thiếu ngữ cảnh, quá lớn làm loãng embedding và tốn context. Đánh giá bằng eval truy xuất thay vì đoán.

### [TB] Hybrid search là gì? Vì sao tìm kiếm vector thuần chưa đủ?

Tìm kiếm vector giỏi về **ngữ nghĩa** nhưng kém với **khớp chính xác**: mã sản phẩm, số hiệu văn bản ("Quyết định 123/QĐ"), tên riêng, từ viết tắt.

**Hybrid** = vector search + **keyword search (BM25)**, rồi trộn kết quả, phổ biến bằng **Reciprocal Rank Fusion (RRF)**: cộng điểm theo thứ hạng ở mỗi danh sách, không cần chuẩn hóa điểm số. Thường cải thiện rõ độ chính xác truy xuất, đặc biệt với tài liệu doanh nghiệp nhiều mã số và thuật ngữ.

### [TB] Reranking là gì? Vì sao nên có?

Truy xuất bước đầu (bi-encoder: tính embedding câu hỏi và tài liệu **riêng rẽ**) nhanh nhưng thô. **Reranker** (cross-encoder) đọc **cặp (câu hỏi, chunk) cùng lúc** để chấm mức liên quan chính xác hơn, nhưng chậm hơn.

Quy trình hai giai đoạn: lấy rộng top 50–100 bằng hybrid search → rerank → giữ top 5–10 đưa vào prompt. Lợi ích: câu trả lời đúng hơn, ít chunk nhiễu hơn → tiết kiệm token. Lựa chọn: bge-reranker (tự host), Cohere Rerank, Voyage rerank; hoặc dùng LLM để chấm.

### [TB] Query transformation trong RAG gồm những kỹ thuật nào?

Câu hỏi người dùng thường ngắn, mơ hồ hoặc phụ thuộc hội thoại trước:
- **Query rewriting**: viết lại câu hỏi thành câu đầy đủ, độc lập ("còn bên kế toán thì sao?" → "Quy trình nghỉ phép của phòng kế toán là gì?").
- **Multi-query**: sinh nhiều biến thể câu hỏi, truy xuất cho từng biến thể rồi gộp.
- **Decomposition**: tách câu hỏi phức tạp thành các câu hỏi con.
- **HyDE**: để LLM viết một câu trả lời giả định rồi dùng nó để tìm kiếm (gần với văn phong tài liệu hơn).
- **Trích xuất bộ lọc metadata** từ câu hỏi (năm, phòng ban).

Đánh đổi: thêm lần gọi LLM → thêm độ trễ và chi phí.

### [NC] Đánh giá hệ thống RAG thế nào?

Đánh giá **tách riêng hai phần**:
- **Truy xuất**: recall@k (chunk đúng có nằm trong top-k không), precision, MRR, nDCG. Cần bộ câu hỏi có gắn nhãn chunk/tài liệu đúng.
- **Sinh câu trả lời**:
  - **Faithfulness/groundedness**: câu trả lời có bám đúng tài liệu được cung cấp không (không bịa).
  - **Answer relevance**: có trả lời đúng câu hỏi không.
  - **Context relevance**: ngữ cảnh truy xuất có liên quan không.
  - Độ chính xác so với đáp án chuẩn, trích dẫn đúng nguồn.

Công cụ: RAGAS, DeepEval, promptfoo; LLM-as-judge có rubric. Bộ test nên có cả câu hỏi **không có đáp án trong kho** để kiểm tra model biết từ chối. Theo dõi online qua phản hồi người dùng.

### [NC] Phân quyền trong RAG nên làm thế nào?

- Gắn metadata quyền cho mỗi chunk khi ingest (phòng ban, vai trò, mức mật, danh sách người được xem), đồng bộ khi quyền ở hệ thống nguồn thay đổi.
- **Lọc trước khi truy xuất** (pre-filter trong vector DB) theo quyền của người dùng hiện tại; không lọc sau khi đã lấy top-k (vừa thiếu kết quả vừa rủi ro).
- Danh tính lấy từ token đã xác thực (SSO), không tin vào thông tin model hay client tự khai.
- Tài liệu mật: chỉ xử lý bằng model chạy nội bộ, không gửi ra nhà cung cấp bên ngoài; ghi audit mỗi lần truy cập.
- Cache câu trả lời phải tính tới quyền (không trả kết quả cache của người có quyền cao cho người có quyền thấp).

### [NC] Các dạng RAG nâng cao: Agentic RAG, GraphRAG là gì?

- **Agentic RAG**: thay vì truy xuất một lần cố định, agent **tự quyết định** có cần tìm không, tìm ở nguồn nào (vector store, SQL, API), đánh giá kết quả và tìm lại nếu chưa đủ. Hợp với câu hỏi nhiều bước; đổi lại chậm và tốn hơn.
- **GraphRAG**: trích xuất thực thể và quan hệ thành **đồ thị tri thức**, có thể tóm tắt theo cụm. Tốt cho câu hỏi tổng hợp toàn kho ("các chủ đề chính trong các báo cáo năm nay?") và câu hỏi cần nối nhiều quan hệ, điều mà truy xuất chunk thông thường làm kém. Chi phí xây dựng đồ thị cao.
- **Self-RAG/Corrective RAG**: model tự đánh giá mức liên quan của tài liệu và tính bám nguồn của câu trả lời, sửa lại khi cần.

### [NC] Khi nào dùng RAG, khi nào fine-tuning, khi nào chỉ cần prompt engineering?

- **Prompt engineering** trước tiên: rẻ, nhanh, giải quyết được phần lớn vấn đề về định dạng và hành vi.
- **RAG**: khi vấn đề là **thiếu kiến thức** (dữ liệu riêng, dữ liệu thay đổi thường xuyên, cần trích dẫn, cần phân quyền).
- **Fine-tuning**: khi cần thay đổi **hành vi/phong cách/định dạng** ổn định mà prompt không đạt, dạy một tác vụ hẹp cho model nhỏ để giảm chi phí và độ trễ, hoặc rút ngắn prompt dài. Fine-tuning **không phải** cách tốt để nạp kiến thức thay đổi thường xuyên.

Kỹ thuật fine-tuning hiệu quả tham số: **LoRA/QLoRA** (chỉ huấn luyện ma trận hạng thấp, chạy được trên GPU phổ thông). Thường kết hợp: model đã fine-tune + RAG.

### [NC] Chạy LLM nội bộ (on-premise) cần cân nhắc những gì?

- **Lý do**: dữ liệu mật không được ra ngoài, yêu cầu pháp lý, chi phí khi lưu lượng lớn và ổn định, chạy offline.
- **Phần cứng**: VRAM quyết định kích thước model; **quantization** (4-bit, 8-bit; định dạng GGUF, AWQ) giảm bộ nhớ đổi lại giảm nhẹ chất lượng. Ước lượng: model 7–8B ở 4-bit cần khoảng 5–6 GB VRAM chưa kể KV cache cho context.
- **Phần mềm phục vụ**: Ollama, llama.cpp, LocalAI (đơn giản, máy đơn); **vLLM**, TGI, SGLang (throughput cao nhờ continuous batching, PagedAttention) cho production.
- **Đánh đổi**: model mở nhỏ thường kém model thương mại lớn ở suy luận phức tạp và tool calling → dùng định tuyến lai (dữ liệu mật → model nội bộ; còn lại → model mạnh qua API).
- Vận hành: giám sát GPU, giới hạn đồng thời, cập nhật model, đánh giá lại bằng bộ eval khi đổi model.

### [NC] KV cache và prompt caching là gì?

- **KV cache** (bên trong model): khi sinh token, các vector Key/Value của token trước được lưu lại để không phải tính lại → sinh nhanh hơn; đổi lại tốn bộ nhớ GPU tăng theo độ dài context và số request đồng thời.
- **Prompt caching** (tính năng của API): lưu trạng thái đã xử lý của **phần đầu prompt giống nhau** giữa các lần gọi (system prompt, định nghĩa tool, tài liệu dài). Lần gọi sau trúng cache sẽ rẻ hơn nhiều và token đầu tiên ra nhanh hơn.

Để tận dụng: đặt nội dung **ổn định ở đầu**, nội dung thay đổi ở cuối; không chèn dữ liệu thay đổi (thời gian hiện tại, id ngẫu nhiên) vào đầu prompt.

### [NC] Streaming phản hồi LLM hoạt động thế nào? Lưu ý khi triển khai?

API trả về từng phần token qua **Server-Sent Events** (SSE) thay vì chờ toàn bộ câu trả lời → người dùng thấy chữ xuất hiện ngay, cảm nhận độ trễ thấp hơn nhiều (đo bằng **TTFT** — time to first token).

Lưu ý triển khai:
- Proxy/gateway/CDN phải hỗ trợ và **không buffer** response (tắt buffering ở Nginx, một số tunnel không hỗ trợ SSE tốt).
- Tool call cũng được stream từng phần (tham số JSON đến từng mảnh) → phải gộp đủ rồi mới parse.
- Xử lý ngắt kết nối giữa chừng, hủy request phía server khi client rời đi để không tốn token.
- Kiểm tra nội dung (guardrail đầu ra) khó hơn khi đã gửi dần cho người dùng.
- Ghi nhận token usage ở event cuối để tính chi phí.

### [NC] Làm sao đưa tài liệu scan, bảng biểu, hình ảnh vào hệ thống RAG?

- **OCR** cho tài liệu scan: Tesseract, PaddleOCR (miễn phí; cần kiểm tra chất lượng với tiếng Việt có dấu), dịch vụ đám mây (Azure Document Intelligence, Google Document AI), hoặc model thị giác-ngôn ngữ (VLM) đọc trực tiếp ảnh trang.
- **Phân tích bố cục** (layout): nhận diện tiêu đề, đoạn, bảng, đầu trang/chân trang để chunk đúng cấu trúc (Docling, Unstructured, Marker).
- **Bảng**: chuyển thành Markdown/HTML giữ nguyên hàng-cột, chunk nguyên bảng, kèm tiêu đề bảng.
- **Hình ảnh/biểu đồ**: dùng VLM sinh mô tả văn bản để index, lưu liên kết tới ảnh gốc.
- Đánh giá chất lượng trích xuất trên mẫu thật trước khi nạp hàng loạt; giữ số trang để trích dẫn.
- Chú ý **prompt injection** ẩn trong tài liệu đưa vào (chữ trắng, chữ cực nhỏ).

### [TB] Context window lớn (hàng trăm nghìn token) có làm RAG trở nên thừa không?

Không hẳn. Context lớn cho phép đưa nguyên tài liệu dài vào khi kho **nhỏ** (vài tài liệu) — lúc đó không cần RAG phức tạp. Nhưng với kho lớn, RAG vẫn cần vì:
- **Chi phí và độ trễ** tăng theo số token mỗi lần hỏi.
- Chất lượng giảm khi context quá dài và nhiễu (model dễ bỏ sót thông tin nằm giữa).
- Kho doanh nghiệp vượt xa mọi context window, và cần **lọc theo quyền**.
- Cần trích dẫn chính xác nguồn.

Thực tế kết hợp: truy xuất chính xác rồi đưa vào các đoạn dài hơn (cả mục, cả tài liệu nhỏ) nhờ context lớn; dùng prompt caching cho tài liệu dùng lại nhiều.

### [TB] Cập nhật và đồng bộ kho tri thức RAG khi tài liệu thay đổi thế nào?

- Mỗi tài liệu có định danh và **hash nội dung**/phiên bản; chỉ ingest lại tài liệu thay đổi (incremental), xóa các chunk cũ của tài liệu đó trước khi thêm chunk mới.
- Xóa tài liệu ở nguồn → xóa chunk trong vector store (tránh trả lời theo quy định đã hết hiệu lực).
- Metadata hiệu lực (ngày ban hành, ngày hết hiệu lực, phiên bản) để ưu tiên tài liệu mới nhất.
- Đồng bộ quyền khi quyền ở hệ thống nguồn thay đổi.
- Đổi model embedding hoặc chiến lược chunking → index lại toàn bộ vào chỉ mục mới rồi chuyển đổi (blue-green index), chạy lại eval trước khi chuyển.
- Ghi log ingest để biết tài liệu nào lỗi trích xuất.

### [CB] Prompt engineering và context engineering khác nhau thế nào?

- **Prompt engineering**: viết chỉ dẫn tốt cho một lần gọi model — câu chữ, cấu trúc, ví dụ, định dạng đầu ra.
- **Context engineering**: thiết kế **toàn bộ thông tin** model nhận được ở mỗi bước trong một hệ thống nhiều lượt: system prompt, định nghĩa tool, tài liệu truy xuất, lịch sử hội thoại, kết quả tool, bộ nhớ — chọn đưa vào gì, bỏ gì, tóm tắt thế nào, theo thứ tự nào.

Với agent chạy nhiều bước, context engineering quan trọng hơn: context là tài nguyên có hạn, thông tin đúng lúc đúng chỗ quyết định chất lượng nhiều hơn một câu chữ khéo léo.
