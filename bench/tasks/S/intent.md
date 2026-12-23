# Intent: Sửa tổng tiền làm tròn sai

## Vấn đề
Khách báo tổng giỏ hàng bị thiếu 0.01: giỏ 1 món giá 2.675 hiện 2.67 thay vì 2.68. `round2` trong src/cart.js cắt bớt thay vì làm tròn.

## Kết quả mong muốn
Tổng tiền làm tròn half-up tới 2 chữ số thập phân, kể cả khi số thực có sai số (vd 1.005 → 1.01). Có test chứng minh.

## Ngoài phạm vi
Đổi đơn vị tiền, đổi cách tính giảm giá.
