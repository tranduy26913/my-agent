"""Tool chuyển PDF/scan sang Word giữ bố cục (docs/18). Đang ở giai đoạn thí nghiệm E2 (mục 11.3).

- `layout`: dạng trung gian (dòng có toạ độ, chữ, kiểu) -> cây bố cục (section, đoạn, bảng, ảnh).
- `from_pdf`: PDF có lớp chữ -> dạng trung gian (đường 1).
- `docx_writer`: cây bố cục -> docx dạng luồng chảy (không text box đặt toạ độ).
"""
