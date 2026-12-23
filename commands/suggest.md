---
description: In gợi ý cấu hình an toàn để tự dán: deny rule, CI, CODEOWNERS, bảo vệ nhánh, chạy cloud
argument-hint: "[all|settings|ci|codeowners|branch|cloud]"
---

Chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" suggest $ARGUMENTS` (không có đối số thì `all`).
Đưa nguyên văn kết quả cho người dùng, kèm một câu cho mỗi mục: dán vào đâu, chặn được gì.
**Không tự ghi** `.claude/settings.json`, `.github/` hay bất cứ file nào trong số đó: người dùng tự dán.
Nói rõ giới hạn: deny rule của Bash chỉ so khớp chữ trong lệnh nên lách được; flow.py vẫn kiểm cổng và khoá test nghiệm thu bằng mã băm.
