---
description: Đưa dự án tới trạng thái dùng flowkit đầy đủ: chấm checklist, chốt convention, kiến trúc, design pattern, SOLID; tạo 3 skill riêng của dự án
argument-hint: "[nhóm cần làm lại: conventions | architecture | design | checks | all]"
---

Thiết lập flowkit cho dự án ở thư mục hiện tại. Đối số: `$ARGUMENTS` (trống là `all`; chỉ một nhóm thì chỉ làm nhóm đó ở bước 3–5 của skill).

1. Gọi skill `flowkit:setting-up-a-project` và làm theo từng bước.
2. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" doctor` ở đầu và cuối; báo bảng cuối cho người dùng.
3. Kết thúc bằng: đã chốt gì, file đã tạo/sửa, phần người dùng phải tự dán (in nguyên văn), mục còn thiếu.

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
