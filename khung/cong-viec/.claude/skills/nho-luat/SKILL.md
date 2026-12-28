---
name: nho-luat
description: Dùng khi người dùng nói "từ nay", "nhớ giúp", "lần sau", "đừng bao giờ", đặt giá riêng, đổi hoặc bỏ một luật, hoặc khi họ sửa lưng bạn về điều có thể lặp lại.
---

# Nhớ luật

**Bạn chịu trách nhiệm để người dùng không phải nhắc lần thứ hai.**

1. Đọc `LUAT.md` ở gốc và ở folder liên quan. Đã có luật nói cùng chuyện thì sửa dòng đó. Trái luật ở folder cha thì hỏi.
2. **Chọn cách chắc nhất dùng được**, theo thứ tự:
   1. Làm cho không sai được nữa. Giá riêng, địa chỉ, hạn mức của một khách thì sửa thẳng trong bảng dữ liệu, để lần sau tra là ra đúng.
   2. Khoá bằng code, nếu nhận ra được bằng chữ và: đã dặn mà vẫn sai, hoặc sai một lần là mất tiền, mất uy tín. Thêm vào cuối dòng luật:
      - `[khoá: cấm "hoàn tiền 100%", "bao đậu"]`
      - `[khoá: có "báo giá" thì phải có "hiệu lực 15 ngày"]`
   3. Viết thành luật, một dòng `- ...`, đọc riêng nó vẫn hiểu, kèm lý do nếu người dùng có nói. Đã có luật mà vẫn sai thì thêm vào chính dòng đó một ví dụ sai.
3. Chọn chỗ: mọi việc đều cần thì ở gốc, một việc cần thì ở folder của việc đó.
4. Một cách làm nhiều bước lặp lại từ ba lần thì đề nghị thành skill riêng ở `.claude/skills/<tên>/SKILL.md`, theo khuôn của các skill đang có. Đừng sửa skill có sẵn, lần cập nhật sau sẽ ghi đè.
5. Mở lại tệp, đọc dòng vừa ghi.

Code so đúng chữ, nên khoá không hiểu nghĩa: cấm "hoàn tiền 100%" thì "trả lại toàn bộ" vẫn lọt. Mức giảm giá cũng không khoá được. Nói điều này khi người dùng tưởng khoá rồi là yên tâm. Bỏ khoá thì họ phải bấm đồng ý, đó là cố ý.

**Trả lời:** đã nhớ câu gì, dùng cho việc nào, giữ bằng cách nào, thay câu nào.
