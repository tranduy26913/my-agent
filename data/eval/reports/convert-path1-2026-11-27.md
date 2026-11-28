# Điểm mốc đường 1: PDF có lớp chữ → docx (read_pdf + ghi mỗi khối một đoạn)

Ngày đo: 2026-11-27. Tạo bởi `python -m app.ocr.eval_convert`.

| Văn bản | Mức | Trang | Giây | Engine | CER | CER bỏ dấu | F1 từ | Đoạn / dòng gt / khối gt | Khổ giấy | Lề mm (T/D/Tr/P) | Căn lề | Bảng / khung chữ | Đầu 2 cột | Đậm R/P | Font đúng |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 02-cv | pdf | 8 | 0 | docio | 0.032 | 0.032 | 1.000 | 154 / 285 / 154 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 03-cv | pdf | 2 | 0 | docio | 0.117 | 0.116 | 1.000 | 35 / 86 / 35 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 04-cv | pdf | 16 | 0 | docio | 0.065 | 0.064 | 1.000 | 157 / 546 / 157 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 06-tb | pdf | 5 | 0 | docio | 0.034 | 0.034 | 1.000 | 57 / 201 / 57 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 07-tb | pdf | 3 | 0 | docio | 0.038 | 0.038 | 0.883 | 37 / 92 / 37 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 97%/98% | 0% (timesnewroman) |
| 08-tb | pdf | 5 | 0 | docio | 0.006 | 0.006 | 1.000 | 54 / 208 / 54 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 09-tb | pdf | 5 | 0 | docio | 0.010 | 0.010 | 1.000 | 53 / 209 / 53 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 15-tt | pdf | 6 | 0 | docio | 0.011 | 0.011 | 1.000 | 100 / 226 / 100 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 18-qd | pdf | 16 | 0 | docio | 0.251 | 0.245 | 1.000 | 358 / 1070 / 359 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | – | 100%/100% | 0% (timesnewroman) |
| 19-qd | pdf | 5 | 0 | docio | 0.052 | 0.051 | 1.000 | 82 / 165 / 82 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 20-qd | pdf | 2 | 0 | docio | 0.120 | 0.119 | 1.000 | 27 / 84 / 27 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 21-qd | pdf | 5 | 0 | docio | 0.039 | 0.039 | 1.000 | 77 / 209 / 77 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |
| 22-qd | pdf | 47 | 0 | docio | 0.048 | 0.048 | 0.995 | 652 / 3173 / 652 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 92%/96% | 0% (timesnewroman) |
| 23-qd | pdf | 18 | 0 | docio | 0.004 | 0.004 | 1.000 | 287 / 696 / 287 | sai 612x792 | 25/25/32/32 | 0% | 0 / 0 | ❌ | 100%/100% | 0% (timesnewroman) |

## Tổng theo mức

| Mức | Số văn bản | CER trung bình | CER bỏ dấu | F1 từ | Đậm recall | Font đúng | Khổ đúng | Đầu 2 cột thành bảng | Thành phần NĐ30 tách riêng |
|---|---|---|---|---|---|---|---|---|---|
| pdf | 14 | 0.059 | 0.058 | 0.991 | 99% | 0% | 0/14 | 0/13 | 55/59 |

## Thành phần NĐ30: có nằm trong đoạn riêng không

| Văn bản | Mức | quoc_hieu | tieu_ngu | so_ky_hieu | ngay_thang | noi_nhan |
|---|---|---|---|---|---|---|
| 02-cv | pdf | ✅ | ✅ | ✅ | ✅ | ✅ |
| 03-cv | pdf | ✅ | ✅ | ✅ | ✅ | ✅ |
| 04-cv | pdf | ✅ | ✅ | ✅ | ✅ | ✅ |
| 06-tb | pdf | ✅ | ✅ | ❌ | ✅ | ✅ |
| 07-tb | pdf | ✅ | ✅ | ✅ | – | – |
| 08-tb | pdf | ✅ | ❌ | ❌ | ❌ | ✅ |
| 09-tb | pdf | ✅ | ✅ | ✅ | – | ✅ |
| 15-tt | pdf | ✅ | ✅ | ✅ | – | ✅ |
| 18-qd | pdf | – | – | – | ✅ | – |
| 19-qd | pdf | ✅ | ✅ | ✅ | ✅ | ✅ |
| 20-qd | pdf | ✅ | ✅ | ✅ | ✅ | ✅ |
| 21-qd | pdf | ✅ | ✅ | ✅ | ✅ | ✅ |
| 22-qd | pdf | ✅ | – | ✅ | ✅ | – |
| 23-qd | pdf | ✅ | ✅ | ✅ | – | ✅ |

`–`: đáp án của các trang đã đo không có thành phần này.
