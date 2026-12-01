"""Batch 2: CVS Exact DP Roll Planner stress & optimality tests (~280 tests)."""

import itertools
import math
import random
import pytest
from python.engine.cvs_planner import CVSDeal as Deal, EXACT_LIMIT, plan_roll


def _make_random_deals(seed: int, n: int) -> list[Deal]:
    rng = random.Random(seed)
    deals = []
    for i in range(n):
        retail = round(rng.uniform(4.0, 35.0), 2)
        promo = round(rng.uniform(3.0, retail), 2)
        coupon = round(rng.uniform(0.0, promo * 0.6), 2) if rng.random() > 0.3 else 0.0
        eb = float(rng.choice([0, 2, 3, 4, 5, 6, 8, 10]))
        deals.append(Deal(id=f"d{seed}_{i}", name=f"Deal {i}", retail=retail, promo=promo, coupon=coupon, eb=eb))
    return deals


def _simulate_order(order: tuple[Deal, ...]) -> tuple[int, int]:
    bal = 0
    oop = 0
    for d in order:
        due = max(0, round(d.promo * 100) - round(d.coupon * 100))
        used = min(bal, due)
        pay = due - used
        bal = bal - used + round(d.eb * 100)
        oop += pay
    return oop, bal


# 1. Exact Optimality vs All Permutations (120 tests: seeds 0..119)
@pytest.mark.parametrize("seed", range(120))
def test_cvs_exact_optimality_vs_permutations(seed):
    n = 2 + (seed % 5)  # sizes 2..6
    deals = _make_random_deals(seed, n)
    res = plan_roll(deals)

    assert res.method == "exact"
    assert len(res.steps) == n

    oop_c = round(res.totals.oop * 100)
    min_perm_oop = min(_simulate_order(p)[0] for p in itertools.permutations(deals))
    assert oop_c == min_perm_oop

    # Verify step-by-step accounting
    bal_c = 0
    for s in res.steps:
        due_c = max(0, round(s.deal.promo * 100) - round(s.deal.coupon * 100))
        used_c = round(s.eb_used * 100)
        pay_c = round(s.pay * 100)
        after_c = round(s.eb_after * 100)
        assert used_c == min(bal_c, due_c)
        assert pay_c == due_c - used_c
        assert after_c == bal_c - used_c + round(s.deal.eb * 100)
        bal_c = after_c


# 2. Order Invariance & Conservation Laws on Larger Baskets (80 tests: seeds 1000..1079)
@pytest.mark.parametrize("seed", range(1000, 1080))
def test_cvs_order_invariance_and_conservation(seed):
    n = 4 + (seed % 6)  # sizes 4..9
    deals = _make_random_deals(seed, n)
    res1 = plan_roll(deals)

    shuffled = deals[:]
    random.Random(seed + 9999).shuffle(shuffled)
    res2 = plan_roll(shuffled)

    # Optimal OOP and effective cost must be invariant under input order
    assert math.isclose(res1.totals.oop, res2.totals.oop, abs_tol=1e-9)
    assert math.isclose(res1.totals.effective, res2.totals.effective, abs_tol=1e-9)
    assert math.isclose(res1.totals.eb_left, res2.totals.eb_left, abs_tol=1e-9)

    # Conservation: effective == sum(due) - sum(eb)
    total_due = sum(max(0.0, round(d.promo * 100) - round(d.coupon * 100)) / 100 for d in deals)
    total_eb = sum(d.eb for d in deals)
    assert math.isclose(res1.totals.effective, total_due - total_eb, abs_tol=1e-6)


# 3. Edge Cases, Moneymakers, Ties & Greedy Fallback (60 tests)
@pytest.mark.parametrize("coupon_val", [0.0, 2.0, 5.0, 10.0, 15.0, 25.0])
@pytest.mark.parametrize("eb_val", [0.0, 2.0, 5.0, 10.0, 15.0])
def test_cvs_moneymakers_and_zero_due(coupon_val, eb_val):
    deals = [
        Deal(id="a", name="Item A", retail=10.0, promo=10.0, coupon=coupon_val, eb=eb_val),
        Deal(id="b", name="Item B", retail=12.0, promo=12.0, coupon=0.0, eb=4.0),
    ]
    res = plan_roll(deals)
    assert res.totals.oop >= 0.0
    assert res.totals.eb_left >= 0.0
    # If Item A due is 0, Q67 prefers Item A first (pay=0)
    if coupon_val >= 10.0:
        assert res.steps[0].deal.id == "a"
        assert res.steps[0].pay == 0.0


@pytest.mark.parametrize("count", [1, 2, 5, 8, 11, 12, 13, 14, 16, 20])
def test_cvs_exact_vs_greedy_threshold(count):
    deals = _make_random_deals(500 + count, count)
    res = plan_roll(deals)
    assert len(res.steps) == count
    if count <= EXACT_LIMIT:
        assert res.method == "exact"
    else:
        assert res.method == "greedy"


@pytest.mark.parametrize("tie_eb_a,tie_eb_b", [(2.0, 8.0), (3.0, 6.0), (1.0, 10.0), (0.0, 5.0), (4.0, 7.0)])
def test_cvs_q67_tie_breaking_max_eb_first(tie_eb_a, tie_eb_b):
    # Both have identical due=$5, so first step pays $5; Q67 picks larger EB first
    deals = [
        Deal(id="low", name="Low EB", retail=5.0, promo=5.0, coupon=0.0, eb=tie_eb_a),
        Deal(id="high", name="High EB", retail=5.0, promo=5.0, coupon=0.0, eb=tie_eb_b),
    ]
    res = plan_roll(deals)
    assert res.steps[0].deal.id == "high"


@pytest.mark.parametrize("idx", range(15))
def test_cvs_single_deal_identity(idx):
    d = _make_random_deals(700 + idx, 1)[0]
    res = plan_roll([d])
    due = max(0.0, round(d.promo * 100) - round(d.coupon * 100)) / 100
    assert math.isclose(res.totals.oop, due, abs_tol=1e-9)
    assert math.isclose(res.totals.eb_left, d.eb, abs_tol=1e-9)


# 4. Invalid Input Validation (20 tests)
@pytest.mark.parametrize(
    "bad_deal_kwargs",
    [
        {"id": "x", "name": "Bad", "retail": -1.0, "promo": 5.0, "coupon": 0.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": -0.01, "coupon": 0.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": -1.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": 0.0, "eb": -2.0},
        {"id": "x", "name": "Bad", "retail": float("nan"), "promo": 5.0, "coupon": 0.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": float("nan"), "coupon": 0.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": float("nan"), "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": 0.0, "eb": float("nan")},
        {"id": "x", "name": "Bad", "retail": -10.0, "promo": -5.0, "coupon": 0.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 10.0, "promo": 5.0, "coupon": -0.5, "eb": 2.0},
        {"id": "x", "name": "Bad", "retail": 10.0, "promo": 5.0, "coupon": 0.0, "eb": -0.1},
        {"id": "x", "name": "Bad", "retail": -0.5, "promo": 5.0, "coupon": 0.0, "eb": 2.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": -5.0, "coupon": 0.0, "eb": 2.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": -5.0, "eb": 2.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": 0.0, "eb": -5.0},
        {"id": "x", "name": "Bad", "retail": float("inf"), "promo": 5.0, "coupon": 0.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": float("inf"), "coupon": 0.0, "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": float("inf"), "eb": 0.0},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": 0.0, "eb": float("inf")},
        {"id": "x", "name": "Bad", "retail": 5.0, "promo": 5.0, "coupon": -99.0, "eb": 0.0},
    ],
)
def test_cvs_invalid_deals_rejected(bad_deal_kwargs):
    with pytest.raises((ValueError, OverflowError)):
        plan_roll([Deal(**bad_deal_kwargs)])
