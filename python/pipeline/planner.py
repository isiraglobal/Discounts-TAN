"""
planner.py — Deterministic roll planner for store discount stacking.
Ported from math/planner.mjs to maintain 100% mathematical and behavioral parity.

DETERMINISTIC:
- Exact search (DFS + memoization over subsets and balances) for baskets up to EXACT_LIMIT deals.
- Fallback to greedy cheapest-cash-first for large baskets.
- Same deals in -> same transaction sequence out, always.
"""

from dataclasses import dataclass, asdict
from typing import List, Dict, Tuple, Optional, Any
import math

EXACT_LIMIT = 12

def cents(n: float) -> int:
    return int(round(n * 100))

@dataclass
class Deal:
    id: str
    name: str
    retail: float
    promo: float
    coupon: float
    eb: float  # ExtraBucks (CVS) or Register Rewards / Walgreens Cash (Walgreens)
    category: Optional[str] = "General"
    store: Optional[str] = "cvs"
    items: Optional[List[str]] = None
    coupon_desc: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Deal":
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            retail=float(data.get("retail", 0.0)),
            promo=float(data.get("promo", 0.0)),
            coupon=float(data.get("coupon", 0.0)),
            eb=float(data.get("eb", 0.0)),
            category=data.get("category", "General"),
            store=data.get("store", "cvs"),
            items=data.get("items", []),
            coupon_desc=data.get("coupon_desc", ""),
            notes=data.get("notes", ""),
        )

@dataclass
class Step:
    deal: Deal
    due: float
    eb_used: float
    pay: float
    eb_after: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "deal": self.deal.to_dict(),
            "due": round(self.due, 2),
            "ebUsed": round(self.eb_used, 2),
            "pay": round(self.pay, 2),
            "ebAfter": round(self.eb_after, 2),
        }

@dataclass
class PlanResult:
    method: str
    steps: List[Step]
    totals: Dict[str, float]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method": self.method,
            "steps": [s.to_dict() for s in self.steps],
            "totals": {k: round(v, 2) for k, v in self.totals.items()},
        }

def due_of(d: Deal) -> int:
    return max(0, cents(d.promo) - cents(d.coupon))

def _best_additional_oop(deals: List[Deal], dues: List[int], mask: int, bal_c: int, memo: Dict[str, int]) -> int:
    if mask == 0:
        return 0
    key = f"{mask}|{bal_c}"
    if key in memo:
        return memo[key]

    best = float("inf")
    for i in range(len(deals)):
        if not (mask & (1 << i)):
            continue
        used = min(bal_c, dues[i])
        pay = dues[i] - used
        next_bal = bal_c - used + cents(deals[i].eb)
        total = pay + _best_additional_oop(deals, dues, mask ^ (1 << i), next_bal, memo)
        if total < best:
            best = total

    memo[key] = int(best)
    return int(best)

def plan_exact(deals: List[Deal]) -> Tuple[List[Step], float, float, float]:
    dues = [due_of(d) for d in deals]
    memo: Dict[str, int] = {}
    mask = (1 << len(deals)) - 1
    bal_c = 0
    steps: List[Step] = []
    total_retail = 0.0
    total_oop_c = 0

    while mask != 0:
        target = _best_additional_oop(deals, dues, mask, bal_c, memo)
        chosen = -1
        chosen_pay = float("inf")
        chosen_eb = -1.0

        for i in range(len(deals)):
            if not (mask & (1 << i)):
                continue
            used = min(bal_c, dues[i])
            pay = dues[i] - used
            next_bal = bal_c - used + cents(deals[i].eb)
            total = pay + _best_additional_oop(deals, dues, mask ^ (1 << i), next_bal, memo)

            if total == target and (pay < chosen_pay or (pay == chosen_pay and deals[i].eb > chosen_eb)):
                chosen = i
                chosen_pay = pay
                chosen_eb = deals[i].eb

        deal = deals[chosen]
        due = dues[chosen]
        eb_used = min(bal_c, due)
        pay = due - eb_used
        bal_c = bal_c - eb_used + cents(deal.eb)
        mask ^= (1 << chosen)
        total_retail += deal.retail
        total_oop_c += pay
        steps.append(Step(
            deal=deal,
            due=due / 100.0,
            eb_used=eb_used / 100.0,
            pay=pay / 100.0,
            eb_after=bal_c / 100.0,
        ))

    return steps, total_retail, total_oop_c / 100.0, bal_c / 100.0

def plan_greedy(deals: List[Deal]) -> Tuple[List[Step], float, float, float]:
    remaining = list(deals)
    eb_bal = 0.0
    total_retail = 0.0
    total_oop = 0.0
    steps: List[Step] = []

    while remaining:
        best_idx = 0
        best_pay = float("inf")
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
        steps.append(Step(
            deal=deal,
            due=due,
            eb_used=eb_used,
            pay=pay,
            eb_after=eb_bal,
        ))

    return steps, total_retail, total_oop, eb_bal

def plan_roll(deals: List[Deal]) -> PlanResult:
    exact = len(deals) <= EXACT_LIMIT
    if exact:
        steps, total_retail, total_oop, eb_left = plan_exact(deals)
        method = "exact"
    else:
        steps, total_retail, total_oop, eb_left = plan_greedy(deals)
        method = "greedy"

    effective = total_oop - eb_left
    totals = {
        "retail": total_retail,
        "oop": total_oop,
        "ebLeft": eb_left,
        "effective": effective,
        "saved": total_retail - effective,
    }
    return PlanResult(method=method, steps=steps, totals=totals)
