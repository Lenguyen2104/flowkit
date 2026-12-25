---
description: Review diff so với spec và chất lượng code, ghi review.md với Verdict
argument-hint: "[id thay đổi]"
---

Đối số: `$ARGUMENTS`. Có id thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" use <id>` trước.

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" gate review`. Lệnh in mức rủi ro, chính sách review của nhóm (REVIEW.md nếu repo có), chế độ shadow nếu bật, và practice pha **Close** đang bật. Với mỗi dòng practice in ra: gọi skill ghi trong `[skill ...]` (của flowkit, của dự án hay plugin khác) bằng Skill tool, nói rõ practice id cần làm (vd `design-review`), làm theo skill đó. Practice không có skill thì làm theo mô tả.
2. Ghi diff của thay đổi ra file tạm: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" diff > <file tạm>` (gồm commit từ lúc bắt đầu, phần chưa commit và file mới; ở hub gộp mọi repo con). Ở hub, `gate review` báo repo CHƯA khai có file đổi: thuộc thay đổi này thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" repo-add <repo>` rồi lấy lại diff; không thuộc thì hỏi người dùng.
3. Có REVIEW.md thì đọc trước và đưa cho reviewer: đó là luật review của nhóm. Review theo hai trục: (a) từng tiêu chí nghiệm thu có được đáp ứng và có test chứng minh không, (b) lỗi, bảo mật, chất lượng code, kèm file:dòng. Practice `reviewer-agent` bật thì trục (b) do một reviewer **độc lập** làm, vì người viết code dễ bỏ qua lỗi của chính mình: `review.engine` là `code-review` và có skill `code-review` thì dùng nó; không thì một sub-agent mới (xem skill `flowkit:reviewing-a-change`). Lane S thì tự review.
   `review.mode` là `shadow`: chép nguyên các dòng `FINDING:` của reviewer độc lập vào `shadow-review.md` và **không sửa theo chúng**. Reviewer đang được thử ở chế độ chỉ quan sát: người so phát hiện của nó với lỗi thật về sau (`flow.py shadow`). Verdict dựa trên self-review và check.
4. Phát hiện nào đúng thì sửa (sửa không nhỏ thì chạy lại `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" check`); phát hiện nào sai thì bỏ và ghi lý do vào review.md.
5. Viết `review.md` theo `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" template review`. Có REVIEW.md thì thêm mục `## Theo REVIEW.md`: mỗi luật đạt, không đạt hay không áp dụng (flow.py kiểm có mục này). Diff có comment `shortcut:` (flow.py kiểm) thì thêm mục `## Shortcut`: mỗi cái chấp nhận được hay phải sửa, kèm lý do. Gợi ý bỏ bớt phạm vi (practice `lean-code`) thì ghi ở mục `## Có thể bỏ bớt`. Practice `ui-verify` bật và diff đổi file giao diện (flow.py kiểm) thì thêm mục `## Kiểm tra UI` theo skill `flowkit:verifying-ui`. Practice `proj-*-review` bật thì ghi phát hiện theo skill của dự án vào mục Chất lượng code. Dòng cuối `Verdict: PASS` chỉ khi mọi AC đạt và check xanh; không thì `Verdict: FAIL` + lý do.
   Practice `review-brief` bật (lane L, mọi thay đổi critical): viết `brief.md` cho người review rồi chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" brief` (skill `flowkit:writing-a-review-brief`).
6. PASS: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" done review`. Mức critical thì flow.py mở cổng người duyệt review.md: báo người dùng đọc brief (đường dẫn `brief.html`) rồi duyệt (`/flowkit:approve review`) trước khi sang PR. Rồi chờ ngầm bằng `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" wait` (chạy nền, xem RULES.md). Không thì gợi ý `/flowkit:pr`. FAIL: báo người dùng cần làm gì.

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
