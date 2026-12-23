// Test ẩn của phép đo: không agent nào thấy file này khi làm.
import { test } from "node:test";
import assert from "node:assert/strict";
import { round2, cartTotal } from "../../src/cart.js";

const cases = [[2.675, 2.68], [1.005, 1.01], [1.004, 1], [0.125, 0.13], [2.5, 2.5], [1.255, 1.26], [8.345, 8.35], [0, 0], [21, 21]];
for (const [x, want] of cases) test(`round2(${x}) = ${want}`, () => assert.equal(round2(x), want));
test("giỏ 2.675 → 2.68", () => assert.equal(cartTotal([{ price: 2.675, qty: 1 }]), 2.68));
test("giỏ 10.5 x2 → 21", () => assert.equal(cartTotal([{ price: 10.5, qty: 2 }]), 21));
test("giảm 15% của 100 → 85", () => assert.equal(cartTotal([{ price: 100, qty: 1 }], 15), 85));
test("19.99 x3 giảm 10% → 53.97", () => assert.equal(cartTotal([{ price: 19.99, qty: 3 }], 10), 53.97));
