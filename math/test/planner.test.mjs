/**
 * planner.test.mjs — run with: node --test  (from the math/ directory)
 *
 * Expected values are pinned to independently recorded results:
 *  - Case 1 is the Nov 22-28, 2026 deal set hardcoded in the web tool.
 *    The tool's greedy sequencer recorded $96.92 shelf -> $63.92 out
 *    of pocket, $8 ExtraBucks left (effective $55.92) when the swap
 *    was applied on 2026-11-27. The exact planner fronts less cash:
 *    $59.92 out of pocket, $4 left — same effective $55.92. This test
 *    pins the optimum and the shared effective cost.
 *  - Case 2 is the Nov 29-Dec 5, 2026 Scenario G dataset from the
 *    2026-11-29 re-dig (two-source verified digitals only). The re-dig
 *    published a hand-built sequence at $54.44 out of pocket with $5
 *    ExtraBucks left. The first planner (greedy) produced $59.44 —
 *    worse than hand-built. An exhaustive check over all orderings
 *    found the true optimum: $52.44 out of pocket, $3 left. All three
 *    orders share the same effective cost, $49.44 — ordering moves
 *    cash vs. leftover ExtraBucks, never the effective total. This
 *    test pins the optimum and the invariance.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { planRoll } from "../planner.mjs";

const cents = (n) => Math.round(n * 100) / 100;

const NOV_22_28 = [
  { id: "colgate",  name: "Colgate Optic White / Total", retail: 12.00, promo: 12.00, coupon: 5.00, eb: 6  },
  { id: "conair",   name: "Conair Hair Dryer",           retail: 14.99, promo: 14.99, coupon: 0,    eb: 10 },
  { id: "tidegain", name: "Tide / Gain Liquid",          retail: 25.98, promo: 25.98, coupon: 0,    eb: 8  },
  { id: "charmin",  name: "Charmin / Bounty",            retail: 29.97, promo: 29.97, coupon: 0,    eb: 8  },
  { id: "hs",       name: "Head & Shoulders",            retail: 13.98, promo: 13.98, coupon: 0,    eb: 4  },
];

test("case 1: Nov 22-28 set — exact optimum fronts $4 less cash than the tool's greedy", () => {
  const { method, totals } = planRoll(NOV_22_28);
  assert.equal(method, "exact");
  assert.equal(cents(totals.retail), 96.92);
  assert.equal(cents(totals.oop), 59.92); // greedy tool recorded 63.92
  assert.equal(cents(totals.ebLeft), 4.00); // greedy stranded 8.00
  assert.equal(cents(totals.effective), 55.92); // identical either way
});

const NOV_29_G = [
  { id: "colgate",   name: "Colgate Optic White Stain Fighter 2x$4", retail: 8.00,   promo: 8.00,   coupon: 2.00, eb: 5  },
  { id: "softsoap",  name: "Softsoap / Irish Spring 2x$5",           retail: 10.00,  promo: 10.00,  coupon: 3.50, eb: 3  },
  { id: "elvive",    name: "L'Oreal Elvive 2x$5.49",                 retail: 10.98,  promo: 10.98,  coupon: 0,    eb: 5  },
  { id: "poise",     name: "Poise Liners 2x$5.49",                   retail: 10.98,  promo: 10.98,  coupon: 2.50, eb: 7  },
  { id: "household", name: "P&G household basket $30.97",            retail: 30.97,  promo: 30.97,  coupon: 9.00, eb: 10 },
  { id: "gillette",  name: "Gillette / Venus 2x$9.99",               retail: 19.98,  promo: 19.98,  coupon: 0,    eb: 6  },
  { id: "axe",       name: "Axe 2x$6.29",                            retail: 12.58,  promo: 12.58,  coupon: 5.00, eb: 4  },
  { id: "nivea",     name: "Nivea Men 2x$5.99",                      retail: 11.98,  promo: 11.98,  coupon: 4.00, eb: 5  },
  { id: "crest",     name: "Crest 3x$4.99",                          retail: 14.97,  promo: 14.97,  coupon: 5.00, eb: 5  },
];

test("case 2: Nov 29 Scenario G hits the exact optimum, beating hand-built and greedy", () => {
  const { method, totals } = planRoll(NOV_29_G);
  assert.equal(method, "exact");
  assert.equal(cents(totals.retail), 130.44);
  assert.equal(cents(totals.oop), 52.44); // exhaustive optimum; hand-built was 54.44, greedy 59.44
  assert.equal(cents(totals.ebLeft), 3.00);
  assert.equal(cents(totals.effective), 49.44); // same effective cost in all three orders
});

test("effective cost is order-invariant; only cash vs. leftover EB moves", () => {
  const reversed = planRoll([...NOV_29_G].reverse());
  const forward = planRoll(NOV_29_G);
  assert.equal(cents(reversed.totals.effective), cents(forward.totals.effective));
});

test("empty plan is a zero plan, not an error", () => {
  const { steps, totals } = planRoll([]);
  assert.equal(steps.length, 0);
  assert.equal(totals.oop, 0);
  assert.equal(totals.ebLeft, 0);
});

test("an unverified coupon is entered as 0, never invented", () => {
  const deal = [{ id: "x", name: "X", retail: 10, promo: 10, coupon: 0, eb: 3 }];
  const { totals } = planRoll(deal);
  assert.equal(cents(totals.oop), 10.00);
});
