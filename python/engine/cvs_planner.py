"""cvs_planner.py — the CVS ExtraBucks roll planner.

DETERMINISTIC. No AI, no randomness, no network, no dates.
Same deals in -> same transaction sequence out, always.
Mirrors math/planner.mjs (exact subset DP roll planner minimizing cash out-of-pocket,
cents precision, Q67 tie-breaking: cheapest first then max EB earned, fallback to
greedy with labeled method for >12 deals).

Model:
  Each deal is one transaction. A deal's amount due is
  max(0, promo - coupon). ExtraBucks from earlier transactions pay
  down later ones; each deal earns its ExtraBucks once.

What ordering can and cannot change:
  When every selected deal is bought, the EFFECTIVE cost
  (out of pocket - ExtraBucks left) is the same for every ordering:
  total dues - total ExtraBucks earned. Ordering decides only how
  much cash is fronted (out of pocket) versus left as ExtraBucks.
  This planner therefore minimizes out of pocket — equivalently,
  it minimizes stranded ExtraBucks. Among minimum-cash orders it
  prefers the cheapest next step, then the largest ExtraBucks
  earned, so the run starts with the transaction most certain to
  match at the register (Master's Q67).

Algorithm:
  Exact search (memoized DP over subsets and balances) for
  baskets of up to EXACT_LIMIT deals (12). Above that, a greedy
  cheapest-cash-first fallback runs and the result is labeled method: "greedy".
"""

from dataclasses import dataclass
import math
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

EXACT_LIMIT = 12


def to_cents(val: Union[int, float]) -> int:
    return int(round(val * 100))


@dataclass
class CVSDeal:
    id: str
    name: str
    retail: float
    promo: float
    coupon: float
    eb: float

    @classmethod
    def from_dict(cls, d: dict) -> "CVSDeal":
        return cls(
            id=str(d.get("id", "")),
            name=str(d.get("name", "")),
            retail=float(d.get("retail", 0.0)),
            promo=float(d.get("promo", 0.0)),
            coupon=float(d.get("coupon", 0.0)),
            eb=float(d.get("eb", 0.0)),
        )


@dataclass
class CVSPlanStep:
    deal: CVSDeal
    due: float
    eb_used: float
    pay: float
    eb_after: float

    def to_dict(self) -> dict:
        return {
            "deal": self.deal.__dict__,
            "due": self.due,
            "ebUsed": self.eb_used,
            "pay": self.pay,
            "ebAfter": self.eb_after,
        }


@dataclass
class CVSTotals:
    retail: float
    oop: float
    eb_left: float
    effective: float
    saved: float


@dataclass
class CVSPlanResult:
    method: Literal["exact", "greedy"]
    steps: List[CVSPlanStep]
    totals: CVSTotals


def due_of(d: CVSDeal) -> int:
    return max(0, to_cents(d.promo) - to_cents(d.coupon))


def _best_additional_oop(
    deals: List[CVSDeal],
    dues: List[int],
    mask: int,
    bal_c: int,
    memo: Dict[Tuple[int, int], int],
) -> int:
    if mask == 0:
        return 0
    state_key = (mask, bal_c)
    if state_key in memo:
        return memo[state_key]

    best = math.inf
    n = len(deals)
    for i in range(n):
        if not (mask & (1 << i)):
            continue
        used = min(bal_c, dues[i])
        pay = dues[i] - used
        next_bal = bal_c - used + to_cents(deals[i].eb)
        total = pay + _best_additional_oop(deals, dues, mask ^ (1 << i), next_bal, memo)
        if total < best:
            best = total

    memo[state_key] = int(best)
    return int(best)


def plan_exact(deals: List[CVSDeal]) -> Tuple[List[CVSPlanStep], float, float, float]:
    dues = [due_of(d) for d in deals]
    memo: Dict[Tuple[int, int], int] = {}
    mask = (1 << len(deals)) - 1
    bal_c = 0
    steps: List[CVSPlanStep] = []
    total_retail = 0.0
    total_oop_c = 0

    while mask != 0:
        target = _best_additional_oop(deals, dues, mask, bal_c, memo)
        chosen = -1
        chosen_pay = math.inf
        chosen_eb = -1.0

        for i in range(len(deals)):
            if not (mask & (1 << i)):
                continue
            used = min(bal_c, dues[i])
            pay = dues[i] - used
            next_bal = bal_c - used + to_cents(deals[i].eb)
            total = pay + _best_additional_oop(deals, dues, mask ^ (1 << i), next_bal, memo)
            if total == target:
                if pay < chosen_pay or (pay == chosen_pay and deals[i].eb > chosen_eb):
                    chosen = i
                    chosen_pay = pay
                    chosen_eb = deals[i].eb

        deal = deals[chosen]
        due = dues[chosen]
        eb_used = min(bal_c, due)
        pay = due - eb_used
        bal_c = bal_c - eb_used + to_cents(deal.eb)
        mask ^= (1 << chosen)
        total_retail += deal.retail
        total_oop_c += pay

        steps.append(
            CVSPlanStep(
                deal=deal,
                due=due / 100.0,
                eb_used=eb_used / 100.0,
                pay=pay / 100.0,
                eb_after=bal_c / 100.0,
            )
        )

    return steps, total_retail, total_oop_c / 100.0, bal_c / 100.0


def plan_greedy(deals: List[CVSDeal]) -> Tuple[List[CVSPlanStep], float, float, float]:
    remaining = list(deals)
    eb_bal = 0.0
    total_retail = 0.0
    total_oop = 0.0
    steps: List[CVSPlanStep] = []

    while remaining:
        best_idx = 0
        best_pay = math.inf
        best_eb = -1.0

        for i, d in enumerate(remaining):
            due = max(0.0, d.promo - d.coupon)
            pay = max(0.0, due - eb_bal)
            if pay < best_pay - 1e-9 or (abs(pay - best_pay) < 1e-9 and d.eb > best_eb):
                best_idx = i
                best_pay = pay
                best_eb = d.eb

        deal = remaining.pop(best_idx)
        due = max(0.0, deal.promo - deal.coupon)
        eb_used = min(eb_bal, due)
        pay = due - eb_used
        eb_bal = eb_bal - eb_used + deal.eb
        total_retail += deal.retail
        total_oop += pay

        steps.append(
            CVSPlanStep(
                deal=deal,
                due=due,
                eb_used=eb_used,
                pay=pay,
                eb_after=eb_bal,
            )
        )

    return steps, total_retail, total_oop, eb_bal


def plan_roll(deals_input: List[Union[CVSDeal, dict]]) -> CVSPlanResult:
    """Plan the roll for a set of CVS deals."""
    deals: List[CVSDeal] = []
    for d in deals_input:
        if isinstance(d, dict):
            # Validate input
            for k in ["retail", "promo", "coupon", "eb"]:
                if k in d and (not isinstance(d[k], (int, float)) or not math.isfinite(d[k]) or d[k] < 0):
                    raise ValueError(f"invalid deal value for {k}: {d[k]}")
            deals.append(CVSDeal.from_dict(d))
        elif isinstance(d, CVSDeal):
            for k in ["retail", "promo", "coupon", "eb"]:
                v = getattr(d, k)
                if not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                    raise ValueError(f"invalid deal value for {k}: {v}")
            deals.append(d)
        else:
            raise ValueError(f"expected CVSDeal or dict, got {type(d)}")

    exact = len(deals) <= EXACT_LIMIT
    if exact:
        steps, total_retail, total_oop, eb_left = plan_exact(deals)
    else:
        steps, total_retail, total_oop, eb_left = plan_greedy(deals)

    effective = total_oop - eb_left
    return CVSPlanResult(
        method="exact" if exact else "greedy",
        steps=steps,
        totals=CVSTotals(
            retail=total_retail,
            oop=total_oop,
            eb_left=eb_left,
            effective=effective,
            saved=total_retail - effective,
        ),
    )
