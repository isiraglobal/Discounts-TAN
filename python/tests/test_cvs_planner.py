"""Tests for CVS planner mirroring math/test/planner.test.mjs and weekly scenarios."""

import itertools
import pytest
from engine.cvs_planner import CVSDeal, plan_roll


def cents(n: float) -> float:
    return round(n * 100) / 100


NOV_22_28 = [
    {"id": "colgate",  "name": "Colgate Optic White / Total", "retail": 12.00, "promo": 12.00, "coupon": 5.00, "eb": 6},
    {"id": "conair",   "name": "Conair Hair Dryer",           "retail": 14.99, "promo": 14.99, "coupon": 0,    "eb": 10},
    {"id": "tidegain", "name": "Tide / Gain Liquid",          "retail": 25.98, "promo": 25.98, "coupon": 0,    "eb": 8},
    {"id": "charmin",  "name": "Charmin / Bounty",            "retail": 29.97, "promo": 29.97, "coupon": 0,    "eb": 8},
    {"id": "hs",       "name": "Head & Shoulders",            "retail": 13.98, "promo": 13.98, "coupon": 0,    "eb": 4},
]

NOV_29_G = [
    {"id": "colgate",   "name": "Colgate Optic White Stain Fighter 2x$4", "retail": 8.00,   "promo": 8.00,   "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap / Irish Spring 2x$5",           "retail": 10.00,  "promo": 10.00,  "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive 2x$5.49",                 "retail": 10.98,  "promo": 10.98,  "coupon": 0,    "eb": 5},
    {"id": "poise",     "name": "Poise Liners 2x$5.49",                   "retail": 10.98,  "promo": 10.98,  "coupon": 2.50, "eb": 7},
    {"id": "household", "name": "P&G household basket $30.97",            "retail": 30.97,  "promo": 30.97,  "coupon": 9.00, "eb": 10},
    {"id": "gillette",  "name": "Gillette / Venus 2x$9.99",               "retail": 19.98,  "promo": 19.98,  "coupon": 0,    "eb": 6},
    {"id": "axe",       "name": "Axe 2x$6.29",                            "retail": 12.58,  "promo": 12.58,  "coupon": 5.00, "eb": 4},
    {"id": "nivea",     "name": "Nivea Men 2x$5.99",                      "retail": 11.98,  "promo": 11.98,  "coupon": 4.00, "eb": 5},
    {"id": "crest",     "name": "Crest 3x$4.99",                          "retail": 14.97,  "promo": 14.97,  "coupon": 5.00, "eb": 5},
]

# Nov 29–Dec 5 Scenarios C, C2, E, F from planner-update-nov29-dec5-v3-redig-2026-11-29.md
# Scenario C: original 5, verified digitals only (Colgate $2, Softsoap $3.50, Gillette $0, Depend at prepared $14/$0)
NOV_29_C = [
    {"id": "colgate",   "name": "Colgate Optic White Stain Fighter 2x$4", "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap / Irish Spring 2x$5",           "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive 2x$5.49",                 "retail": 10.98, "promo": 10.98, "coupon": 0,    "eb": 5},
    {"id": "depend",    "name": "Depend / Poise (prepared)",              "retail": 14.00, "promo": 14.00, "coupon": 0,    "eb": 7},
    {"id": "gillette",  "name": "Gillette / Venus 2x$9.99",               "retail": 19.98, "promo": 19.98, "coupon": 0,    "eb": 6},
]

# Scenario C2: original 5 with verified Poise liners ($10.98 - $2.50) instead of prepared Depend
NOV_29_C2 = [
    {"id": "colgate",   "name": "Colgate Optic White Stain Fighter 2x$4", "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap / Irish Spring 2x$5",           "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive 2x$5.49",                 "retail": 10.98, "promo": 10.98, "coupon": 0,    "eb": 5},
    {"id": "poise",     "name": "Poise Liners 2x$5.49",                   "retail": 10.98, "promo": 10.98, "coupon": 2.50, "eb": 7},
    {"id": "gillette",  "name": "Gillette / Venus 2x$9.99",               "retail": 19.98, "promo": 19.98, "coupon": 0,    "eb": 6},
]

# Scenario E: C2 + household basket with $6 coupons
NOV_29_E = [
    {"id": "colgate",   "name": "Colgate Optic White Stain Fighter 2x$4", "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap / Irish Spring 2x$5",           "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive 2x$5.49",                 "retail": 10.98, "promo": 10.98, "coupon": 0,    "eb": 5},
    {"id": "poise",     "name": "Poise Liners 2x$5.49",                   "retail": 10.98, "promo": 10.98, "coupon": 2.50, "eb": 7},
    {"id": "household", "name": "P&G household basket $30.97",            "retail": 30.97, "promo": 30.97, "coupon": 6.00, "eb": 10},
    {"id": "gillette",  "name": "Gillette / Venus 2x$9.99",               "retail": 19.98, "promo": 19.98, "coupon": 0,    "eb": 6},
]

# Scenario F: E with Gain Fireworks $5 digital (household coupons $9)
NOV_29_F = [
    {"id": "colgate",   "name": "Colgate Optic White Stain Fighter 2x$4", "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap / Irish Spring 2x$5",           "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive 2x$5.49",                 "retail": 10.98, "promo": 10.98, "coupon": 0,    "eb": 5},
    {"id": "poise",     "name": "Poise Liners 2x$5.49",                   "retail": 10.98, "promo": 10.98, "coupon": 2.50, "eb": 7},
    {"id": "household", "name": "P&G household basket $30.97",            "retail": 30.97, "promo": 30.97, "coupon": 9.00, "eb": 10},
    {"id": "gillette",  "name": "Gillette / Venus 2x$9.99",               "retail": 19.98, "promo": 19.98, "coupon": 0,    "eb": 6},
]


def test_nov_22_28_exact_optimum():
    """Case 1: Nov 22-28 set exact optimum fronts $59.92 OOP with $4 EB left."""
    res = plan_roll(NOV_22_28)
    assert res.method == "exact"
    assert cents(res.totals.retail) == 96.92
    assert cents(res.totals.oop) == 59.92
    assert cents(res.totals.eb_left) == 4.00
    assert cents(res.totals.effective) == 55.92


def test_nov_29_scenario_g_optimum():
    """Case 2: Nov 29 Scenario G hits exact optimum $52.44 OOP with $3 EB left (beating hand-built $54.44 / greedy $59.44)."""
    res = plan_roll(NOV_29_G)
    assert res.method == "exact"
    assert cents(res.totals.retail) == 130.44
    assert cents(res.totals.oop) == 52.44
    assert cents(res.totals.eb_left) == 3.00
    assert cents(res.totals.effective) == 49.44


def test_nov_29_scenario_c():
    """Scenario C: $62.96 retail. Exact optimum fronts $34.46 OOP with $3 EB left (effective $31.46).
    Note: Hand-built sequence had $37.46 OOP with $6 EB left (same $31.46 effective).
    The exact DP optimizer finds the true cash minimum ($34.46).
    """
    res = plan_roll(NOV_29_C)
    assert res.method == "exact"
    assert cents(res.totals.retail) == 62.96
    assert cents(res.totals.oop) == 34.46
    assert cents(res.totals.eb_left) == 3.00
    assert cents(res.totals.effective) == 31.46


def test_nov_29_scenario_c2():
    """Scenario C2: $59.94 retail. Exact optimum fronts $28.94 OOP with $3 EB left (effective $25.94).
    Note: Hand-built was $31.94 with $6 EB left.
    """
    res = plan_roll(NOV_29_C2)
    assert res.method == "exact"
    assert cents(res.totals.retail) == 59.94
    assert cents(res.totals.oop) == 28.94
    assert cents(res.totals.eb_left) == 3.00
    assert cents(res.totals.effective) == 25.94


def test_nov_29_scenario_e():
    """Scenario E: $90.91 retail. Exact optimum fronts $43.91 OOP with $3 EB left (effective $40.91).
    Note: Hand-built was $46.91 with $6 EB left.
    """
    res = plan_roll(NOV_29_E)
    assert res.method == "exact"
    assert cents(res.totals.retail) == 90.91
    assert cents(res.totals.oop) == 43.91
    assert cents(res.totals.eb_left) == 3.00
    assert cents(res.totals.effective) == 40.91


def test_nov_29_scenario_f():
    """Scenario F: $90.91 retail. Exact optimum fronts $40.91 OOP with $3 EB left (effective $37.91).
    Note: Hand-built was $43.91 with $6 EB left.
    """
    res = plan_roll(NOV_29_F)
    assert res.method == "exact"
    assert cents(res.totals.retail) == 90.91
    assert cents(res.totals.oop) == 40.91
    assert cents(res.totals.eb_left) == 3.00
    assert cents(res.totals.effective) == 37.91


def test_effective_cost_order_invariance():
    """Property test: Effective cost is strictly invariant to deal input order."""
    res_orig = plan_roll(NOV_29_G)
    res_rev = plan_roll(list(reversed(NOV_29_G)))
    assert cents(res_orig.totals.effective) == cents(res_rev.totals.effective)
    assert cents(res_orig.totals.retail) == cents(res_rev.totals.retail)


def test_oop_strictly_minimized_vs_all_permutations():
    """Verify that plan_roll OOP is <= any possible permutation of deals."""
    small_basket = NOV_22_28[:4]
    plan_opt = plan_roll(small_basket)
    opt_oop = cents(plan_opt.totals.oop)

    for perm in itertools.permutations(small_basket):
        # Calculate OOP for this specific fixed permutation
        eb_bal = 0.0
        perm_oop = 0.0
        for d in perm:
            due = max(0.0, d["promo"] - d["coupon"])
            eb_used = min(eb_bal, due)
            pay = due - eb_used
            eb_bal = eb_bal - eb_used + d["eb"]
            perm_oop += pay
        assert opt_oop <= cents(perm_oop) + 1e-9


def test_empty_deal_list():
    """Empty list returns zero plan with exact method."""
    res = plan_roll([])
    assert res.steps == []
    assert res.totals.oop == 0.0
    assert res.totals.eb_left == 0.0
    assert res.totals.retail == 0.0
    assert res.totals.effective == 0.0


def test_fallback_to_greedy_above_limit():
    """Deal counts > 12 trigger greedy fallback with labeled method."""
    deals_13 = [
        {"id": f"d_{i}", "name": f"Deal {i}", "retail": 10.0, "promo": 10.0, "coupon": 1.0, "eb": 2.0}
        for i in range(13)
    ]
    res = plan_roll(deals_13)
    assert res.method == "greedy"
    assert len(res.steps) == 13


def test_invalid_deals_raise_value_error():
    """Invalid input values throw ValueError."""
    with pytest.raises(ValueError):
        plan_roll([{"id": "bad", "name": "Bad", "retail": -5.0, "promo": 10.0, "coupon": 0, "eb": 2}])
    with pytest.raises(ValueError):
        plan_roll([{"id": "bad", "name": "Bad", "retail": 10.0, "promo": float("nan"), "coupon": 0, "eb": 2}])
