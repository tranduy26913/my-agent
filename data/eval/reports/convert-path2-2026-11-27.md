# Điểm mốc đường 2: scan giả → OCR hiện có → docx (1 trang đầu mỗi văn bản)

Ngày đo: 2026-11-27. Tạo bởi `python -m app.ocr.eval_convert`.

| Văn bản | Mức | Trang | Giây | Engine | CER | CER bỏ dấu | F1 từ | Đoạn / dòng gt / khối gt | Khổ giấy | Căn lề | Đậm R/P | Font đúng |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 02-cv | sach | 1 | 35 | paddleocr_vl | 0.167 | 0.165 | 0.980 | 28 / 40 / 23 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 02-cv | vua | 1 | 35 | paddleocr_vl | 0.208 | 0.203 | 0.956 | 26 / 40 / 23 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 02-cv | xau | 1 | 31 | paddleocr_vl | 0.181 | 0.167 | 0.911 | 27 / 40 / 23 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 03-cv | sach | 1 | 38 | paddleocr_vl | 0.163 | 0.159 | 0.969 | 23 / 50 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 03-cv | vua | 1 | 39 | paddleocr_vl | 0.167 | 0.162 | 0.954 | 22 / 50 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 03-cv | xau | 1 | 40 | paddleocr_vl | 0.132 | 0.122 | 0.923 | 19 / 50 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 04-cv | sach | 1 | 42 | paddleocr_vl | 0.141 | 0.135 | 0.955 | 43 / 50 / 13 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 04-cv | vua | 1 | 70 | paddleocr_vl | 1.986 | 1.897 | 0.027 | 5 / 50 / 13 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 04-cv | xau | 1 | 41 | paddleocr_vl | 0.150 | 0.140 | 0.907 | 11 / 50 / 13 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 06-tb | sach | 1 | 46 | paddleocr_vl | 0.123 | 0.114 | 0.934 | 48 / 52 / 15 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 06-tb | vua | 1 | 47 | paddleocr_vl | 0.122 | 0.113 | 0.932 | 19 / 52 / 15 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 06-tb | xau | 1 | 47 | paddleocr_vl | 0.104 | 0.088 | 0.882 | 13 / 52 / 15 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 07-tb | sach | 1 | 32 | paddleocr_vl | 0.040 | 0.032 | 0.842 | 14 / 38 / 19 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 07-tb | vua | 1 | 30 | paddleocr_vl | 0.042 | 0.033 | 0.832 | 14 / 38 / 19 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 07-tb | xau | 1 | 29 | paddleocr_vl | 0.059 | 0.045 | 0.809 | 18 / 38 / 19 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 08-tb | sach | 1 | 33 | paddleocr_vl | 0.019 | 0.013 | 0.969 | 17 / 44 / 12 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 08-tb | vua | 1 | 36 | paddleocr_vl | 0.019 | 0.013 | 0.973 | 17 / 44 / 12 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 08-tb | xau | 1 | 33 | paddleocr_vl | 0.028 | 0.016 | 0.930 | 17 / 44 / 12 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 09-tb | sach | 1 | 35 | paddleocr_vl | 0.020 | 0.011 | 0.949 | 14 / 44 / 12 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 09-tb | vua | 1 | 36 | paddleocr_vl | 0.020 | 0.010 | 0.941 | 11 / 44 / 12 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 09-tb | xau | 1 | 35 | paddleocr_vl | 0.020 | 0.012 | 0.931 | 12 / 44 / 12 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 15-tt | sach | 1 | 31 | paddleocr_vl | 0.033 | 0.029 | 0.962 | 19 / 41 / 20 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 15-tt | vua | 1 | 32 | paddleocr_vl | 0.033 | 0.029 | 0.962 | 19 / 41 / 20 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 15-tt | xau | 1 | 30 | paddleocr_vl | 0.054 | 0.045 | 0.924 | 17 / 41 / 20 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 18-qd | sach | 1 | 23 | paddleocr_vl | 0.367 | 0.348 | 0.873 | 12 / 73 / 25 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 18-qd | vua | 1 | 19 | paddleocr_vl | 0.426 | 0.421 | 0.757 | 18 / 73 / 25 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 18-qd | xau | 1 | 20 | paddleocr_vl | 0.339 | 0.321 | 0.793 | 22 / 73 / 25 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 19-qd | sach | 1 | 31 | paddleocr_vl | 0.209 | 0.202 | 0.942 | 22 / 44 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 19-qd | vua | 1 | 31 | paddleocr_vl | 0.207 | 0.201 | 0.955 | 22 / 44 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 19-qd | xau | 1 | 31 | paddleocr_vl | 0.209 | 0.202 | 0.938 | 22 / 44 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 20-qd | sach | 1 | 36 | paddleocr_vl | 0.098 | 0.086 | 0.900 | 21 / 47 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewromanps) |
| 20-qd | vua | 1 | 36 | paddleocr_vl | 0.090 | 0.080 | 0.928 | 21 / 47 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewromanps) |
| 20-qd | xau | 1 | 36 | paddleocr_vl | 0.113 | 0.094 | 0.868 | 21 / 47 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewromanps) |
| 21-qd | sach | 1 | 42 | paddleocr_vl | 0.139 | 0.135 | 0.960 | 23 / 46 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 21-qd | vua | 1 | 40 | paddleocr_vl | 0.224 | 0.220 | 0.920 | 22 / 46 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 21-qd | xau | 1 | 38 | paddleocr_vl | 0.107 | 0.099 | 0.907 | 18 / 46 / 21 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 22-qd | sach | 1 | 28 | paddleocr_vl | 0.105 | 0.091 | 0.925 | 13 / 60 / 17 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 22-qd | vua | 1 | 28 | paddleocr_vl | 0.058 | 0.047 | 0.922 | 14 / 60 / 17 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 22-qd | xau | 1 | 27 | paddleocr_vl | 0.065 | 0.054 | 0.907 | 12 / 60 / 17 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 23-qd | sach | 1 | 33 | paddleocr_vl | 0.032 | 0.026 | 0.947 | 18 / 39 / 22 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 23-qd | vua | 1 | 31 | paddleocr_vl | 0.036 | 0.026 | 0.923 | 19 / 39 / 22 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |
| 23-qd | xau | 1 | 31 | paddleocr_vl | 0.039 | 0.023 | 0.907 | 19 / 39 / 22 | sai 612x792 | 0% | 0%/0% | 0% (timesnewroman) |

## Tổng theo mức

| Mức | Số văn bản | CER trung bình | CER bỏ dấu | F1 từ | Đậm recall | Thành phần NĐ30 tách riêng |
|---|---|---|---|---|---|---|
| sach | 14 | 0.118 | 0.110 | 0.936 | 0% | 38/47 |
| vua | 14 | 0.260 | 0.247 | 0.856 | 0% | 33/47 |
| xau | 14 | 0.114 | 0.102 | 0.895 | 0% | 30/47 |

## Thành phần NĐ30: có nằm trong đoạn riêng không

| Văn bản | Mức | quoc_hieu | tieu_ngu | so_ky_hieu | ngay_thang | noi_nhan |
|---|---|---|---|---|---|---|
| 02-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 02-cv | vua | ❌ | ✅ | ✅ | ✅ | – |
| 02-cv | xau | ❌ | ✅ | ✅ | ✅ | – |
| 03-cv | sach | ❌ | ✅ | ✅ | ✅ | – |
| 03-cv | vua | ❌ | ❌ | ✅ | ✅ | – |
| 03-cv | xau | ❌ | ✅ | ✅ | ✅ | – |
| 04-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 04-cv | vua | ❌ | ❌ | ✅ | ✅ | – |
| 04-cv | xau | ❌ | ✅ | ✅ | ✅ | – |
| 06-tb | sach | ❌ | ✅ | ✅ | ✅ | – |
| 06-tb | vua | ❌ | ✅ | ✅ | ✅ | – |
| 06-tb | xau | ✅ | ❌ | ✅ | ✅ | – |
| 07-tb | sach | ❌ | ❌ | ✅ | – | – |
| 07-tb | vua | ❌ | ❌ | ✅ | – | – |
| 07-tb | xau | ❌ | ✅ | ✅ | – | – |
| 08-tb | sach | ✅ | ✅ | ✅ | ✅ | – |
| 08-tb | vua | ✅ | ✅ | ✅ | ✅ | – |
| 08-tb | xau | ❌ | ✅ | ✅ | ✅ | – |
| 09-tb | sach | ✅ | ✅ | ✅ | – | – |
| 09-tb | vua | ❌ | ❌ | ✅ | – | – |
| 09-tb | xau | ❌ | ✅ | ✅ | – | – |
| 15-tt | sach | ❌ | ✅ | ✅ | – | – |
| 15-tt | vua | ❌ | ✅ | ✅ | – | – |
| 15-tt | xau | ❌ | ❌ | ✅ | – | – |
| 18-qd | sach | – | – | – | ✅ | – |
| 18-qd | vua | – | – | – | ✅ | – |
| 18-qd | xau | – | – | – | ✅ | – |
| 19-qd | sach | ✅ | ✅ | ✅ | ✅ | – |
| 19-qd | vua | ✅ | ✅ | ✅ | ✅ | – |
| 19-qd | xau | ❌ | ✅ | ✅ | ✅ | – |
| 20-qd | sach | ❌ | ✅ | ✅ | ✅ | – |
| 20-qd | vua | ✅ | ✅ | ✅ | ✅ | – |
| 20-qd | xau | ❌ | ✅ | ✅ | ✅ | – |
| 21-qd | sach | ❌ | ✅ | ✅ | ✅ | – |
| 21-qd | vua | ✅ | ✅ | ✅ | ✅ | – |
| 21-qd | xau | ❌ | ✅ | ❌ | ✅ | – |
| 22-qd | sach | – | – | ✅ | ✅ | – |
| 22-qd | vua | – | – | ❌ | ✅ | – |
| 22-qd | xau | – | – | ❌ | ✅ | – |
| 23-qd | sach | ❌ | ✅ | ❌ | – | – |
| 23-qd | vua | ❌ | ✅ | ❌ | – | – |
| 23-qd | xau | ❌ | ❌ | ❌ | – | – |

`–`: đáp án của các trang đã đo không có thành phần này.
