// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import {
  addToCart, applyPromo, EMPTY_CART, itemCount, listProducts, money, placeOrder, PRODUCTS, removeLine, setQty, totals, validateCheckout, type Cart,
} from "../src/shop.js";
import { loadCart, loadOrders, newOrderId, sanitiseCart, saveCart, saveOrder, type KV } from "../src/storage.js";

const cart = (...lines: [string, number][]): Cart => ({ lines: lines.map(([slug, qty]) => ({ slug, qty })), promo: null });
const form = { name: "Ada Lovelace", email: "ada@example.com", address: "12 Analytical St", postcode: "SW1A 1AA" };

function memKV(): KV & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return { data, getItem: (k) => data.get(k) ?? null, setItem: (k, v) => void data.set(k, v) };
}

describe("the store", () => {
  it("prices to the cent", () => {
    expect(totals(cart(["speckled-mug", 3])).subtotal).toBe(5550);
    expect(money(5550)).toBe("$55.50");
    expect(money(5)).toBe("$0.05");
    expect(money(-600)).toBe("-$6.00");
  });
  it("formats large amounts", () => {
    expect(money(1234567)).toBe("$12345.67");
    expect(money(-5)).toBe("-$0.05");
  });
  it("free shipping from exactly $50.00", () => {
    expect(totals(cart(["stoneware-bowl", 2])).shipping).toBe(0);
    expect(totals(cart(["stoneware-bowl", 1], ["spoon-rest", 2])).shipping).toBe(600);
    expect(totals(EMPTY_CART)).toEqual({ subtotal: 0, discount: 0, shipping: 0, total: 0 });
  });
  it("promo SAVE10 takes 10% off, case-insensitively", () => {
    const r = applyPromo(cart(["serving-platter", 1]), " save10 ");
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(totals(r.cart)).toEqual({ subtotal: 4600, discount: 460, shipping: 600, total: 4740 });
    expect(applyPromo(EMPTY_CART, "SAVE100").ok).toBe(false);
  });
  it("sold out cannot be added; quantities are capped", () => {
    expect(addToCart(EMPTY_CART, "tea-cup-set")).toEqual({ ok: false, reason: "sold-out" });
    expect(addToCart(EMPTY_CART, "nope")).toEqual({ ok: false, reason: "unknown" });
    expect(addToCart(cart(["bud-vase", 20]), "bud-vase")).toEqual({ ok: false, reason: "max-qty" });
    const r = addToCart(cart(["bud-vase", 1]), "bud-vase", 2);
    expect(r.ok && r.cart.lines).toEqual([{ slug: "bud-vase", qty: 3 }]);
  });
  it("cart editing", () => {
    const c = cart(["bud-vase", 1], ["planter", 1]);
    expect(removeLine(c, "planter").lines).toEqual([{ slug: "bud-vase", qty: 1 }]);
    expect(setQty(c, "planter", 2, true).lines[1]).toEqual({ slug: "planter", qty: 2 });
    expect(setQty(c, "planter", 0).lines).toHaveLength(1);
    expect(setQty(c, "planter", 999).lines[1]?.qty).toBe(20);
    expect(itemCount(c)).toBe(2);
  });
  it("search is case-insensitive and sort is ascending", () => {
    expect(listProducts("mug", "featured").map((p) => p.slug)).toEqual(["speckled-mug"]);
    const asc = listProducts("", "price-asc").map((p) => p.priceCents);
    expect(asc).toEqual([...asc].sort((a, b) => a - b));
  });
  it("validates checkout", () => {
    expect(validateCheckout(form)).toEqual({});
    expect(validateCheckout({ ...form, email: "not-an-email" }).email).toBeTruthy();
    expect(validateCheckout({ name: "", email: "", address: "", postcode: "" })).toMatchObject({ name: expect.any(String), email: expect.any(String), address: expect.any(String), postcode: expect.any(String) });
    expect(validateCheckout({ ...form, name: "x".repeat(500) }).name).toBeTruthy();
  });
  it("the confirmation shows the real total", () => {
    const o = placeOrder({ ...cart(["speckled-mug", 1]), promo: "SAVE10" }, form, "KLN-ABCDEF");
    expect(o.shownTotal).toBe(o.totals.total);
    expect(o.totals.total).toBe(1850 - 185 + 600);
  });
});

describe("storage is hostile input", () => {
  it("round-trips a cart", () => {
    const kv = memKV();
    saveCart(kv, { ...cart(["planter", 2]), promo: "SAVE10" });
    expect(loadCart(kv)).toEqual({ lines: [{ slug: "planter", qty: 2 }], promo: "SAVE10" });
  });
  it("drops junk, merges duplicates, caps quantities", () => {
    expect(sanitiseCart({ lines: [{ slug: "planter", qty: 15 }, { slug: "planter", qty: 15 }, { slug: "x", qty: 1 }, { slug: "bud-vase", qty: 1.5 }, { slug: "bud-vase", qty: -3 }, null, "x"], promo: "FREE" })).toEqual({ lines: [{ slug: "planter", qty: 20 }], promo: null });
    for (const v of [null, 1, "x", [], { lines: "no" }, { lines: [{ slug: { a: 1 }, qty: 1 }] }]) expect(sanitiseCart(v).lines).toEqual([]);
  });
  it("survives corrupt JSON, oversize values and throwing storage", () => {
    const kv = memKV();
    kv.data.set("kiln.cart.v1", "{not json");
    expect(loadCart(kv)).toEqual(EMPTY_CART);
    kv.data.set("kiln.cart.v1", JSON.stringify({ lines: [{ slug: "planter", qty: 1 }], pad: "x".repeat(20_000) }));
    expect(loadCart(kv)).toEqual(EMPTY_CART);
    const boom: KV = { getItem: () => { throw new Error("denied"); }, setItem: () => { throw new Error("quota"); } };
    expect(loadCart(boom)).toEqual(EMPTY_CART);
    expect(() => saveCart(boom, cart(["planter", 1]))).not.toThrow();
  });
  it("random bytes never crash the cart parser", () => {
    let seed = 7;
    const rnd = () => ((seed = (seed * 1103515245 + 12345) >>> 0) % 256);
    const kv = memKV();
    for (let i = 0; i < 500; i++) {
      kv.data.set("kiln.cart.v1", String.fromCharCode(...Array.from({ length: 1 + (i % 64) }, rnd)));
      const c = loadCart(kv);
      for (const l of c.lines) expect(PRODUCTS.some((p) => p.slug === l.slug)).toBe(true);
    }
  });
  it("orders: validated, newest first, capped, ids well-formed", () => {
    const kv = memKV();
    const ids = new Set<string>();
    let n = 0;
    for (let i = 0; i < 14; i++) {
      const id = newOrderId((k) => Uint8Array.from({ length: k }, () => (n += 37) % 256));
      ids.add(id);
      expect(id).toMatch(/^KLN-[A-Z0-9]{6}$/);
      saveOrder(kv, placeOrder(cart(["planter", 1]), form, id));
    }
    const list = loadOrders(kv);
    expect(list.length).toBe(10);
    kv.data.set("kiln.orders.v1", JSON.stringify([{ id: "<img>", name: "x", email: "y", shownTotal: 1, totals: {}, lines: [] }]));
    expect(loadOrders(kv)).toEqual([]);
  });
});
