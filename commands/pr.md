---
description: Mở pull request cho thay đổi và gắn link vào board (chỉ khi người dùng đồng ý)
argument-hint: "[id thay đổi] [url PR nếu đã có]"
---

Đối số: `$ARGUMENTS`. Có id thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" use <id>` trước.

PR là bước cuối, sau khi mọi task, check và review đã xong. Tách nhánh, commit, push đều nằm ở đây.

0. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" gate pr`. Bị CHẶN thì báo còn thiếu bước nào rồi dừng, không commit hay mở PR.
   Lệnh in dòng `Hub:` thì đây là hub nhiều repo: làm theo mục **Hub nhiều repo** ở dưới, bỏ qua bước 1–6.
1. Có sẵn URL PR trong đối số: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr <url>` rồi xong.
   `pr.engine` trong `.flow/config.json` là `ship`: không tự mở PR. Đang ở nhánh mặc định thì hỏi người dùng để tách nhánh và chạy lại `gate pr` như bước 2. Bảo người dùng gõ `/ship` (chỉ người gõ được; nó commit, push, mở PR và review), và `/steward` nếu muốn Claude theo dõi CI và góp ý review cho tới khi merge. Sau đó chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr-sync`: flow.py tự tìm PR theo nhánh của thay đổi. Rồi dừng.
2. Không: hỏi người dùng có muốn commit, push và mở PR không. Chỉ làm khi họ đồng ý.
   Đang ở nhánh mặc định (main/master/develop) thì tách nhánh trước: `git switch -c <kind>/<slug>` mang theo mọi thay đổi chưa commit. Chạy lại `gate pr` để flow.py ghi nhánh mới. `git status` trước khi commit: chỉ thêm file của thay đổi này và `.flow/` của nó, file lạ thì hỏi.
3. Mô tả PR lấy từ spec.md (vấn đề, kết quả, AC) và review.md (verdict, check), ghi mức rủi ro, và một dòng `Flowkit-Change: <thư mục thay đổi>` (commit message cũng thêm dòng này), để từ commit tìm lại được spec và review (`flow.py which <sha>`). Dùng `gh pr create` nếu là GitHub.
4. Practice pha PR (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" practices pr`), vd `ci-green` → skill `flowkit:verifying-a-change`.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr <url>`. Thay đổi **ở lại bước Pull request** cho tới khi PR được merge thật.
6. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr-sync` đọc trạng thái PR và CI qua `gh`. CI fail thì sửa, push lên nhánh của PR (người dùng đã đồng ý push ở bước 2), chạy lại pr-sync. PR merged thì flow.py tự chuyển sang Merged.
   pr-sync ghi lại commit đầu của PR và merge commit vào status.json.
   Không có `gh`: nhờ người dùng tự đánh dấu khi đã merge, bằng cách gõ `! python3 <đường dẫn plugin>/scripts/flow.py merged --commit <merge commit>` (bạn không được chạy `merged`).

## Hub nhiều repo
Một thay đổi, mỗi repo con có sửa một PR. flow.py tự commit, đẩy và mở PR; **không** tự chạy `git commit`, `git push`, `gh pr create` trong repo con: cách đó sẽ kéo cả việc dở có sẵn vào PR.
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr-plan`: xem trước, chưa đẩy gì. Bị CHẶN thì báo nguyên văn lý do và hỏi người dùng chọn cách nào:
   - nhánh đích chưa có trên remote: người dùng đẩy nhánh đó, hoặc chọn nhánh khác (`pr-plan --base <repo>=<nhánh>`);
   - file không tách được khỏi việc dở có sẵn: người dùng commit và đẩy phần dở trước, hoặc đồng ý đưa nguyên file vào PR (`pr-plan --take <repo>/<file>`). Không tự chọn `--take`: nó đưa cả việc dở của người dùng vào PR.
2. Sửa `pr.md` (đường dẫn lệnh in ra) thành mô tả PR: vấn đề, kết quả, AC, verdict, mức rủi ro. Không cần ghi link các PR anh em và dòng `Flowkit-Change`, flow.py tự thêm. Chạy lại `pr-plan` để lấy mã mới.
3. Cho người dùng xem: mỗi repo, nhánh → nhánh đích, danh sách file, và **mọi dòng `!`**. Có dòng "vùng critical" thì nói rõ người cần đọc kỹ phần đó. Có dòng "đổi SAU khi review xong" thì soát lại phần đó trước. Hỏi một lần có tạo hết các PR không. Đồng ý thì `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr-push <mã>`. Báo mã đã đổi thì xem lại từ bước 1.
4. Lỗi giữa chừng: xử lý nguyên nhân rồi chạy lại `pr-plan` và `pr-push`; repo đã xong không bị đẩy lại.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr-sync` đọc PR và CI của mọi repo. CI fail: sửa code trong repo con, chạy check, rồi lại `pr-plan` và `pr-push` (thêm commit vào PR đang mở). Mọi PR merge thì thay đổi mới sang Merged.
6. Sau khi merge, code vẫn nằm chưa commit trong repo con, vì PR được dựng riêng. flow.py in hướng dẫn dọn trước khi `git pull`; không tự xoá file của người dùng.
Mở PR bằng tay thì gắn từng cái: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr <url> --repo <repo>`.

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
