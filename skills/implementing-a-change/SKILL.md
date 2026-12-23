---
name: implementing-a-change
description: "Practice flowkit test-first ở bước Build: mỗi hành vi có test được thấy đỏ đúng lý do trước khi có code. Dùng khi /flowkit:build chạy và practice test-first bật."
---

# implementing-a-change

**Mục đích:** mỗi test mới chứng minh được hành vi mà nó nói tới. Test chưa từng đỏ có thể là test rỗng: nó xanh cả khi code sai.

**Điều cần đạt** với mỗi hành vi trong tasks.md:
- Có test diễn đạt hành vi đó, tên hoặc mô tả dẫn tới AC/FR.
- Test được chạy và thấy **fail vì thiếu hành vi**, không phải vì lỗi cú pháp, import sai hay thiếu fixture, trước khi có code làm nó xanh.
- Sau đó test xanh, và test của module vẫn xanh.

Thứ tự task, cỡ mỗi vòng, lúc nào refactor, có giao task cho sub-agent hay không (task `[P]` chạm file rời nhau thì làm song song được): bạn tự chọn theo code thực tế.

Task không cần test (đổi config, đổi tên) thì ghi trong dòng task `(không test: <lý do>)` để người review biết đó là chủ ý.
