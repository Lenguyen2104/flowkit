---
description: Soạn plan chạy qua đêm để người dùng duyệt (chưa chạy gì)
argument-hint: "[local|cloud] [ghi chú: thay đổi nào, tới bước nào, mấy giờ]"
---

Đối số: `$ARGUMENTS`. Bạn chỉ **soạn** plan. Người dùng duyệt, rồi tự khởi động runner.

0. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" night show`. Có dòng `Yêu cầu sửa:` nghĩa là người dùng đã trả plan lại: sửa chính plan đó theo góp ý bằng `night add` / `night remove` rồi sang bước 4. Chỉ `night new` khi góp ý đổi thứ thuộc cả plan (chế độ, số giờ, ngân sách), vì nó xoá danh sách việc và góp ý cũ: chép lại cả hai trước. Báo chưa có plan thì làm từ bước 1.
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" list` và `status --json` từng thay đổi đang mở. Chọn thay đổi chạy được qua đêm: không đang chờ duyệt, intent/spec rõ. Hỏi người dùng nếu đối số không nói rõ.
2. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" night new [--mode local|cloud] [--hours N] [--budget-usd X] [--no-commit]`.
3. Mỗi thay đổi: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" night add <id> --until <bước> [--minutes N] [--turns N]`. `--until` là bước runner **dừng trước**. Lane M/L đang ở spec thì runner sẽ dừng ở cổng duyệt spec, nên đặt `--until plan` là đủ.
4. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" night show` rồi đưa bảng cho người dùng, kèm: thay đổi nào sẽ dừng ở cổng duyệt nào, rủi ro bạn thấy.
5. Chế độ cloud: kiểm `.flowkit/` đã có và đã commit chưa; chưa thì nói người dùng chạy `flow.py vendor` rồi commit, và xem `flow.py suggest cloud`.
6. Dừng. Nói người dùng:
   - Duyệt: nút "Duyệt plan" ở tab Runner trên board, hoặc `! python3 <plugin>/scripts/flow.py night approve`.
   - Chạy thử: `python3 <plugin>/scripts/flow.py run --dry-run` (in lệnh, không chạy Claude).
   - Chạy thật, trong terminal để máy tự thức: `python3 <plugin>/scripts/flow.py run`.
   - Sáng xem tab Runner: báo cáo + sổ vấn đề. Code và tài liệu của mỗi thay đổi nằm trên nhánh `flowkit/night/<ngày>/<id>`; trước khi merge hoặc pull nhánh đó, chạy `flow.py night tidy` (bỏ bản làm việc ở dự án gốc khi nó giống hệt bản trên nhánh).

Duyệt plan và khởi động runner là việc của người dùng: plan đêm là thứ họ đồng ý cho chạy khi không có ai trực (deny rule cũng chặn `night approve`/`reject`).
