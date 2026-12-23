// Danh sách mã giảm giá. expires: ngày cuối còn dùng được (YYYY-MM-DD).
export const COUPONS = [
  { code: "SALE10", type: "percent", value: 10, maxDiscount: 50, expires: "2099-12-31" },
  { code: "BIG20", type: "percent", value: 20, maxDiscount: 30, minSubtotal: 100, expires: "2099-12-31" },
  { code: "OFF15", type: "fixed", value: 15, expires: "2099-12-31" },
  { code: "JAN", type: "percent", value: 50, expires: "2026-01-31" },
];
