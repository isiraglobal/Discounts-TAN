"""Real-life shopper scenarios & comparison checks (User-level end-to-end)."""

import math
import pytest
from python.engine.cvs_planner import CVSDeal, plan_roll
from python.engine.walgreens_planner import WalgreensDeal, plan_walgreens_roll
from python.pipeline.deal_puller import DealPuller
from python.pipeline.instructions import format_instructions_html, format_instructions_markdown
from python.pipeline.planner import Deal as PipelineDeal, plan_roll as pipeline_plan_roll


def _naive_random_order_oop(deals: list[CVSDeal]) -> float:
    """What a shopper pays if they just check out in shelf-aisle order."""
    bal = 0
    oop = 0
    for d in deals:
        due = max(0, round(d.promo * 100) - round(d.coupon * 100))
        used = min(bal, due)
        oop += due - used
        bal = bal - used + round(d.eb * 100)
    return oop / 100


def test_real_life_family_weekly_cvs_run():
    """Full family weekly run (Nov 29-Dec 5 Scenario G): Full price vs No-Plan vs System Plan."""
    puller = DealPuller()
    deals = puller.pull_deals("cvs")
    plan = pipeline_plan_roll(deals)

    cvs_deals = [CVSDeal(d.id, d.name, d.retail, d.promo, d.coupon, d.eb) for d in deals]
    # Reverse order (worst-case aisle order, e.g. laundry/razors first before earning EB)
    worst_aisle_order = sorted(cvs_deals, key=lambda x: x.promo, reverse=True)
    unplanned_oop = _naive_random_order_oop(worst_aisle_order)

    assert plan.totals["retail"] == 130.44
    assert plan.totals["oop"] == 52.44
    assert plan.totals["ebLeft"] == 3.00
    assert unplanned_oop > plan.totals["oop"]

    # Buyer instructions must clearly show every step and exact cash
    md = format_instructions_markdown(plan, store="cvs")
    html = format_instructions_html(plan, store="cvs")
    assert "$52.44" in md and "$52.44" in html
    assert "$130.44" in md and "$130.44" in html


def test_real_life_starter_budget_under_25_cvs():
    """Shopper with only ~$25 cash for the week (Colgate + Softsoap + Poise)."""
    puller = DealPuller()
    baskets = puller.get_preset_baskets("cvs")
    starter = baskets["conservative"]
    plan = pipeline_plan_roll(starter)

    # Shelf value is $28.96, shopper pays $14.98 out of pocket, ends with $3 EB
    assert plan.totals["retail"] > 25.0
    assert plan.totals["oop"] < 20.0
    assert plan.totals["ebLeft"] >= 3.0
    # First transaction is Poise ($8.48 -> earns $7 EB to cover Colgate & Softsoap)
    assert plan.steps[0].pay <= 8.50


def test_real_life_walgreens_everyday_haul():
    """Walgreens weekly run: $79.46 shelf -> $26.00 out-of-pocket (67%+ cash reduction)."""
    puller = DealPuller()
    deals = puller.pull_deals("walgreens")
    plan = pipeline_plan_roll(deals)

    assert plan.totals["retail"] == 79.46
    assert plan.totals["oop"] == 26.00
    assert math.isclose(plan.totals["saved"], 56.46, abs_tol=1e-9)


def test_real_life_walgreens_spend_booster_trap_avoided():
    """Real-life trap: shopper has $10 Walgreens Cash and a 'Spend $20 get $5 WCB' deal.
    Using WCB on the Spend $20 deal in real life forfeits the $5 reward.
    The system must avoid using WCB on that transaction."""
    deals = [
        WalgreensDeal(
            id="booster",
            name="Spend $20 on Personal Care, get $5 W Cash",
            retail=22.00,
            promo=20.00,
            earn_wcb=5.00,
            is_spend_threshold=True,
            item_count=3,
        ),
        WalgreensDeal(
            id="paper",
            name="Bounty / Charmin Pack, get $4 Register Reward",
            retail=14.00,
            promo=10.00,
            earn_rr_mfr=4.00,
            is_spend_threshold=False,
            item_count=2,
        ),
    ]
    res = plan_walgreens_roll(deals, initial_wcb=10.00)
    booster_step = next(s for s in res.steps if s.deal.id == "booster")
    paper_step = next(s for s in res.steps if s.deal.id == "paper")

    assert booster_step.wcb_used == 0.0  # Protected the $5 booster!
    assert paper_step.wcb_used == 10.0   # Used the $10 WCB safely on the non-spend deal!
    assert res.totals.oop == 16.00       # Rolled $4 Mfr RR into Spend $20 -> only $16 cash OOP!
    assert res.totals.wcb_left == 5.00   # Kept the $5 WCB reward!


def test_real_life_nov22_vs_greedy_savings():
    """Real-life Nov 22-28 basket: system saves $4 extra cash at the register vs standard greedy."""
    deals = [
        CVSDeal("colgate", "Colgate", 12.00, 12.00, 5.00, 6.00),
        CVSDeal("conair", "Conair Hair Dryer", 14.99, 14.99, 0.00, 10.00),
        CVSDeal("tidegain", "Tide / Gain", 25.98, 25.98, 0.00, 8.00),
        CVSDeal("charmin", "Charmin / Bounty", 29.97, 29.97, 0.00, 8.00),
        CVSDeal("hs", "Head & Shoulders", 13.98, 13.98, 0.00, 4.00),
    ]
    res = plan_roll(deals)
    assert res.totals.retail == 96.92
    assert res.totals.oop == 59.92  # Greedy was $63.92 -> $4 less cash needed!
    assert res.totals.eb_left == 4.00
