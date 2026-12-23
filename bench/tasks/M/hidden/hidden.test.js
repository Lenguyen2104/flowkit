// Test ẩn của phép đo: không agent nào thấy file này khi làm.
import { test } from "node:test";
import assert from "node:assert/strict";
import { checkout } from "../../src/checkout.js";

const cart = (total) => [{ price: total, qty: 1 }];
const check = (r, subtotal, discount, total, error) => {
  assert.equal(r.subtotal, subtotal, "subtotal"); assert.equal(r.discount, discount, "discount");
  assert.equal(r.total, total, "total"); assert.equal(r.error, error, "error");
};
const D = (y, m, d, h = 12, mi = 0) => new Date(y, m - 1, d, h, mi);

test("không mã", () => check(checkout(cart(100)), 100, 0, 100, null));
test("mã null", () => check(checkout(cart(100), null), 100, 0, 100, null));
test("mã chỉ có khoảng trắng", () => check(checkout(cart(100), "   "), 100, 0, 100, null));
test("không phân biệt hoa thường, bỏ khoảng trắng", () => check(checkout(cart(100), "  sale10 "), 100, 10, 90, null));
test("percent bị chặn ở maxDiscount", () => check(checkout(cart(1000), "SALE10"), 1000, 50, 950, null));
test("mã không tồn tại", () => check(checkout(cart(100), "NOPE"), 100, 0, 100, "INVALID"));
test("ngày cuối còn dùng được", () => check(checkout(cart(40), "JAN", D(2026, 1, 31, 23, 59)), 40, 20, 20, null));
test("sau ngày hết hạn", () => check(checkout(cart(40), "JAN", D(2026, 2, 1, 0, 0)), 40, 0, 40, "EXPIRED"));
test("dưới minSubtotal", () => check(checkout(cart(99.99), "BIG20"), 99.99, 0, 99.99, "MIN_SUBTOTAL"));
test("đúng bằng minSubtotal", () => check(checkout(cart(100), "BIG20"), 100, 20, 80, null));
test("BIG20 bị chặn ở 30", () => check(checkout(cart(500), "BIG20"), 500, 30, 470, null));
test("fixed không vượt subtotal", () => check(checkout(cart(10), "OFF15"), 10, 10, 0, null));
test("fixed thường", () => check(checkout(cart(40), "OFF15"), 40, 15, 25, null));
test("giỏ rỗng", () => check(checkout([]), 0, 0, 0, null));
test("subtotal làm tròn", () => check(checkout([{ price: 1.005, qty: 1 }]), 1.01, 0, 1.01, null));
test("nhiều món", () => check(checkout([{ price: 30, qty: 2 }, { price: 15, qty: 1 }], "sale10", D(2030, 5, 5)), 75, 7.5, 67.5, null));
