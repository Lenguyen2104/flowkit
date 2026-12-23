# bench: đo flowkit so với prompt thường

Cùng một việc, hai cách, cùng model và `--permission-mode auto`:
- **A**: `claude -p "<intent.md>"`, không nạp flowkit.
- **B**: flowkit qua runner đêm (`flow.py run`) tới trước bước PR. `bin/claude` là wrapper nạp flowkit bằng `--plugin-dir` (như máy đã cài). Ở cổng cần người, script **đóng vai người**: duyệt mọi file đang chờ, chọn theo đề xuất (`pick --recommended`), rồi chạy đêm tiếp (tối đa 6 đêm). Vì vậy phép đo không có góp ý thật của người giữa chừng.

Việc (`tasks/<id>/`): `project/` (repo ban đầu), `intent.md` (đề bài, giống nhau cho A và B), `hidden/` (test ẩn, agent không thấy; chép vào sau khi chạy để chấm), `task.json` (lane, ngân sách mỗi lượt, số test ẩn).
- **S**: sửa `round2` làm tròn sai (lane S). 13 test ẩn.
- **M**: thêm `checkout()` với mã giảm giá (lane M: spec, trang chọn, reviewer độc lập). 16 test ẩn.

## Chạy
```bash
python3 bench.py --out <thư mục> --reps 2 --cap 20          # thật, tốn tiền; trần tổng 20 USD
python3 bench.py --out <thư mục> --reps 1 --fake <claude giả> # thử script
python3 bench.py --out <thư mục> --report-only               # dựng lại report.md
```
Chạy lại cùng `--out` thì bỏ qua lượt đã có (tiếp tục được khi bị ngắt). Mỗi lượt có trần `--max-budget-usd`; trước mỗi lượt, tổng đã tiêu cộng trần lượt đó vượt `--cap` thì không chạy.

## Đo gì
USD, số lượt, token ra, token vào (gồm cache; lấy `modelUsage` nên có cả sub-agent), thời gian, test ẩn đạt, test của chính lượt đó có xanh không, số dòng thêm ở `src/` và ở test. Kết quả: `<out>/report.md`, số liệu thô `<out>/results.jsonl`, log `<out>/logs/`, repo từng lượt `<out>/runs/` (cách B: code ở `.flow/worktrees/<id>`).
