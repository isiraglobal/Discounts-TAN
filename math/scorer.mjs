/**
 * scorer.mjs — the Clearance Arbitrage 7-gate scorer.
 *
 * DETERMINISTIC. No AI, no randomness, no network, no dates.
 * Same inputs -> same outputs, always. This file is the single source
 * of truth for the scorer math; the web tool embeds a copy of this
 * logic and must be re-synced whenever this file changes.
 *
 * Spec: Adeola's MUSEAI_PACKAGE (2026-11-18), as implemented in the
 * Clearance Arbitrage Tool prototype (2026-11-20, audit-verified).
 *
 * Formulas
 *   C  = price * TAX                       cost per unit, tax included
 *   p  = sold90 / (sold90 + active)        sell-through, clamped .05-.95
 *   N  = [S*lot*(1-F) - f0 - ship - pack*lot] / lot    net per unit
 *   R  = C * SALVAGE                       salvage value if unsold
 *   EV = p*N + (1-p)*R - C                 expected value per unit
 *
 * Channels
 *   ebay : S = comp median,        F = 13.25%, f0 = $0.30, shipping applies
 *   local: S = 75% of comp median, F = 0,      f0 = $0,    no shipping
 *
 * BUY only if ALL seven gates pass on the single best-EV
 * channel x lot combination. Lot sizes tested: 1 / 2 / 3 / 4 / 6.
 */

export const TAX_MULTIPLIER = 1.06;
export const SALVAGE_RATE = 0.15;
export const DEMAND_CAP = 0.25; // never buy more than 25% of proven 90-day demand
export const LOT_SIZES = [1, 2, 3, 4, 6];
export const P_MIN = 0.05;
export const P_MAX = 0.95;

export const CHANNELS = {
  ebay:  { feeRate: 0.1325, fixedFee: 0.30, priceFactor: 1.0,  shippingApplies: true  },
  local: { feeRate: 0,      fixedFee: 0,    priceFactor: 0.75, shippingApplies: false },
};

/**
 * Score one channel x lot combination.
 * @param {"ebay"|"local"} channel
 * @param {number} lot
 * @param {{price:number, sold:number, active:number, comp:number, ship:number, pack:number}} inp
 *   price  clearance price per unit, before tax
 *   sold   units sold in the last 90 days (sold90)
 *   active competing active listings
 *   comp   median eBay sale price
 *   ship   shipping cost per eBay order (per lot)
 *   pack   packaging cost per unit
 */
export function scoreCombo(channel, lot, inp) {
  const ch = CHANNELS[channel];
  if (!ch) throw new Error(`unknown channel: ${channel}`);
  const C = inp.price * TAX_MULTIPLIER;
  const denom = inp.sold + inp.active;
  const pRaw = denom > 0 ? inp.sold / denom : 0;
  const p = Math.min(P_MAX, Math.max(P_MIN, pRaw));
  const S = inp.comp * ch.priceFactor;
  const ship = ch.shippingApplies ? inp.ship : 0;
  const N = (S * lot * (1 - ch.feeRate) - ch.fixedFee - ship - inp.pack * lot) / lot;
  const R = C * SALVAGE_RATE;
  const EV = p * N + (1 - p) * R - C;
  return { channel, lot, C, p, S, N, R, EV };
}

/** The seven gates, evaluated against the best combination. */
export function evaluateGates(best, inp, recUnits) {
  return [
    { id: 1, name: "EV clears 60% of cost",        rule: "EV >= 0.60 * C",
      pass: best.EV >= 0.60 * best.C },
    { id: 2, name: "Net doubles cost",             rule: "N / C >= 2.0",
      pass: best.C > 0 && best.N / best.C >= 2.0 },
    { id: 3, name: "One lot clears $8 over cost",  rule: "lot net - C*lot >= $8",
      pass: best.N * best.lot - best.C * best.lot >= 8 },
    { id: 4, name: "Sell-through at least half",   rule: "p >= 0.50",
      pass: best.p >= 0.50 },
    { id: 5, name: "Proven demand",                rule: "sold90 >= 5",
      pass: inp.sold >= 5 },
    { id: 6, name: "Bought cheap vs comps",        rule: "C <= 0.35 * comp median",
      pass: best.C <= 0.35 * inp.comp },
    { id: 7, name: "Units fit the demand cap",     rule: "units <= 0.25 * sold90",
      pass: recUnits > 0 && recUnits <= DEMAND_CAP * inp.sold },
  ];
}

/**
 * Full scorer run: every channel x lot, best first, gates, verdict.
 * @returns {{buy:boolean, best:object, combos:object[], gates:object[],
 *            recUnits:number, totalProfit:number, cashIn:number}}
 */
export function runScorer(inp) {
  for (const k of ["price", "sold", "active", "comp", "ship", "pack"]) {
    if (typeof inp[k] !== "number" || Number.isNaN(inp[k]) || inp[k] < 0) {
      throw new Error(`invalid input: ${k}`);
    }
  }
  if (inp.price <= 0 || inp.comp <= 0) throw new Error("price and comp must be above $0");

  const combos = [];
  for (const ch of Object.keys(CHANNELS)) {
    for (const lot of LOT_SIZES) combos.push(scoreCombo(ch, lot, inp));
  }
  combos.sort((a, b) => b.EV - a.EV);
  const best = combos[0];

  const maxUnits = Math.floor(DEMAND_CAP * inp.sold);
  const recUnits = Math.floor(maxUnits / best.lot) * best.lot;
  const gates = evaluateGates(best, inp, recUnits);
  const buy = gates.every((g) => g.pass);

  return {
    buy,
    best,
    combos,
    gates,
    recUnits,
    totalProfit: best.EV * recUnits,
    cashIn: best.C * recUnits,
  };
}
