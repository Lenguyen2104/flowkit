import { test } from "node:test";
import assert from "node:assert/strict";
import { cartTotal } from "../src/cart.js";

test("tổng không giảm giá", () => {
  assert.equal(cartTotal([{ price: 10.5, qty: 2 }]), 21);
});
