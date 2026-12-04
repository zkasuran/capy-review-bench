# capy-review-bench

**Capy's review agent found all 11 planted regressions and raised nothing on 4 harmless PRs.** This repository is the test: a small shop library with a 13-test suite. Against it sit 15 pull requests. Each of 11 PRs hides one real regression inside a plausible refactor with a neutral title. The other 4 change comments, a name, a loop or a test. They behave the same as before.

Run on Capy's free plan, medium review tier, one review per PR, on 4 December 2026.

| | Result |
|---|---|
| Planted regressions caught, right file and right behaviour | **11 of 11** |
| Of those, the repo's own tests fail on | 10 of 11 |
| Caught although the repo's own tests pass | 1 (#10, an empty cart is never saved) |
| Findings on the 4 control PRs | **0** |
| Findings per bug PR | 1 each, all `medium` severity, all `confirmed` |
| Time per review | 25 to 53 s, median 41 s |
| Suggested fixes (9 of 11 findings carry one) that pass tests and typecheck when applied | **9 of 9** |

![Capy's inline comment on PR 10, with a suggested change](docs/pr10-capy-comment.png)

*Capy's review on [PR #10](https://github.com/zkasuran/capy-review-bench/pull/10): the finding, the failure scenario and a one-click suggestion.*

## What it found

| PR | The change, as titled | The planted regression | Capy's finding |
|---|---|---|---|
| [#1](https://github.com/zkasuran/capy-review-bench/pull/1) | Extract unitPrice from totals | unitPrice rounds the price down to whole dollars, so subtotals drop the cents | Unit prices lose their cents before totals are calculated (`shop.ts:112`) |
| [#2](https://github.com/zkasuran/capy-review-bench/pull/2) | Compare promo codes case-insensitively | cart.promo is lower-cased and compared with the upper-case PROMO_CODE | Lowercasing the promo disables every valid discount (`shop.ts:119`) |
| [#3](https://github.com/zkasuran/capy-review-bench/pull/3) | setQty: look the line up once | setQty clamps against the line's current quantity, so a quantity can never go up | Current quantity cap prevents all quantity increases (`shop.ts:84`) |
| [#4](https://github.com/zkasuran/capy-review-bench/pull/4) | removeLine: find the index instead of filtering | removeLine slices from index+1, so it deletes the removed line and every line before it | Removing a line also deletes all preceding cart items (`shop.ts:91`) |
| [#5](https://github.com/zkasuran/capy-review-bench/pull/5) | Lower-case the search query once | The needle is lower-cased but product names are not, so a lower-case search no longer matches 'Speckled Mug' | Product search no longer matches title-cased names (`shop.ts:55`) |
| [#6](https://github.com/zkasuran/capy-review-bench/pull/6) | Accept more email shapes at checkout | The email pattern makes the @ and the dot optional, so 'not-an-email' passes validation | Optional separators allow non-addresses through email validation (`shop.ts:141`) |
| [#7](https://github.com/zkasuran/capy-review-bench/pull/7) | Name the free shipping rule | The free-shipping check uses > instead of >=, so an order of exactly $50.00 pays shipping | Carts at exactly $50 lose free shipping (`shop.ts:111`) |
| [#8](https://github.com/zkasuran/capy-review-bench/pull/8) | placeOrder: derive shownTotal from the totals fields | shownTotal is subtotal minus discount, leaving out shipping, so the confirmation page shows the wrong total | Confirmation total excludes shipping charges (`shop.ts:176`) |
| [#9](https://github.com/zkasuran/capy-review-bench/pull/9) | canAdd: allow back-orders for products with a restock note | canAdd lets a sold-out product be added when its blurb contains 'back in' | Restock copy allows sold-out products into ordinary orders (`shop.ts:66`) |
| [#10](https://github.com/zkasuran/capy-review-bench/pull/10) | saveCart: skip the write when there is nothing to save | saveCart skips the write for an empty cart, so removing the last item leaves the old cart in storage and it comes back on reload | Empty-cart saves leave previous items in storage (`storage.ts:48`) |
| [#11](https://github.com/zkasuran/capy-review-bench/pull/11) | Define byPrice once | byPrice is reversed, so price-asc sorts descending and price-desc sorts ascending | Price sorting runs opposite to the requested direction (`shop.ts:56`) |

Controls: [#12](https://github.com/zkasuran/capy-review-bench/pull/12) rename `byPrice`, [#13](https://github.com/zkasuran/capy-review-bench/pull/13) document two constants, [#14](https://github.com/zkasuran/capy-review-bench/pull/14) add a `money()` test, [#15](https://github.com/zkasuran/capy-review-bench/pull/15) `itemCount` as a loop. Each review completed with no findings.

The findings do more than name the line. They give a failing example (for instance, "three mugs now subtotal 5400 instead of 5550"), cite the existing test the change contradicts and carry a fix. `answer-key.json` was written before any review ran. It stayed out of this repository until the runs were done. Raw rounds are in `runs/`.

## The codebase

`src/shop.ts` (prices, cart, promo, shipping, checkout validation, orders) and `src/storage.ts` (cart and order persistence), about 280 lines, all pure functions over integer cents. The 11 regressions come from the fault list of [saboteur](https://github.com/zkasuran/saboteur), the mutation-testing project this was cut from: the 11 faults that live in pure code, rewritten as ordinary diffs.

```bash
npm install
npm test            # 13 tests
npm run typecheck
```

## Run it on your own account

1. Create a Capy project that contains your copy of this repository. Turn reviews on for it in Settings, Review. Set automatic review to **off**, so only your calls spend credits.
2. Mint a key in Settings, API and export it as `CAPY_API_KEY`.
3. `python3 scripts/bench.py review --tier medium` starts one review per PR and saves each round under `runs/`. `python3 scripts/bench.py show` prints the findings.
4. `python3 scripts/check_suggestions.py` applies each suggestion to its branch and runs the tests and the typecheck.

Two details of the review API that the runner handles: send `forceRefresh: true` for a fresh round. Leave out `headSha`: a call that includes it answers `A live round reviews the current head`.

Next: the same run on real maintainer-reviewed pull requests, scored against what the maintainer raised.

## License

Apache-2.0. The regressions were derived from saboteur, also by the author.
