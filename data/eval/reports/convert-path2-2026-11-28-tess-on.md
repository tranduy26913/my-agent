# E4 đường 2: scan giả → khử nghiêng + PP-DocLayoutV3 + OCR từng vùng → bộ dựng (1 trang đầu)

Ngày đo: 2026-11-28. Tạo bởi `python -m app.ocr.eval_convert`.

| Văn bản | Mức | Trang | Giây | Engine | CER | CER bỏ dấu | F1 từ | Đoạn / dòng gt / khối gt | Khổ giấy | Lề mm (T/D/Tr/P) | Căn lề | Bảng / khung chữ | Đầu 2 cột | Đậm R/P | Nghiêng R/P | Font đúng |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 02-cv | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.172 | 0.165 | 0.961 | 27 / 40 / 23 | đúng | 20/20/30/17 | 100% | 1 / 0 | ✅ | 74%/89% | 88%/88% | 100% (timesnewroman) |
| 02-cv | vua | 1 | 0 | layout+tesseract hộp+paddleocr_vl vùng | 0.172 | 0.168 | 0.957 | 27 / 40 / 23 | đúng | 20/20/30/17 | 100% | 1 / 0 | ✅ | 74%/81% | 88%/88% | 100% (timesnewroman) |
| 02-cv | xau | 1 | 0 | layout+tesseract hộp+paddleocr_vl vùng | 0.210 | 0.195 | 0.880 | 27 / 40 / 23 | đúng | 20/20/30/16 | 100% | 1 / 0 | ✅ | 74%/61% | 88%/88% | 100% (timesnewroman) |
| 03-cv | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.143 | 0.136 | 0.959 | 21 / 50 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 90%/88% | 60%/38% | 100% (timesnewroman) |
| 03-cv | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.153 | 0.140 | 0.920 | 23 / 50 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 90%/82% | 60%/38% | 100% (timesnewroman) |
| 03-cv | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.149 | 0.132 | 0.839 | 18 / 50 / 21 | đúng | 20/20/30/19 | 100% | 1 / 0 | ✅ | 80%/68% | 80%/44% | 100% (timesnewroman) |
| 04-cv | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.137 | 0.127 | 0.938 | 22 / 50 / 13 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 86%/86% | 62%/62% | 100% (timesnewroman) |
| 04-cv | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.136 | 0.129 | 0.948 | 21 / 50 / 13 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 86%/86% | 88%/88% | 100% (timesnewroman) |
| 04-cv | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.152 | 0.138 | 0.881 | 22 / 50 / 13 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 79%/85% | 100%/100% | 100% (timesnewroman) |
| 06-tb | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.166 | 0.151 | 0.908 | 21 / 52 / 15 | đúng | 20/20/30/20 | 100% | 2 / 0 | ❌ | 82%/89% | 88%/88% | 100% (timesnewroman) |
| 06-tb | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.177 | 0.158 | 0.896 | 20 / 52 / 15 | đúng | 20/20/30/20 | 100% | 2 / 0 | ❌ | 74%/79% | 75%/75% | 100% (timesnewroman) |
| 06-tb | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.182 | 0.162 | 0.783 | 22 / 52 / 15 | đúng | 20/20/30/20 | 100% | 2 / 0 | ❌ | 86%/93% | 88%/88% | 100% (timesnewroman) |
| 07-tb | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.035 | 0.023 | 0.936 | 19 / 38 / 19 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 96%/96% | 50%/50% | 100% (timesnewroman) |
| 07-tb | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.033 | 0.026 | 0.957 | 19 / 38 / 19 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 96%/96% | 67%/67% | 100% (timesnewroman) |
| 07-tb | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.053 | 0.030 | 0.847 | 22 / 38 / 19 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 72%/87% | 67%/67% | 100% (timesnewroman) |
| 08-tb | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.030 | 0.014 | 0.934 | 17 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 91%/75% | 75%/75% | 100% (timesnewroman) |
| 08-tb | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.033 | 0.015 | 0.922 | 17 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 96%/80% | 100%/100% | 100% (timesnewroman) |
| 08-tb | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.058 | 0.030 | 0.857 | 20 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 83%/75% | 88%/88% | 100% (timesnewroman) |
| 09-tb | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.020 | 0.014 | 0.974 | 15 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 95%/95% | 86%/86% | 100% (timesnewroman) |
| 09-tb | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.021 | 0.014 | 0.962 | 15 / 44 / 12 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 93%/94% | 71%/71% | 100% (timesnewroman) |
| 09-tb | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.038 | 0.019 | 0.876 | 13 / 44 / 12 | đúng | 20/20/30/20 | 100% | 0 / 0 | ❌ | 77%/87% | 0%/0% | 100% (timesnewroman) |
| 15-tt | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.027 | 0.010 | 0.912 | 20 / 41 / 20 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 70%/74% | 55%/55% | 100% (timesnewroman) |
| 15-tt | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.029 | 0.016 | 0.922 | 21 / 41 / 20 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 77%/82% | 59%/59% | 100% (timesnewroman) |
| 15-tt | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.043 | 0.031 | 0.896 | 20 / 41 / 20 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 41%/82% | 23%/71% | 100% (timesnewroman) |
| 18-qd | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.431 | 0.400 | 0.838 | 24 / 73 / 25 | đúng | 20/20/34/19 | 100% | 0 / 0 | – | 48%/69% | 89%/94% | 100% (timesnewroman) |
| 18-qd | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.475 | 0.444 | 0.783 | 28 / 73 / 25 | đúng | 20/20/30/19 | 100% | 0 / 0 | – | 72%/73% | 89%/94% | 100% (timesnewroman) |
| 18-qd | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.519 | 0.479 | 0.642 | 24 / 73 / 25 | đúng | 20/20/34/20 | 100% | 0 / 0 | – | 54%/36% | 83%/83% | 100% (timesnewroman) |
| 19-qd | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.216 | 0.205 | 0.914 | 24 / 44 / 21 | đúng | 20/20/35/20 | 100% | 2 / 0 | ✅ | 91%/95% | 91%/87% | 100% (timesnewroman) |
| 19-qd | vua | 1 | 0 | layout+tesseract hộp+paddleocr_vl vùng | 0.219 | 0.208 | 0.915 | 22 / 44 / 21 | đúng | 20/20/35/20 | 100% | 2 / 0 | ✅ | 88%/91% | 94%/91% | 100% (timesnewroman) |
| 19-qd | xau | 1 | 0 | layout+tesseract hộp+paddleocr_vl vùng | 0.197 | 0.177 | 0.829 | 25 / 44 / 21 | đúng | 20/20/35/20 | 100% | 1 / 0 | ✅ | 87%/72% | 82%/77% | 100% (timesnewroman) |
| 20-qd | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.203 | 0.171 | 0.828 | 25 / 47 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 57%/70% | 89%/87% | 0% (timesnewromanps) |
| 20-qd | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.198 | 0.165 | 0.836 | 25 / 47 / 21 | đúng | 20/20/30/20 | 100% | 2 / 0 | ✅ | 62%/74% | 88%/86% | 0% (timesnewromanps) |
| 20-qd | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.163 | 0.128 | 0.780 | 25 / 47 / 21 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 54%/77% | 81%/79% | 0% (timesnewromanps) |
| 21-qd | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.151 | 0.144 | 0.941 | 27 / 46 / 21 | đúng | 20/20/30/15 | 100% | 2 / 0 | ✅ | 89%/92% | 96%/96% | 100% (timesnewroman) |
| 21-qd | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.157 | 0.146 | 0.918 | 27 / 46 / 21 | đúng | 20/20/30/15 | 100% | 2 / 0 | ✅ | 91%/93% | 92%/92% | 100% (timesnewroman) |
| 21-qd | xau | 1 | 0 | layout+tesseract hộp+paddleocr_vl vùng | 0.231 | 0.210 | 0.749 | 29 / 46 / 21 | đúng | 20/20/30/15 | 100% | 1 / 0 | ✅ | 84%/86% | 31%/82% | 100% (timesnewroman) |
| 22-qd | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.462 | 0.428 | 0.702 | 21 / 60 / 17 | đúng | 20/20/35/20 | 100% | 1 / 0 | – | 77%/72% | 95%/95% | 100% (timesnewroman) |
| 22-qd | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.370 | 0.342 | 0.744 | 27 / 60 / 17 | đúng | 20/20/30/20 | 100% | 1 / 0 | – | 83%/80% | 68%/62% | 100% (timesnewroman) |
| 22-qd | xau | 1 | 0 | layout+tesseract hộp+paddleocr_vl vùng | 0.309 | 0.289 | 0.742 | 20 / 60 / 17 | đúng | 20/20/35/20 | 100% | 0 / 0 | – | 62%/44% | 84%/84% | 100% (timesnewroman) |
| 23-qd | sach | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.034 | 0.011 | 0.886 | 23 / 39 / 22 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 79%/83% | 90%/88% | 100% (timesnewroman) |
| 23-qd | vua | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.051 | 0.030 | 0.904 | 23 / 39 / 22 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 74%/75% | 94%/93% | 100% (timesnewroman) |
| 23-qd | xau | 1 | 1 | layout+tesseract hộp+paddleocr_vl vùng | 0.046 | 0.025 | 0.858 | 24 / 39 / 22 | đúng | 20/20/30/20 | 100% | 1 / 0 | ✅ | 79%/55% | 89%/86% | 100% (timesnewroman) |

## Tổng theo mức

| Mức | Số văn bản | CER trung bình | CER bỏ dấu | F1 từ | Đậm recall | Đậm precision | Nghiêng recall | Nghiêng precision | Font đúng | Khổ đúng | Đầu 2 cột thành bảng | Thành phần NĐ30 tách riêng |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sach | 14 | 0.159 | 0.143 | 0.902 | 80% | 84% | 79% | 78% | 93% | 14/14 | 11/12 | 46/47 |
| vua | 14 | 0.159 | 0.143 | 0.899 | 83% | 83% | 81% | 79% | 93% | 14/14 | 11/12 | 46/47 |
| xau | 14 | 0.168 | 0.146 | 0.818 | 72% | 72% | 70% | 74% | 93% | 14/14 | 10/12 | 44/47 |

## Thành phần NĐ30: có nằm trong đoạn riêng không

| Văn bản | Mức | quoc_hieu | tieu_ngu | so_ky_hieu | ngay_thang | noi_nhan |
|---|---|---|---|---|---|---|
| 02-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 02-cv | vua | ✅ | ✅ | ✅ | ✅ | – |
| 02-cv | xau | ✅ | ✅ | ✅ | ✅ | – |
| 03-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 03-cv | vua | ✅ | ✅ | ✅ | ✅ | – |
| 03-cv | xau | ✅ | ✅ | ✅ | ✅ | – |
| 04-cv | sach | ✅ | ✅ | ✅ | ✅ | – |
| 04-cv | vua | ✅ | ✅ | ✅ | ✅ | – |
| 04-cv | xau | ✅ | ✅ | ✅ | ✅ | – |
| 06-tb | sach | ✅ | ✅ | ✅ | ✅ | – |
| 06-tb | vua | ✅ | ✅ | ✅ | ✅ | – |
| 06-tb | xau | ✅ | ✅ | ✅ | ❌ | – |
| 07-tb | sach | ✅ | ✅ | ✅ | – | – |
| 07-tb | vua | ✅ | ✅ | ✅ | – | – |
| 07-tb | xau | ✅ | ✅ | ✅ | – | – |
| 08-tb | sach | ✅ | ✅ | ✅ | ❌ | – |
| 08-tb | vua | ✅ | ✅ | ✅ | ✅ | – |
| 08-tb | xau | ✅ | ✅ | ✅ | ✅ | – |
| 09-tb | sach | ✅ | ✅ | ✅ | – | – |
| 09-tb | vua | ✅ | ✅ | ✅ | – | – |
| 09-tb | xau | ❌ | ✅ | ✅ | – | – |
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
| 22-qd | vua | – | – | ✅ | ❌ | – |
| 22-qd | xau | – | – | ❌ | ✅ | – |
| 23-qd | sach | ✅ | ✅ | ✅ | – | – |
| 23-qd | vua | ✅ | ✅ | ✅ | – | – |
| 23-qd | xau | ✅ | ✅ | ✅ | – | – |

`–`: đáp án của các trang đã đo không có thành phần này.
