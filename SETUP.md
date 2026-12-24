# Checklist: đưa flowkit vào một dự án

**Cách nhanh:** gõ `/flowkit:init` rồi `/flowkit:setup`. Lệnh setup chấm checklist này bằng `flow.py doctor`, cùng bạn chốt convention, kiến trúc, design pattern, SOLID, tự làm những mục plugin được phép làm, và in sẵn phần bạn phải tự dán. Chạy lại `/flowkit:setup` (hoặc chỉ `flow.py doctor`) bất cứ lúc nào để xem còn thiếu gì. File này là danh sách đầy đủ để tra.

Đi từ trên xuống. Mục **Bắt buộc** thiếu thì flowkit chạy sai hoặc không an toàn; mục **Nên có** thiếu thì vẫn chạy nhưng luật chỉ là chữ; mục **Tuỳ chọn** dùng khi cần.
Cột "Ai làm": **Claude** là `/flowkit:init` tự làm (bạn chỉ soát lại); **Bạn** là việc plugin không được phép tự làm (dán quyền, cài CI, cài trên GitHub).

## 0. Một lần trên máy

| # | Việc | Ai làm | Cách |
|---|---|---|---|
| 0.1 | Cài flowkit | Bạn | `claude plugin marketplace add Lenguyen2104/flowkit` rồi `claude plugin install flowkit@flowkit` |
| 0.2 | `python3` 3.9+ và `git` | Bạn | `python3 --version`, `git --version` |
| 0.3 | Ponytail | **Không cần** | Đã chép sẵn trong flowkit (`vendor/ponytail/`). Cài plugin Ponytail riêng chỉ thêm hook đếm chi phí, flowkit không dùng |
| 0.4 | (nên có) Playwright cho kiểm tra UI | Bạn | Plugin Playwright MCP, hoặc trong dự án: `npm i -D @playwright/test && npx playwright install chromium` |

## 1. Khởi tạo trong dự án

| # | Việc | Ai làm | Cách |
|---|---|---|---|
| 1.1 | Dự án là git repo, đang ở nhánh sạch | Bạn | Runner đêm cần git (mỗi thay đổi một worktree, một nhánh). Hub nhiều repo: thư mục tổng không cần git, từng repo con phải có git và remote |
| 1.2 | Chạy init | Bạn gõ, Claude làm | `/flowkit:init <tên> \| <north star>`: tạo `.flow/`, nhận diện stack, điền constitution, hỏi lại chỗ không chắc |
| 1.2b | Chạy setup | Bạn gõ, Claude làm | `/flowkit:setup`: làm mục 2–4 dưới đây cùng bạn |
| 1.3 | Commit `.flow/` | Bạn | `config.json`, `constitution.md`, `decisions/`, `changes/` đi cùng repo; `.flow/.gitignore` đã bỏ file local |

## 2. Bắt buộc

| # | Việc | Ai làm | Ở đâu / cách | Vì sao |
|---|---|---|---|---|
| 2.1 | Lệnh check đúng của dự án (format, lint, phân tích tĩnh, test, build) | Claude đề xuất, bạn soát | `stack.checks` trong `.flow/config.json` | Check là cổng cứng duy nhất máy tự kiểm; sai lệnh thì đỏ mãi hoặc xanh giả |
| 2.2 | Đánh dấu check nhanh | Bạn | `"fast": true` cho check chạy dưới ~1 phút (format, lint) | Stop hook chạy check nhanh mỗi lần Claude định dừng |
| 2.3 | Deny rule và ask rule | **Bạn dán** | `flow.py suggest settings` → `.claude/settings.json` | Chặn đọc `.env`, `push --force`, Claude tự duyệt (`approve`, `pick`...), hỏi trước khi `git push` hay đăng artifact. Plugin không được mang sẵn quyền |
| 2.4 | Test chạy trên dữ liệu riêng | Bạn | DB test riêng (Laravel: sqlite `:memory:` trong `phpunit.xml`), không trỏ vào DB có dữ liệu thật | Lượt chạy đêm ở auto mode có thể chạy migrate/seed |
| 2.5 | Constitution phản ánh đúng dự án | Claude điền, bạn soát | `.flow/constitution.md`: stack, format và quy ước, kiến trúc, nguyên tắc thiết kế, kiểm thử, ranh giới | Spec, plan, build, review đều đọc file này |
| 2.6 | (nếu chạy đêm) Lệnh chuẩn bị worktree | Claude đề xuất, bạn soát | `stack.setup`: cài thư viện, tạo `.env` từ `.env.example`. Không chép `.env` thật | Worktree mới không có `vendor/`, `node_modules/`, `.env` |

## 2b. Chuẩn của dự án (convention, kiến trúc, thiết kế)

`/flowkit:setup` hỏi bạn từng nhóm, mỗi đề xuất kèm bằng chứng `file:dòng` từ code, bạn chọn giữ / sửa / bỏ. Kết quả ghi hai tầng: luật ngắn trong `constitution.md`, chi tiết và ví dụ trong 3 skill của dự án.

| Nhóm | Ghi vào | Gắn vào bước |
|---|---|---|
| Format, đặt tên, idiom, xử lý lỗi | `.claude/skills/<dự án>-conventions/SKILL.md` | Build (viết code), Close (soát diff) |
| Kiểu kiến trúc, mẫu kiến trúc, tầng và ranh giới, khung/tham chiếu | `.claude/skills/<dự án>-architecture/SKILL.md` + decision record | Plan (đặt task đúng tầng), Close |
| SOLID, design pattern đang dùng, những gì tránh | `.claude/skills/<dự án>-design/SKILL.md` | Build, Close |

Tạo khung tay: `flow.py project-skills`. `flow.py doctor` báo skill còn chỗ `[[...]]` chưa điền.

## 3. Nên có

| # | Việc | Ai làm | Ở đâu / cách |
|---|---|---|---|
| 3.1 | Biến luật thành check máy kiểm được | Bạn cài tool, Claude thêm check | Format (pint, prettier), phân tích tĩnh (phpstan/larastan, eslint, mypy), ranh giới tầng (deptrac, phparkitect, dependency-cruiser) → `stack.checks`. Luật nào kiểm được bằng máy thì đừng để chỉ là chữ |
| 3.2 | Test nghiệm thu | Bạn | `acceptance.paths` (vd `tests/Feature/Acceptance/**`) và `acceptance.cmd` trong config. Lane M/L viết test này trước, flowkit khoá sau khi duyệt plan |
| 3.3 | Quyết định kiến trúc đã có | Claude ghi, bạn duyệt | `/flowkit:decide <tiêu đề>` cho mỗi lựa chọn lớn đã chốt (kiểu kiến trúc, kho dữ liệu, xác thực). Spec dẫn link, khỏi hỏi lại |
| 3.4 | Chính sách review của nhóm | Bạn | `flow.py suggest review` in mẫu → `REVIEW.md` ở gốc repo. Có file này thì review.md bắt buộc có mục "Theo REVIEW.md" |
| 3.5 | CI chạy cùng bộ check | **Bạn cài** | `flow.py suggest ci` → `.github/workflows/flowkit-check.yml`. Kiểm bản PHP/Node trong file |
| 3.6 | Bảo vệ nhánh chính, CODEOWNERS | **Bạn cài** | `flow.py suggest branch`, `flow.py suggest codeowners` |
| 3.7 | Chọn mức soát | Bạn | `flow.py tier light\|standard\|strict`, `flow.py set pace careful\|balanced\|fast`. Mặc định standard + balanced |
| 3.8 | Kiểm tra UI | Claude điền, bạn soát | `ui_verify.start` (lệnh chạy app, vd `php artisan serve --port=8123`) và `ui_verify.url` trong config; `ui_verify.paths` là các file tính là giao diện |

## 4. Tuỳ chọn

| # | Việc | Cách |
|---|---|---|
| 4.1 | Thêm skill riêng khác (ngoài 3 skill chuẩn) | Tạo `.claude/skills/<tên>/SKILL.md`, thêm practice vào `.flow/config.json`: `{"id":"arch-rules","name":"Luật kiến trúc","phase":"build","skill":"project:<tên>","weight":"core","lanes":["S","M","L"],"what":"..."}`. Gate báo nếu thiếu file |
| 4.2 | Bật/tắt practice theo lane | Board → tab Workflow, hoặc sửa `lanes` trong config |
| 4.3 | Chạy đêm | `night` trong config: số giờ, số thay đổi, `budget_usd` (nên đặt trần), `model` |
| 4.4 | Reviewer ở chế độ shadow | `"review": {"mode": "shadow"}` khi chưa tin reviewer; so phát hiện với lỗi thật bằng `flow.py shadow` |
| 4.5 | Eval cho reviewer | `flow.py eval add ...` từ lỗi thật đã gặp, `flow.py eval run` khi đổi luật hay model |
| 4.6 | Chạy trên cloud | `flow.py suggest cloud`, `flow.py vendor` rồi commit `.flowkit/` |
| 4.7 | Tắt Stop hook | `"stop_hook": {"enabled": false}` nếu check nhanh vẫn quá chậm |

## 5. Mẫu cho Laravel

`.flow/config.json` (phần liên quan):

```json
"stack": {
  "name": "laravel",
  "checks": [
    {"name": "format", "cmd": "./vendor/bin/pint --test", "fast": true},
    {"name": "analyse", "cmd": "./vendor/bin/phpstan analyse --no-progress"},
    {"name": "architecture", "cmd": "./vendor/bin/deptrac analyse --no-progress"},
    {"name": "test", "cmd": "php artisan test"}
  ],
  "setup": [
    "composer install --no-interaction --prefer-dist --no-progress",
    "test -f .env || cp .env.example .env",
    "grep -q '^APP_KEY=base64:' .env || php artisan key:generate --no-interaction"
  ]
},
"acceptance": {"paths": ["tests/Feature/Acceptance/**"], "cmd": "php artisan test tests/Feature/Acceptance", "fast": true},
"ui_verify": {"start": "php artisan serve --port=8123", "url": "http://127.0.0.1:8123"}
```

Chỉ giữ check của tool dự án thật sự có (`init` tự lọc theo `composer.json`). Frontend có build thì thêm `npm ci` vào setup và check `npm run build`.

## 6. Kiểm tra đã xong

- [ ] `python3 <flowkit>/scripts/flow.py doctor` không còn mục "thiếu" ở nhóm Bắt buộc
- [ ] `python3 <flowkit>/scripts/flow.py check` chạy hết check, đều xanh trên nhánh chính
- [ ] 3 skill của dự án và constitution đã đọc lại, đã commit
- [ ] `.claude/settings.json` có deny rule (thử bảo Claude đọc `.env`: phải bị chặn)
- [ ] `.flow/constitution.md` không còn dòng mẫu "(vd: ...)" nào không áp dụng
- [ ] `/flowkit:board` mở được, tab Workflow hiện practice đúng ý
- [ ] Làm thử một thay đổi lane S nhỏ đi hết intent → pr (có đổi một file giao diện thì thấy mục Kiểm tra UI và ảnh trong brief)
- [ ] (nếu chạy đêm) `flow.py run --dry-run` in đủ lệnh setup và lệnh claude; chạy thử một đêm ngắn có `budget_usd`
