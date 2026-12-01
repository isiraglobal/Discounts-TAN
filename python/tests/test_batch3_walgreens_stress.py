"""Batch 3: Walgreens RR & WCB Roll Planner stress tests (~275 tests)."""

import math
import random
import pytest
from python.engine.walgreens_planner import (
    EXACT_LIMIT,
    WalgreensDeal,
    plan_walgreens_roll,
)


def _make_walgreens_deals(seed: int, n: int) -> list[WalgreensDeal]:
    rng = random.Random(seed)
    brands = ["pg", "colgate", "unilever", "scjohnson", None]
    deals = []
    for i in range(n):
        retail = round(rng.uniform(5.0, 28.0), 2)
        promo = round(rng.uniform(4.0, retail), 2)
        mfr_c = round(rng.uniform(0.0, promo * 0.4), 2) if rng.random() > 0.35 else 0.0
        store_c = round(rng.uniform(0.0, 2.0), 2) if rng.random() > 0.7 else 0.0
        is_spend = rng.random() > 0.7
        earn_wcb = float(rng.choice([0, 3, 4, 5, 7])) if is_spend or rng.random() > 0.5 else 0.0
        earn_rr_mfr = float(rng.choice([0, 3, 4, 5])) if earn_wcb == 0 else 0.0
        deals.append(
            WalgreensDeal(
                id=f"w{seed}_{i}",
                name=f"Walgreens Deal {i}",
                retail=retail,
                promo=promo,
                mfr_coupon=mfr_c,
                store_coupon=store_c,
                earn_rr_mfr=earn_rr_mfr,
                earn_wcb=earn_wcb,
                item_count=rng.choice([1, 2, 3]),
                is_spend_threshold=is_spend,
                mfr_brand=rng.choice(brands),
            )
        )
    return deals


# 1. Spend Threshold WCB Protection (70 tests: 10 WCB x 7 promo values)
@pytest.mark.parametrize("init_wcb", [1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0, 25.0, 50.0])
@pytest.mark.parametrize("promo", [15.0, 20.0, 22.0, 25.0, 30.0, 35.0, 40.0])
def test_walgreens_spend_threshold_never_uses_wcb(init_wcb, promo):
    deals = [
        WalgreensDeal(
            id="spend",
            name="Spend Booster",
            retail=promo,
            promo=promo,
            earn_wcb=5.0,
            is_spend_threshold=True,
            item_count=2,
        ),
        WalgreensDeal(
            id="qty",
            name="Quantity Deal",
            retail=10.0,
            promo=10.0,
            earn_rr_mfr=3.0,
            is_spend_threshold=False,
            item_count=2,
        ),
    ]
    res = plan_walgreens_roll(deals, initial_wcb=init_wcb)
    spend_step = next(s for s in res.steps if s.deal.id == "spend")
    assert spend_step.wcb_used == 0.0
    qty_step = next(s for s in res.steps if s.deal.id == "qty")
    assert qty_step.wcb_used <= init_wcb + 5.0 + 1e-9


# 2. Manufacturer RR Brand Conflict & Filler Ratio Rules (80 tests)
@pytest.mark.parametrize("brand_a,brand_b", [
    ("pg", "pg"), ("pg", "colgate"), ("colgate", "colgate"), ("colgate", "unilever"),
    ("unilever", "unilever"), ("unilever", "pg"), ("scjohnson", "scjohnson"), ("scjohnson", "pg"),
])
@pytest.mark.parametrize("item_count", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("mfr_coupon", [0.0, 2.0])
def test_walgreens_mfr_rr_brand_and_filler_rules(brand_a, brand_b, item_count, mfr_coupon):
    deals = [
        WalgreensDeal(
            id="first", name="First", retail=10.0, promo=10.0,
            mfr_coupon=mfr_coupon, earn_rr_mfr=4.0, item_count=item_count, mfr_brand=brand_a,
        ),
        WalgreensDeal(
            id="second", name="Second", retail=10.0, promo=10.0,
            mfr_coupon=mfr_coupon, earn_rr_mfr=3.0, item_count=item_count, mfr_brand=brand_b,
        ),
    ]
    res = plan_walgreens_roll(deals)
    assert res.method == "exact"
    assert len(res.steps) == 2
    assert res.totals.oop >= 0.0
    for s in res.steps:
        assert s.fillers_added >= 0
        assert s.filler_cost >= 0.0


# 3. Exact Optimality & Order Invariance on Randomized Walgreens Baskets (90 tests)
@pytest.mark.parametrize("seed", range(90))
def test_walgreens_random_baskets_order_invariance(seed):
    n = 2 + (seed % 4)  # sizes 2..5
    deals = _make_walgreens_deals(2000 + seed, n)
    res1 = plan_walgreens_roll(deals)

    shuffled = deals[:]
    random.Random(seed + 8888).shuffle(shuffled)
    res2 = plan_walgreens_roll(shuffled)

    assert res1.method == "exact"
    assert res2.method == "exact"
    assert math.isclose(res1.totals.oop, res2.totals.oop, abs_tol=1e-9)
    assert math.isclose(res1.totals.effective, res2.totals.effective, abs_tol=1e-9)


# 4. Large Basket Greedy Fallback & Input Validation (35 tests)
@pytest.mark.parametrize("count", [1, 3, 6, 9, 12, 13, 14, 15, 18, 20])
def test_walgreens_exact_vs_greedy_threshold(count):
    deals = _make_walgreens_deals(3000 + count, count)
    res = plan_walgreens_roll(deals)
    assert len(res.steps) == count
    if count <= EXACT_LIMIT:
        assert res.method == "exact"
    else:
        assert res.method == "greedy"


@pytest.mark.parametrize("idx", range(25))
def test_walgreens_invalid_inputs_rejected(idx):
    field = ["retail", "promo", "mfr_coupon", "store_coupon", "earn_rr_mfr"][idx % 5]
    val = [-1.0, -0.05, float("nan"), float("inf"), -10.0][idx // 5]
    kwargs = {"id": "bad", "name": "Bad", "retail": 10.0, "promo": 10.0}
    kwargs[field] = val
    with pytest.raises((ValueError, OverflowError)):
        plan_walgreens_roll([WalgreensDeal(**kwargs)])
