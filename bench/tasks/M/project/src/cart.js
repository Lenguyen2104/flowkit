// Tính tổng giỏ hàng (đơn vị: nghìn đồng, 2 chữ số thập phân)
export function round2(x) {
  return Number(Math.round(Number(x + "e2")) + "e-2");
}

export function cartTotal(items, discountPct = 0) {
  const sub = items.reduce((s, it) => s + it.price * it.qty, 0);
  return round2(sub * (1 - discountPct / 100));
}
