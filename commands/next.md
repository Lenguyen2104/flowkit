---
description: Làm tiếp bước kế của thay đổi đang làm (tự chọn spec/plan/build/review/pr)
argument-hint: "[id thay đổi]"
---

Đối số: `$ARGUMENTS`. Có id thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" use <id>` trước.

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" status --json`.
2. `next.blocked` là true: báo người dùng đang chờ gì (vd duyệt spec.md) và cách duyệt. Rồi chờ ngầm bằng `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" wait` (chạy nền, xem RULES.md) và kết thúc lượt; họ phản hồi thì làm tiếp. Đang chờ merge PR thì chỉ báo rồi dừng.
3. Không bị chặn: làm đúng bước `stage` theo hướng dẫn của lệnh tương ứng trong plugin này
   (intent → `/flowkit:new`, spec → `/flowkit:spec`, plan → `/flowkit:plan`, build → `/flowkit:build`, review → `/flowkit:review`, pr → `/flowkit:pr`).
   Đọc file lệnh đó ở `${CLAUDE_PLUGIN_ROOT}/commands/<bước>.md` và làm theo.
4. Đọc `pace` trong `.flow/config.json`:
   - `careful`: làm **một** bước rồi dừng, báo người dùng.
   - `balanced` (mặc định): làm tiếp các bước cho tới cổng duyệt kế tiếp hoặc tới khi cần hỏi người dùng.
   - `fast`: như balanced, và tự sang bước review/pr khi cổng do flow.py kiểm đã qua; vẫn dừng ở cổng người duyệt và trước mọi thao tác commit/push.
   Ở cả ba pace, dừng và chờ ngầm ở cổng người duyệt (kể cả `careful`: người duyệt nghĩa là cho làm bước kế): đó là chỗ người quyết định hướng đi, và flow.py cũng không cho bước sau bắt đầu khi chưa duyệt.

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
