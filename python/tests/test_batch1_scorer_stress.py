"""Batch 1: 7-Gate Clearance Scorer exhaustive & boundary stress tests (~294 tests)."""

import math
import pytest
from python.engine.scorer import (
    DEMAND_CAP,
    LOT_SIZES,
    P_MAX,
    P_MIN,
    SALVAGE_RATE,
    TAX_MULTIPLIER,
    run_scorer,
    score_combo,
)


# 1. Parameterized Grid Invariants (5 * 4 * 4 * 3 = 240 tests)
@pytest.mark.parametrize("price", [1.50, 3.00, 6.00, 12.50, 25.00])
@pytest.mark.parametrize("sold", [0, 4, 15, 60])
@pytest.mark.parametrize("comp", [10.00, 22.00, 45.00, 90.00])
@pytest.mark.parametrize("active", [0, 5, 40])
def test_scorer_channel_and_lot_grid(price, sold, comp, active):
    inp = {
        "price": price,
        "sold": sold,
        "active": active,
        "comp": comp,
        "ship": 5.50,
        "pack": 0.50,
    }
    res = run_scorer(inp)

    # Best combo is always the highest EV among all 10 (2 channels x 5 lots)
    assert len(res.combos) == 2 * len(LOT_SIZES)
    max_ev = max(c.EV for c in res.combos)
    assert math.isclose(res.best.EV, max_ev, rel_tol=1e-12)

    # Cost and sell-through clamping invariants
    expected_c = price * TAX_MULTIPLIER
    assert math.isclose(res.best.C, expected_c, rel_tol=1e-12)
    assert P_MIN <= res.best.p <= P_MAX

    # Gate count and BUY consistency
    assert len(res.gates) == 7
    assert res.buy == all(g.passed for g in res.gates)

    # Units & cash invariants
    assert res.rec_units >= 0
    assert res.rec_units <= math.floor(DEMAND_CAP * sold)
    assert math.isclose(res.cash_in, res.best.C * res.rec_units, rel_tol=1e-12)
    assert math.isclose(res.total_profit, res.best.EV * res.rec_units, rel_tol=1e-12)


# 2. Gate Boundary & Sensitivity Tests (42 tests)
@pytest.mark.parametrize(
    "sold,active,expected_p",
    [
        (0, 0, P_MIN),
        (0, 100, P_MIN),
        (1, 99, P_MIN),
        (5, 95, 0.05),
        (50, 50, 0.50),
        (95, 5, 0.95),
        (100, 0, P_MAX),
        (500, 1, P_MAX),
    ],
)
def test_sell_through_boundaries(sold, active, expected_p):
    c = score_combo("local", 1, {
        "price": 5.0, "sold": sold, "active": active,
        "comp": 30.0, "ship": 0.0, "pack": 0.0,
    })
    assert math.isclose(c.p, expected_p, rel_tol=1e-12)


@pytest.mark.parametrize("lot", LOT_SIZES)
@pytest.mark.parametrize("channel", ["ebay", "local"])
def test_combo_formula_exactness(lot, channel):
    inp = {"price": 4.0, "sold": 20, "active": 5, "comp": 28.0, "ship": 6.0, "pack": 0.40}
    c = score_combo(channel, lot, inp)
    expected_c = 4.0 * TAX_MULTIPLIER
    expected_p = 20 / 25
    if channel == "ebay":
        expected_s = 28.0
        expected_n = (expected_s * lot * (1 - 0.1325) - 0.30 - 6.0 - 0.40 * lot) / lot
    else:
        expected_s = 28.0 * 0.75
        expected_n = (expected_s * lot - 0.40 * lot) / lot
    expected_r = expected_c * SALVAGE_RATE
    expected_ev = expected_p * expected_n + (1 - expected_p) * expected_r - expected_c

    assert math.isclose(c.C, expected_c, rel_tol=1e-12)
    assert math.isclose(c.p, expected_p, rel_tol=1e-12)
    assert math.isclose(c.S, expected_s, rel_tol=1e-12)
    assert math.isclose(c.N, expected_n, rel_tol=1e-12)
    assert math.isclose(c.EV, expected_ev, rel_tol=1e-12)


@pytest.mark.parametrize("sold_val", [0, 1, 2, 3, 4, 5, 6, 8, 12, 24])
def test_gate5_and_gate7_demand_thresholds(sold_val):
    res = run_scorer({
        "price": 3.0, "sold": sold_val, "active": 1,
        "comp": 25.0, "ship": 5.0, "pack": 0.25,
    })
    g5 = next(g for g in res.gates if g.id == 5)
    g7 = next(g for g in res.gates if g.id == 7)
    assert g5.passed == (sold_val >= 5)
    if sold_val < 4:
        assert res.rec_units == 0
        assert not g7.passed


@pytest.mark.parametrize("price_val", [5.0, 8.0, 9.5, 10.0, 11.0, 15.0])
def test_gate6_cost_vs_comp_cap(price_val):
    comp = 30.0  # 0.35 * 30 = 10.50 cap; C = price * 1.06
    res = run_scorer({
        "price": price_val, "sold": 40, "active": 5,
        "comp": comp, "ship": 4.0, "pack": 0.25,
    })
    g6 = next(g for g in res.gates if g.id == 6)
    assert g6.passed == (price_val * TAX_MULTIPLIER <= 0.35 * comp)


@pytest.mark.parametrize("ship_val", [0.0, 3.0, 6.0, 12.0, 20.0, 35.0, 50.0, 80.0])
def test_channel_switch_under_shipping_pressure(ship_val):
    res = run_scorer({
        "price": 3.0, "sold": 30, "active": 5,
        "comp": 25.0, "ship": ship_val, "pack": 0.25,
    })
    if ship_val >= 20.0:
        assert res.best.channel == "local"


# 3. Invalid Input Rejection (12 tests)
@pytest.mark.parametrize(
    "bad_inp",
    [
        {"price": 0, "sold": 10, "active": 5, "comp": 20, "ship": 4, "pack": 0.5},
        {"price": -1, "sold": 10, "active": 5, "comp": 20, "ship": 4, "pack": 0.5},
        {"price": 5, "sold": 10, "active": 5, "comp": 0, "ship": 4, "pack": 0.5},
        {"price": 5, "sold": 10, "active": 5, "comp": -10, "ship": 4, "pack": 0.5},
        {"price": 5, "sold": -1, "active": 5, "comp": 20, "ship": 4, "pack": 0.5},
        {"price": 5, "sold": 10, "active": -2, "comp": 20, "ship": 4, "pack": 0.5},
        {"price": 5, "sold": 10, "active": 5, "comp": 20, "ship": -1, "pack": 0.5},
        {"price": 5, "sold": 10, "active": 5, "comp": 20, "ship": 4, "pack": -0.5},
        {"price": float("nan"), "sold": 10, "active": 5, "comp": 20, "ship": 4, "pack": 0.5},
        {"price": 5, "sold": float("nan"), "active": 5, "comp": 20, "ship": 4, "pack": 0.5},
        {"price": "5", "sold": 10, "active": 5, "comp": 20, "ship": 4, "pack": 0.5},
        {"price": 5, "sold": 10, "active": 5, "comp": 20, "ship": 4},  # missing pack
    ],
)
def test_scorer_invalid_inputs_rejected(bad_inp):
    with pytest.raises((ValueError, KeyError)):
        run_scorer(bad_inp)
