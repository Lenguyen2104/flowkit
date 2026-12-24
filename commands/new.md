---
description: Tạo thay đổi mới (Intent) hoặc viết tiếp intent của thay đổi đang có
argument-hint: "<mô tả thay đổi> [--lane S|M|L] [--risk exploration|routine|critical]  hoặc  <id thay đổi>"
---

Đối số: `$ARGUMENTS`

**Nếu đối số là id/tên thư mục của thay đổi đã có** (vd `001` hoặc `001-user-follow`): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" use <id>` rồi làm tiếp từ bước 4.

1. Chọn lane nếu người dùng chưa ghi: **S** sửa lỗi/chỉnh nhỏ (bỏ bước Spec, không cổng duyệt), **M** tính năng thường (duyệt spec và plan), **L** lớn/khó đảo ngược (thêm practice nặng hơn). Không chắc thì hỏi một câu.
2. Chọn mức rủi ro: nó quyết định người soát kỹ tới đâu, lane chỉ nói cỡ việc.
   - **exploration**: prototype, script dùng một lần. Người chỉ xem kết quả.
   - **routine** (mặc định): thay đổi thường, có test tốt. Người xem kết quả test và các phát hiện.
   - **critical**: thanh toán, xác thực, dữ liệu người dùng, khó đảo ngược. Người xem mọi bước, kể cả review.md trước PR; cần lane M hoặc L.
   Nghiêng về mức cao hơn khi không chắc: nâng lên thì ai cũng làm được, hạ xuống là quyết định của người (`--lower`).
3. Không ghi lane thì dùng `size` trong `.flow/config.json`. Đặt tiêu đề ngắn rõ nghĩa rồi chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" new "<tiêu đề>" --lane <S|M|L> --risk <mức> --risk-why "<một câu lý do>" --kind <feat|fix|chore|refactor|docs>`. Thay đổi này sửa lỗi của một thay đổi đã merge thì thêm `--fixes <id>` (số đo chất lượng đếm nó).
   Hub nhiều repo (`repos` trong `.flow/config.json` là các thư mục con có git riêng): thêm `--repo <tên>` cho từng repo mà thay đổi chạm. Không ghi thì tính mọi repo. Chưa chắc thì khai những repo đã rõ, sau thêm bằng `flow.py repo-add <tên>`. Tạo thay đổi **trước khi** sửa code: flow.py chụp hiện trạng lúc này để tách việc dở có sẵn ra khỏi review và PR.
   Có ticket ở nơi khác thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" link <url> --kind ticket` để hai bên trỏ nhau.
4. Mở `intent.md` (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" path intent.md`), viết: Vấn đề, Kết quả mong muốn, Ngoài phạm vi, dựa trên yêu cầu và những gì đọc được trong code. Điều không biết thì hỏi người dùng, đừng bịa.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" done intent`. Nếu báo CHƯA XONG thì sửa theo lý do rồi chạy lại.
6. Báo người dùng một dòng (kèm lane và mức rủi ro) + bước tiếp (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" status`).

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
