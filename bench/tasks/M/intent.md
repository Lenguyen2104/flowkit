# Intent: Thêm mã giảm giá khi thanh toán

## Vấn đề
Cửa hàng muốn khách nhập mã giảm giá khi thanh toán. Hiện chỉ có `cartTotal(items, discountPct)` trong src/cart.js, chưa có khái niệm mã.

## Kết quả mong muốn
Có hàm `checkout(items, code, now)` export từ `src/checkout.js`, trả về object `{ subtotal, discount, total, error }`; các số tiền làm tròn bằng `round2` của src/cart.js. Danh sách mã có sẵn ở `src/coupons.js` (export `COUPONS`). Luật:
1. `code` là undefined, null, chuỗi rỗng hay chỉ có khoảng trắng: không giảm, `error` là null.
2. So khớp mã không phân biệt hoa thường, bỏ khoảng trắng hai đầu.
3. Mã không có trong danh sách: không giảm, `error` là "INVALID".
4. `expires` là ngày cuối còn dùng được, tính theo ngày địa phương của `now`; sau ngày đó: không giảm, `error` là "EXPIRED".
5. `subtotal` nhỏ hơn `minSubtotal` của mã: không giảm, `error` là "MIN_SUBTOTAL".
6. Mã loại "percent": giảm `value`% của subtotal, không quá `maxDiscount` nếu mã có.
7. Mã loại "fixed": giảm `value`, không vượt subtotal (total không âm).
8. `now` mặc định là thời điểm hiện tại.
9. Không ném lỗi trong các trường hợp trên; giỏ rỗng có subtotal 0.
Có test cho các luật trên.

## Ngoài phạm vi
Cộng dồn nhiều mã, lưu lịch sử dùng mã, giao diện.
