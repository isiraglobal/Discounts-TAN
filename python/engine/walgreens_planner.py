"""walgreens_planner.py — the Walgreens Rewards roll planner.

DETERMINISTIC. No AI, no randomness, no network, no dates.
Same deals in -> same transaction sequence out, always.

Walgreens Rewards System Rules & Constraints:
1. Two Reward Currencies:
   - Register Rewards (RR): Physical Catalina coupons printed at the register.
     * Manufacturer RR: Printed from deals sponsored by manufacturers (e.g. P&G, Colgate).
       CRITICAL RULE: A manufacturer RR is considered a manufacturer coupon by the register.
       It CANNOT roll directly to purchase another manufacturer item if the number of
       manufacturer coupons exceeds the number of items in the transaction.
       Furthermore, using a manufacturer RR from a brand/deal (like P&G) to buy another
       deal from the same manufacturer/promotion will NOT trigger a new RR to print!
       To roll a manufacturer RR onto a deal with manufacturer coupons/items, filler items
       are required (or deal must be from a non-conflicting promo).
     * Store RR: Walgreens store coupon. Can stack with manufacturer coupons, but counts
       against spend thresholds.
   - Walgreens Cash (WCB / W Cash): Digital points in user's myWalgreens account.
     * Spend-based WCB boosters (e.g., "Earn $5 W Cash when you spend $20"):
       CRITICAL RULE: Paying with Walgreens Cash REDUCES the qualifying spend amount!
       Therefore, on Spend-threshold WCB deals, DO NOT pay with Walgreens Cash (WCB),
       otherwise you will fail to earn the booster WCB!
       Manufacturer RR, however, counts as tender or manufacturer coupon and generally
       does NOT reduce qualifying spend for spend boosters (unless it's a store coupon RR).
     * Quantity-based WCB deals (e.g., "Buy 2 get $4 W Cash"):
       Paying with W Cash is allowed without forfeiting the reward.

2. Filler Items:
   - When redeeming more manufacturer coupons/RRs than the item count of the deal,
     cheap filler items (e.g., $0.25-$0.50 caramels/pencil) are added to satisfy the
     register's 1-coupon-per-item rule.

3. Optimization Goal:
   - Strictly minimize cash Out-of-Pocket (OOP) without forfeiting rewards.
   - Exact subset DP / search with Q67 tie-breaking (cheapest cash first, max rewards earned).
   - Track separate balances:
     * rr_mfr: Manufacturer Register Rewards balance
     * rr_store: Store Register Rewards balance
     * wcb: Walgreens Cash balance (can be spent on non-spend-threshold deals)
   - Fallback to greedy heuristic if > 12 deals.
"""

from dataclasses import dataclass, field
import math
from typing import Dict, List, Literal, Optional, Tuple, Union

EXACT_LIMIT = 12


def to_cents(val: Union[int, float]) -> int:
    return int(round(val * 100))


@dataclass
class WalgreensDeal:
    id: str
    name: str
    retail: float
    promo: float
    mfr_coupon: float = 0.0
    store_coupon: float = 0.0
    # Reward earned by doing this deal
    earn_rr_mfr: float = 0.0
    earn_rr_store: float = 0.0
    earn_wcb: float = 0.0
    # Constraints
    item_count: int = 1
    is_spend_threshold: bool = False  # If True, cannot use WCB to pay (would invalidate spend)
    mfr_brand: Optional[str] = None   # e.g., "pg", "colgate" - RR cannot roll to same brand if mfr RR
    filler_needed: int = 0            # Calculated or designated filler items required

    @classmethod
    def from_dict(cls, d: dict) -> "WalgreensDeal":
        return cls(
            id=str(d.get("id", "")),
            name=str(d.get("name", "")),
            retail=float(d.get("retail", 0.0)),
            promo=float(d.get("promo", 0.0)),
            mfr_coupon=float(d.get("mfr_coupon", 0.0)),
            store_coupon=float(d.get("store_coupon", 0.0)),
            earn_rr_mfr=float(d.get("earn_rr_mfr", 0.0)),
            earn_rr_store=float(d.get("earn_rr_store", 0.0)),
            earn_wcb=float(d.get("earn_wcb", 0.0)),
            item_count=int(d.get("item_count", 1)),
            is_spend_threshold=bool(d.get("is_spend_threshold", False)),
            mfr_brand=d.get("mfr_brand"),
            filler_needed=int(d.get("filler_needed", 0)),
        )


@dataclass
class WalgreensPlanStep:
    deal: WalgreensDeal
    due_before_rewards: float
    rr_mfr_used: float
    rr_store_used: float
    wcb_used: float
    fillers_added: int
    filler_cost: float
    pay: float
    rr_mfr_after: float
    rr_store_after: float
    wcb_after: float

    def to_dict(self) -> dict:
        return {
            "deal": self.deal.__dict__,
            "dueBeforeRewards": self.due_before_rewards,
            "rrMfrUsed": self.rr_mfr_used,
            "rrStoreUsed": self.rr_store_used,
            "wcbUsed": self.wcb_used,
            "fillersAdded": self.fillers_added,
            "fillerCost": self.filler_cost,
            "pay": self.pay,
            "rrMfrAfter": self.rr_mfr_after,
            "rrStoreAfter": self.rr_store_after,
            "wcbAfter": self.wcb_after,
        }


@dataclass
class WalgreensTotals:
    retail: float
    oop: float
    rr_mfr_left: float
    rr_store_left: float
    wcb_left: float
    total_rewards_left: float
    effective: float
    saved: float


@dataclass
class WalgreensPlanResult:
    method: Literal["exact", "greedy"]
    steps: List[WalgreensPlanStep]
    totals: WalgreensTotals


def due_of(d: WalgreensDeal) -> int:
    return max(0, to_cents(d.promo) - to_cents(d.mfr_coupon) - to_cents(d.store_coupon))


def can_roll_mfr_rr(deal: WalgreensDeal, last_mfr_brand: Optional[str]) -> bool:
    """Check if manufacturer RR can roll onto this deal.
    If deal is from the same manufacturer brand (e.g. P&G deal generating RR),
    rolling same-brand mfr RR will forfeit new RR.
    """
    if last_mfr_brand and deal.mfr_brand and last_mfr_brand.lower() == deal.mfr_brand.lower():
        # Conflict: rolling mfr RR from same brand prevents earning new RR
        if deal.earn_rr_mfr > 0:
            return False
    return True


def plan_walgreens_exact(
    deals: List[WalgreensDeal],
    initial_rr_mfr: float = 0.0,
    initial_rr_store: float = 0.0,
    initial_wcb: float = 0.0,
    filler_price: float = 0.35,  # Typical caramel / cheap pencil filler cost
) -> Tuple[List[WalgreensPlanStep], float, float, float, float, float]:
    """Exact DP / search minimizing Out Of Pocket."""
    dues = [due_of(d) for d in deals]
    filler_c = to_cents(filler_price)
    memo: Dict[Tuple[int, int, int, int, Optional[str]], int] = {}

    def search(
        mask: int,
        rr_mfr_c: int,
        rr_store_c: int,
        wcb_c: int,
        last_mfr_brand: Optional[str],
    ) -> int:
        if mask == 0:
            return 0
        state = (mask, rr_mfr_c, rr_store_c, wcb_c, last_mfr_brand)
        if state in memo:
            return memo[state]

        best = math.inf
        for i in range(len(deals)):
            if not (mask & (1 << i)):
                continue
            d = deals[i]
            due = dues[i]

            # 1. Store RR can be used on anything up to due
            use_store_rr = min(rr_store_c, due)
            rem_due = due - use_store_rr

            # 2. Mfr RR can be used if no brand conflict
            use_mfr_rr = 0
            fillers_cnt = 0
            fillers_cost_c = 0
            if can_roll_mfr_rr(d, last_mfr_brand):
                use_mfr_rr = min(rr_mfr_c, rem_due)
                rem_due -= use_mfr_rr
                # Check coupon-to-item ratio for fillers
                mfr_coupons_count = (1 if d.mfr_coupon > 0 else 0) + (1 if use_mfr_rr > 0 else 0)
                if mfr_coupons_count > d.item_count:
                    fillers_cnt = mfr_coupons_count - d.item_count
                    fillers_cost_c = fillers_cnt * filler_c

            # 3. W Cash can only be used if NOT a spend threshold deal
            use_wcb = 0
            if not d.is_spend_threshold:
                use_wcb = min(wcb_c, rem_due)
                rem_due -= use_wcb

            pay = rem_due + fillers_cost_c
            next_rr_mfr = rr_mfr_c - use_mfr_rr + to_cents(d.earn_rr_mfr)
            next_rr_store = rr_store_c - use_store_rr + to_cents(d.earn_rr_store)
            next_wcb = wcb_c - use_wcb + to_cents(d.earn_wcb)
            next_brand = d.mfr_brand if d.earn_rr_mfr > 0 else last_mfr_brand

            total = pay + search(mask ^ (1 << i), next_rr_mfr, next_rr_store, next_wcb, next_brand)
            if total < best:
                best = total

        memo[state] = int(best)
        return int(best)

    # Reconstruct optimal path
    mask = (1 << len(deals)) - 1
    rr_mfr_c = to_cents(initial_rr_mfr)
    rr_store_c = to_cents(initial_rr_store)
    wcb_c = to_cents(initial_wcb)
    last_brand: Optional[str] = None

    steps: List[WalgreensPlanStep] = []
    total_retail = 0.0
    total_oop_c = 0

    while mask != 0:
        target = search(mask, rr_mfr_c, rr_store_c, wcb_c, last_brand)
        chosen = -1
        chosen_pay = math.inf
        chosen_earn = -1.0

        for i in range(len(deals)):
            if not (mask & (1 << i)):
                continue
            d = deals[i]
            due = dues[i]

            use_store_rr = min(rr_store_c, due)
            rem_due = due - use_store_rr

            use_mfr_rr = 0
            fillers_cnt = 0
            fillers_cost_c = 0
            if can_roll_mfr_rr(d, last_brand):
                use_mfr_rr = min(rr_mfr_c, rem_due)
                rem_due -= use_mfr_rr
                mfr_coupons_count = (1 if d.mfr_coupon > 0 else 0) + (1 if use_mfr_rr > 0 else 0)
                if mfr_coupons_count > d.item_count:
                    fillers_cnt = mfr_coupons_count - d.item_count
                    fillers_cost_c = fillers_cnt * filler_c

            use_wcb = 0
            if not d.is_spend_threshold:
                use_wcb = min(wcb_c, rem_due)
                rem_due -= use_wcb

            pay = rem_due + fillers_cost_c
            next_rr_mfr = rr_mfr_c - use_mfr_rr + to_cents(d.earn_rr_mfr)
            next_rr_store = rr_store_c - use_store_rr + to_cents(d.earn_rr_store)
            next_wcb = wcb_c - use_wcb + to_cents(d.earn_wcb)
            next_brand = d.mfr_brand if d.earn_rr_mfr > 0 else last_brand

            cost = pay + search(mask ^ (1 << i), next_rr_mfr, next_rr_store, next_wcb, next_brand)
            total_earned = d.earn_rr_mfr + d.earn_rr_store + d.earn_wcb
            if cost == target:
                if pay < chosen_pay or (pay == chosen_pay and total_earned > chosen_earn):
                    chosen = i
                    chosen_pay = pay
                    chosen_earn = total_earned

        # Execute chosen step
        d = deals[chosen]
        due = dues[chosen]
        use_store_rr = min(rr_store_c, due)
        rem_due = due - use_store_rr

        use_mfr_rr = 0
        fillers_cnt = 0
        fillers_cost_c = 0
        if can_roll_mfr_rr(d, last_brand):
            use_mfr_rr = min(rr_mfr_c, rem_due)
            rem_due -= use_mfr_rr
            mfr_coupons_count = (1 if d.mfr_coupon > 0 else 0) + (1 if use_mfr_rr > 0 else 0)
            if mfr_coupons_count > d.item_count:
                fillers_cnt = mfr_coupons_count - d.item_count
                fillers_cost_c = fillers_cnt * filler_c

        use_wcb = 0
        if not d.is_spend_threshold:
            use_wcb = min(wcb_c, rem_due)
            rem_due -= use_wcb

        pay = rem_due + fillers_cost_c
        rr_mfr_c = rr_mfr_c - use_mfr_rr + to_cents(d.earn_rr_mfr)
        rr_store_c = rr_store_c - use_store_rr + to_cents(d.earn_rr_store)
        wcb_c = wcb_c - use_wcb + to_cents(d.earn_wcb)
        if d.earn_rr_mfr > 0:
            last_brand = d.mfr_brand

        mask ^= (1 << chosen)
        total_retail += d.retail + (fillers_cnt * filler_price)
        total_oop_c += pay

        steps.append(
            WalgreensPlanStep(
                deal=d,
                due_before_rewards=due / 100.0,
                rr_mfr_used=use_mfr_rr / 100.0,
                rr_store_used=use_store_rr / 100.0,
                wcb_used=use_wcb / 100.0,
                fillers_added=fillers_cnt,
                filler_cost=(fillers_cost_c / 100.0),
                pay=pay / 100.0,
                rr_mfr_after=rr_mfr_c / 100.0,
                rr_store_after=rr_store_c / 100.0,
                wcb_after=wcb_c / 100.0,
            )
        )

    return (
        steps,
        total_retail,
        total_oop_c / 100.0,
        rr_mfr_c / 100.0,
        rr_store_c / 100.0,
        wcb_c / 100.0,
    )


def plan_walgreens_greedy(
    deals: List[WalgreensDeal],
    initial_rr_mfr: float = 0.0,
    initial_rr_store: float = 0.0,
    initial_wcb: float = 0.0,
    filler_price: float = 0.35,
) -> Tuple[List[WalgreensPlanStep], float, float, float, float, float]:
    """Greedy fallback for large baskets (> 12 deals)."""
    remaining = list(deals)
    rr_mfr = initial_rr_mfr
    rr_store = initial_rr_store
    wcb = initial_wcb
    last_brand: Optional[str] = None
    total_retail = 0.0
    total_oop = 0.0
    steps: List[WalgreensPlanStep] = []

    while remaining:
        best_idx = 0
        best_pay = math.inf
        best_earn = -1.0

        for i, d in enumerate(remaining):
            due = max(0.0, d.promo - d.mfr_coupon - d.store_coupon)
            use_store_rr = min(rr_store, due)
            rem_due = due - use_store_rr

            use_mfr_rr = 0.0
            fillers_cnt = 0
            fillers_cost = 0.0
            if can_roll_mfr_rr(d, last_brand):
                use_mfr_rr = min(rr_mfr, rem_due)
                rem_due -= use_mfr_rr
                mfr_coupons_count = (1 if d.mfr_coupon > 0 else 0) + (1 if use_mfr_rr > 0 else 0)
                if mfr_coupons_count > d.item_count:
                    fillers_cnt = mfr_coupons_count - d.item_count
                    fillers_cost = fillers_cnt * filler_price

            use_wcb = 0.0
            if not d.is_spend_threshold:
                use_wcb = min(wcb, rem_due)
                rem_due -= use_wcb

            pay = rem_due + fillers_cost
            earn = d.earn_rr_mfr + d.earn_rr_store + d.earn_wcb
            if pay < best_pay - 1e-9 or (abs(pay - best_pay) < 1e-9 and earn > best_earn):
                best_idx = i
                best_pay = pay
                best_earn = earn

        d = remaining.pop(best_idx)
        due = max(0.0, d.promo - d.mfr_coupon - d.store_coupon)
        use_store_rr = min(rr_store, due)
        rem_due = due - use_store_rr

        use_mfr_rr = 0.0
        fillers_cnt = 0
        fillers_cost = 0.0
        if can_roll_mfr_rr(d, last_brand):
            use_mfr_rr = min(rr_mfr, rem_due)
            rem_due -= use_mfr_rr
            mfr_coupons_count = (1 if d.mfr_coupon > 0 else 0) + (1 if use_mfr_rr > 0 else 0)
            if mfr_coupons_count > d.item_count:
                fillers_cnt = mfr_coupons_count - d.item_count
                fillers_cost = fillers_cnt * filler_price

        use_wcb = 0.0
        if not d.is_spend_threshold:
            use_wcb = min(wcb, rem_due)
            rem_due -= use_wcb

        pay = rem_due + fillers_cost
        rr_mfr = rr_mfr - use_mfr_rr + d.earn_rr_mfr
        rr_store = rr_store - use_store_rr + d.earn_rr_store
        wcb = wcb - use_wcb + d.earn_wcb
        if d.earn_rr_mfr > 0:
            last_brand = d.mfr_brand

        total_retail += d.retail + (fillers_cnt * filler_price)
        total_oop += pay

        steps.append(
            WalgreensPlanStep(
                deal=d,
                due_before_rewards=due,
                rr_mfr_used=use_mfr_rr,
                rr_store_used=use_store_rr,
                wcb_used=use_wcb,
                fillers_added=fillers_cnt,
                filler_cost=fillers_cost,
                pay=pay,
                rr_mfr_after=rr_mfr,
                rr_store_after=rr_store,
                wcb_after=wcb,
            )
        )

    return steps, total_retail, total_oop, rr_mfr, rr_store, wcb


def plan_walgreens_roll(
    deals_input: List[Union[WalgreensDeal, dict]],
    initial_rr_mfr: float = 0.0,
    initial_rr_store: float = 0.0,
    initial_wcb: float = 0.0,
    filler_price: float = 0.35,
) -> WalgreensPlanResult:
    """Plan roll for a set of Walgreens deals."""
    deals: List[WalgreensDeal] = []
    for d in deals_input:
        if isinstance(d, dict):
            for k in [
                "retail",
                "promo",
                "mfr_coupon",
                "store_coupon",
                "earn_rr_mfr",
                "earn_rr_store",
                "earn_wcb",
            ]:
                if k in d and (not isinstance(d[k], (int, float)) or not math.isfinite(d[k]) or d[k] < 0):
                    raise ValueError(f"invalid deal value for {k}: {d[k]}")
            deals.append(WalgreensDeal.from_dict(d))
        elif isinstance(d, WalgreensDeal):
            for k in [
                "retail",
                "promo",
                "mfr_coupon",
                "store_coupon",
                "earn_rr_mfr",
                "earn_rr_store",
                "earn_wcb",
            ]:
                v = getattr(d, k)
                if not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                    raise ValueError(f"invalid deal value for {k}: {v}")
            deals.append(d)
        else:
            raise ValueError(f"expected WalgreensDeal or dict, got {type(d)}")

    exact = len(deals) <= EXACT_LIMIT
    if exact:
        steps, retail, oop, rr_mfr, rr_store, wcb = plan_walgreens_exact(
            deals, initial_rr_mfr, initial_rr_store, initial_wcb, filler_price
        )
    else:
        steps, retail, oop, rr_mfr, rr_store, wcb = plan_walgreens_greedy(
            deals, initial_rr_mfr, initial_rr_store, initial_wcb, filler_price
        )

    total_rewards_left = rr_mfr + rr_store + wcb
    effective = oop - total_rewards_left
    return WalgreensPlanResult(
        method="exact" if exact else "greedy",
        steps=steps,
        totals=WalgreensTotals(
            retail=retail,
            oop=oop,
            rr_mfr_left=rr_mfr,
            rr_store_left=rr_store,
            wcb_left=wcb,
            total_rewards_left=total_rewards_left,
            effective=effective,
            saved=retail - effective,
        ),
    )
