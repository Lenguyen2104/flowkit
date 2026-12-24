---
description: Khởi tạo flowkit cho dự án hiện tại (tạo .flow/, nhận diện stack, constitution)
argument-hint: "[tên dự án] [| north star]"
---

Khởi tạo flowkit cho dự án ở thư mục hiện tại. Đối số: `$ARGUMENTS`

1. Chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" init --name "<tên>" --north-star "<north star>"`. Không có tên thì bỏ `--name` (lấy tên thư mục).
2. Đọc JSON trả về. Xem `stack.checks` đã nhận diện; mở các file dự án (package.json scripts, composer.json scripts, Makefile, CI ...) để sửa `stack.checks` trong `.flow/config.json` cho đúng lệnh lint/test/build thật của dự án. Stack `unknown` thì hỏi người dùng lệnh test.
   JSON có `repos` là các thư mục con có git riêng thì đây là **hub nhiều repo**: hỏi người dùng danh sách repo đã đúng chưa, và khai check cho từng repo với `"cwd": "<repo>"` (tên check nên có tên repo, vd `api:test`). Check có `cwd` chỉ chạy khi thay đổi chạm repo đó.
3. Điền `.flow/constitution.md` từ những gì thấy trong repo: ngôn ngữ, framework, format và quy ước code, kiến trúc (kiểu, mẫu, ranh giới tầng, tham chiếu), nguyên tắc thiết kế (SOLID, design pattern đang dùng), cách test. Suy từ cấu trúc thư mục, file cấu hình tool (pint.json, phpstan.neon, deptrac.yaml, .eslintrc...), CLAUDE.md và code thật; chỉ ghi điều thấy được bằng chứng. Chỗ không chắc thì để nguyên dòng mẫu và hỏi người dùng (gộp thành một danh sách câu hỏi). Dòng mẫu không áp dụng thì xoá.
   - Dự án có skill riêng trong `.claude/skills/` (vd quy ước kiến trúc) thì hỏi người dùng có muốn gắn vào bước nào không; gắn bằng practice trong `.flow/config.json` có `"skill": "project:<tên>"`, `"phase"`, `"lanes"`, `"weight": "core"`.
   - `stack.setup` (nếu có) là lệnh runner đêm chạy trong worktree mới (cài thư viện, tạo .env từ .env.example). Kiểm tra nó khớp dự án; không chép `.env` thật vào đó.
4. Hỏi người dùng có muốn đổi `tier` (light/standard/strict, `flow.py tier <tên>`) và `pace` (careful/balanced/fast, `flow.py set pace <giá trị>`) không; mặc định standard + balanced.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" suggest all` in gợi ý deny rule (`.claude/settings.json`), CI, CODEOWNERS, bảo vệ nhánh. **Không tự ghi các file đó**: đưa nguyên văn cho người dùng tự dán. Nhắc họ khai báo `acceptance.cmd` (lệnh chạy test nghiệm thu) và đánh dấu `"fast": true` cho check nhanh (Stop hook chỉ chạy check nhanh).
6. Báo lại ngắn: stack, lệnh check, lane S/M/L, và cách mở board: `/flowkit:board`.

## Luật chung
Đọc `${CLAUDE_PLUGIN_ROOT}/RULES.md` một lần trong phiên nếu chưa đọc: duyệt là việc của người, không `--force`, không commit/push/PR khi chưa được bảo, theo constitution và code xung quanh, bị chặn thì dừng và ghi sổ vấn đề.
