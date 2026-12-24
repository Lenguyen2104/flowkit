---
description: Làm các task trong tasks.md tới khi test nghiệm thu và check của stack xanh
argument-hint: "[id thay đổi] [ghi chú]"
---

Đối số: `$ARGUMENTS`. Có id thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" use <id>` trước.

**Mục tiêu:** code đáp ứng plan.md, chứng minh bằng test. **Xong khi** (flow.py kiểm ở `done build`):
- mọi task trong tasks.md là `[x]`;
- `flow.py check` pass hết, gồm cả test nghiệm thu nếu có;
- test nghiệm thu giữ nguyên như lúc người duyệt plan.

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" gate build`. Bị CHẶN (vd chờ duyệt plan.md) thì báo và dừng. Lệnh in kèm practice đang bật; dòng nào có `[skill flowkit:...]` thì gọi skill đó bằng Skill tool, nói rõ practice id. Practice không có skill thì làm theo mô tả.
2. Đọc plan.md, tasks.md, constitution. Code thẳng trên thư mục đang mở: không tách nhánh, commit hay hỏi về PR ở bước này. Những việc đó dồn về `/flowkit:pr`, khi code và review đã xong.
3. Làm các task theo cách bạn thấy hợp lý. Những điều có lý do phải giữ:
   - Practice `test-first` bật: test của một hành vi phải được thấy **đỏ đúng lý do** trước khi có code cho nó. Test chưa từng đỏ thì không chứng minh được gì. Chi tiết trong skill `flowkit:implementing-a-change`.
   - Đánh `[x]` trong tasks.md khi một task xong: board và runner đọc file này để biết tiến độ.
   - Việc phát sinh ngoài danh sách thì thêm dòng vào tasks.md trước, để người duyệt plan thấy phạm vi đã đổi.
   - Practice `lean-code` bật: viết thay đổi nhỏ nhất mà vẫn đủ, theo skill `flowkit:writing-lean-code` (dùng plugin Ponytail nếu đã cài). Plan đã duyệt vẫn thắng: không bỏ task nào; chỗ cố ý làm tắt ghi comment `shortcut: <giới hạn>, <khi nào nâng cấp>`.
   - Practice kiểm thử ranh giới (integration, e2e, fuzzing, contract diff) nếu bật: skill `flowkit:testing-boundaries`.
   - Hub nhiều repo: chỉ sửa trong các repo đã khai. Cần chạm repo khác thì `flow.py repo-add <tên>` trước khi sửa. Không commit, đổi nhánh hay pull trong repo con giữa chừng: PR sẽ dính thêm phần đó.
4. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" check` (trong lúc làm có thể dùng `check --fast`). Fail thì sửa code. Lệnh check sai (không phải code sai) thì sửa `stack.checks` và báo người dùng.
   Test nghiệm thu bị khoá khi người duyệt plan, vì nó là thứ người đã đồng ý: không sửa, không xoá (`flow.py acceptance` xem danh sách). Thấy test sai thật thì dừng và báo người dùng để họ yêu cầu sửa plan.
   Stop hook của flowkit không cho kết thúc lượt khi mọi task đã `[x]` mà check còn fail; lý do nó trả về là output của check.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" done build`, rồi báo người dùng ngắn gọn: đã làm gì, check, bước tiếp là `/flowkit:review`.

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
