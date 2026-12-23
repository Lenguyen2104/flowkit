---
name: verifying-ui
description: "Practice flowkit ui-verify ở pha Close: diff đổi file giao diện thì chạy app, dùng Playwright đi qua từng tiêu chí nghiệm thu có UI, chụp ảnh làm bằng chứng, ghi mục '## Kiểm tra UI' trong review.md. Dùng khi practice ui-verify bật và flow.py gate báo diff có file giao diện."
---

# verifying-ui

Test tự động chứng minh logic; bước này chứng minh **người dùng thấy đúng**: trang mở được, không vỡ bố cục, không lỗi console, luồng trong AC bấm qua được. `flow.py gate` in danh sách file giao diện đổi, thư mục lưu ảnh và cấu hình `ui_verify` (`start`, `url`). Không có file giao diện đổi thì bỏ qua practice này.

## 1. Chạy app
- Mở `ui_verify.url` trước; đã chạy sẵn thì dùng luôn.
- Chưa chạy: chạy `ui_verify.start` ở chế độ nền (Bash `run_in_background`), chờ URL trả lời (thử lại tối đa ~60 giây). Ghi lại process bạn đã mở để tắt ở bước 5.
- `start` hoặc `url` trống: đoán từ dự án (Laravel `php artisan serve --port=8123` → `http://127.0.0.1:8123`; Vite `npm run dev`), dùng rồi **ghi vào `ui_verify` trong `.flow/config.json`** và báo người dùng.
- Chỉ mở app trên máy (localhost). Không đăng nhập bằng tài khoản thật; cần đăng nhập thì dùng user seed/factory của môi trường test.

## 2. Chọn công cụ
1. **Có công cụ Playwright MCP** (tên dạng `browser_navigate`, `browser_snapshot`, `browser_take_screenshot`, `browser_console_messages`, `browser_resize`): dùng nó.
2. Không có: Playwright của dự án. `npx playwright --version` chạy được thì viết script tạm `ui/check.mjs` (trong thư mục ảnh, đã gitignore) dùng `playwright` (chromium headless), chạy bằng `node`. Chỉ cần ảnh tĩnh của một URL thì `npx playwright screenshot --viewport-size=1280,800 <url> <file>`.
3. Cả hai đều không có: không tự cài gói vào dự án. Ghi `Không kiểm được: <lý do>` trong review.md (bước 4) và gợi ý người dùng cài plugin Playwright MCP hoặc `npm i -D @playwright/test`.

## 3. Đi qua từng AC có UI
Với mỗi tiêu chí nghiệm thu trong spec.md (hoặc intent.md với lane S) mà người dùng nhìn thấy được:
1. Mở trang, làm đúng các bước người dùng làm (điền, bấm, chuyển trang). Dùng snapshot (cây accessibility) để tìm phần tử theo vai trò và nhãn, không đoán selector.
2. Kiểm điều AC nói (chữ hiện ra, trạng thái, thông báo lỗi). Đây là phần chính, ảnh chỉ là bằng chứng.
3. Chụp ảnh vào thư mục `gate` in ra, tên `<AC>-<mô-tả-ngắn>.png` (vd `AC2-ma-giam-gia-het-han.png`). Trang đổi bố cục thì chụp thêm khổ hẹp 375px (`-mobile.png`).
4. Đọc console: lỗi JS hay request 4xx/5xx mới xuất hiện là phát hiện, ghi lại.
Thấy sai: sửa code, chạy lại `flow.py check`, rồi kiểm lại AC đó. Đừng ghi PASS cho AC chưa bấm qua được.

## 4. Ghi review.md
```
## Kiểm tra UI
App: <url>, công cụ: <Playwright MCP | npx playwright>
| AC | Đã làm | Kết quả | Ảnh |
|---|---|---|---|
| AC1 | Thêm 2 sản phẩm, nhập SALE10, bấm Áp dụng | Hiện "Giảm 10%", tổng đúng | AC1-sale10.png |
Console: không lỗi mới (hoặc liệt kê)
```
Không chạy được trình duyệt thì thay bảng bằng dòng `Không kiểm được: <lý do>` và liệt kê những trang người review nên tự mở. `flow.py done review` chặn khi diff có file giao diện mà thiếu mục này, hoặc mục có mà không có ảnh lẫn dòng "Không kiểm được:".

## 5. Dọn
Đóng trình duyệt, tắt process app bạn đã mở ở bước 1 (chỉ process của bạn). Ảnh ở lại trên máy trong `.flow/changes/<id>/ui/` (đã gitignore, không commit, không đăng đi đâu); brief hiển thị chúng cho người review.
