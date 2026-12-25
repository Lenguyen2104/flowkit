---
description: Biến một sự cố production (alert, lỗi khách báo) thành thay đổi: điều tra chỉ đọc, viết intent, chờ người phân loại
argument-hint: "<mô tả sự cố> [--source <link alert>] [--severity low|medium|high|critical]"
---

Đối số: `$ARGUMENTS`

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" incident "<tiêu đề ngắn>" --severity <mức> --source "<link hoặc nguồn>"`. Mặc định lane S; sự cố chạm vùng nhạy cảm thì `--risk critical --lane M`.
2. Điều tra **chỉ đọc**: log, dashboard người dùng đưa, code, `git log`. Không sửa code, không chạy lệnh ghi dữ liệu, không restart dịch vụ: người phải quyết định trước. Tìm thay đổi nghi gây lỗi bằng `git log` / `git blame` rồi `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" which <sha>`. Chắc chắn thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" fixes <id thay đổi đó>` (số đo chất lượng đếm nó là lỗi lọt); chưa chắc thì chỉ ghi nghi vấn trong intent.
3. Viết `intent.md` (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" path intent.md`), giữ nguyên mục `## Sự cố` flow.py đã ghi: Vấn đề (ai bị ảnh hưởng, từ lúc nào, bao nhiêu), nguyên nhân nghi ngờ **kèm bằng chứng** (dòng log, file:dòng, commit), cách sửa đề xuất và rủi ro của nó, Ngoài phạm vi. Chưa chắc thì nói chưa chắc.
4. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" done intent`.
5. Báo người dùng tóm tắt, và phân loại bằng nút trên board hoặc tự gõ: `! python3 <plugin>/scripts/flow.py triage fix|schedule|dismiss --note "..."` (sửa ngay / xếp lịch / bỏ qua). Bạn không chạy `triage`. Rồi chờ ngầm bằng `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" wait` (chạy nền, xem RULES.md).
6. Khi bản sửa đã merge: gợi ý người dùng thêm một ca eval cho reviewer từ thay đổi gây lỗi (`flow.py eval add --change <id gây lỗi> --bug ... --where file:dòng --source incident --confirmed-by <người>`) và một dòng vào REVIEW.md mục "Ví dụ lỗi nhóm từng bỏ sót".

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
