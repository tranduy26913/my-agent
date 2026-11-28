# E1 đường 1: PDF có lớp chữ → docx bằng pdf2docx

Ngày đo: 2026-11-27. Tạo bởi `python -m app.ocr.eval_convert`.

| Văn bản | Mức | Trang | Giây | Engine | CER | CER bỏ dấu | F1 từ | Đoạn / dòng gt / khối gt | Khổ giấy | Lề mm (T/D/Tr/P) | Căn lề | Bảng / khung chữ | Đầu 2 cột | Đậm R/P | Font đúng |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 02-cv | pdf | 8 | 2 | pdf2docx | 0.030 | 0.030 | 0.998 | 113 / 285 / 154 | đúng | 10/3/25/15 | 100% | 2 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |
| 03-cv | pdf | 2 | 0 | pdf2docx | 0.097 | 0.096 | 0.994 | 28 / 86 / 35 | đúng | 1/9/25/18 | 100% | 1 / 0 | ❌ | 99%/97% | 100% (timesnewroman) |
| 04-cv | pdf | 16 | 2 | pdf2docx | 0.019 | 0.019 | 0.999 | 197 / 546 / 157 | sai 595x842 | 1/10/25/18 | 100% | 14 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |
| 06-tb | pdf | 5 | 1 | pdf2docx | 0.025 | 0.025 | 1.000 | 54 / 201 / 57 | đúng | 1/9/25/17 | 100% | 0 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |
| 07-tb | pdf | 3 | 0 | pdf2docx | 0.096 | 0.096 | 0.641 | 34 / 92 / 37 | đúng | 8/14/25/12 | 100% | 0 / 0 | ❌ | 97%/98% | 84% (timesnewroman) |
| 08-tb | pdf | 5 | 1 | pdf2docx | 0.005 | 0.005 | 1.000 | 68 / 208 / 54 | đúng | 10/13/25/17 | 100% | 1 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |
| 09-tb | pdf | 5 | 9 | pdf2docx | 0.013 | 0.013 | 0.997 | 70 / 209 / 53 | đúng | 10/11/25/18 | 100% | 1 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |
| 15-tt | pdf | 6 | 1 | pdf2docx | 0.006 | 0.006 | 0.998 | 79 / 226 / 100 | đúng | 10/14/25/18 | 100% | 0 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |
| 18-qd | pdf | 16 | 4 | pdf2docx | 0.004 | 0.004 | 0.998 | 528 / 1070 / 359 | đúng | 2/10/9/13 | 100% | 34 / 0 | – | 100%/100% | 100% (timesnewroman) |
| 19-qd | pdf | 5 | 1 | pdf2docx | 0.051 | 0.050 | 0.997 | 74 / 165 / 82 | đúng | 1/11/25/12 | 100% | 1 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |
| 20-qd | pdf | 2 | 0 | pdf2docx | 0.118 | 0.116 | 0.996 | 34 / 84 / 27 | đúng | 1/10/20/6 | 100% | 3 / 0 | ✅ | 100%/100% | 100% (timesnewroman) |
| 21-qd | pdf | 5 | 1 | pdf2docx | 0.041 | 0.041 | 0.998 | 74 / 209 / 77 | đúng | 1/10/25/13 | 100% | 2 / 0 | ❌ | 99%/98% | 100% (timesnewroman) |
| 22-qd | pdf | 47 | 14 | pdf2docx | 0.023 | 0.023 | 0.989 | 1838 / 3173 / 652 | đúng | 1/11/25/3 | 100% | 54 / 0 | ✅ | 92%/96% | 100% (timesnewroman) |
| 23-qd | pdf | 18 | 3 | pdf2docx | 0.003 | 0.003 | 0.999 | 281 / 696 / 287 | đúng | 10/13/25/18 | 100% | 1 / 0 | ❌ | 100%/100% | 100% (timesnewroman) |

## Tổng theo mức

| Mức | Số văn bản | CER trung bình | CER bỏ dấu | F1 từ | Đậm recall | Font đúng | Khổ đúng | Đầu 2 cột thành bảng | Thành phần NĐ30 tách riêng |
|---|---|---|---|---|---|---|---|---|---|
| pdf | 14 | 0.038 | 0.038 | 0.972 | 99% | 99% | 13/14 | 2/13 | 36/59 |

## Thành phần NĐ30: có nằm trong đoạn riêng không

| Văn bản | Mức | quoc_hieu | tieu_ngu | so_ky_hieu | ngay_thang | noi_nhan |
|---|---|---|---|---|---|---|
| 02-cv | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 03-cv | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 04-cv | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 06-tb | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 07-tb | pdf | ❌ | ❌ | ✅ | – | – |
| 08-tb | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 09-tb | pdf | ❌ | ❌ | ✅ | – | ✅ |
| 15-tt | pdf | ✅ | ❌ | ✅ | – | ✅ |
| 18-qd | pdf | – | – | – | ✅ | – |
| 19-qd | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 20-qd | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 21-qd | pdf | ❌ | ❌ | ✅ | ✅ | ✅ |
| 22-qd | pdf | ✅ | – | ✅ | ✅ | – |
| 23-qd | pdf | ❌ | ❌ | ✅ | – | ✅ |

`–`: đáp án của các trang đã đo không có thành phần này.
