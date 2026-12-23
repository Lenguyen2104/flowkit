---
description: Số đo của quy trình: thời gian từng khâu, nút thắt, lead time, tỉ lệ revert; eval của reviewer
argument-hint: "[--days N] [--change <id>] [eval]"
---

Đối số: `$ARGUMENTS`

- Không đối số hoặc `--days`: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" metrics $ARGUMENTS`. Có `--change`: số đo của một thay đổi.
- `eval`: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" eval list` và `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" shadow`.

Đưa nguyên kết quả cho người dùng, rồi thêm tối đa ba câu:
1. Nút thắt là khâu nào và đó là thời gian **chờ người** hay thời gian **làm**. Chờ người duyệt thì gợi ý hạ mức soát cho thay đổi rủi ro thấp (mức `exploration`/`routine`, bớt practice) chứ đừng gợi ý bỏ cổng của mức critical.
2. Một số đo tốc độ đi cùng một số đo chất lượng: tốc độ tốt lên mà revert tăng thì không phải tiến bộ.
3. Chưa có mốc hay mục tiêu thì nói người dùng có thể đặt `metrics.lead_time_target_days`, `metrics.revert_rate_max` trong `.flow/config.json`, hoặc tự gõ `! python3 <plugin>/scripts/flow.py metrics --save-baseline` (bạn không lưu mốc thay họ).

Dưới 5 thay đổi đã merge thì nói rõ là chưa đủ để kết luận. Không tự sửa config.
