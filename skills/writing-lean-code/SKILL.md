---
name: writing-lean-code
description: "Practice flowkit lean-code ở bước Build: viết thay đổi nhỏ nhất mà vẫn đủ, theo Ponytail (dùng plugin Ponytail nếu đã cài, không thì bản chép trong flowkit). Dùng khi /flowkit:build chạy và practice lean-code bật."
---

# writing-lean-code

**Mục đích:** code ít mà đủ thì người review đọc nhanh hơn và ít chỗ sai hơn. Cách làm lấy từ Ponytail (MIT, https://github.com/DietrichGebert/ponytail).

## Nạp luật Ponytail

1. Danh sách skill của bạn có `ponytail:ponytail` (người dùng đã cài plugin Ponytail): gọi nó bằng Skill tool với đối số `full`.
2. Không có: đọc `${CLAUDE_PLUGIN_ROOT}/vendor/ponytail/SKILL.md` và làm theo, ở mức `full`. Lệnh `/ponytail ...` mà file nhắc tới không có ở đây; bỏ qua.

Luật đó áp dụng cho code bạn viết ở bước Build của thay đổi này.

## Luật của flowkit thắng khi trái với Ponytail

Người đã duyệt plan, nên phạm vi đã chốt trước khi Build bắt đầu:

- **Không bỏ task nào** trong tasks.md, không bỏ tiêu chí nghiệm thu nào trong spec.md, không sửa hay xoá test nghiệm thu đã khoá. Ponytail nói "bỏ thứ không ai yêu cầu"; ở đây những thứ trong plan là đã được yêu cầu.
- Thấy một task hay một phần plan **thừa**: vẫn làm, rồi ghi một dòng vào review.md mục `## Có thể bỏ bớt` để người quyết lần sau. Thấy thừa tới mức làm sai mục tiêu thì dừng và báo người dùng, như mọi chỗ plan sai.
- **Không dùng mức `ultra`** ở bước Build: chất vấn yêu cầu là việc của bước Spec và Plan, trước khi người duyệt. Mức `lite` cũng không cần: mặc định là `full`.
- Test: practice `test-first` vẫn đòi test đỏ trước cho mỗi hành vi. "Một test nhỏ" của Ponytail là mức tối thiểu, không thay cho `test-first`.
- Danh sách "không bao giờ cắt" của Ponytail (validation ở ranh giới tin cậy, xử lý lỗi chống mất dữ liệu, bảo mật, accessibility) giữ nguyên ở mọi mức rủi ro. Mức `critical` thì càng không cắt.
- Ponytail dặn cuối câu trả lời ghi một hai dòng về thứ đã bỏ qua hay chưa kiểm: giữ, và đưa các dòng đó vào review.md khi tới bước Review.

## Comment `shortcut:`

Chỗ cố ý làm tắt có giới hạn biết trước thì ghi comment đúng dạng Ponytail: `shortcut: <giới hạn>, <khi nào nâng cấp>`.
Ở bước Review, flow.py quét diff tìm các comment này, hiện chúng trong brief và board, và đòi review.md có mục `## Shortcut` nói từng cái chấp nhận được hay phải sửa. Đừng viết comment này cho chỗ không thật sự tắt: mỗi cái là một việc người review phải đọc.
