---
name: setting-up-a-project
description: "Đưa dự án tới trạng thái dùng flowkit đầy đủ theo SETUP.md: chấm checklist bằng flow.py doctor, chốt coding convention, kiến trúc, design pattern, SOLID với người dùng, ghi vào constitution và 3 skill riêng của dự án, thêm check máy kiểm được, in phần người dùng phải tự dán. Dùng khi /flowkit:setup chạy."
---

# setting-up-a-project

Nguyên tắc: **chỉ ghi luật có bằng chứng trong code hoặc được người dùng chốt.** Luật bịa ra từ "best practice chung" làm Claude và reviewer bắt lỗi sai chỗ. Mỗi luật kèm lý do và ví dụ `file:dòng` từ chính dự án.

## 1. Chấm hiện trạng
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" doctor`. Chưa init thì chạy `/flowkit:init` trước (theo commands/init.md) rồi chấm lại. Giữ danh sách mục thiếu để làm lần lượt.

## 2. Quét repo (một lần, có chọn lọc)
- Cấu trúc thư mục 2–3 tầng; file cấu hình tool (pint.json, .php-cs-fixer*, phpstan.neon, deptrac.yaml, .eslintrc*, .prettierrc*, tsconfig, .editorconfig); CLAUDE.md, AGENTS.md, CONTRIBUTING, docs/; `.claude/skills/` có sẵn; `.flow/decisions/`.
- Đọc 5–10 file tiêu biểu mỗi tầng (controller, service/action, model, test, view) để thấy quy ước thật. Nhiều file: giao cho một sub-agent Explore và chỉ nhận kết luận kèm file:dòng.
- Ghi chỗ code **không nhất quán** (hai cách đặt tên, hai kiểu tầng): đây là câu hỏi cho người dùng, không tự chọn.

## 3. Chốt với người dùng, từng nhóm
Thứ tự: format → coding convention → kiểu kiến trúc → mẫu kiến trúc và ranh giới tầng → khung/tham chiếu → design pattern → SOLID và những gì tránh.
Mỗi nhóm: nói điều thấy trong code (kèm file:dòng), đề xuất luật, hỏi **giữ / sửa / bỏ**. Gộp câu hỏi của một nhóm vào một lượt; có AskUserQuestion thì dùng (tối đa 4 câu một lần, phương án khuyên dùng đặt đầu). Người dùng chưa có ý kiến thì ghi đúng hiện trạng code, đánh dấu "theo hiện trạng".
Lựa chọn kiến trúc lớn đã chốt (kiểu kiến trúc, cách chia module, kho dữ liệu) thì ghi decision: `flow.py decide "<tiêu đề>"`, Status `accepted` chỉ khi người dùng đồng ý, ghi tên họ vào Deciders.

## 4. Ghi hai tầng
1. `flow.py project-skills` tạo (nếu chưa có) `.claude/skills/<tiền tố>-conventions`, `-architecture`, `-design` và gắn 6 practice: kiến trúc ở Plan, convention và thiết kế ở Build, cả ba ở Close (review). Skill đã có thì giữ, chỉ điền phần thiếu.
2. Điền mọi `[[...]]` trong 3 SKILL.md: chi tiết, bảng, ví dụ đúng/sai trích từ dự án. Mục không áp dụng thì xoá mục, đừng để trống.
3. `.flow/constitution.md`: mỗi nhóm vài dòng ngắn nhất (luật + lý do), dẫn tới skill tương ứng cho chi tiết. Xoá mọi dòng mẫu `(vd: ...)`.
Không chép lại trong skill những gì tool đã tự sửa (format): chỉ ghi tên check.

## 5. Biến luật thành check
Với mỗi luật máy kiểm được (format, phân tích tĩnh, ranh giới tầng, quy ước đặt tên có tool hỗ trợ):
- Tool đã cài: thêm vào `stack.checks` (format/lint đánh `"fast": true`), chạy `flow.py check` thấy chạy được.
- Chưa cài: đề xuất tool và **hỏi trước khi cài** (thêm dependency là quyết định của người dùng). Được đồng ý thì cài, viết cấu hình nháp từ các tầng vừa chốt (vd `deptrac.yaml` theo bảng tầng trong skill architecture), chạy thử; code cũ vi phạm sẵn thì dùng baseline của tool thay vì sửa hàng loạt, và báo số vi phạm.

## 6. Phần còn lại của checklist
- `stack.setup` (nếu chạy đêm), `acceptance` (paths, cmd), `ui_verify` (start, url): điền theo dự án, hỏi khi không chắc.
- Deny rule, CI, CODEOWNERS, bảo vệ nhánh, REVIEW.md: `flow.py suggest <loại>`, **đưa nguyên văn cho người dùng tự dán**; không tự ghi `.claude/settings*.json`, `.github/`.
- tier/pace: hỏi nếu người dùng chưa chọn.

## 7. Chấm lại và báo
Chạy lại `flow.py doctor`. Báo ngắn: đã chốt gì (mỗi nhóm một dòng), file nào đã tạo/sửa, check mới, mục còn thiếu và ai làm. Nhắc người dùng xem lại 3 SKILL.md và constitution rồi commit cùng `.flow/`. Chạy `/flowkit:setup` lại bất cứ lúc nào để cập nhật: lần sau chỉ hỏi phần thiếu hoặc phần code đã lệch khỏi luật.
