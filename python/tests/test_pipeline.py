"""Tests for pipeline modules: deal_puller, planner, instructions, emailer, and cli."""

import pytest
from pathlib import Path
from python.pipeline.planner import Deal, plan_roll
from python.pipeline.deal_puller import DealPuller, validate_deal_schema, DealSchemaError
from python.pipeline.instructions import format_instructions_markdown, format_instructions_html
from python.pipeline.emailer import Emailer

def test_deal_schema_validation():
    valid = {"id": "test-1", "name": "Item", "retail": 10.0, "promo": 10.0, "coupon": 2.0, "eb": 4.0}
    validate_deal_schema(valid)

    invalid_missing = {"id": "test-1", "name": "Item"}
    with pytest.raises(DealSchemaError):
        validate_deal_schema(invalid_missing)

    invalid_negative = {"id": "test-1", "name": "Item", "retail": 10.0, "promo": -5.0, "coupon": 0.0, "eb": 2.0}
    with pytest.raises(DealSchemaError):
        validate_deal_schema(invalid_negative)

def test_deal_puller_cvs_and_walgreens():
    puller = DealPuller()
    cvs_deals = puller.pull_deals("cvs")
    assert len(cvs_deals) >= 5
    assert any("Colgate" in d.name for d in cvs_deals)

    wag_deals = puller.pull_deals("walgreens")
    assert len(wag_deals) >= 4
    assert any(d.store == "walgreens" for d in wag_deals)

def test_plan_roll_exact_optimum():
    deals = [
        Deal(id="c", name="Colgate", retail=8.00, promo=8.00, coupon=2.00, eb=5.00),
        Deal(id="s", name="Softsoap", retail=10.00, promo=10.00, coupon=3.50, eb=3.00),
    ]
    res = plan_roll(deals)
    assert res.method == "exact"
    assert len(res.steps) == 2
    assert res.totals["retail"] == 18.00
    assert res.totals["effective"] == 4.50

def test_instructions_markdown_and_html():
    deals = [
        Deal(id="c", name="Colgate", retail=8.00, promo=8.00, coupon=2.00, eb=5.00, items=["2x Colgate"]),
    ]
    plan = plan_roll(deals)
    md = format_instructions_markdown(plan, "cvs")
    html = format_instructions_html(plan, "cvs")

    assert "# 🛒 CVS Pharmacy" in md
    assert "Transaction 1: Colgate" in md
    assert "CVS Pharmacy Weekly Roll" in html
    assert "Retail Shelf Value" in html

def test_emailer_dry_run():
    emailer = Emailer()
    res = emailer.send_email(
        recipient="test@example.com",
        subject="Test Deal",
        html_content="<h1>Test</h1>",
        text_content="Test",
        dry_run=True
    )
    assert res.success is True
    assert res.preview_path is not None
    assert Path(res.preview_path).exists()
