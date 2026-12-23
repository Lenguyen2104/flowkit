---
name: designing-architecture
description: "Practice flowkit: ghi decision record MADR (decision-records) và lập bản đồ quyết định (decision-map) cho thay đổi lớn. Dùng khi practice tương ứng bật ở pha Spec, hoặc khi gặp lựa chọn khó đảo ngược."
---

# designing-architecture

## decision-records
Một lựa chọn cần decision khi **đổi lại sẽ tốn hơn một ngày** hoặc ảnh hưởng ngoài thay đổi này: chọn kho dữ liệu, thư viện lõi, kiểu xác thực, định dạng contract công khai, cách chia service.
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" decide "<tiêu đề ngắn>"`, điền file nó in ra.
2. Ít nhất **2 phương án thật** (không dựng phương án rơm), mỗi cái có ưu/nhược cụ thể với dự án này.
3. Để `Status: proposed`. Chỉ đổi `accepted` khi người dùng đồng ý; ghi tên họ vào `Deciders`.
4. Dẫn link decision vào spec.md (mục Thiết kế) và plan.md (mục Decision).

## decision-map
Thêm mục `## Bản đồ quyết định` vào spec.md, bảng:

| Quyết định | Trạng thái | Decision | Phụ thuộc |
|---|---|---|---|
| Lưu giỏ hàng ở đâu | đã chốt | 0003 | |
| Thanh toán đồng bộ hay hàng đợi | còn mở | | Lưu giỏ hàng ở đâu |

- Liệt kê **mọi** điểm phải quyết của thay đổi, kể cả cái đã có sẵn trong constitution (ghi "theo constitution").
- Mục "còn mở" chặn plan: hoặc chốt bằng decision, hoặc hỏi người dùng.
