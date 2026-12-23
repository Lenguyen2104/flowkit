# Constitution

Nguyên tắc chung của dự án. Mọi bước spec, plan, build, review đều phải tuân theo file này.
Sửa file này khi nhóm thống nhất một quy ước mới. Mỗi luật nên kèm lý do, để Claude tự phán đoán ở chỗ luật không nói tới.
Luật nào máy kiểm được (format, phân tích tĩnh, ranh giới tầng) thì thêm thành check trong `stack.checks`: check là cổng cứng, chữ trong file này chỉ là cổng mềm (Claude đọc, reviewer soát).

## Stack
- Ngôn ngữ / framework: (vd: Laravel 12 + MySQL 8, PHP 8.3)
- Lệnh check: xem `stack.checks` trong `.flow/config.json`

## Format và quy ước code
- Format: (vd: Pint preset laravel, chạy bằng check `format`)
- Đặt tên: (vd: class PascalCase, method camelCase, bảng snake_case số nhiều)
- Theo code xung quanh: mật độ comment, cách đặt tên, idiom của file đang sửa.
- (thêm quy ước riêng của nhóm, kèm lý do: ...)

## Kiến trúc
- Kiểu kiến trúc (architectural style): (vd: modular monolith, mỗi module trong app/Modules/<Tên>; hoặc layered, hexagonal, microservices)
- Mẫu kiến trúc (architectural pattern): (vd: Controller mỏng → Action/Service → Repository; MVC; CQRS; event-driven)
- Ranh giới tầng: (vd: Controller không query Eloquent trực tiếp; module chỉ gọi nhau qua contract. Có deptrac/phparkitect thì ghi tên check)
- Khung / tiêu chuẩn / kiến trúc tham chiếu: (vd: C4 cho sơ đồ, theo reference architecture nội bộ <link>; không có thì xoá dòng này)
- Quyết định kiến trúc đã chốt: xem `.flow/decisions/`; đổi kiểu hay mẫu kiến trúc thì phải có decision mới.

## Nguyên tắc thiết kế
- SOLID: (vd: phụ thuộc vào interface khi có hơn một cài đặt; không tạo interface chỉ có một cài đặt)
- Design pattern dùng trong dự án: (vd: Strategy cho cổng thanh toán, Observer qua Laravel Events, Factory cho model test)
- Tránh: (vd: kế thừa quá 1 tầng, helper toàn cục mới, service locator `app()` trong domain)

## Kiểm thử
- Mỗi tiêu chí nghiệm thu có ít nhất một test.
- Viết test trước, thấy đỏ rồi mới code.

## Skill riêng của dự án
- (vd: `.claude/skills/laravel-architecture`: gắn vào bước build bằng practice có `"skill": "project:laravel-architecture"` trong `.flow/config.json`)

## Ranh giới
- Không commit, push, tạo PR trừ khi người dùng yêu cầu.
- Không xoá dữ liệu thật, không sửa file bí mật (.env ...).
