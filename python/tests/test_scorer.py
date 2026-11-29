"""Tests for 7-gate clearance scorer mirroring math/test/scorer.test.mjs."""

import pytest
from engine.scorer import run_scorer, score_combo


def cents(n: float) -> float:
    return round(n * 100) / 100


def test_case_1_tool_defaults_buy_ebay_lot_6():
    """Case 1 is the web tool's default input set; audit-verified 2026-11-20."""
    r = run_scorer({"price": 3.50, "sold": 60, "active": 20, "comp": 14.99, "ship": 5.00, "pack": 0.50})
    assert r.buy is True
    assert r.best.channel == "ebay"
    assert r.best.lot == 6
    assert cents(r.best.EV) == 5.14
    assert r.rec_units == 12  # floor(0.25*60)=15 -> 2 full lots of 6
    assert cents(r.total_profit) == 61.73
    assert all(g.passed for g in r.gates)


def test_case_2_failing_example_no_buy():
    """Case 2 is the tool's built-in failing example."""
    r = run_scorer({"price": 18.00, "sold": 3, "active": 40, "comp": 24.99, "ship": 6.50, "pack": 0.75})
    assert r.buy is False
    assert any(not g.passed for g in r.gates)


def test_combo_math_tax_and_local_discount():
    """Cost carries 6% tax; local prices at 75% of comp, no fees."""
    inp = {"price": 10.00, "sold": 50, "active": 50, "comp": 20.00, "ship": 5.00, "pack": 0.50}
    ebay = score_combo("ebay", 1, inp)
    local = score_combo("local", 1, inp)
    assert cents(ebay.C) == 10.60
    assert cents(ebay.S) == 20.00
    assert cents(local.S) == 15.00
    assert ebay.p == 0.5


def test_sell_through_clamping():
    """Sell-through clamps to .05-.95."""
    hot = score_combo("ebay", 1, {"price": 1, "sold": 1000, "active": 1, "comp": 10, "ship": 0, "pack": 0})
    dead = score_combo("ebay", 1, {"price": 1, "sold": 0, "active": 100, "comp": 10, "ship": 0, "pack": 0})
    assert hot.p == 0.95
    assert dead.p == 0.05


def test_invalid_inputs_raise_value_error():
    """Invalid inputs raise ValueError instead of guessing."""
    with pytest.raises(ValueError):
        run_scorer({"price": 0, "sold": 10, "active": 5, "comp": 10, "ship": 0, "pack": 0})
    with pytest.raises(ValueError):
        run_scorer({"price": 5, "sold": -1, "active": 5, "comp": 10, "ship": 0, "pack": 0})
    with pytest.raises(ValueError):
        run_scorer({"price": 5, "sold": 10, "active": 5, "comp": -2, "ship": 0, "pack": 0})
    with pytest.raises(ValueError):
        score_combo("invalid_channel", 1, {"price": 10, "sold": 5, "active": 5, "comp": 20, "ship": 0, "pack": 0})
