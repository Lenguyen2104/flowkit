# flowkit

Một "Spec Kit" đơn giản cho Claude Code, dùng được với mọi ngôn ngữ, kèm **Flow Board** để theo dõi.

```
Intent → Spec → Plan → Build (test trước) → Review → Pull request → Merged
            ↑ người duyệt   ↑ người duyệt
```

> **Trạng thái: 0.10.0, thử nghiệm.** `flow.py` và các cổng đã được test bằng kịch bản, nhưng luồng đầy đủ chưa được kiểm chứng với Claude thật. Hãy thử một thay đổi nhỏ trước, và chưa nên chạy qua đêm trên dự án quan trọng.

## Cài

Cần Claude Code, `git` và `python3` 3.9+. Không cần cài thư viện Python nào. Có `gh` thì flowkit đọc được trạng thái PR và CI.

```bash
claude plugin marketplace add Lenguyen2104/flowkit
claude plugin install flowkit@flowkit
```

Mở phiên Claude Code mới để nạp plugin, rồi gõ `/flowkit:` để xem danh sách lệnh.

## Bắt đầu nhanh

Các lệnh `/flowkit:...` gõ trong Claude Code, tại thư mục dự án (là git repo).

**Một lần cho mỗi dự án**

1. `/flowkit:init`: tạo `.flow/`, đoán lệnh lint/test/build. Soát lại `stack.checks` trong `.flow/config.json`: sai lệnh thì check đỏ mãi hoặc xanh giả.
2. `/flowkit:setup`: chốt convention, kiến trúc, cách thiết kế với bạn và tạo 3 skill riêng của dự án.
3. **Dán deny rule**: gõ `/flowkit:suggest settings`, rồi tự dán kết quả vào `.claude/settings.json` (đã có file thì gộp vào). Thiếu bước này thì việc Claude không tự duyệt thay bạn chỉ là lời dặn, không có gì chặn.
4. Commit `.flow/`, `.claude/settings.json` và `.claude/skills/` (có thể để tới PR đầu tiên).

**Thay đổi đầu tiên** (lane S: sửa nhỏ, không có cổng duyệt)

```
/flowkit:new sửa lỗi tổng tiền giỏ hàng bị âm --lane S
/flowkit:next
```

`/flowkit:next` tự làm các bước kế: plan → build → review, và dừng khi cần bạn. Claude hỏi bạn trước khi commit, push và mở PR. Bạn merge PR xong thì gõ `/flowkit:pr` để cập nhật trạng thái.

**Tính năng thường** (lane M: bạn duyệt spec và plan)

```
/flowkit:new thêm mã giảm giá cho giỏ hàng --lane M
/flowkit:next            viết spec, dừng chờ bạn
/flowkit:approve spec    in lệnh duyệt để bạn tự gõ
/flowkit:next            viết plan và test nghiệm thu, dừng chờ bạn
/flowkit:approve plan
/flowkit:next            build → review → PR
```

- **PR là bước cuối.** Từ intent tới review, Claude làm ngay trên thư mục đang mở, không tách nhánh, không commit, không push. Git trên máy chỉ dùng để so diff khi review. Xong hết mới tới `/flowkit:pr`: tách nhánh, commit, push, mở PR, và hỏi bạn trước. (Chạy đêm là ngoại lệ: runner commit lên nhánh riêng trên máy, không push.)
- Claude có thể đưa ra các câu hỏi thiết kế để bạn chọn trước khi chốt spec: chọn trên board hoặc gõ `/flowkit:approve pick`.
- Muốn yêu cầu sửa: `/flowkit:approve spec --reject "góp ý"`.
- Không muốn gõ lệnh duyệt: mở `/flowkit:board` và bấm **Duyệt**. Phiên Claude đang chờ sẽ tự làm tiếp ngay; bấm **Yêu cầu sửa** thì nó sửa theo ghi chú rồi trình lại. Cần để phiên đó mở (board ghi rõ có phiên nào đang chờ không); đã đóng thì mở lại và gõ `/flowkit:next`.
- Không nhớ đang ở đâu: `/flowkit:status`. Xem mọi việc đang chờ bạn: `/flowkit:queue`.

### Nhiều repo: một thay đổi, mỗi repo con một PR

Thư mục tổng chứa nhiều git repo con (vd `api/`, `web/`) thì chạy `/flowkit:init` ở thư mục tổng. Bản thân thư mục tổng không cần là git repo. `repos` trong `.flow/config.json` liệt kê tên các thư mục con; check của repo nào thì ghi `"cwd": "<repo>"`.

```
/flowkit:new thêm mã giảm giá, chạm api và web --lane M
/flowkit:next            spec → plan → build → review cho cả hai repo cùng lúc
/flowkit:pr              xem trước, bạn đồng ý một lần, flowkit mở PR ở từng repo có sửa
```

- Mở Claude Code ở thư mục tổng. Repo con có `.flow/` riêng vẫn dùng độc lập được; lệnh chạy bên trong nó sẽ theo `.flow/` của nó.
- **Việc đang làm dở không lẫn vào PR.** Lúc tạo thay đổi, flowkit chụp hiện trạng từng repo con; review và PR chỉ lấy phần sửa sau đó, tách theo từng dòng. Chỗ không tách được (sửa trùng dòng với việc dở) thì flowkit dừng và hỏi, chưa đẩy repo nào.
- **Không đụng thư mục của bạn.** Commit được dựng riêng: không đổi nhánh, không stash, không động vào phần đã `git add`. Vì vậy sau khi merge, code vẫn nằm chưa commit trong repo con; flowkit in cách dọn trước khi `git pull`. Hook pre-commit của repo cũng không chạy cho commit này (CI vẫn chạy).
- **PR trỏ về nhánh repo con đang đứng lúc tạo thay đổi.** Nhánh đó phải có trên remote; đổi bằng `flow.py pr-plan --base <repo>=<nhánh>`.
- PR được gắn link chéo. CI đỏ hay cần sửa thêm thì `/flowkit:pr` thêm commit vào PR đang mở. Mọi PR merge xong thì thay đổi mới sang Merged.
- Cần `gh` đã đăng nhập. Chưa hỗ trợ chạy đêm, `ship`, và submodule nằm trong repo con. File chưa track mà không bị gitignore được chép vào `.git` của repo con cho tới khi thay đổi merge (không được push); thay đổi bỏ dở thì xoá bằng `flow.py repo-clean --change <id>`.
- Dán lại `/flowkit:suggest settings`: có thêm rule hỏi bạn trước khi `pr-push`.

Checklist đầy đủ cho một dự án (CI, bảo vệ nhánh, kiểm tra UI, mẫu Laravel) ở [SETUP.md](SETUP.md).

## Các lệnh

| Lệnh | Việc |
|---|---|
| `/flowkit:init [tên] \| [north star]` | Tạo `.flow/`, nhận diện stack, điền constitution |
| `/flowkit:setup [conventions\|architecture\|design\|checks\|all]` | Đưa dự án tới đủ checklist [SETUP.md](SETUP.md): chấm bằng `flow.py doctor`, chốt convention, kiến trúc, design pattern, SOLID với bạn, tạo 3 skill riêng của dự án, thêm check; in phần bạn phải tự dán. Chạy lại được bất cứ lúc nào |
| `/flowkit:new <mô tả> --lane S\|M\|L --risk <mức>` | Tạo thay đổi mới, chọn mức rủi ro, viết intent |
| `/flowkit:incident <sự cố>` | Sự cố production thành thay đổi: Claude điều tra chỉ đọc, viết intent; bạn phân loại sửa ngay / xếp lịch / bỏ qua |
| `/flowkit:metrics [--days N] [eval]` | Số đo: thời gian từng khâu, nút thắt, lead time, tỉ lệ revert; eval của reviewer |
| `/flowkit:spec` | Viết spec.md, hỏi lại chỗ chưa rõ, dừng chờ duyệt |
| `/flowkit:plan [stack]` | Viết plan.md + tasks.md, dừng chờ duyệt |
| `/flowkit:build` | Làm các task tới khi test nghiệm thu và check xanh (test mới phải từng đỏ) |
| `/flowkit:review` | Review diff so với spec, ghi review.md có `Verdict` |
| `/flowkit:pr [url]` | Mở PR (khi bạn đồng ý), gắn link, theo dõi CI; ở bước PR tới khi merge thật |
| `/flowkit:next` | Tự làm bước kế, dừng ở cổng duyệt |
| `/flowkit:approve spec\|plan\|review\|night\|triage\|pick [--reject "góp ý"]` | In lệnh `! flow.py approve ...` để **bạn** tự gõ (Claude không duyệt thay) |
| `/flowkit:suggest [all\|settings\|ci\|codeowners\|branch\|cloud\|review]` | In gợi ý deny rule, CI, CODEOWNERS, REVIEW.md để bạn tự dán |
| `/flowkit:night [local\|cloud]` | Claude soạn plan chạy qua đêm, bạn duyệt |
| `/flowkit:decide <tiêu đề>` | Ghi decision record (MADR) |
| `/flowkit:status [all]` | Xem trạng thái |
| `/flowkit:board [--static]` | Mở Flow Board |
| `/flowkit:queue [--html]` | Mọi việc đang chờ bạn (duyệt, chọn, phân loại sự cố, merge PR, plan đêm), cũ nhất trước |
| `/flowkit:share brief\|choices\|queue\|board [id]` | (**Chỉ bạn gõ**) đăng một trang lên artifact riêng tư; chia sẻ cho ai là việc bạn làm trên claude.ai |

## Practice và skill

Mỗi practice gắn một skill trong `skills/`, chạy ở một pha:

| Pha | Practice | Skill |
|---|---|---|
| Plan | Test nghiệm thu trước (M, L) | `writing-acceptance-tests` |
| Spec | Phần thiết kế trong spec · Decision record · Bản đồ quyết định · Prototype · Trang chọn quyết định (M, L) | `writing-a-spec`, `designing-architecture`, `prototyping`, `presenting-choices` |
| Spec review | Soát thiết kế · Thiết kế mù · Lăng kính phản biện | `reviewing-a-spec` |
| Build, test first | Test trước · Code gọn (Ponytail) · Check xanh · Integration · E2E · API fuzzing · Contract diff | `implementing-a-change`, `writing-lean-code`, `verifying-a-change`, `testing-boundaries` |
| Close | Kiểm tra UI bằng Playwright (S, M, L; khi diff đổi file giao diện) · Code review có sẵn · Bảng AC → test · Kiểm tra test từng đỏ · Reviewer độc lập hai trục · Soát góc rủi ro · Review brief (L, mọi critical) · Ghi bài học | `verifying-ui`, `reviewing-a-change`, `verifying-a-change`, `writing-a-review-brief` |
| Pull request | CI xanh | `verifying-a-change` |

Bật/tắt: trên board (tab Workflow, bản live) hoặc `flow.py practice <id> --lane M --on|--off|--reset`. Dự án tạo trước khi có một practice mới thì chạy `flow.py tier <tier đang dùng>` để thêm nó vào `.flow/config.json`.

**Code gọn (Ponytail)** bật mặc định cho mọi lane: ở bước Build, Claude viết thay đổi nhỏ nhất mà vẫn đủ, theo [Ponytail](https://github.com/DietrichGebert/ponytail) (MIT). Ponytail đã chép sẵn trong `vendor/ponytail/`, **không cần cài gì thêm**; máy có cài plugin Ponytail riêng thì flowkit dùng skill của plugin đó (nguồn và commit trong `vendor/ponytail/SOURCE.md`). Plan đã duyệt vẫn thắng: không bỏ task, không sửa test nghiệm thu, không dùng mức `ultra`. Chỗ cố ý làm tắt ghi `shortcut: <giới hạn>, <khi nào nâng cấp>`; flow.py gom chúng vào brief và đòi review.md nói từng cái. Cài cả plugin Ponytail thì có thêm hook đếm chi phí ghi vào `~/.config/ponytail/` và một webhook (mặc định trống, không gửi gì ra ngoài); flowkit không cần những phần đó.

## size · pace · tier

| | Giá trị | Tác dụng | Đổi |
|---|---|---|---|
| size | S / M / L | Lane mặc định khi `/flowkit:new` không ghi lane | `flow.py set size M` hoặc board |
| pace | careful / balanced / fast | `/flowkit:next` dừng sau mỗi bước / tới cổng duyệt / chạy liền, chỉ dừng ở cổng người duyệt | `flow.py set pace fast` hoặc board |
| tier | light / standard / strict | Bộ practice: chỉ lõi / mặc định / thêm practice nặng cho lane M. Nhãn "default" trên board so với tier này | `flow.py tier strict` hoặc board (chọn hai lần để xác nhận) |

## Lane

| Lane | Khi nào | Bước | Cổng duyệt |
|---|---|---|---|
| S | Sửa lỗi, chỉnh nhỏ | bỏ Spec | không |
| M | Tính năng thường | đủ | spec.md, plan.md |
| L | Lớn, khó đảo ngược | đủ + practice nặng (thiết kế mù, decision, e2e) | spec.md, plan.md |

Lane, cổng duyệt, practice và lệnh check đều sửa được trong `.flow/config.json`.

## Mức rủi ro

Lane nói cỡ việc; **mức rủi ro** nói người soát kỹ tới đâu. Soát mọi thay đổi như nhau thì nút thắt ở review không bao giờ hết: soát nhẹ việc rủi ro thấp để dành sức cho việc rủi ro cao.

| Mức | Khi nào | Người soát | flowkit làm gì (mặc định, sửa ở `risk.levels`) |
|---|---|---|---|
| exploration | prototype, script dùng một lần | xem kết quả | tắt test nghiệm thu trước, verifier, reviewer độc lập, soát góc rủi ro |
| routine (mặc định) | thay đổi thường, có test tốt | xem kết quả test và các phát hiện | theo lane |
| critical | tiền, xác thực, dữ liệu người dùng, khó đảo ngược | xem mọi bước, từ spec tới release | cần lane M/L; bật test nghiệm thu, reviewer độc lập, soát góc rủi ro, verifier, CI xanh; thêm cổng **người duyệt review.md** trước PR |

- `flow.py new ... --risk critical --risk-why "..."`, `flow.py risk [mức]`. Nâng lên ai cũng làm được; **hạ xuống cần `--lower`** (deny rule chặn Claude). `flow.py lane M` đổi lane, sang lane có bước đã bỏ qua thì quay lại bước đó.
- `risk.critical_paths` (vd `["src/payments/**", "migrations/**"]`): diff chạm các đường dẫn này mà thay đổi chưa ở mức critical thì `done build`/`done review` bị chặn. Đây là bộ phân loại rủi ro đơn giản, chạy bằng mã chứ không bằng lời dặn.

## Số đo (metrics)

`flow.py metrics [--days 30]` tính từ nhật ký sự kiện trong status.json (vào bước, xin duyệt, duyệt, PR, merge):

- **Tốc độ**: lead time median (tạo → merge). **Chất lượng**: tỉ lệ revert, và số thay đổi phải sửa tiếp (thay đổi khác có `--fixes` trỏ tới nó). Một số đo tốc độ luôn đi cùng một số đo chất lượng.
- **Thời gian theo khâu**: thời gian làm ở từng bước và thời gian **chờ người** (duyệt spec, plan, review, chờ merge), tách riêng. Khâu có median lớn nhất là **nút thắt**.
- Revert tự nhận từ commit `This reverts commit <sha>` khớp commit đã ghi của thay đổi, hoặc `flow.py reverted`.
- Mục tiêu: `metrics.lead_time_target_days`, `metrics.revert_rate_max`. Mốc: `flow.py metrics --save-baseline` (người lưu, ghi `.flow/metrics/baseline.json`). Có mốc hoặc mục tiêu thì in kết luận theo bảng 30 ngày: đạt tốc độ và revert không tăng → mở rộng; đạt tốc độ mà revert tăng → thêm test cho lỗi bị lọt; chưa nhanh hơn → xem lại nút thắt; chậm hơn và revert tăng → quay lại shadow.
- `flow.py metrics --change <id>`: số đo của một thay đổi. Board có tab **Metrics**.
- Thay đổi tạo trước 0.5.0 không có nhật ký: số đo dựng lại gần đúng từ history.

## Review: REVIEW.md, shadow, eval

- **REVIEW.md**: chính sách review của nhóm (`flow.py suggest review` in một mẫu). Có file này (gốc repo, `.github/` hay `docs/`) thì reviewer được đưa nó, và review.md phải có mục `## Theo REVIEW.md`.
- **Shadow**: `review.mode: "shadow"` thì reviewer độc lập chỉ ghi phát hiện vào `shadow-review.md`, Claude không sửa theo. `flow.py shadow` so các phát hiện đó với lỗi thật về sau (ca eval, revert, sửa tiếp). Reviewer bắt đủ lỗi người bắt được thì chuyển về `enforce`.
- **Eval cho reviewer** (`.flow/evals/reviewer/`): mỗi ca là một diff từng có lỗi thật, do người hiểu code xác nhận. `flow.py eval add --change <id> --bug "..." --where file:dòng --source revert|incident|fix-forward|review-miss|review-catch --confirmed-by <người>`. `flow.py eval run` cho reviewer (cùng prompt với reviewer thật, kèm REVIEW.md) xem từng diff và chấm: bắt được khi có phát hiện không phải nit chỉ đúng file, lệch không quá 10 dòng. Kết quả lưu ở `.flow/evals/runs/`, có model, mã băm prompt và REVIEW.md; lần sau sót ca lần trước bắt được thì cảnh báo. Chạy lại khi đổi luật, skill hay model. Có `/eval-builder` thì cũng dùng được để dựng ca từ PR cũ.
- **PR qua /ship**: `pr.engine: "ship"` thì flowkit bảo bạn gõ `/ship` (và `/steward` để theo dõi tới khi merge), rồi `flow.py pr-sync` tự tìm PR theo nhánh.

## Sự cố (khâu Maintain)

`flow.py incident "<chuyện gì>" --severity high --source <link alert> [--fixes <id gây lỗi>]` tạo thay đổi loại fix có mục `## Sự cố` trong intent. Claude điều tra chỉ đọc và viết intent; sau đó thay đổi bị chặn tới khi **người** chạy `flow.py triage fix|schedule|dismiss` (hoặc bấm nút trên board). `dismiss` đóng thay đổi. Số đo tính thời gian phát hiện → merge của sự cố. Sửa xong thì thêm một ca eval từ thay đổi gây lỗi.

## Nối với nơi khác

- Mỗi thay đổi ghi commit gốc (lúc tạo), commit đầu (xong build, review, từ PR) và merge commit (`pr-sync`, `merged --commit`).
- Commit và mô tả PR có dòng `Flowkit-Change: <thư mục thay đổi>`. `flow.py which <sha>` tìm ngược từ commit ra thay đổi.
- `flow.py link <url> --kind ticket|doc|incident|design` nối với ticket, tài liệu ở nơi khác: mỗi thứ một nguồn chính, hai bên trỏ nhau.

## Mọi ngôn ngữ

Phần lõi không biết gì về ngôn ngữ của dự án. Chỉ có một chỗ phụ thuộc stack là `stack.checks` trong `.flow/config.json`.
`init` tự đoán lệnh check theo file có trong repo (package.json, go.mod, pyproject.toml, Cargo.toml, pubspec.yaml, pom.xml, build.gradle, *.csproj, composer.json, Gemfile, mix.exs). Bạn sửa lại cho đúng:

```json
"stack": {
  "name": "go",
  "checks": [
    { "name": "vet",  "cmd": "go vet ./..." },
    { "name": "test", "cmd": "go test ./...", "timeout": 600 },
    { "name": "api",  "cmd": "go test ./...", "cwd": "services/api" }
  ]
}
```

## Flow Board

- `flow.py board --serve --open` mở board live ở `http://127.0.0.1:4377/`. Board tự cập nhật mỗi 3 giây, có nút **Duyệt** / **Yêu cầu sửa**. Chỉ nghe trên 127.0.0.1.
- `flow.py board --open` sinh một file `.flow/board.html` tĩnh để gửi cho người khác xem (không có nút duyệt).

Board có các tab: **Changes** (danh sách, thanh bước, bước tiếp + copy prompt, đang chờ ai, còn thiếu gì, tài liệu, mức rủi ro, commit, link, nút phân loại sự cố, tab con Lựa chọn và Brief), **Việc của tôi** (mọi việc chờ bạn, nút Mở), **Kanban** (lane × bước, chỉ hiện lane đang có việc), **Metrics** (lead time, revert, thời gian từng khâu tách làm / chờ người, nút thắt, kết luận), **Decisions & conventions** (decision + constitution), **Workflow** (7 pha × lane, bật/tắt practice, size/pace/tier, bảng mức rủi ro), **Runner** (plan đêm, nút Duyệt/Dừng, sổ vấn đề, báo cáo sáng).
Bộ lọc: Đang làm, Chờ duyệt, Bugs, Check fail, Merged, Đã đóng, Tất cả, theo lane, repository, tác giả, tìm kiếm.

## Trang cho người: chọn quyết định, review brief, hàng chờ

Ba trang HTML nằm **trên máy** (không gửi đi đâu), mở bằng trình duyệt hoặc trong board:

| Trang | Khi nào | Dùng một lần hay lâu dài |
|---|---|---|
| **Lựa chọn** (`choices.md` → `choices.html`) | Bước Spec/Plan còn điểm bạn nên quyết. Mỗi câu có bối cảnh, ≥2 phương án, ví dụ trong dự án, đề xuất của Claude kèm bằng chứng. Bạn chọn trên board live (tab Lựa chọn) hoặc `! flow.py pick Q1 B --note "..."`, `pick --recommended` để nhận mọi đề xuất. Chưa chọn xong thì không qua bước; chọn xong Claude ghi mục `## Lựa chọn đã chốt`. Sửa một câu sau khi chọn thì câu đó phải chọn lại. | một lần |
| **Review brief** (`brief.md` → `brief.html`) | Bước Review, lane L và mọi thay đổi critical. Claude viết phần giải thích; flow.py tự ghép file đổi (+/−), commit, check, tiêu chí nghiệm thu. Merge xong trang hiện "bản cũ". | một lần |
| **Việc của tôi** (tab trên board, `flow.py queue`, `queue --html`) | Mọi việc chờ bạn, cũ nhất trước, kèm nút hoặc lệnh. | lâu dài |

**Chia sẻ khi cần:** gõ `/flowkit:share <trang> [id]`. `flow.py share` sinh file trong `.flow/share/` chỉ gồm dữ liệu của trang đó, in ra trang gồm gì; Claude đăng lên artifact **chỉ bạn xem được** và nhớ slug để lần sau đăng vào cùng URL. Muốn người khác xem thì bạn tự bấm Share trên claude.ai. Lệnh có `disable-model-invocation`, Claude không tự gọi được; rule ask (`flow.py suggest settings`) hỏi bạn ở mỗi lần đăng; runner đêm chặn hẳn bằng `--disallowedTools`.

## File trong dự án

```
.flow/
├── config.json            # dự án, stack.checks, stack.setup, lanes, practices   (commit)
├── constitution.md        # nguyên tắc dự án                         (commit)
├── changes/001-slug/      # intent spec plan tasks review .md + status.json (commit)
├── decisions/0001-*.md    # decision record                          (commit)
├── metrics/baseline.json  # mốc số đo                                (commit)
├── evals/reviewer/*.json  # ca eval cho reviewer                     (commit)
├── evals/runs/*.json      # kết quả eval                             (commit)
├── runs/<ngày>/           # plan đêm, issues.md, report.md, logs/   (logs gitignore)
├── worktrees/             # worktree của runner                      (gitignore)
├── changes/*/brief.html, choices.html  # trang sinh ra               (gitignore)
├── share/                 # trang chuẩn bị để đăng + shares.json     (gitignore)
├── local.json             # thay đổi đang làm trên máy này           (gitignore)
└── board.html             # board tĩnh                               (gitignore)
```

## Cổng (do `flow.py` kiểm tra, không phải do Claude tự quyết)

| Bước xong khi | |
|---|---|
| intent / spec / plan | File có đủ, không còn `[[...]]`; spec không còn `[NEEDS CLARIFICATION`; tasks.md có ít nhất 1 task |
| plan (khi bật acceptance-first) | Có file test nghiệm thu, và `flow.py acceptance --red` đã xác nhận chúng đỏ trên đúng bộ file hiện tại |
| bắt đầu plan / build | spec.md / plan.md đã được người duyệt (nếu lane yêu cầu) |
| build | Mọi task `[x]`, mọi check pass, test nghiệm thu giống hệt lúc duyệt plan (so mã băm) |
| review | review.md có `Verdict: PASS`; có REVIEW.md thì có mục `## Theo REVIEW.md`; review.mode shadow thì có shadow-review.md |
| build / review (khi có `critical_paths`) | Diff không chạm vùng critical, hoặc thay đổi đã ở mức critical |
| spec / plan (khi đã trình choices.md ở bước đó) | Người đã chọn mọi câu, và spec.md / plan.md có mục `## Lựa chọn đã chốt` |
| review (khi bật review-brief) | Có brief.md, không còn `[[...]]` |
| review (khi diff có comment `shortcut:`) | review.md có mục `## Shortcut` |
| review (practice ui-verify, diff đổi file giao diện) | review.md có mục `## Kiểm tra UI`, và có ảnh trong `.flow/changes/<id>/ui/` hoặc dòng `Không kiểm được: <lý do>` |
| bắt đầu pr (mức critical) | review.md đã được người duyệt |
| bắt đầu mọi bước sau intent (sự cố) | Người đã phân loại "sửa ngay" |
| gắn link PR (`flow.py pr <url>`) | Thay đổi đã qua build và review |
| pr | Có link PR, PR đã **merge** (`flow.py pr-sync` đọc qua `gh`, hoặc bạn gõ `flow.py merged`); khi bật ci-green thì CI không fail |

Luật chung cho mọi lệnh nằm ở `RULES.md` (mỗi luật kèm lý do). Claude được dặn không tự chạy `approve` / `reject` và không dùng `--force` khi bạn chưa bảo. Muốn chặn hẳn: dán deny rule từ `flow.py suggest settings`.

## Rào an toàn

Lời dặn trong prompt không chặn được gì. flowkit chặn bằng các lớp:

| Lớp | Chặn gì | Cài |
|---|---|---|
| Deny rule trong `.claude/settings.json` | `.env`, `git reset --hard`/`clean`/`push --force`, `gh pr merge`, Claude chạy `flow.py approve/reject/merged/triage/pick/--force/--lower`, `metrics --save-baseline`, sửa `status.json`, mốc số đo, kết quả eval, `.claude/settings*.json`, hook | `flow.py suggest settings`, **bạn tự dán** (plugin không được phép mang theo permission rule) |
| Ask rule trong `.claude/settings.json` | `git push`, công cụ đăng artifact (`mcp__claude-artifacts__publish_*`, `edit_version`...): Claude Code hỏi bạn mỗi lần, kể cả trong auto mode. Không dùng deny vì deny chặn luôn cả `/flowkit:share` | `flow.py suggest settings`, bạn tự dán |
| Khoá test nghiệm thu | Sửa/xoá test nghiệm thu sau khi bạn duyệt plan, bằng bất cứ cách nào | Tự động: flow.py lưu mã băm lúc duyệt plan |
| Stop hook (`hooks/hooks.json`) | Claude kết thúc lượt khi mọi task `[x]` mà check nhanh còn fail. Chặn tối đa `stop_hook.max_blocks` (3) lần rồi nhả và ghi sổ vấn đề | Tự có khi cài plugin. Tắt: `"stop_hook": {"enabled": false}` hoặc `FLOWKIT_STOP_HOOK=0` |
| CI + bảo vệ nhánh | Merge khi check fail | `flow.py suggest ci`, `codeowners`, `branch`, bạn tự cài |

Giới hạn: deny rule của Bash chỉ so chữ trong lệnh nên lách được (vd gọi qua biến). Duyệt vẫn làm được: nút trên board, hoặc gõ `! python3 <plugin>/scripts/flow.py approve spec` (dấu `!` chạy thẳng, không qua Claude).

Check nhanh: đánh dấu `"fast": true` trong `stack.checks`; Stop hook chỉ chạy những check đó (`flow.py check --fast`). Test nghiệm thu khai báo ở `acceptance` (`paths`, `cmd`), tự thành check tên `acceptance`.

## Luật và skill riêng của từng dự án

Mỗi dự án có bộ luật riêng, nằm trong repo và commit cùng code:

| Muốn áp | Để ở | Ràng buộc |
|---|---|---|
| Format, phân tích tĩnh, ranh giới tầng (pint, phpstan, deptrac, eslint...) | `stack.checks` trong `.flow/config.json` | Cứng: check đỏ thì không qua cổng |
| Coding convention, kiểu và mẫu kiến trúc, tham chiếu, SOLID, design pattern | `.flow/constitution.md` (template có sẵn các mục) | Mềm: Claude đọc ở spec/plan/build, reviewer soát vi phạm |
| Lựa chọn kiến trúc khó đảo ngược | `.flow/decisions/` (`/flowkit:decide`) | Spec phải dẫn link; còn mở thì chặn plan |
| Luật review của nhóm | `REVIEW.md` | review.md bắt buộc có mục `## Theo REVIEW.md` |
| Skill riêng (vd `.claude/skills/laravel-architecture/`) | practice trong `.flow/config.json` | Bật/tắt theo lane và mức rủi ro như practice có sẵn |

`/flowkit:setup` làm hết bảng trên cùng bạn. `flow.py project-skills [--prefix tên]` tạo khung 3 skill `<tên>-conventions`, `<tên>-architecture`, `<tên>-design` trong `.claude/skills/` (có rồi thì giữ) và gắn 6 practice: kiến trúc ở Plan, convention và thiết kế ở Build, cả ba ở Close để soát diff. Skill nằm trong repo nên cả nhóm dùng chung, và Claude Code cũng tự gọi chúng ngoài flowkit. `flow.py doctor` chấm checklist (còn `[[...]]` trong skill, dòng mẫu trong constitution, thiếu deny rule, CI...).

**Kiểm tra UI** (practice `ui-verify`, bật mọi lane): diff đổi file khớp `ui_verify.paths` (Blade, Vue, TSX, CSS...) thì ở bước review Claude chạy app (`ui_verify.start`, `ui_verify.url`), dùng Playwright (plugin Playwright MCP nếu có, không thì `npx playwright` của dự án) đi qua từng AC có UI, chụp ảnh vào `.flow/changes/<id>/ui/` (gitignore, chỉ trên máy). Brief và board hiện ảnh. Không có Playwright thì Claude không tự cài mà ghi `Không kiểm được`.

Trường `skill` của practice: tên trần là skill của flowkit (`writing-spec` → `flowkit:writing-spec`); `project:<tên>` là skill của dự án trong `.claude/skills/<tên>/` (gate báo nếu chưa có file); tên có `:` khác (vd `ponytail:ponytail`) là skill của plugin khác, giữ nguyên. Ví dụ:

```json
{"id": "arch-rules", "name": "Luật kiến trúc", "phase": "build", "skill": "project:laravel-architecture",
 "weight": "core", "lanes": ["S", "M", "L"], "what": "Theo luật kiến trúc của dự án"}
```

**stack.setup**: lệnh runner đêm chạy một lần trong worktree mới, vì thư viện và `.env` không nằm trong git. Chạy lại khi danh sách lệnh đổi hoặc lần trước lỗi; lỗi thì ghi sổ vấn đề và bỏ qua thay đổi đó. Biến `FLOWKIT_HOME` trỏ về dự án gốc.

**PHP / Laravel**: `init` đọc `composer.json`: có `laravel/pint` (hoặc php-cs-fixer) thì thêm check `format`, có phpstan/larastan thì `analyse`, có deptrac thì `architecture`; Laravel (có file `artisan`) test bằng `php artisan test`. `stack.setup` mặc định `composer install`, Laravel thêm tạo `.env` từ `.env.example` và `key:generate` (không chép `.env` thật). Test nên chạy trên DB riêng (sqlite `:memory:` trong `phpunit.xml`), vì lượt chạy đêm ở auto mode có thể chạy migrate. Comment `shortcut:` nhận cả `// ...`, `# ...`, `/* ... */` và Blade `{{-- ... --}}`. Dự án đã init trước 0.7.1 thì sửa `stack` trong config tay hoặc `flow.py init --force` (ghi lại config, giữ changes/ và decisions/).

## Chạy qua đêm

```
/flowkit:night            Claude soạn .flow/runs/<ngày>/plan.json + plan.md
Board → Runner → Duyệt    hoặc: ! python3 <plugin>/scripts/flow.py night approve
python3 <plugin>/scripts/flow.py run --dry-run    in lệnh, không chạy Claude
python3 <plugin>/scripts/flow.py run              chạy thật (trong terminal)
```

- Plan chưa duyệt, hoặc bị sửa sau khi duyệt (so mã băm), thì runner từ chối chạy. Plan đã duyệt bị khoá.
- **local**: mỗi thay đổi một git worktree ở `.flow/worktrees/<id>` trên nhánh `flowkit/night/<ngày>/<id>`. Runner gọi `claude -p --permission-mode auto --output-format json --max-turns N --max-budget-usd X`, trạng thái vẫn ghi về `.flow/` của dự án gốc (biến `FLOWKIT_HOME`), nên board thấy ngay. Deny rule và Stop hook áp dụng. macOS giữ máy thức bằng `caffeinate`.
- **cloud**: `flow.py vendor` chép flowkit vào `.flowkit/`, commit; push nhánh; runner gọi `claude --cloud "<prompt>"` cho từng thay đổi rồi thôi (không theo dõi được tiến độ). Cloud không đọc `~/.claude/settings.json` và không có plugin: commit `.claude/settings.json` (deny + Stop hook ở `flow.py suggest cloud`). Trong Projects thì hook và deny của repo cũng không áp dụng, chỉ còn CI và bảo vệ nhánh.
- Dừng khi: hết việc, hết giờ (`max_hours`), hết ngân sách (`budget_usd`), hoặc bạn bấm Dừng (board, `flow.py night stop`).
- **Tài liệu đi cùng nhánh** (local, `commit: true`): trong đêm, `.flow/` của dự án gốc là bản làm việc cho board. Sau mỗi lượt runner chép `.flow/changes/<id>/` (cùng decision, constitution đang sửa) sang worktree và commit, nên sáng ra code và tài liệu nằm chung nhánh `flowkit/night/<ngày>/<id>`. Git chặn merge/pull nhánh đó khi dự án gốc còn bản làm việc chưa commit của chính các file ấy, nên trước khi merge chạy `flow.py night tidy [id]`: chỉ bỏ những file giống hệt bản trên nhánh, file nào khác thì từ chối. Sửa tài liệu sau đêm thì `flow.py night sync [id]` để chép lại sang nhánh. `flow.py status` nhắc khi cần.
- **Claude biết giới hạn thật**: prompt ghi số phút, số lượt, ngân sách còn lại và giờ kết thúc; trong lượt, `flow.py clock` (hoặc `flow.py status`) in còn bao lâu. Prompt dặn dùng hết thời gian để làm cho đúng, không dừng chỉ để báo tiến độ, không cần viết ghi chú bàn giao (lượt sau đọc lại tasks.md và `.flow/`).
- Sổ vấn đề `.flow/runs/<ngày>/issues.md` ghi: gặp cổng duyệt, thiếu quyết định, hết phút, `claude` lỗi, hai lượt liền không tiến (kẹt, bỏ qua), Stop hook bỏ cuộc, và **sự cố Claude tự báo** bằng `flow.py issue "<chuyện gì>" --kind <loại> --need "<cần gì>" [--blocking]` (thiếu file, credential hỏng, tool lỗi im lặng, lệnh bị auto mode chặn, test nghiệm thu sai). `--blocking` làm runner dừng thay đổi đó sau lượt hiện tại. Dòng `CẦN NGƯỜI:` cuối câu trả lời vẫn được đọc như cũ. Trên cloud, `issue` ghi vào `.flow/changes/<id>/night-issues.md`. Sáng xem `report.md` và tab Runner.
- Không push lên nhánh chính, không merge, không mở PR, không tự duyệt. Mặc định trong `night` của config: 6 giờ, 5 thay đổi, 90 phút và 150 lượt mỗi thay đổi, commit lên nhánh riêng.

## Cập nhật, gỡ cài đặt

```bash
# Cập nhật, rồi mở phiên mới
claude plugin marketplace update flowkit
claude plugin update flowkit@flowkit

# Gỡ
claude plugin uninstall flowkit@flowkit
claude plugin marketplace remove flowkit
```

Gỡ plugin không xoá `.flow/` và `.claude/skills/` trong các dự án. Dự án khởi tạo từ bản cũ chạy `flow.py tier <tier đang dùng>` để nhận practice mới.

## Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Không thấy lệnh `/flowkit:...` | Mở phiên mới; kiểm tra bằng `claude plugin list` |
| `Chưa có .flow/ ở thư mục này hay thư mục cha` | Chạy `/flowkit:init` tại thư mục gốc dự án |
| `/flowkit:next` không làm tiếp | Đang chờ bạn duyệt hoặc chọn. Xem bằng `/flowkit:status` hoặc `/flowkit:queue` |
| `còn N chỗ [[...]] chưa điền` | Tài liệu còn chỗ trống từ khung mẫu; bảo Claude điền tiếp |
| Claude bị chặn khi định dừng ở bước Build | Stop hook thấy check nhanh còn fail. Sửa check, hoặc tắt bằng `"stop_hook": {"enabled": false}` trong `.flow/config.json` |
| Check luôn đỏ dù code đúng | Lệnh trong `stack.checks` không khớp dự án; sửa trong `.flow/config.json` |
| `pr-plan` báo CHẶN ở hub | Nhánh đích chưa đẩy lên remote, hoặc file dính với việc dở có sẵn. Lệnh in rõ file, lý do và cách xử lý |
| PR đã merge mà thay đổi vẫn ở bước Pull request | Gõ `/flowkit:pr`. Không có `gh` thì Claude in lệnh `flow.py merged` để bạn tự gõ |
