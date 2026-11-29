/**
 * planner.mjs — the CVS ExtraBucks roll planner.
 *
 * DETERMINISTIC. No AI, no randomness, no network, no dates.
 * Same deals in -> same transaction sequence out, always.
 * This file is the single source of truth for the roll math; the web
 * tool embeds a copy of this logic and must be re-synced whenever
 * this file changes.
 *
 * Model
 *   Each deal is one transaction. A deal's amount due is
 *   max(0, promo - coupon). ExtraBucks from earlier transactions pay
 *   down later ones; each deal earns its ExtraBucks once.
 *
 * What ordering can and cannot change (proved by the pinned tests)
 *   When every selected deal is bought, the EFFECTIVE cost
 *   (out of pocket - ExtraBucks left) is the same for every ordering:
 *   total dues - total ExtraBucks earned. Ordering decides only how
 *   much cash is fronted (out of pocket) versus left as ExtraBucks.
 *   This planner therefore minimizes out of pocket — equivalently,
 *   it minimizes stranded ExtraBucks. Among minimum-cash orders it
 *   prefers the cheapest next step, then the largest ExtraBucks
 *   earned, so the run starts with the transaction most certain to
 *   match at the register (Master's Q67).
 *
 * Algorithm
 *   Exact search (DFS + memoization over subsets and balances) for
 *   baskets of up to EXACT_LIMIT deals — weekly baskets are 5-10.
 *   Above that, a greedy cheapest-cash-first fallback runs and the
 *   result is labeled method: "greedy". The greedy is NOT optimal:
 *   on the Nov 29 Scenario G basket it stranded $10 of ExtraBucks
 *   ($59.44 out of pocket) where the exact search strands $3
 *   ($52.44). That failure is why the exact search exists.
 *
 * Honesty limits of the model (also printed in the tool):
 *   - ExtraBucks cannot pay tax; tax is not modeled.
 *   - A register may consume tendered ExtraBucks in full; the model
 *     assumes exact tender. Balances are modeled, not guaranteed.
 *   - Coupons are inputs. A coupon that is not verified is entered
 *     as 0 — the planner never invents a coupon.
 */

export const EXACT_LIMIT = 12;

const cents = (n) => Math.round(n * 100);

/**
 * @typedef {object} Deal
 * @property {string} id
 * @property {string} name
 * @property {number} retail  shelf value of the items in the deal
 * @property {number} promo   amount the deal rings up before coupons
 * @property {number} coupon  verified digital coupon total for the deal (0 if none verified)
 * @property {number} eb      ExtraBucks earned by the deal
 */

function dueOf(d) {
  return Math.max(0, cents(d.promo) - cents(d.coupon));
}

/** Exact minimum additional out-of-pocket from a state, memoized. */
function bestAdditionalOop(deals, dues, mask, balC, memo) {
  if (mask === 0) return 0;
  const key = mask + "|" + balC;
  const hit = memo.get(key);
  if (hit !== undefined) return hit;
  let best = Infinity;
  for (let i = 0; i < deals.length; i++) {
    if (!(mask & (1 << i))) continue;
    const used = Math.min(balC, dues[i]);
    const pay = dues[i] - used;
    const nextBal = balC - used + cents(deals[i].eb);
    const total = pay + bestAdditionalOop(deals, dues, mask ^ (1 << i), nextBal, memo);
    if (total < best) best = total;
  }
  memo.set(key, best);
  return best;
}

function planExact(deals) {
  const dues = deals.map(dueOf);
  const memo = new Map();
  let mask = (1 << deals.length) - 1;
  let balC = 0;
  const steps = [];
  let totalRetail = 0;
  let totalOopC = 0;

  while (mask !== 0) {
    const target = bestAdditionalOop(deals, dues, mask, balC, memo);
    // Among steps that achieve the optimum, prefer cheapest pay now,
    // then most ExtraBucks earned (Q67: most certain step first).
    let chosen = -1;
    let chosenPay = Infinity;
    let chosenEb = -1;
    for (let i = 0; i < deals.length; i++) {
      if (!(mask & (1 << i))) continue;
      const used = Math.min(balC, dues[i]);
      const pay = dues[i] - used;
      const nextBal = balC - used + cents(deals[i].eb);
      const total = pay + bestAdditionalOop(deals, dues, mask ^ (1 << i), nextBal, memo);
      if (total === target && (pay < chosenPay || (pay === chosenPay && deals[i].eb > chosenEb))) {
        chosen = i;
        chosenPay = pay;
        chosenEb = deals[i].eb;
      }
    }
    const deal = deals[chosen];
    const due = dues[chosen];
    const ebUsed = Math.min(balC, due);
    const pay = due - ebUsed;
    balC = balC - ebUsed + cents(deal.eb);
    mask ^= 1 << chosen;
    totalRetail += deal.retail;
    totalOopC += pay;
    steps.push({ deal, due: due / 100, ebUsed: ebUsed / 100, pay: pay / 100, ebAfter: balC / 100 });
  }
  return { steps, totalRetail, totalOop: totalOopC / 100, ebLeft: balC / 100 };
}

function planGreedy(deals) {
  const remaining = deals.slice();
  let ebBal = 0;
  let totalRetail = 0;
  let totalOop = 0;
  const steps = [];
  while (remaining.length) {
    let bestIdx = 0;
    let bestPay = Infinity;
    let bestEb = -1;
    remaining.forEach((d, i) => {
      const due = Math.max(0, d.promo - d.coupon);
      const pay = Math.max(0, due - ebBal);
      if (pay < bestPay - 1e-9 || (Math.abs(pay - bestPay) < 1e-9 && d.eb > bestEb)) {
        bestIdx = i;
        bestPay = pay;
        bestEb = d.eb;
      }
    });
    const deal = remaining.splice(bestIdx, 1)[0];
    const due = Math.max(0, deal.promo - deal.coupon);
    const ebUsed = Math.min(ebBal, due);
    const pay = due - ebUsed;
    ebBal = ebBal - ebUsed + deal.eb;
    totalRetail += deal.retail;
    totalOop += pay;
    steps.push({ deal, due, ebUsed, pay, ebAfter: ebBal });
  }
  return { steps, totalRetail, totalOop, ebLeft: ebBal };
}

/**
 * Plan the roll for a set of deals.
 * @param {Deal[]} deals
 * @returns {{method: "exact"|"greedy",
 *            steps: Array<{deal:Deal, due:number, ebUsed:number, pay:number, ebAfter:number}>,
 *            totals: {retail:number, oop:number, ebLeft:number, effective:number, saved:number}}}
 */
export function planRoll(deals) {
  const exact = deals.length <= EXACT_LIMIT;
  const r = exact ? planExact(deals) : planGreedy(deals);
  const effective = r.totalOop - r.ebLeft;
  return {
    method: exact ? "exact" : "greedy",
    steps: r.steps,
    totals: {
      retail: r.totalRetail,
      oop: r.totalOop,
      ebLeft: r.ebLeft,
      effective,
      saved: r.totalRetail - effective,
    },
  };
}
