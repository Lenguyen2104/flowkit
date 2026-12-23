# Review: {{title}}

<!-- Kết quả review của thay đổi này. Chỗ trong ngoặc vuông kép phải điền; flow.py chặn done review khi còn.
Thêm mục khi cần (flow.py kiểm các mục này, nên đặt đúng tên heading cấp 2):
- Repo có REVIEW.md: thêm mục "Theo REVIEW.md", mỗi luật một dòng: đạt, không đạt hay không áp dụng.
- Diff có comment shortcut: thêm mục "Shortcut", mỗi cái một dòng file:dòng, chấp nhận hay phải sửa, vì sao.
- Practice lean-code thấy phần plan thừa: thêm mục "Có thể bỏ bớt" để người quyết lần sau.
- Thử red-first-audit: ghi kết quả vào mục "Đúng spec" hoặc một mục riêng.
- Practice ui-verify và diff đổi file giao diện: thêm mục "Kiểm tra UI" (bảng AC, đã làm, kết quả, ảnh), xem skill verifying-ui. -->

## Đúng spec
<!-- Practice verifier: bảng từng tiêu chí nghiệm thu với test chứng minh và kết quả chạy riêng. AC không có test ghi THIẾU. -->
| AC | Test (file:dòng) | Kết quả |
|---|---|---|
| [[AC1]] | [[...]] | [[pass/fail/THIẾU]] |

## Chất lượng code
<!-- Từng phát hiện (của bạn và của reviewer độc lập): file:dòng, mức chặn/nên sửa/nit, đã sửa hay bỏ và vì sao.
Người đọc cần thấy cả phát hiện đã bỏ. Không có phát hiện nào thì ghi rõ ai đã review và "không có". -->
- [[file:dòng · mức · phát hiện · đã sửa / bỏ vì ...]]

## Check
<!-- Kết quả flow.py check lần cuối; có fail thì nêu tên check và lý do. -->
[[mọi check pass, hoặc check nào fail]]

## Bài học
<!-- Practice lesson: điều lần sau nên làm khác, và đã thêm vào đâu (REVIEW.md, constitution, decision). Không có thì "Không có" kèm một câu lý do. -->
[[...]]

Verdict: [[PASS khi mọi AC đạt và check xanh; không thì FAIL kèm lý do]]
