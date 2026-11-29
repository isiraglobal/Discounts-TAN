/**
 * scorer.test.mjs — run with: node --test  (from the math/ directory)
 *
 * Expected values are pinned to independently recorded results:
 *  - Case 1 is the web tool's default input set; its output was
 *    audit-verified at build time on 2026-11-20
 *    (BUY, eBay lot 6, EV $5.14/unit, $61.73 expected profit).
 *  - Case 2 is the tool's built-in failing example.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { runScorer, scoreCombo } from "../scorer.mjs";

const cents = (n) => Math.round(n * 100) / 100;

test("case 1: tool defaults -> BUY, eBay lot 6 (audit-verified 2026-11-20)", () => {
  const r = runScorer({ price: 3.50, sold: 60, active: 20, comp: 14.99, ship: 5.00, pack: 0.50 });
  assert.equal(r.buy, true);
  assert.equal(r.best.channel, "ebay");
  assert.equal(r.best.lot, 6);
  assert.equal(cents(r.best.EV), 5.14);
  assert.equal(r.recUnits, 12); // floor(0.25*60)=15 -> 2 full lots of 6
  assert.equal(cents(r.totalProfit), 61.73);
  assert.ok(r.gates.every((g) => g.pass));
});

test("case 2: the tool's failing example -> NO_BUY", () => {
  const r = runScorer({ price: 18.00, sold: 3, active: 40, comp: 24.99, ship: 6.50, pack: 0.75 });
  assert.equal(r.buy, false);
  assert.ok(r.gates.some((g) => !g.pass));
});

test("combo math: cost carries 6% tax; local prices at 75% of comp, no fees", () => {
  const inp = { price: 10.00, sold: 50, active: 50, comp: 20.00, ship: 5.00, pack: 0.50 };
  const ebay = scoreCombo("ebay", 1, inp);
  const local = scoreCombo("local", 1, inp);
  assert.equal(cents(ebay.C), 10.60);
  assert.equal(cents(ebay.S), 20.00);
  assert.equal(cents(local.S), 15.00);
  assert.equal(ebay.p, 0.5);
});

test("sell-through clamps to .05-.95", () => {
  const hot = scoreCombo("ebay", 1, { price: 1, sold: 1000, active: 1, comp: 10, ship: 0, pack: 0 });
  const dead = scoreCombo("ebay", 1, { price: 1, sold: 0, active: 100, comp: 10, ship: 0, pack: 0 });
  assert.equal(hot.p, 0.95);
  assert.equal(dead.p, 0.05);
});

test("invalid inputs throw instead of guessing", () => {
  assert.throws(() => runScorer({ price: 0, sold: 10, active: 5, comp: 10, ship: 0, pack: 0 }));
  assert.throws(() => runScorer({ price: 5, sold: -1, active: 5, comp: 10, ship: 0, pack: 0 }));
});
