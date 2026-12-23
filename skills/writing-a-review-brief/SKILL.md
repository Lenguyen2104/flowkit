---
name: writing-a-review-brief
description: "Practice flowkit review-brief: viết brief.md giải thích thay đổi từ đầu cho người review chưa có bối cảnh, rồi sinh trang brief.html kèm file đổi, commit, check. Dùng khi practice review-brief bật ở bước Review (mặc định lane L và mọi thay đổi mức critical)."
---

# writing-a-review-brief

**Mục tiêu:** người review chưa từng thấy thay đổi này đọc 3–5 phút là biết nó làm gì, vì sao, nên đọc file nào trước và soi kỹ chỗ nào. Brief dùng một lần: merge xong là bản cũ (trang tự hiện dòng báo).

## Cách làm
1. Viết sau khi review.md đã có kết quả, vì chỗ nên soi kỹ lấy một phần từ đó.
2. Khung: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" template brief`, ghi vào `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" path brief.md`.
3. Viết cho người ngoài: giải thích thuật ngữ riêng của dự án, kể hệ thống chạy thế nào trước thay đổi. Không chép lại spec; dẫn link nếu cần.
4. **Đừng kể lại những gì flow.py tự lấy**: danh sách file đổi và số dòng, comment `shortcut:` trong diff, commit, kết quả check, tiêu chí nghiệm thu. Trang ghép chúng vào, và chúng luôn đúng với repo còn lời kể thì có thể sai.
5. "Chỗ nên soi kỹ" phải thật: chỗ có lựa chọn không hiển nhiên, chỗ người viết không chắc, phát hiện của reviewer mà bạn đã bỏ qua kèm lý do. Kèm file:dòng.
6. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" brief`: sinh `brief.html` cạnh brief.md. Báo người dùng đường dẫn; ở mức critical, họ đọc brief trước khi duyệt review.md.

Trang nằm trên máy. Chỉ khi người dùng gõ `/flowkit:share brief` thì mới đăng lên artifact.
