---
name: testing-boundaries
description: "Practice flowkit bước Build: integration test, end-to-end test, API fuzzing, contract diff. Dùng khi /flowkit:build chạy và một trong các practice integration-tests, e2e-tests, api-fuzzing, contract-diff bật."
---

# testing-boundaries

Dùng công cụ test **đã có trong dự án** (xem constitution và `stack.checks`). Không cài framework mới nếu chưa hỏi người dùng.

## integration-tests
- Luồng chính của mỗi FR có ít nhất một test đi qua ranh giới thật: DB thật (container/test DB), HTTP thật tới app, hàng đợi thật.
- Không giả lập chính thứ đang được test. Giả lập chỉ dịch vụ bên ngoài (cổng thanh toán, email).
- Test tự dọn dữ liệu, chạy lặp lại được.

## e2e-tests
- Mỗi AC chính có một test end-to-end chạy như người dùng: qua UI (Playwright...) hoặc qua API công khai với app chạy đầy đủ.
- Đặt tên test theo AC (`AC-002 thanh toán thẻ hợp lệ thì đơn paid`).

## api-fuzzing
- Với mỗi endpoint/hàm public mới: bắn đầu vào biên và ngẫu nhiên (rỗng, rất dài, unicode, số âm, kiểu sai, thiếu trường, trường thừa, id của người khác).
- Đạt khi: không có 5xx, không lộ stack trace hay câu SQL, lỗi trả đúng mã đã ghi trong contract.
- Có thư viện property-based của ngôn ngữ thì dùng (fast-check, hypothesis, proptest, gopter...); không có thì viết bảng đầu vào.

## contract-diff
- Lấy contract trước thay đổi (từ nhánh gốc: OpenAPI, GraphQL schema, proto, kiểu export) và sau thay đổi, so sánh.
- Mỗi thay đổi phá vỡ (xoá trường, đổi kiểu, thêm trường bắt buộc, đổi mã lỗi) phải có trong spec. Không có thì là lỗi: sửa code hoặc bổ sung spec và xin duyệt lại.
- Ghi kết quả vào tasks.md dưới dạng một task đã xong kèm tóm tắt.
