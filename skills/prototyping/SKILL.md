---
name: prototyping
description: "Practice flowkit prototype: dựng bản thử nhỏ, vứt đi được, để kiểm chứng phần rủi ro nhất trước khi chốt spec. Dùng khi practice prototype bật ở pha Spec."
---

# prototyping

1. Chọn **một** câu hỏi rủi ro nhất mà đọc tài liệu không trả lời được (vd: thư viện X có làm được Y không, API đối tác trả gì thật, truy vấn này có đủ nhanh không). Ghi câu hỏi ra trước.
2. Dựng prototype trong `.flow/changes/<id>/prototype/` hoặc thư mục tạm, **không** trong source chính. Không test, không chuẩn code, tối đa khoảng 1 giờ công.
3. Chạy, ghi kết quả thật (output, số đo, lỗi).
4. Thêm vào spec.md mục `## Prototype`: câu hỏi, cách thử, kết quả, kết luận ảnh hưởng thiết kế thế nào.
5. Không chuyển code prototype sang source chính. Code thật viết lại ở bước Build theo test.
