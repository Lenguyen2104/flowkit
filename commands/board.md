---
description: Mở Flow Board (kanban, bước, chờ duyệt, decision) trên trình duyệt
argument-hint: "[--static]"
---

Đối số: `$ARGUMENTS`

- Mặc định (live, có nút Duyệt): chạy nền `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" board --serve --open` (Bash với run_in_background). Báo người dùng địa chỉ `http://127.0.0.1:4377/`; board tự cập nhật mỗi 3 giây. Có việc đang chờ duyệt hay chọn mà phiên này chưa chờ ngầm thì chạy nền thêm `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" wait` (xem RULES.md), để bấm trên board là làm tiếp ngay. Cổng bận thì thêm `--port <số khác>`.
- `--static`: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" board --open` sinh `.flow/board.html` một file (không có nút duyệt, không tự cập nhật).
