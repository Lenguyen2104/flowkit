---
description: Lập plan kỹ thuật và chia tasks.md cho thay đổi đang làm (sau khi spec được duyệt)
argument-hint: "[id thay đổi] [stack / ràng buộc kỹ thuật / góp ý cần sửa]"
---

Đối số: `$ARGUMENTS`. Có id thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" use <id>` trước.

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" gate plan`. Bị CHẶN (vd chờ duyệt spec.md) thì báo và dừng.
2. Đọc `spec.md` (hoặc `intent.md` với lane S), constitution, decisions, và code thật của dự án. Stack lấy từ đối số hoặc constitution; ngôn ngữ nào cũng được.
3. Viết `plan.md` theo `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" template plan`: stack, kiến trúc, dữ liệu, contract, bảng đối chiếu FR → nơi làm → test chứng minh, rủi ro.
4. Practice pha Plan nếu có (lane M, L mặc định có `acceptance-first`: viết test nghiệm thu từ AC và chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" acceptance --red`, xem skill `flowkit:writing-acceptance-tests`): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" practices plan`, gọi skill ghi kèm. Lựa chọn khó đảo ngược (xem skill `flowkit:designing-architecture`): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" decide "<tiêu đề>"` rồi điền file nó in ra.
   Ở bước Plan mà còn từ hai điểm người nên quyết (thường gặp ở lane S, không có bước Spec): bày vào `choices.md` theo skill `flowkit:presenting-choices`, chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" choices` và chờ người chọn như skill đó ghi; chọn xong thì ghi mục `## Lựa chọn đã chốt` vào plan.md.
5. Viết `tasks.md` theo `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" template tasks`: task nhỏ, có thứ tự, test đi trước code, mỗi dòng `- [ ] Txxx ...` có file sẽ chạm.
6. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" done plan`. CHƯA XONG thì sửa rồi chạy lại.
7. Nếu lane cần duyệt plan: nhờ người dùng duyệt trên board hoặc `/flowkit:approve plan`, nói rõ họ duyệt **cả test nghiệm thu** (liệt kê file). Khi họ duyệt, flow.py khoá các file đó. Chưa duyệt thì không code. Rồi chờ ngầm bằng `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" wait` (chạy nền, xem RULES.md).

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
