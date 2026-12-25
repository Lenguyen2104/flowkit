---
description: (Người dùng) duyệt hoặc yêu cầu sửa spec.md / plan.md / review.md / plan đêm, chọn quyết định, phân loại sự cố
argument-hint: "<spec|plan|review|night|triage|pick> [id thay đổi] [--reject \"góp ý\"]"
disable-model-invocation: true
---

Người dùng muốn duyệt. Đối số: `$ARGUMENTS`

Bạn **không** tự chạy lệnh duyệt: dự án có thể đã chặn `flow.py approve/reject` bằng deny rule để Claude không duyệt thay người.
Hãy in đúng một lệnh để người dùng tự gõ, với đường dẫn plugin thật (giá trị của `${CLAUDE_PLUGIN_ROOT}`):

- Duyệt spec/plan/review (review.md chỉ có cổng ở mức rủi ro critical): `! python3 <plugin>/scripts/flow.py approve <spec|plan|review>.md [--change <id>]`
- Yêu cầu sửa: `! python3 <plugin>/scripts/flow.py reject <spec|plan|review>.md [--change <id>] --note "góp ý"`
- Phân loại sự cố: `! python3 <plugin>/scripts/flow.py triage <fix|schedule|dismiss> [--change <id>] --note "lý do"`
- Hạ mức rủi ro hoặc lane: `! python3 <plugin>/scripts/flow.py risk <mức> --lower --why "lý do"` / `lane <S|M> --lower`
- Chọn quyết định trong choices.md: `! python3 <plugin>/scripts/flow.py pick <Q> <phương án> [--change <id>] [--note "ghi chú"]`, hoặc `pick --recommended` để nhận mọi đề xuất còn mở
- Duyệt plan đêm: `! python3 <plugin>/scripts/flow.py night approve` (hoặc `night reject --note "góp ý"`)

Dấu `!` ở đầu làm lệnh chạy thẳng trong phiên, không qua Claude. Cách khác: bấm nút trên board (`/flowkit:board`).
Sau khi người dùng chạy xong, `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" status` để báo bước tiếp. Phiên đang chạy nền `flow.py wait` thì nó tự báo để làm tiếp; không có thì chỉ làm bước tiếp khi người dùng bảo.
