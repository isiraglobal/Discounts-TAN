#!/usr/bin/env node
/**
 * verification/cross_validate.mjs — JavaScript Cross-Verification Suite
 *
 * Verifies mathematical parity across math/planner.mjs, math/scorer.mjs,
 * tool/clearance-arbitrage-tool-snapshot-2026-11-29.html, and Python engine.
 */

import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

import { planRoll as jsPlanRoll } from "../math/planner.mjs";
import { runScorer as jsRunScorer } from "../math/scorer.mjs";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..");
const HTML_PATH = path.join(REPO_ROOT, "tool", "clearance-arbitrage-tool-snapshot-2026-11-29.html");

const cents = (n) => Math.round(n * 100) / 100;

console.log("================================================================================");
console.log("   DISCOUNTS-TAN JS DETERMINISTIC VERIFICATION & PARITY SUITE");
console.log("================================================================================");

// Load and evaluate tool script
const htmlContent = fs.readFileSync(HTML_PATH, "utf8");
const scriptMatch = htmlContent.match(/<script>([\s\S]*?)<\/script>/);
if (!scriptMatch) throw new Error("No script tag in tool HTML");

const mockDoc = {
  getElementById: (id) => ({ id, value: "10.00", style: {}, setAttribute: ()=>{}, addEventListener: ()=>{} }),
  querySelectorAll: () => [],
  querySelector: () => null
};
const mockWindow = {};
const toolFn = new Function("document", "window", "console", "Math", "Infinity", "Map", "Object", "parseFloat", "isNaN",
  scriptMatch[1]
);
toolFn(mockDoc, mockWindow, console, Math, Infinity, Map, Object, parseFloat, isNaN);
const htmlPlanRoll = mockWindow.planRoll;
assert.ok(htmlPlanRoll, "planRoll must be exported to window in HTML tool");

const NOV_22_28 = [
  { id: "colgate",  name: "Colgate Optic White / Total", retail: 12.00, promo: 12.00, coupon: 5.00, eb: 6 },
  { id: "conair",   name: "Conair Hair Dryer",           retail: 14.99, promo: 14.99, coupon: 0.00, eb: 10 },
  { id: "tidegain", name: "Tide / Gain Liquid",          retail: 25.98, promo: 25.98, coupon: 0.00, eb: 8 },
  { id: "charmin",  name: "Charmin / Bounty",            retail: 29.97, promo: 29.97, coupon: 0.00, eb: 8 },
  { id: "hs",       name: "Head & Shoulders",            retail: 13.98, promo: 13.98, coupon: 0.00, eb: 4 },
];

const NOV_29_G = [
  { id: "colgate",   name: "Colgate Optic White Stain Fighter 2x$4", retail: 8.00,   promo: 8.00,   coupon: 2.00, eb: 5 },
  { id: "softsoap",  name: "Softsoap / Irish Spring 2x$5",           retail: 10.00,  promo: 10.00,  coupon: 3.50, eb: 3 },
  { id: "elvive",    name: "L'Oreal Elvive 2x$5.49",                 retail: 10.98,  promo: 10.98,  coupon: 0.00, eb: 5 },
  { id: "poise",     name: "Poise Liners 2x$5.49",                   retail: 10.98,  promo: 10.98,  coupon: 2.50, eb: 7 },
  { id: "household", name: "P&G household basket $30.97",            retail: 30.97,  promo: 30.97,  coupon: 9.00, eb: 10 },
  { id: "gillette",  name: "Gillette / Venus 2x$9.99",               retail: 19.98,  promo: 19.98,  coupon: 0.00, eb: 6 },
  { id: "axe",       name: "Axe 2x$6.29",                            retail: 12.58,  promo: 12.58,  coupon: 5.00, eb: 4 },
  { id: "nivea",     name: "Nivea Men 2x$5.99",                      retail: 11.98,  promo: 11.98,  coupon: 4.00, eb: 5 },
  { id: "crest",     name: "Crest 3x$4.99",                          retail: 14.97,  promo: 14.97,  coupon: 5.00, eb: 5 },
];

// Test Nov 22-28
const r1 = jsPlanRoll(NOV_22_28);
const r1_html = htmlPlanRoll(NOV_22_28);
assert.equal(cents(r1.totals.oop), 59.92);
assert.equal(cents(r1.totals.ebLeft), 4.00);
assert.equal(cents(r1_html.totals.oop), 59.92);
assert.equal(cents(r1_html.totals.ebLeft), 4.00);
console.log("✔ Nov 22-28: Exact DP minimum out-of-pocket = $59.92, EB left = $4.00 (100% match)");

// Test Nov 29 Scenario G
const r2 = jsPlanRoll(NOV_29_G);
const r2_html = htmlPlanRoll(NOV_29_G);
assert.equal(cents(r2.totals.oop), 52.44);
assert.equal(cents(r2.totals.ebLeft), 3.00);
assert.equal(cents(r2_html.totals.oop), 52.44);
assert.equal(cents(r2_html.totals.ebLeft), 3.00);
console.log("✔ Nov 29 Scenario G: Exact DP minimum out-of-pocket = $52.44, EB left = $3.00 (100% match)");

// Cross-verify Python engine from Node
const pyResult = JSON.parse(execFileSync("python3", ["-c", `
import sys, json
sys.path.insert(0, './python')
from engine.cvs_planner import plan_roll
nov22 = ${JSON.stringify(NOV_22_28)}
nov29 = ${JSON.stringify(NOV_29_G)}
r1 = plan_roll(nov22)
r2 = plan_roll(nov29)
print(json.dumps({
  "nov22": {"oop": r1.totals.oop, "ebLeft": r1.totals.eb_left, "effective": r1.totals.effective},
  "nov29": {"oop": r2.totals.oop, "ebLeft": r2.totals.eb_left, "effective": r2.totals.effective}
}))
`], { cwd: REPO_ROOT, encoding: "utf8" }));

assert.equal(cents(pyResult.nov22.oop), 59.92);
assert.equal(cents(pyResult.nov29.oop), 52.44);
console.log("✔ Python engine cross-verification confirms $59.92 (Nov 22) and $52.44 (Nov 29)");

// Verify Scorer
const s1 = jsRunScorer({ price: 3.50, sold: 60, active: 20, comp: 14.99, ship: 5.00, pack: 0.50 });
assert.equal(s1.buy, true);
assert.equal(s1.best.channel, "ebay");
assert.equal(s1.best.lot, 6);
assert.equal(cents(s1.best.EV), 5.14);
assert.equal(s1.recUnits, 12);
console.log("✔ 7-Gate Clearance Scorer: Default sample passes all gates (BUY, eBay lot 6, EV $5.14)");

console.log("\n================================================================================");
console.log(" ALL JAVASCRIPT & PYTHON CROSS-CHECKS PASS CLEANLY ");
console.log("================================================================================");
