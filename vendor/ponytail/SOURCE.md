# Nguồn

- `SKILL.md` và `LICENSE` chép nguyên văn từ https://github.com/DietrichGebert/ponytail (MIT, © 2026 DietrichGebert),
  commit `c01848810e995f356b91dfcf5d1d24fa8c5dda67` (bản 5.4.0), lấy ngày 2026-12-20.
- Để ở `vendor/` chứ không ở `skills/`: Claude Code không tự nạp nó thành skill, nên nó chỉ có hiệu lực khi
  skill `flowkit:writing-lean-code` đọc nó ở bước Build. Luật riêng của flowkit nằm trong skill đó, không sửa file này.
- Cập nhật: tải lại hai file từ commit mới, ghi lại commit ở đây, chạy lại test.
