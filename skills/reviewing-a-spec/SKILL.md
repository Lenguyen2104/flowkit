---
name: reviewing-a-spec
description: "Practice flowkit pha Spec review: soát thiết kế (design-review), thiết kế mù (blind-design), lăng kính phản biện (adversarial-lenses). Dùng khi /flowkit:spec chạy tới pha spec_review và practice tương ứng đang bật."
---

# reviewing-a-spec

Ba practice, theo thứ tự nếu bật: `design-review` → `blind-design` → `adversarial-lenses`.

**Sub-agent hay tự làm:** `blind-design` **phải** do sub-agent mới làm, vì nó chỉ có giá trị khi người thiết kế chưa thấy mục Thiết kế của spec. `design-review` nên do sub-agent mới làm vì bạn vừa viết spec và dễ đọc theo ý mình; `adversarial-lenses` thì tự làm hoặc gộp vào prompt của `design-review`. Prompt cho sub-agent phải tự đủ (nó không thấy cuộc trò chuyện): đường dẫn tuyệt đối tới spec.md, intent.md, constitution.md, thư mục decisions, thư mục code gốc.

## design-review
Prompt cho agent: *"Đọc spec.md, constitution.md và mọi decision. Liệt kê chỗ spec vi phạm constitution hoặc mâu thuẫn decision đã accepted, FR không có AC, AC không kiểm chứng được, trường hợp biên còn thiếu. Mỗi phát hiện ghi: mức (chặn/nên sửa/gợi ý), trích dẫn dòng trong spec, lý do. Không sửa file."*

## blind-design
1. Prompt cho agent chỉ có **intent.md và phần yêu cầu/AC của spec** (không đưa mục Thiết kế): *"Đề xuất thiết kế đơn giản nhất đáp ứng được các yêu cầu này trong codebase ở <đường dẫn>. Nêu module, dữ liệu, API, luồng gọi. Không đọc .flow/changes."*
2. Bạn so thiết kế mù với mục Thiết kế của spec. Chỗ thiết kế mù đơn giản hơn mà vẫn đủ yêu cầu thì đề xuất đổi sang. Chỗ spec phức tạp hơn thì phải có lý do ghi trong spec.

## adversarial-lenses
Bốn góc nhìn, mỗi góc tối đa 5 phát hiện:
- **Kẻ tấn công**: lạm dụng quyền, IDOR, nhập độc, chạy lặp lại, race.
- **Người dùng vụng**: bấm hai lần, mất mạng giữa chừng, dữ liệu rỗng hoặc rất dài.
- **Vận hành lúc 3 giờ sáng**: lỗi thì biết bằng cách nào, rollback thế nào, migration có đảo ngược được không.
- **Dữ liệu gấp 100 lần**: truy vấn nào chậm, cái gì không phân trang.

## Sau khi có phát hiện
- Phát hiện sai thì bỏ, ghi lý do một dòng (người duyệt spec cần thấy).
- Phát hiện đúng: sửa spec. Cần quyết định nghiệp vụ thì ghi `[NEEDS CLARIFICATION: ...]` và hỏi người dùng.
- Thêm vào cuối spec.md mục `## Spec review` tóm tắt: practice đã chạy, số phát hiện, đã sửa gì, bỏ gì.
