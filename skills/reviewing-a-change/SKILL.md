---
name: reviewing-a-change
description: "Practice flowkit pha Close: tự review (self-review), reviewer độc lập hai trục (reviewer-agent), soát thêm các góc rủi ro (review-personas), ghi bài học (lesson). Dùng khi /flowkit:review chạy và practice tương ứng bật."
---

# reviewing-a-change

Chuẩn bị: ghi diff đầy đủ ra file tạm bằng `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" diff` (gồm phần chưa commit và file mới; ở hub gộp mọi repo con, đường dẫn có tên repo đứng đầu).

## self-review
Đọc toàn bộ diff, đối chiếu intent.md: có làm thừa, làm thiếu, để lại code debug, TODO, file rác không.

## reviewer-agent
**Vì sao độc lập:** người vừa viết code dễ đọc diff theo ý mình định viết, không theo cái đã viết. Nên trục chất lượng do một reviewer không thấy cuộc trò chuyện làm.
Dùng `/code-review` nếu `review.engine` là `code-review`; không thì một sub-agent mới với prompt tự đủ gồm đường dẫn spec.md, plan.md, constitution.md, REVIEW.md (nếu có), SKILL.md của các skill dự án có practice `proj-*-review` đang bật (gate in tên; file ở `.claude/skills/<tên>/SKILL.md`), file diff, và đúng đoạn sau (flow.py eval dùng cùng đoạn này để đo reviewer, nên giữ nguyên chữ):
*"Review diff theo hai trục. (A) Đúng spec: với từng tiêu chí nghiệm thu, diff có đáp ứng không, test nào chứng minh. (B) Chất lượng: lỗi logic, bảo mật, xử lý lỗi, dữ liệu, đặt tên, trùng lặp, vi phạm constitution hay chính sách review. Không sửa file. Ghi mỗi phát hiện trên một dòng đúng dạng:
FINDING: <file>:<dòng> | <chặn|nên sửa|nit> | <lý do và cách sửa>
Không có phát hiện nào thì ghi đúng một dòng: FINDING: none"*

**Chế độ shadow** (`review.mode` là `shadow` trong config): chép nguyên các dòng `FINDING:` vào `shadow-review.md` của thay đổi và không sửa theo chúng. Mục đích là thử reviewer mà chưa giao quyền: người so phát hiện của nó với lỗi thật về sau (`flow.py shadow`, `flow.py eval run`). Khi nó bắt đủ các lỗi người bắt được thì người chuyển về `enforce`.

## review-personas
Soát thêm ba góc mà review chung hay lướt qua:
- **Bảo mật**: xác thực, phân quyền, đầu vào, bí mật, log lộ dữ liệu.
- **Hiệu năng**: truy vấn N+1, thiếu index, vòng lặp nặng, thiếu phân trang, bộ nhớ.
- **Người bảo trì 1 năm sau**: chỗ nào khó hiểu, khó đổi, thiếu test, đặt tên gây hiểu nhầm.

Gộp vào prompt của reviewer độc lập ở trên, hoặc tự soát. Chỉ tách thành sub-agent riêng khi diff lớn tới mức một reviewer không giữ nổi cả ba góc trong context; chia theo phần code nếu tách, không nhất thiết theo vai.

## Sau khi có phát hiện
- Sửa phát hiện mức chặn và nên sửa. Phát hiện sai (reviewer cũng có thể sai) thì bỏ.
- Sửa không nhỏ thì chạy lại `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" check`.
- Ghi vào review.md mục "Chất lượng code": phát hiện, mức, đã sửa hay bỏ và vì sao. Người đọc review.md cần thấy cả cái đã bỏ.

## lesson
Cuối review: thay đổi này dạy được gì mà lần sau nên làm khác? (quy ước mới, bẫy của thư viện, cách test hay). Có thì:
- Luật review mới (lỗi mà reviewer nên bắt) → đề xuất một dòng cho REVIEW.md, để người dùng thêm.
- Quy ước chung → thêm dòng vào `.flow/constitution.md` (nói người dùng biết đã thêm gì).
- Lựa chọn kiến trúc → `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" decide`.
Ghi vào review.md mục `## Bài học`. Không có gì đáng ghi thì viết "Không có" kèm một câu lý do.
