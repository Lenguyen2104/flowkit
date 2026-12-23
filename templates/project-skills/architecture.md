---
name: {{name}}-architecture
description: "Kiến trúc của dự án {{project}}: kiểu kiến trúc, mẫu kiến trúc, các tầng và ranh giới, module đặt ở đâu, kiến trúc tham chiếu. Dùng khi lập plan, quyết định đặt code ở đâu, thêm module, và khi review."
---

# Kiến trúc: {{project}}

Quyết định đã chốt nằm ở `.flow/decisions/`; đổi kiểu hay mẫu kiến trúc thì phải có decision mới, không đổi lặng lẽ trong một thay đổi.

## Kiểu kiến trúc (architectural style)
- [[vd modular monolith: mỗi module nghiệp vụ trong app/Modules/<Tên>, chung một DB, deploy một khối. Decision: 0002]]

## Mẫu kiến trúc (architectural pattern)
- [[vd Controller mỏng → Action → Repository → Model; event nội bộ qua Laravel Events]]

## Tầng và hướng phụ thuộc
| Tầng | Thư mục | Được gọi | Không được gọi |
|---|---|---|---|
| [[vd Http]] | [[app/Http]] | [[Action]] | [[Model, DB trực tiếp]] |

Check máy kiểm: [[vd `architecture` (deptrac.yaml); chưa có thì ghi "chưa có"]]

## Thêm code mới đặt ở đâu
- [[vd Tính năng mới của module Order → app/Modules/Order/Actions/<Động từ><Danh từ>.php]]

## Khung, tiêu chuẩn, kiến trúc tham chiếu
- [[vd C4 cho sơ đồ; reference architecture nội bộ <link>. Không có thì ghi "không dùng"]]

## Khi lập plan
Mỗi task ghi tầng và thư mục sẽ đụng tới. Task nào vượt ranh giới ở bảng trên thì dừng, đưa thành câu hỏi hoặc decision.

## Khi review
Soát diff: file mới đặt đúng chỗ, import không đi ngược hướng phụ thuộc, không có module gọi thẳng nội bộ module khác. Vi phạm ghi file:dòng.
