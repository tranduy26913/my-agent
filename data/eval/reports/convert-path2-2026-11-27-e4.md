# E4 đường 2: scan giả → khử nghiêng + PP-DocLayoutV3 + OCR từng vùng → bộ dựng (1 trang đầu)

Ngày đo: 2026-11-27. Tạo bởi `python -m app.ocr.eval_convert`.

| Văn bản | Mức | Trang | Giây | Engine | CER | CER bỏ dấu | F1 từ | Đoạn / dòng gt / khối gt | Khổ giấy | Lề mm (T/D/Tr/P) | Căn lề | Bảng / khung chữ | Đầu 2 cột | Đậm R/P | Font đúng |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 02-cv | sach | 1 | 39 | layout+tesseract hộp+paddleocr_vl vùng | 0.165 | 0.165 | 0.992 | 27 / 40 / 23 | đúng | 20/20/30/17 | 100% | 1 / 0 | ✅ | 83%/100% | 100% (timesnewroman) |
| 02-cv | vua | 1 | 37 | layout+tesseract hộp+paddleocr_vl vùng | 0.168 | 0.167 | 0.983 | 27 / 40 / 23 | đúng | 20/20/30/17 | 100% | 1 / 0 | ✅ | 83%/90% | 100% (timesnewroman) |
| 02-cv | xau | 1 | 36 | layout+tesseract hộp+paddleocr_vl vùng | 0.187 | 0.181 | 0.946 | 27 / 40 / 23 | đúng | 20/20/30/17 | 100% | 1 / 0 | ✅ | 43%/77% | 100% (timesnewroman) |
| 03-cv | sach | 1 | 47 | layout+tesseract hộp+paddleocr_vl vùng | 0.162 | 0.159 | 0.979 | 20 / 50 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 95%/93% | 100% (timesnewroman) |
| 03-cv | vua | 1 | 44 | layout+tesseract hộp+paddleocr_vl vùng | 0.139 | 0.136 | 0.979 | 20 / 50 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 95%/93% | 100% (timesnewroman) |
| 03-cv | xau | 1 | 43 | layout+tesseract hộp+paddleocr_vl vùng | 0.152 | 0.144 | 0.909 | 19 / 50 / 21 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 90%/92% | 100% (timesnewroman) |
| 04-cv | sach | 1 | 50 | layout+tesseract hộp+paddleocr_vl vùng | 0.129 | 0.127 | 0.983 | 20 / 50 / 13 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 44%/86% | 100% (timesnewroman) |
| 04-cv | vua | 1 | 46 | layout+tesseract hộp+paddleocr_vl vùng | 0.129 | 0.126 | 0.973 | 20 / 50 / 13 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 40%/77% | 100% (timesnewroman) |
| 04-cv | xau | 1 | 45 | layout+tesseract hộp+paddleocr_vl vùng | 0.166 | 0.155 | 0.901 | 18 / 50 / 13 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 40%/77% | 100% (timesnewroman) |
| 06-tb | sach | 1 | 53 | layout+tesseract hộp+paddleocr_vl vùng | 0.139 | 0.138 | 0.973 | 16 / 52 / 15 | đúng | 20/20/30/20 | 100% | 2 / 0 | ❌ | 31%/100% | 100% (timesnewroman) |
| 06-tb | vua | 1 | 50 | layout+tesseract hộp+paddleocr_vl vùng | 0.154 | 0.150 | 0.964 | 17 / 52 / 15 | đúng | 20/20/30/20 | 100% | 1 / 0 | ❌ | 31%/100% | 100% (timesnewroman) |
| 06-tb | xau | 1 | 49 | layout+tesseract hộp+paddleocr_vl vùng | 0.131 | 0.117 | 0.904 | 16 / 52 / 15 | đúng | 20/20/30/19 | 100% | 1 / 0 | ❌ | 32%/85% | 100% (timesnewroman) |
| 07-tb | sach | 1 | 37 | layout+tesseract hộp+paddleocr_vl vùng | 0.026 | 0.023 | 0.974 | 20 / 38 / 19 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 22%/86% | 100% (timesnewroman) |
| 07-tb | vua | 1 | 34 | layout+tesseract hộp+paddleocr_vl vùng | 0.029 | 0.026 | 0.969 | 19 / 38 / 19 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 22%/86% | 100% (timesnewroman) |
| 07-tb | xau | 1 | 33 | layout+tesseract hộp+paddleocr_vl vùng | 0.038 | 0.027 | 0.927 | 21 / 38 / 19 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 22%/86% | 100% (timesnewroman) |
| 08-tb | sach | 1 | 41 | layout+tesseract hộp+paddleocr_vl vùng | 0.017 | 0.013 | 0.982 | 20 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 34%/62% | 100% (timesnewroman) |
| 08-tb | vua | 1 | 38 | layout+tesseract hộp+paddleocr_vl vùng | 0.018 | 0.014 | 0.980 | 18 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 92%/80% | 100% (timesnewroman) |
| 08-tb | xau | 1 | 37 | layout+tesseract hộp+paddleocr_vl vùng | 0.031 | 0.022 | 0.951 | 20 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 92%/92% | 100% (timesnewroman) |
| 09-tb | sach | 1 | 42 | layout+tesseract hộp+paddleocr_vl vùng | 0.015 | 0.014 | 0.992 | 15 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 40%/98% | 100% (timesnewroman) |
| 09-tb | vua | 1 | 41 | layout+tesseract hộp+paddleocr_vl vùng | 0.030 | 0.027 | 0.987 | 15 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 37%/97% | 100% (timesnewroman) |
| 09-tb | xau | 1 | 40 | layout+tesseract hộp+paddleocr_vl vùng | 0.028 | 0.022 | 0.952 | 11 / 44 / 12 | đúng | 20/20/30/20 | 100% | 0 / 0 | ❌ | 27%/93% | 100% (timesnewroman) |
| 15-tt | sach | 1 | 39 | layout+tesseract hộp+paddleocr_vl vùng | 0.011 | 0.010 | 0.991 | 19 / 41 / 20 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 92%/98% | 100% (timesnewroman) |
| 15-tt | vua | 1 | 37 | layout+tesseract hộp+paddleocr_vl vùng | 0.011 | 0.010 | 0.989 | 19 / 41 / 20 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 92%/98% | 100% (timesnewroman) |
| 15-tt | xau | 1 | 35 | layout+tesseract hộp+paddleocr_vl vùng | 0.019 | 0.011 | 0.963 | 20 / 41 / 20 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 42%/88% | 100% (timesnewroman) |
| 18-qd | sach | 1 | 26 | layout+tesseract hộp+paddleocr_vl vùng | 0.384 | 0.363 | 0.898 | 15 / 73 / 25 | đúng | 20/20/30/15 | 100% | 0 / 0 | – | 0%/0% | 100% (timesnewroman) |
| 18-qd | vua | 1 | 26 | layout+tesseract hộp+paddleocr_vl vùng | 0.071 | 0.067 | 0.967 | 6 / 73 / 25 | đúng | 20/20/30/15 | 100% | 0 / 0 | – | 0%/0% | 100% (timesnewroman) |
| 18-qd | xau | 1 | 20 | layout+tesseract hộp+paddleocr_vl vùng | 0.342 | 0.330 | 0.776 | 5 / 73 / 25 | đúng | 20/20/30/15 | 100% | 0 / 0 | – | 30%/38% | 100% (timesnewroman) |
| 19-qd | sach | 1 | 38 | layout+tesseract hộp+paddleocr_vl vùng | 0.209 | 0.207 | 0.970 | 21 / 44 / 21 | đúng | 20/20/35/20 | 100% | 2 / 0 | ✅ | 72%/96% | 100% (timesnewroman) |
| 19-qd | vua | 1 | 35 | layout+tesseract hộp+paddleocr_vl vùng | 0.211 | 0.206 | 0.957 | 21 / 44 / 21 | đúng | 20/20/35/20 | 100% | 2 / 0 | ✅ | 39%/93% | 100% (timesnewroman) |
| 19-qd | xau | 1 | 35 | layout+tesseract hộp+paddleocr_vl vùng | 0.219 | 0.209 | 0.912 | 20 / 44 / 21 | đúng | 20/20/34/20 | 100% | 1 / 0 | ✅ | 37%/86% | 100% (timesnewroman) |
| 20-qd | sach | 1 | 47 | layout+tesseract hộp+paddleocr_vl vùng | 0.171 | 0.163 | 0.948 | 23 / 47 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 50%/91% | 0% (timesnewromanps) |
| 20-qd | vua | 1 | 44 | layout+tesseract hộp+paddleocr_vl vùng | 0.168 | 0.160 | 0.939 | 25 / 47 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 51%/91% | 0% (timesnewromanps) |
| 20-qd | xau | 1 | 44 | layout+tesseract hộp+paddleocr_vl vùng | 0.185 | 0.165 | 0.867 | 24 / 47 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 47%/75% | 0% (timesnewromanps) |
| 21-qd | sach | 1 | 51 | layout+tesseract hộp+paddleocr_vl vùng | 0.143 | 0.142 | 0.985 | 24 / 46 / 21 | đúng | 20/20/30/15 | 100% | 2 / 0 | ✅ | 92%/95% | 100% (timesnewroman) |
| 21-qd | vua | 1 | 49 | layout+tesseract hộp+paddleocr_vl vùng | 0.144 | 0.143 | 0.979 | 24 / 46 / 21 | đúng | 20/20/30/15 | 100% | 2 / 0 | ✅ | 93%/96% | 100% (timesnewroman) |
| 21-qd | xau | 1 | 46 | layout+tesseract hộp+paddleocr_vl vùng | 0.158 | 0.147 | 0.909 | 23 / 46 / 21 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 43%/82% | 100% (timesnewroman) |
| 22-qd | sach | 1 | 32 | layout+tesseract hộp+paddleocr_vl vùng | 0.098 | 0.091 | 0.959 | 10 / 60 / 17 | đúng | 20/20/30/20 | 100% | 1 / 0 | – | 6%/100% | 100% (timesnewroman) |
| 22-qd | vua | 1 | 31 | layout+tesseract hộp+paddleocr_vl vùng | 0.102 | 0.092 | 0.942 | 13 / 60 / 17 | đúng | 20/20/30/20 | 100% | 1 / 0 | – | 51%/78% | 100% (timesnewroman) |
| 22-qd | xau | 1 | 31 | layout+tesseract hộp+paddleocr_vl vùng | 0.177 | 0.153 | 0.834 | 7 / 60 / 17 | đúng | 20/20/30/20 | 100% | 1 / 0 | – | 46%/52% | 100% (timesnewroman) |
| 23-qd | sach | 1 | 40 | layout+tesseract hộp+paddleocr_vl vùng | 0.031 | 0.026 | 0.975 | 23 / 39 / 22 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 82%/94% | 100% (timesnewroman) |
| 23-qd | vua | 1 | 38 | layout+tesseract hộp+paddleocr_vl vùng | 0.029 | 0.026 | 0.982 | 23 / 39 / 22 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 85%/98% | 100% (timesnewroman) |
| 23-qd | xau | 1 | 37 | layout+tesseract hộp+paddleocr_vl vùng | 0.026 | 0.009 | 0.912 | 22 / 39 / 22 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 75%/87% | 100% (timesnewroman) |

## Tổng theo mức

| Mức | Số văn bản | CER trung bình | CER bỏ dấu | F1 từ | Đậm recall | Font đúng | Khổ đúng | Đầu 2 cột thành bảng | Thành phần NĐ30 tách riêng |
|---|---|---|---|---|---|---|---|---|---|
| sach | 14 | 0.121 | 0.117 | 0.971 | 53% | 93% | 14/14 | 11/12 | 47/47 |
| vua | 14 | 0.100 | 0.096 | 0.971 | 58% | 93% | 14/14 | 11/12 | 47/47 |
| xau | 14 | 0.133 | 0.121 | 0.904 | 48% | 93% | 14/14 | 10/12 | 42/47 |

## Thành phần NĐ30: có nằm trong đoạn riêng không

| Văn bản | Mức | quoc_hieu | tieu_ngu | so_ky_hieu | ngay_thang | noi_nhan |
|---|---|---|---|---|---|---|
| 02-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 02-cv | vua | ✅ | ✅ | ✅ | ✅ | – |
| 02-cv | xau | ✅ | ❌ | ✅ | ✅ | – |
| 03-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 03-cv | vua | ✅ | ✅ | ✅ | ✅ | – |
| 03-cv | xau | ✅ | ✅ | ❌ | ✅ | – |
| 04-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 04-cv | vua | ✅ | ✅ | ✅ | ✅ | – |
| 04-cv | xau | ✅ | ✅ | ✅ | ✅ | – |
| 06-tb | sach | ✅ | ✅ | ✅ | ✅ | – |
| 06-tb | vua | ✅ | ✅ | ✅ | ✅ | – |
| 06-tb | xau | ❌ | ✅ | ✅ | ✅ | – |
| 07-tb | sach | ✅ | ✅ | ✅ | – | – |
| 07-tb | vua | ✅ | ✅ | ✅ | – | – |
| 07-tb | xau | ✅ | ✅ | ✅ | – | – |
| 08-tb | sach | ✅ | ✅ | ✅ | ✅ | – |
| 08-tb | vua | ✅ | ✅ | ✅ | ✅ | – |
| 08-tb | xau | ✅ | ✅ | ✅ | ✅ | – |
| 09-tb | sach | ✅ | ✅ | ✅ | – | – |
| 09-tb | vua | ✅ | ✅ | ✅ | – | – |
| 09-tb | xau | ✅ | ❌ | ✅ | – | – |
| 15-tt | sach | ✅ | ✅ | ✅ | – | – |
| 15-tt | vua | ✅ | ✅ | ✅ | – | – |
| 15-tt | xau | ✅ | ✅ | ✅ | – | – |
| 18-qd | sach | – | – | – | ✅ | – |
| 18-qd | vua | – | – | – | ✅ | – |
| 18-qd | xau | – | – | – | ✅ | – |
| 19-qd | sach | ✅ | ✅ | ✅ | ✅ | – |
| 19-qd | vua | ✅ | ✅ | ✅ | ✅ | – |
| 19-qd | xau | ✅ | ✅ | ✅ | ✅ | – |
| 20-qd | sach | ✅ | ✅ | ✅ | ✅ | – |
| 20-qd | vua | ✅ | ✅ | ✅ | ✅ | – |
| 20-qd | xau | ✅ | ✅ | ✅ | ✅ | – |
| 21-qd | sach | ✅ | ✅ | ✅ | ✅ | – |
| 21-qd | vua | ✅ | ✅ | ✅ | ✅ | – |
| 21-qd | xau | ✅ | ✅ | ✅ | ✅ | – |
| 22-qd | sach | – | – | ✅ | ✅ | – |
| 22-qd | vua | – | – | ✅ | ✅ | – |
| 22-qd | xau | – | – | ❌ | ✅ | – |
| 23-qd | sach | ✅ | ✅ | ✅ | – | – |
| 23-qd | vua | ✅ | ✅ | ✅ | – | – |
| 23-qd | xau | ✅ | ✅ | ✅ | – | – |

`–`: đáp án của các trang đã đo không có thành phần này.
