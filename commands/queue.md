---
description: Xem mọi việc đang chờ người (duyệt, chọn quyết định, phân loại sự cố, merge PR, plan đêm), cũ nhất trước
argument-hint: "[--html]"
---

Đối số: `$ARGUMENTS`

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" queue` (thêm `--html` thì sinh `.flow/queue.html` để mở trên trình duyệt).
2. Tóm tắt cho người dùng: việc nào chờ lâu nhất, việc nào đang chặn Claude làm tiếp. Mỗi việc kèm cách làm: nút trên board (`/flowkit:board`, tab **Việc của tôi**) hoặc lệnh có dấu `!` để họ tự gõ.
3. Không tự làm các việc này: chúng là quyết định của người (deny rule chặn `approve`, `reject`, `triage`, `pick`, `night approve`).
