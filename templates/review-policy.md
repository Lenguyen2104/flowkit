# REVIEW.md

Chính sách review của nhóm. Reviewer (người, sub-agent của flowkit, /code-review) đọc file này trước khi review.
Mỗi luật một dòng, có lý do. Luật nào không có ngoại lệ thì nên thành check hoặc hook, đừng chỉ để ở đây.

## Luôn chặn
- Lộ bí mật (key, token, mật khẩu) trong code, log hay test: không lấy lại được khi đã push.
- Thay đổi xác thực, phân quyền mà không có test cho trường hợp bị từ chối.
- Migration dữ liệu không có đường lui (down migration hoặc ghi chú cách khôi phục).
- Xoá hoặc sửa test nghiệm thu để test xanh.

## Soát theo mức rủi ro
- exploration: chỉ cần chạy được, không lộ bí mật. Không bàn đặt tên.
- routine: đúng spec, có test cho hành vi mới, theo code xung quanh.
- critical: thêm đường lỗi, dữ liệu biên, đồng thời, khả năng rollback; người review đọc cả spec và plan.

## Không cần nêu
- Kiểu dáng mà formatter/linter đã lo.
- Sở thích cá nhân không có trong luật của nhóm.

## Ví dụ lỗi nhóm từng bỏ sót
- (Thêm khi có: mỗi revert hay sự cố nên để lại một dòng ở đây và một ca trong `.flow/evals/reviewer/`.)
