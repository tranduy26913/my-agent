# Luyện phỏng vấn

Site tĩnh (Next.js `output: "export"`) liệt kê câu hỏi phỏng vấn theo chủ đề, có nút mở/đóng đáp án,
lọc theo mức, tìm kiếm không dấu, đánh dấu "đã thuộc" (lưu trong localStorage của trình duyệt).

## Chạy local

```bash
npm install
npm run dev        # http://localhost:3200
```

## Thêm / sửa câu hỏi

Mỗi chủ đề là một file trong `content/`, tên dạng `NN-slug.md` (số NN quyết định thứ tự, `slug` là URL).

```markdown
---
title: Tên chủ đề
description: Mô tả ngắn hiện trên thẻ ở trang chủ.
group: Nhóm (các chủ đề cùng group nằm chung một mục)
---

### [CB] Câu hỏi mức cơ bản?

Đáp án viết bằng Markdown: danh sách, bảng, `code`, khối ```csharp ... ```.

### [TB] Câu hỏi mức trung bình?

### [NC] Câu hỏi mức nâng cao?
```

- `[CB]` Cơ bản, `[TB]` Trung bình, `[NC]` Nâng cao. Trang tự sắp theo mức.
- Câu mới nên **thêm ở cuối file**: tiến độ "đã thuộc" gắn với vị trí câu trong file,
  chèn vào giữa sẽ làm lệch đánh dấu của các câu phía sau.

## Deploy lên Cloudflare Pages (interview.tranduyai.id.vn)

Lần đầu:

```bash
npx wrangler@4 login                                 # mở trình duyệt để đăng nhập Cloudflare
npx wrangler@4 pages project create interview-prep --production-branch main
npm run deploy                                       # build + đẩy thư mục out/
```

Gắn subdomain: Cloudflare dashboard → Workers & Pages → `interview-prep` → Custom domains →
Set up a custom domain → `interview.tranduyai.id.vn`. Vì DNS của `tranduyai.id.vn` đã ở Cloudflare,
bản ghi CNAME được tạo tự động, chứng chỉ HTTPS cấp trong vài phút.

Những lần sau chỉ cần `npm run deploy`.
