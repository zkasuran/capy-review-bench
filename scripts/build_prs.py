#!/usr/bin/env python3
"""Create one branch per planted regression and per control, each as a single commit on main.
Each entry is a believable refactor. The answer key (which line is the bug) is kept apart from this repository's main branch."""
import json, subprocess, sys

def sh(*a, check=True):
    r = subprocess.run(a, capture_output=True, text=True)
    if check and r.returncode: sys.exit(f"{' '.join(a)}: {r.stderr.strip()[:300]}")
    return r

def edit(path, old, new):
    s = open(path).read()
    assert s.count(old) == 1, (path, old[:60], s.count(old))
    open(path, "w").write(s.replace(old, new))

# id, kind, title, body, edits [(file, old, new)]
CASES = [
 ("b01", "bug", "Extract unitPrice from totals", "Moves the per-unit price into a helper so other views can reuse it.",
  [("src/shop.ts", "export function totals(cart: Cart): Totals {", "function unitPrice(p: Product): number {\n  return Math.floor(p.priceCents / 100) * 100;\n}\n\nexport function totals(cart: Cart): Totals {"),
   ("src/shop.ts", "    const unit = p.priceCents;\n", "    const unit = unitPrice(p);\n")]),
 ("b02", "bug", "Compare promo codes case-insensitively", "The stored promo may have been typed in any case, so compare without regard to case.",
  [("src/shop.ts", "const discount = cart.promo === PROMO_CODE ?", "const discount = cart.promo?.toLowerCase() === PROMO_CODE ?")]),
 ("b03", "bug", "setQty: look the line up once", "Finds the existing line first and clamps against it, so the map below does less work.",
  [("src/shop.ts", "  const n = Math.max(0, Math.min(MAX_QTY, Math.trunc(qty)));\n  if (n === 0) return removeLine(cart, slug);",
    "  const current = cart.lines.find((l) => l.slug === slug);\n  const n = Math.max(0, Math.min(current?.qty ?? MAX_QTY, Math.trunc(qty)));\n  if (n === 0) return removeLine(cart, slug);")]),
 ("b04", "bug", "removeLine: find the index instead of filtering", "Uses the line's index, which also lets us return the same cart when the slug is not in it.",
  [("src/shop.ts", "  return { ...cart, lines: cart.lines.filter((l) => l.slug !== slug) };\n}",
    "  const i = cart.lines.findIndex((l) => l.slug === slug);\n  if (i < 0) return cart;\n  return { ...cart, lines: cart.lines.slice(i + 1) };\n}")]),
 ("b05", "bug", "Lower-case the search query once", "The query was lower-cased on every product. Do it once before the filter.",
  [("src/shop.ts", "  let out = PRODUCTS.filter((p) =>\n    q === \"\" ? true : p.name.toLowerCase().includes(q.toLowerCase()),\n  );",
    "  const needle = q.toLowerCase();\n  let out = PRODUCTS.filter((p) =>\n    needle === \"\" ? true : p.name.includes(needle),\n  );")]),
 ("b06", "bug", "Accept more email shapes at checkout", "Some valid addresses were refused. Loosen the pattern a little.",
  [("src/shop.ts", "const EMAIL_RE = /^[^\\s@]{1,64}@[^\\s@]{1,190}\\.[A-Za-z]{2,24}$/;", "const EMAIL_RE = /^[^\\s@]{1,64}@?[^\\s@]{0,190}\\.?[A-Za-z]{2,24}$/;")]),
 ("b07", "bug", "Name the free shipping rule", "Gives the free-shipping check a name so the copy on the cart page can reference it.",
  [("src/shop.ts", "export function totals(cart: Cart): Totals {", "const qualifiesForFreeShipping = (subtotal: number): boolean => subtotal > FREE_SHIPPING_FROM_CENTS;\n\nexport function totals(cart: Cart): Totals {"),
   ("src/shop.ts", "  const free = subtotal >= FREE_SHIPPING_FROM_CENTS;\n", "  const free = qualifiesForFreeShipping(subtotal);\n")]),
 ("b08", "bug", "placeOrder: derive shownTotal from the totals fields", "Builds the printed amount from the totals object instead of repeating it.",
  [("src/shop.ts", "    shownTotal: t.total,\n", "    shownTotal: t.subtotal - t.discount,\n")]),
 ("b09", "bug", "canAdd: allow back-orders for products with a restock note", "Products whose blurb says they are coming back can be added, so shoppers can reserve them.",
  [("src/shop.ts", "  return !p.soldOut;\n", "  return !p.soldOut || p.blurb.toLowerCase().includes(\"back in\");\n")]),
 ("b10", "bug", "saveCart: skip the write when there is nothing to save", "Avoids a storage write for an empty cart.",
  [("src/storage.ts", "export function saveCart(kv: KV | null, cart: Cart): void {\n  if (!kv) return;", "export function saveCart(kv: KV | null, cart: Cart): void {\n  if (!kv || cart.lines.length === 0) return;")]),
 ("b11", "bug", "Define byPrice once", "Both price sorts now share the comparator.",
  [("src/shop.ts", "const byPrice = (a: Product, b: Product) => a.priceCents - b.priceCents;", "const byPrice = (a: Product, b: Product) => b.priceCents - a.priceCents;")]),
 ("c01", "control", "Rename byPrice to comparePrice", "Naming only, no behaviour change.",
  [("src/shop.ts", "const byPrice = (a: Product, b: Product) => a.priceCents - b.priceCents;\n  if (sort === \"price-asc\") out = [...out].sort(byPrice);\n  else if (sort === \"price-desc\") out = [...out].sort((a, b) => byPrice(b, a));",
    "const comparePrice = (a: Product, b: Product) => a.priceCents - b.priceCents;\n  if (sort === \"price-asc\") out = [...out].sort(comparePrice);\n  else if (sort === \"price-desc\") out = [...out].sort((a, b) => comparePrice(b, a));")]),
 ("c02", "control", "Document the shipping and promo constants", "Comments only.",
  [("src/shop.ts", "export const SHIPPING_CENTS = 600;", "/** Flat shipping charge in cents, waived at FREE_SHIPPING_FROM_CENTS. */\nexport const SHIPPING_CENTS = 600;"),
   ("src/shop.ts", "export const PROMO_CODE = \"SAVE10\";", "/** The one promo code the store accepts, matched after trimming and upper-casing. */\nexport const PROMO_CODE = \"SAVE10\";")]),
 ("c03", "control", "Test money() with large and negative amounts", "Adds a test, no source change.",
  [("test/shop.test.ts", "  it(\"free shipping from exactly $50.00\", () => {", "  it(\"formats large amounts\", () => {\n    expect(money(1234567)).toBe(\"$12345.67\");\n    expect(money(-5)).toBe(\"-$0.05\");\n  });\n  it(\"free shipping from exactly $50.00\", () => {")]),
 ("c04", "control", "itemCount: use a loop", "Same result with a plain loop, easier to step through.",
  [("src/shop.ts", "  return cart.lines.reduce((n, l) => n + l.qty, 0);", "  let n = 0;\n  for (const l of cart.lines) n += l.qty;\n  return n;")]),
]

if __name__ == "__main__":
    only = set(sys.argv[1:])
    sh("git", "checkout", "-q", "main")
    out = {}
    for cid, kind, title, body, edits in CASES:
        if only and cid not in only: continue
        branch = f"pr/{cid}"
        sh("git", "checkout", "-q", "-B", branch, "main")
        for f, o, n in edits: edit(f, o, n)
        tc = sh("npx", "tsc", "-p", ".", check=False)
        t = sh("npx", "vitest", "run", check=False)
        failed = [l for l in (t.stdout + t.stderr).splitlines() if "FAIL" in l or "✗" in l or "×" in l]
        sh("git", "-c", "user.name=zkasuran", "-c", "user.email=zkasuran@gmail.com", "commit", "-q", "-am", title + "\n\n" + body)
        out[cid] = {"kind": kind, "title": title, "body": body, "branch": branch, "typecheck_ok": tc.returncode == 0,
                    "tests_exit": t.returncode, "sha": sh("git", "rev-parse", "HEAD").stdout.strip()}
        print(cid, kind, "tsc", "ok" if tc.returncode == 0 else "ERR", "tests", "pass" if t.returncode == 0 else "FAIL", flush=True)
        sh("git", "checkout", "-q", "main")
    json.dump(out, open("/tmp/bench-branches.json", "w"), indent=1)
