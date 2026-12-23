---
name: verifying-a-change
description: "Practice flowkit kiểm chứng: check xanh (checks-green), bảng AC → test (verifier), kiểm tra test từng đỏ (red-first-audit), CI xanh (ci-green). Dùng khi các practice này bật ở bước Build, Review hoặc PR."
---

# verifying-a-change

## checks-green (bước Build)
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" check`. Fail: đọc output, sửa code, chạy lại tới khi pass. Lệnh check sai (không phải code sai) thì sửa `stack.checks` trong `.flow/config.json` và báo người dùng. Không được tắt hay bỏ qua check để cho qua.

## Test nghiệm thu bị khoá
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" acceptance` liệt kê file và trạng thái khoá. Đã khoá thì không sửa, không xoá; `done build` sẽ báo nếu mã băm khác lúc duyệt plan.

## verifier (pha Close)
`flow.py check` đã chạy mọi checker ở bước Build và ghi kết quả vào status.json, nên không chạy lại hết. Việc còn lại là nối từng AC với bằng chứng:
với từng AC trong spec.md, tìm test chứng minh nó (file:dòng) và chạy riêng test đó. Lập bảng `AC | test | kết quả`; AC không có test ghi THIẾU. Dòng THIẾU hoặc fail thì sửa (thêm test, sửa code), rồi đưa bảng vào review.md mục "Đúng spec".
Code đã đổi sau lần `check` cuối thì chạy lại `flow.py check` một lần.

## red-first-audit (pha Close)
Chứng minh test mới thật sự bắt được lỗi:
1. Liệt kê test mới/đổi trong diff.
2. Với từng cụm: tạm gỡ phần code tương ứng (`git stash` một phần, hoặc comment hàm), chạy test, nó **phải đỏ**. Trả lại code, chạy lại, phải xanh.
3. Test không đỏ khi gỡ code là test rỗng: viết lại test.
4. Kiểm `git status` sạch như trước khi audit. Ghi kết quả vào review.md.

## ci-green (bước PR)
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/flow.py" pr-sync` đọc CI và trạng thái PR qua `gh`, ghi vào status.json; CI fail thì `done pr` bị chặn. Job fail: đọc log (`gh run view --log-failed`), sửa, push lại (chỉ khi người dùng đã cho phép push), chạy lại pr-sync. PR merged thì pr-sync tự chuyển sang Merged. Bạn không chạy `flow.py merged`: đó là việc của người dùng.
