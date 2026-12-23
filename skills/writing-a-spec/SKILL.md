---
name: writing-a-spec
description: "Practice flowkit pha Spec: viết mục Thiết kế trong spec.md (module, dữ liệu, hình dạng API, luồng gọi, điểm để test). Dùng khi lệnh /flowkit:spec hoặc flow.py gate báo practice design-section đang bật."
---

# writing-a-spec

Practice: **design-section**. Chạy sau khi phần "làm gì, tại sao" của spec.md đã viết xong.

## Làm
1. Đọc spec.md hiện tại, `.flow/constitution.md`, decision trong `.flow/decisions/`, và **code thật** quanh chỗ sẽ đổi (tìm bằng Grep/Glob, mở file). Thiết kế phải bám vào code đang có, không vẽ từ đầu.
2. Điền mục `## Thiết kế` trong spec.md:
   - **Module chạm tới**: đường dẫn thư mục/file thật; module mới thì nêu đặt ở đâu và vì sao.
   - **Dữ liệu**: thực thể, trường, ràng buộc (unique, not null), quan hệ. Không viết SQL hay ORM.
   - **Hình dạng API**: mỗi điểm vào (endpoint, hàm public, event, lệnh CLI) có input, output, các lỗi có thể trả.
   - **Luồng gọi**: 3 tới 7 bước từ điểm vào tới chỗ lưu dữ liệu, mỗi bước một dòng.
   - **Điểm để test**: chỗ nào cắt ra để test được (interface, adapter, hàm thuần), cái gì cần giả lập.
3. Mỗi FR trong spec phải đi qua ít nhất một dòng của luồng gọi. FR nào không đi qua thì hoặc thiếu thiết kế, hoặc FR thừa: sửa một trong hai.
4. Vẫn giữ trung lập công nghệ khi có thể (nói "kho dữ liệu", không nói "bảng Postgres"), trừ khi constitution đã chốt.

## Xong khi
Mục Thiết kế không còn `[[...]]`, và mọi FR đều được thiết kế phủ tới.
