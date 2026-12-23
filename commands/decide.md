---
description: Ghi một decision record (MADR) cho lựa chọn khó đảo ngược
argument-hint: "<tiêu đề quyết định>"
---

Đối số: `$ARGUMENTS`

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" decide "<tiêu đề>"`. Lệnh in đường dẫn file mới (gắn vào thay đổi đang làm nếu có).
2. Điền file: bối cảnh, các phương án đã cân nhắc (ít nhất 2), phương án chọn và lý do, hệ quả. Hỏi người dùng ai là người quyết.
3. Để `Status: proposed`. Chỉ đổi thành `accepted` khi người dùng nói đồng ý.
