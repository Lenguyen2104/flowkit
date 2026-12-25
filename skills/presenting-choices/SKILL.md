---
name: presenting-choices
description: "Practice flowkit decision-picks: bày các điểm người phải quyết vào choices.md (bối cảnh, phương án, ví dụ, đề xuất kèm bằng chứng) để người chọn trên một trang, trước khi chốt spec hoặc plan. Dùng khi practice decision-picks bật, hoặc khi gặp từ hai câu hỏi thiết kế trở lên mà người nên quyết."
---

# presenting-choices

**Mục tiêu:** người chọn được mọi điểm còn mở trong một lần đọc, không phải hỏi lại, và thấy rõ chỗ nào Claude khuyên gì, dựa vào đâu. Trang này là sản phẩm dùng một lần: chọn xong thì kết quả đi vào spec.md / plan.md và decision, trang chỉ còn để tra lại.

## Khi nào làm
- Có điểm mà người nên quyết: nghiệp vụ, đánh đổi chi phí, chọn thư viện lõi, hình dạng API công khai, thứ khó đảo ngược. Điểm đã có câu trả lời trong constitution hay decision cũ thì không đưa vào, chỉ dẫn link trong spec.
- Chỉ một câu hỏi nhỏ thì hỏi thẳng người dùng như `[NEEDS CLARIFICATION]`, không cần trang.
- Không có điểm nào mở thì bỏ qua practice này, ghi một dòng "Không có quyết định mở" trong spec.

## Cách làm
1. Khung: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" template choices`, ghi vào `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" path choices.md`.
2. Mỗi câu hỏi tự đứng một mình: bối cảnh đủ để người chọn không phải mở file khác; ví dụ cụ thể trong dự án này (tên file, dữ liệu mẫu, đoạn code ngắn), không ví dụ chung chung. Sơ đồ bằng chữ trong khối ``` nếu nó giúp hiểu nhanh hơn (trang chạy không cần internet nên không dùng mermaid).
3. Ít nhất 2 phương án thật cho mỗi câu, không dựng phương án rơm để làm nổi đề xuất.
4. Dòng `**Đề xuất: <chữ cái>**` kèm lý do và **bằng chứng**: đã đọc gì, chạy gì, đo gì. Không có bằng chứng thì nói thẳng là đoán theo kinh nghiệm.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" choices`: kiểm định dạng và sinh `choices.html` cạnh choices.md. Báo người dùng mở trang đó (hoặc tab **Lựa chọn** trên board) để chọn. Chọn là việc của người (`flow.py pick` bị deny rule chặn với Claude). Rồi chờ ngầm bằng `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" wait` (chạy nền, xem RULES.md) và kết thúc lượt.
6. Người chọn xong: thêm mục `## Lựa chọn đã chốt` vào spec.md (bước Spec) hoặc plan.md (bước Plan), mỗi câu một dòng: câu hỏi → phương án đã chọn, kèm ghi chú của người nếu có. Câu nào người chọn khác đề xuất thì đọc ghi chú của họ và làm theo, không cãi lại trong tài liệu. Lựa chọn khó đảo ngược thì ghi thêm decision (`flowkit:designing-architecture`).

Sửa choices.md sau khi người đã chọn thì câu bị sửa phải chọn lại (flow.py so mã băm từng câu), nên chỉ sửa khi thật cần.
