"""Tests for Walgreens Rewards & Register Rewards roll planner."""

import itertools
import pytest
from engine.walgreens_planner import WalgreensDeal, plan_walgreens_roll


def cents(n: float) -> float:
    return round(n * 100) / 100


def test_walgreens_spend_threshold_no_wcb():
    """Paying with W Cash on a spend booster forfeits WCB; planner must not use WCB."""
    deals = [
        WalgreensDeal(
            id="spend_booster",
            name="Earn $5 WCB on $20 spend",
            retail=20.0,
            promo=20.0,
            earn_wcb=5.0,
            is_spend_threshold=True,
            item_count=2,
        ),
        WalgreensDeal(
            id="shampoo",
            name="Buy 2 shampoo get $4 RR",
            retail=10.0,
            promo=10.0,
            earn_rr_mfr=4.0,
            is_spend_threshold=False,
            item_count=2,
        ),
    ]
    # If starting with $10 WCB:
    res = plan_walgreens_roll(deals, initial_wcb=10.0)
    assert res.method == "exact"

    # Step for spend_booster must have wcb_used == 0
    step_booster = next(s for s in res.steps if s.deal.id == "spend_booster")
    assert step_booster.wcb_used == 0.0

    # Step for shampoo CAN use WCB
    step_shampoo = next(s for s in res.steps if s.deal.id == "shampoo")
    assert step_shampoo.wcb_used == 10.0


def test_walgreens_mfr_rr_brand_conflict_and_fillers():
    """Rolling Mfr RR to same manufacturer brand forfeits reward or needs filler if coupons exceed items."""
    deals = [
        WalgreensDeal(
            id="crest_pg_1",
            name="Crest Toothpaste (P&G) - earn $3 RR",
            retail=6.0,
            promo=6.0,
            mfr_coupon=2.0,  # 1 coupon, 1 item
            earn_rr_mfr=3.0,
            mfr_brand="pg",
            item_count=1,
        ),
        WalgreensDeal(
            id="oralb_pg_2",
            name="Oral-B Floss (P&G) - earn $3 RR",
            retail=6.0,
            promo=6.0,
            mfr_coupon=2.0,  # 1 coupon, 1 item
            earn_rr_mfr=3.0,
            mfr_brand="pg",
            item_count=1,
        ),
        WalgreensDeal(
            id="colgate_1",
            name="Colgate Toothpaste - earn $4 RR",
            retail=8.0,
            promo=8.0,
            mfr_coupon=2.0,
            earn_rr_mfr=4.0,
            mfr_brand="colgate",
            item_count=1,
        ),
    ]

    res = plan_walgreens_roll(deals)
    assert res.method == "exact"
    assert len(res.steps) == 3

    # Check that when Mfr RR is rolled onto another deal where mfr_coupons > item_count,
    # fillers are added!
    steps_with_fillers = [s for s in res.steps if s.fillers_added > 0]
    # Because items have item_count=1 and each has mfr_coupon=2.0, applying a mfr RR
    # (which counts as a manufacturer coupon) means 2 mfr coupons on 1 item -> requires 1 filler!
    assert len(steps_with_fillers) >= 1
    for s in steps_with_fillers:
        assert s.filler_cost == round(s.fillers_added * 0.35, 2)


def test_walgreens_jeffery_gray_haul_audit():
    """Test the modeled Jeffery Gray Walgreens haul:
    Gain detergent, 3 Crest toothpaste, Bounty, Oral-B floss (~$60 retail).
    Audit shows creator claimed ~$11 net, real out-of-pocket closer to ~$27
    because Register Rewards were double-counted.
    """
    deals = [
        WalgreensDeal(
            id="gain",
            name="Gain Detergent",
            retail=14.99,
            promo=14.99,
            mfr_coupon=3.0,
            item_count=1,
            mfr_brand="pg",
        ),
        WalgreensDeal(
            id="crest",
            name="3x Crest Toothpaste",
            retail=15.00,
            promo=15.00,
            mfr_coupon=5.0,
            earn_rr_mfr=5.0,
            item_count=3,
            mfr_brand="pg",
        ),
        WalgreensDeal(
            id="bounty",
            name="Bounty Paper Towels",
            retail=14.99,
            promo=14.99,
            mfr_coupon=2.0,
            item_count=1,
            mfr_brand="pg",
        ),
        WalgreensDeal(
            id="oralb",
            name="Oral-B Floss",
            retail=15.00,
            promo=15.00,
            mfr_coupon=4.0,
            earn_rr_mfr=5.0,
            item_count=2,
            mfr_brand="pg",
        ),
    ]
    res = plan_walgreens_roll(deals)
    assert res.method == "exact"
    assert cents(res.totals.retail) >= 59.0
    # Modeled out-of-pocket is around ~$27-35, NOT $11!
    assert res.totals.oop >= 25.0
    # Effective cost is also well above $11
    assert res.totals.effective >= 20.0


def test_walgreens_order_invariance_and_minimization():
    """Effective cost invariance property test for Walgreens planner."""
    deals = [
        WalgreensDeal(id="d1", name="Deal 1", retail=10.0, promo=10.0, mfr_coupon=2.0, earn_rr_mfr=3.0, item_count=1),
        WalgreensDeal(id="d2", name="Deal 2", retail=12.0, promo=12.0, store_coupon=2.0, earn_wcb=4.0, item_count=1),
        WalgreensDeal(id="d3", name="Deal 3", retail=8.0, promo=8.0, mfr_coupon=1.0, earn_rr_store=2.0, item_count=1),
    ]
    res1 = plan_walgreens_roll(deals)
    res2 = plan_walgreens_roll(list(reversed(deals)))
    assert cents(res1.totals.effective) == cents(res2.totals.effective)


def test_walgreens_greedy_fallback():
    """Deal counts > 12 trigger greedy fallback with labeled method."""
    deals_13 = [
        WalgreensDeal(id=f"w_{i}", name=f"Deal {i}", retail=10.0, promo=10.0, mfr_coupon=1.0, earn_wcb=2.0)
        for i in range(13)
    ]
    res = plan_walgreens_roll(deals_13)
    assert res.method == "greedy"
    assert len(res.steps) == 13


def test_walgreens_invalid_inputs():
    """Negative or NaN values throw ValueError."""
    with pytest.raises(ValueError):
        plan_walgreens_roll([{"id": "bad", "retail": -10.0, "promo": 10.0}])
    with pytest.raises(ValueError):
        plan_walgreens_roll([{"id": "bad", "retail": 10.0, "promo": float("nan")}])
