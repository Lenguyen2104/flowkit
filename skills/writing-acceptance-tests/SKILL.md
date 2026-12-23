---
name: writing-acceptance-tests
description: "Practice flowkit acceptance-first ở bước Plan: viết test nghiệm thu từ tiêu chí nghiệm thu (AC) trong spec.md, chạy thấy đỏ, để người duyệt cùng plan.md. Dùng khi /flowkit:plan chạy và practice acceptance-first bật."
---

# writing-acceptance-tests

Test nghiệm thu là định nghĩa "xong" mà người duyệt ký vào. Sau khi plan.md được duyệt, `flow.py` khoá chúng bằng mã băm: sửa hay xoá bằng bất cứ cách nào đều bị chặn ở `done build`.

## Làm gì

1. Đọc mọi AC (Cho/khi/thì) trong spec.md. Lane S không có spec thì lấy kết quả mong muốn trong intent.md.
2. Mỗi AC chính một test, đặt trong thư mục `acceptance.paths` của `.flow/config.json` (mặc định `tests/acceptance/`). Tên test dẫn mã AC, vd `test_AC_002_ma_het_han_bi_tu_choi`.
3. Test nhìn từ phía người dùng: gọi qua giao diện công khai (HTTP, CLI, hàm public), không chọc vào chi tiết bên trong. Ưu tiên end-to-end, property test, so sánh hai cách tính (differential) hơn unit test: unit test có thể xanh hết trong khi tính năng vẫn hỏng.
4. Ít mà chắc: một bộ nhỏ, đọc được trong vài phút. Người duyệt phải hiểu từng test kiểm gì.
5. Khai báo lệnh chạy riêng bộ này ở `acceptance.cmd` nếu chưa có (vd `npx vitest run tests/acceptance`, `pytest -q tests/acceptance`, `go test ./tests/acceptance/...`). Lệnh sai thì sửa và báo người dùng.
6. Chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" acceptance --red`. Phải **đỏ vì thiếu hành vi**, không phải vì lỗi cú pháp, import sai hay thiếu fixture. Đọc output để chắc. Xanh nghĩa là test chưa kiểm gì mới: sửa test.
7. Trong plan.md, mục "Đối chiếu spec", cột "Test nào chứng minh" trỏ tới đúng file test nghiệm thu.

## Không làm

- Không viết code tính năng ở bước này.
- Không nới test cho dễ qua về sau. Test sai thật thì nói với người dùng: họ yêu cầu sửa plan, khoá được mở, sửa xong duyệt lại.
