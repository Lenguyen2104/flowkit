---
name: {{name}}-design
description: "Nguyên tắc thiết kế của dự án {{project}}: SOLID áp dụng thế nào, design pattern đang dùng và chỗ dùng, những gì nên tránh. Dùng khi thiết kế class, chọn pattern, refactor, và khi review."
---

# Nguyên tắc thiết kế: {{project}}

Áp dụng theo mức cần thiết: không thêm lớp trừu tượng chỉ để "đúng pattern". Practice lean-code (Ponytail) vẫn áp dụng; khi hai bên vênh nhau, luật trong file này thắng vì là quyết định của nhóm.

## SOLID trong dự án này
| Nguyên tắc | Áp dụng thế nào | Ví dụ trong dự án |
|---|---|---|
| Single responsibility | [[vd một Action làm một việc nghiệp vụ]] | [[file:dòng]] |
| Open/closed | [[vd thêm cổng thanh toán bằng class mới implement PaymentGateway]] | [[file:dòng]] |
| Liskov | [[...]] | [[...]] |
| Interface segregation | [[...]] | [[...]] |
| Dependency inversion | [[vd phụ thuộc interface khi có từ 2 cài đặt; bind trong ServiceProvider]] | [[file:dòng]] |

## Design pattern đang dùng
| Pattern | Dùng cho | Ở đâu |
|---|---|---|
| [[vd Strategy]] | [[cổng thanh toán]] | [[app/Payments]] |

## Tránh
- [[vd kế thừa quá 1 tầng; service locator app() trong domain; helper toàn cục mới; interface chỉ có một cài đặt]]

## Khi review
Soát diff theo các bảng trên. Pattern mới chưa có trong bảng thì hỏi: cần thật không, hay một hàm là đủ. Pattern mới được chấp nhận thì thêm vào bảng.
