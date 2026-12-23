---
name: {{name}}-conventions
description: "Coding convention của dự án {{project}}: format, đặt tên, cấu trúc file, idiom, xử lý lỗi, comment. Dùng khi viết hoặc sửa code trong dự án này, và khi review code."
---

# Coding convention: {{project}}

Luật ngắn nằm ở `.flow/constitution.md`; file này có chi tiết và ví dụ lấy từ chính code của dự án. Mỗi luật một lý do. Luật nào máy kiểm được thì ghi tên check (vd `format`), đừng nhắc lại cái tool đã tự sửa.

## Format
- Tool: [[tên tool và cấu hình, vd Pint preset laravel trong pint.json; check `format`]]

## Đặt tên
| Thứ | Quy ước | Ví dụ trong dự án |
|---|---|---|
| [[vd Controller]] | [[vd số ít + Controller]] | [[file:dòng]] |

## Cấu trúc và idiom
- [[vd Validation đặt trong FormRequest, không validate trong controller. Lý do: ... Ví dụ: app/Http/Requests/StoreOrderRequest.php]]

## Xử lý lỗi và log
- [[vd Lỗi nghiệp vụ ném DomainException riêng của module; không bắt Exception chung]]

## Ví dụ đúng / sai
```
[[đoạn code đúng trích từ dự án (file:dòng)]]
```
```
[[đoạn code sai tương ứng và vì sao sai]]
```

## Khi review
Soát diff theo từng mục trên. Vi phạm ghi file:dòng và luật bị vi phạm; chỗ code cũ đã lệch sẵn thì không bắt sửa trong thay đổi này, chỉ ghi lại.
