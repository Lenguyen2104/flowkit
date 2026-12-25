---
description: Viết hoặc sửa spec.md (làm gì, tại sao, tiêu chí nghiệm thu) cho thay đổi đang làm
argument-hint: "[id thay đổi] [ghi chú / góp ý cần sửa]"
---

Đối số: `$ARGUMENTS`. Có id thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" use <id>` trước.

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" gate spec`. Bị CHẶN thì báo lý do và dừng.
2. Đọc `intent.md`, `.flow/constitution.md`, decision trong `.flow/decisions/`, và phần code liên quan.
3. Lấy khung `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" template spec`, viết vào `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" path spec.md`. Spec nói **làm gì và tại sao**, không nêu công nghệ (trừ mục Thiết kế nếu practice bật).
   - Mỗi yêu cầu FR có ít nhất một tiêu chí nghiệm thu AC dạng Cho/khi/thì.
   - Chỗ chưa rõ ghi `[NEEDS CLARIFICATION: câu hỏi]`, rồi **hỏi người dùng** (tối đa 5 câu, có gợi ý đáp án). Có câu trả lời thì ghi vào spec và xoá dấu.
4. Practice pha **Spec**: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" practices spec`. Với mỗi dòng practice in ra: gọi skill ghi trong `[skill flowkit:...]` bằng Skill tool, nói rõ practice id cần làm (vd `design-review`), làm theo skill đó. Practice không có skill thì làm theo mô tả.
   Practice `decision-picks` bật và còn điểm người phải quyết: viết `choices.md`, chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" choices`, rồi chờ người chọn (skill `flowkit:presenting-choices`). Người chọn xong thì ghi mục `## Lựa chọn đã chốt` vào spec.md trước khi soát spec.
   Rồi practice pha **Spec review**: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" practices spec_review`, làm giống vậy. Sửa spec theo phát hiện đã xác nhận.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" done spec`. CHƯA XONG thì sửa rồi chạy lại.
6. Nếu lane cần duyệt spec: nói người dùng xem spec và duyệt trên board (`/flowkit:board`) hoặc `/flowkit:approve spec`. Chưa duyệt thì không sang plan. Rồi chờ ngầm bằng `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" wait` (chạy nền, xem RULES.md).

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
