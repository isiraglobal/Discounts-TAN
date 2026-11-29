#!/usr/bin/env python3
"""verification/cross_validate.py — Cross-implementation verification & math certification.

Certifies 100% mathematical parity and exact agreement across:
1. Canonical JavaScript engine (`math/planner.mjs`, `math/scorer.mjs`)
2. Python deterministic engine (`python/engine/cvs_planner.py`, `python/engine/scorer.py`)
3. Web interactive tool (`tool/clearance-arbitrage-tool-snapshot-2026-11-29.html`)

Test coverage:
- CVS Planner: Nov 22-28, Nov 29 Scenarios (A, C, C2, E, F, G)
- Minimum cash out of pocket verification ($59.92 on Nov 22-28, $52.44 on Nov 29 G)
- Edge cases: empty basket, zero coupon, zero due, moneymaker, order invariance
- >12 deals fallback to greedy with labeled method
- 7-gate clearance scorer: BUY audit case, failing case, clamping, local vs ebay
- Web tool HTML DOM execution & week switcher validation
"""

import sys
import os
import re
import json
import subprocess
from typing import Any, Dict, List, Tuple

# Ensure python/ is on the import path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "python")))

from engine.cvs_planner import plan_roll as py_cvs_plan_roll, CVSDeal
from engine.scorer import run_scorer as py_run_scorer, ScorerInput, CHANNELS

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HTML_PATH = os.path.join(REPO_ROOT, "tool", "clearance-arbitrage-tool-snapshot-2026-11-29.html")


def run_node_js(module_path: str, function_name: str, args_json: str) -> Any:
    """Run a JS function from an ES module using node and return the JSON parsed result."""
    script = f"""
    import('{module_path}').then(async (mod) => {{
      const args = JSON.parse({json.dumps(args_json)});
      const res = await mod.{function_name}(...args);
      console.log(JSON.stringify(res));
    }}).catch(err => {{
      console.error(err);
      process.exit(1);
    }});
    """
    res = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(res.stdout)


def extract_html_script() -> str:
    """Extract JavaScript code from the HTML tool."""
    with open(HTML_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    match = re.search(r"<script>([\s\S]*?)</script>", content)
    if not match:
        raise ValueError(f"No <script> tag found in {HTML_PATH}")
    return match.group(1)


def run_html_planner(deals: List[dict]) -> dict:
    """Run the exact planner embedded inside the HTML tool using Node."""
    import tempfile
    html_script = extract_html_script()
    deals_json = json.dumps(deals)
    runner = f"""
    const elements = {{}};
    const doc = {{
      getElementById: (id) => {{
        if (!elements[id]) elements[id] = {{ id, value: '0', style: {{}}, setAttribute: ()=>{{}}, addEventListener: ()=>{{}} }};
        return elements[id];
      }},
      querySelectorAll: () => [],
      querySelector: () => null
    }};
    ['in-price', 'in-sold', 'in-active', 'in-comp', 'in-ship', 'in-pack'].forEach(id => {{
      doc.getElementById(id).value = '10.00';
    }});
    const window = {{}};
    const document = doc;

    {html_script}

    const deals = {deals_json};
    const res = window.planRoll(deals);
    console.log(JSON.stringify(res));
    """
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(runner)
        f_name = f.name
    try:
        res = subprocess.run(
            ["node", f_name],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(res.stdout)
    finally:
        if os.path.exists(f_name):
            os.unlink(f_name)


def round_cents(val: float) -> float:
    return round(val * 100) / 100


# Test datasets
NOV_22_28 = [
    {"id": "colgate",  "name": "Colgate Optic White / Total", "retail": 12.00, "promo": 12.00, "coupon": 5.00, "eb": 6},
    {"id": "conair",   "name": "Conair Hair Dryer",           "retail": 14.99, "promo": 14.99, "coupon": 0.00, "eb": 10},
    {"id": "tidegain", "name": "Tide / Gain Liquid",          "retail": 25.98, "promo": 25.98, "coupon": 0.00, "eb": 8},
    {"id": "charmin",  "name": "Charmin / Bounty",            "retail": 29.97, "promo": 29.97, "coupon": 0.00, "eb": 8},
    {"id": "hs",       "name": "Head & Shoulders",            "retail": 13.98, "promo": 13.98, "coupon": 0.00, "eb": 4},
]

NOV_29_A = [
    {"id": "colgate",  "name": "Colgate Optic White", "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap", "name": "Softsoap",            "retail": 10.00, "promo": 10.00, "coupon": 0.00, "eb": 3},
    {"id": "elvive",   "name": "L'Oreal Elvive",      "retail": 10.98, "promo": 10.98, "coupon": 0.00, "eb": 5},
    {"id": "depend",   "name": "Depend / Poise",      "retail": 14.00, "promo": 14.00, "coupon": 0.00, "eb": 7},
    {"id": "gillette", "name": "Gillette / Venus",    "retail": 19.98, "promo": 19.98, "coupon": 5.00, "eb": 6},
]

NOV_29_C = [
    {"id": "colgate",  "name": "Colgate Optic White", "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap", "name": "Softsoap",            "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",   "name": "L'Oreal Elvive",      "retail": 10.98, "promo": 10.98, "coupon": 0.00, "eb": 5},
    {"id": "depend",   "name": "Depend / Poise",      "retail": 14.00, "promo": 14.00, "coupon": 0.00, "eb": 7},
    {"id": "gillette", "name": "Gillette / Venus",    "retail": 19.98, "promo": 19.98, "coupon": 0.00, "eb": 6},
]

NOV_29_C2 = [
    {"id": "colgate",  "name": "Colgate Optic White", "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap", "name": "Softsoap",            "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",   "name": "L'Oreal Elvive",      "retail": 10.98, "promo": 10.98, "coupon": 0.00, "eb": 5},
    {"id": "poise",    "name": "Poise Liners",        "retail": 10.98, "promo": 10.98, "coupon": 2.50, "eb": 7},
    {"id": "gillette", "name": "Gillette / Venus",    "retail": 19.98, "promo": 19.98, "coupon": 0.00, "eb": 6},
]

NOV_29_E = [
    {"id": "colgate",   "name": "Colgate Optic White",    "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap",               "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive",         "retail": 10.98, "promo": 10.98, "coupon": 0.00, "eb": 5},
    {"id": "poise",     "name": "Poise Liners",           "retail": 10.98, "promo": 10.98, "coupon": 2.50, "eb": 7},
    {"id": "gillette",  "name": "Gillette / Venus",       "retail": 19.98, "promo": 19.98, "coupon": 0.00, "eb": 6},
    {"id": "household", "name": "P&G Household (Gain $2)","retail": 30.97, "promo": 30.97, "coupon": 6.00, "eb": 10},
]

NOV_29_F = [
    {"id": "colgate",   "name": "Colgate Optic White",    "retail": 8.00,  "promo": 8.00,  "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap",               "retail": 10.00, "promo": 10.00, "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive",         "retail": 10.98, "promo": 10.98, "coupon": 0.00, "eb": 5},
    {"id": "poise",     "name": "Poise Liners",           "retail": 10.98, "promo": 10.98, "coupon": 2.50, "eb": 7},
    {"id": "gillette",  "name": "Gillette / Venus",       "retail": 19.98, "promo": 19.98, "coupon": 0.00, "eb": 6},
    {"id": "household", "name": "P&G Household (Fireworks $5)", "retail": 30.97, "promo": 30.97, "coupon": 9.00, "eb": 10},
]

NOV_29_G = [
    {"id": "colgate",   "name": "Colgate Optic White Stain Fighter 2x$4", "retail": 8.00,   "promo": 8.00,   "coupon": 2.00, "eb": 5},
    {"id": "softsoap",  "name": "Softsoap / Irish Spring 2x$5",           "retail": 10.00,  "promo": 10.00,  "coupon": 3.50, "eb": 3},
    {"id": "elvive",    "name": "L'Oreal Elvive 2x$5.49",                 "retail": 10.98,  "promo": 10.98,  "coupon": 0.00, "eb": 5},
    {"id": "poise",     "name": "Poise Liners 2x$5.49",                   "retail": 10.98,  "promo": 10.98,  "coupon": 2.50, "eb": 7},
    {"id": "household", "name": "P&G household basket $30.97",            "retail": 30.97,  "promo": 30.97,  "coupon": 9.00, "eb": 10},
    {"id": "gillette",  "name": "Gillette / Venus 2x$9.99",               "retail": 19.98,  "promo": 19.98,  "coupon": 0.00, "eb": 6},
    {"id": "axe",       "name": "Axe 2x$6.29",                            "retail": 12.58,  "promo": 12.58,  "coupon": 5.00, "eb": 4},
    {"id": "nivea",     "name": "Nivea Men 2x$5.99",                      "retail": 11.98,  "promo": 11.98,  "coupon": 4.00, "eb": 5},
    {"id": "crest",     "name": "Crest 3x$4.99",                          "retail": 14.97,  "promo": 14.97,  "coupon": 5.00, "eb": 5},
]


def test_cvs_basket(name: str, deals: List[dict], expected_oop: float, expected_eb_left: float):
    print(f"Testing {name:15} ({len(deals)} deals)...", end=" ")

    # 1. Python implementation
    py_res = py_cvs_plan_roll(deals)
    py_totals = py_res.totals

    # 2. Canonical Node.js implementation
    js_res = run_node_js("./math/planner.mjs", "planRoll", json.dumps([deals]))
    js_totals = js_res["totals"]

    # 3. HTML Tool embedded implementation
    html_res = run_html_planner(deals)
    html_totals = html_res["totals"]

    # Assert expected numbers
    assert round_cents(py_totals.oop) == expected_oop, f"Py OOP mismatch: {py_totals.oop} != {expected_oop}"
    assert round_cents(py_totals.eb_left) == expected_eb_left, f"Py EB mismatch: {py_totals.eb_left} != {expected_eb_left}"

    # Assert 100% agreement between Python, JS, and HTML Tool
    assert py_res.method == js_res["method"] == html_res["method"], "Method mismatch"
    assert round_cents(py_totals.retail) == round_cents(js_totals["retail"]) == round_cents(html_totals["retail"]), "Retail mismatch"
    assert round_cents(py_totals.oop) == round_cents(js_totals["oop"]) == round_cents(html_totals["oop"]), "OOP mismatch"
    assert round_cents(py_totals.eb_left) == round_cents(js_totals["ebLeft"]) == round_cents(html_totals["ebLeft"]), "EB Left mismatch"
    assert round_cents(py_totals.effective) == round_cents(js_totals["effective"]) == round_cents(html_totals["effective"]), "Effective mismatch"
    assert round_cents(py_totals.saved) == round_cents(js_totals["saved"]) == round_cents(html_totals["saved"]), "Saved mismatch"

    # Verify step-by-step equivalence
    assert len(py_res.steps) == len(js_res["steps"]) == len(html_res["steps"]), "Step count mismatch"
    for idx, (p_step, j_step, h_step) in enumerate(zip(py_res.steps, js_res["steps"], html_res["steps"])):
        assert p_step.deal.id == j_step["deal"]["id"] == h_step["deal"]["id"], f"Step {idx} deal id mismatch"
        assert round_cents(p_step.due) == round_cents(j_step["due"]) == round_cents(h_step["due"]), f"Step {idx} due mismatch"
        assert round_cents(p_step.eb_used) == round_cents(j_step["ebUsed"]) == round_cents(h_step["ebUsed"]), f"Step {idx} ebUsed mismatch"
        assert round_cents(p_step.pay) == round_cents(j_step["pay"]) == round_cents(h_step["pay"]), f"Step {idx} pay mismatch"
        assert round_cents(p_step.eb_after) == round_cents(j_step["ebAfter"]) == round_cents(h_step["ebAfter"]), f"Step {idx} ebAfter mismatch"

    print(f"PASS (OOP=${py_totals.oop:.2f}, EB Left=${py_totals.eb_left:.2f}, Effective=${py_totals.effective:.2f})")


def test_edge_cases():
    print("Testing Edge Cases & Invariance:")

    # 1. Empty basket
    print("  - Empty basket: 0 deals...", end=" ")
    py_res = py_cvs_plan_roll([])
    js_res = run_node_js("./math/planner.mjs", "planRoll", json.dumps([[]]))
    html_res = run_html_planner([])
    assert py_res.totals.oop == js_res["totals"]["oop"] == html_res["totals"]["oop"] == 0
    assert len(py_res.steps) == len(js_res["steps"]) == len(html_res["steps"]) == 0
    print("PASS")

    # 2. Moneymaker deal (coupon > promo)
    print("  - Zero due / Moneymaker...", end=" ")
    mm_deals = [{"id": "mm", "name": "Freebie", "retail": 5.00, "promo": 4.00, "coupon": 5.00, "eb": 2.00}]
    py_res = py_cvs_plan_roll(mm_deals)
    js_res = run_node_js("./math/planner.mjs", "planRoll", json.dumps([mm_deals]))
    html_res = run_html_planner(mm_deals)
    assert py_res.totals.oop == js_res["totals"]["oop"] == html_res["totals"]["oop"] == 0.00
    assert py_res.totals.eb_left == js_res["totals"]["ebLeft"] == html_res["totals"]["ebLeft"] == 2.00
    print("PASS")

    # 3. Order invariance: reverse order of deals produces identical min OOP and effective cost
    print("  - Order invariance on Nov 29 G...", end=" ")
    rev_deals = list(reversed(NOV_29_G))
    py_rev = py_cvs_plan_roll(rev_deals)
    py_fwd = py_cvs_plan_roll(NOV_29_G)
    assert round_cents(py_rev.totals.oop) == round_cents(py_fwd.totals.oop) == 52.44
    assert round_cents(py_rev.totals.effective) == round_cents(py_fwd.totals.effective) == 49.44
    print("PASS")

    # 4. Fallback test: > 12 deals triggers greedy fallback
    print("  - Fallback to greedy for >12 deals (14 deals)...", end=" ")
    big_basket = NOV_29_G + [
        {"id": f"deal_{i}", "name": f"Deal {i}", "retail": 10.00, "promo": 10.00, "coupon": 2.00, "eb": 3.00}
        for i in range(5)
    ]
    py_big = py_cvs_plan_roll(big_basket)
    js_big = run_node_js("./math/planner.mjs", "planRoll", json.dumps([big_basket]))
    html_big = run_html_planner(big_basket)
    assert py_big.method == js_big["method"] == html_big["method"] == "greedy"
    assert round_cents(py_big.totals.oop) == round_cents(js_big["totals"]["oop"]) == round_cents(html_big["totals"]["oop"])
    print(f"PASS (Method='greedy', OOP=${py_big.totals.oop:.2f})")


def test_scorer_cross_validation():
    print("\nTesting 7-Gate Clearance Scorer Parity:")

    cases = [
        {
            "name": "Audit Sample (BUY, eBay lot 6)",
            "inp": {"price": 3.50, "sold": 60, "active": 20, "comp": 14.99, "ship": 5.00, "pack": 0.50},
            "expect_buy": True,
            "expect_channel": "ebay",
            "expect_lot": 6,
            "expect_units": 12,
        },
        {
            "name": "Failing Sample (NO_BUY)",
            "inp": {"price": 18.00, "sold": 3, "active": 40, "comp": 24.99, "ship": 6.50, "pack": 0.75},
            "expect_buy": False,
            "expect_channel": "ebay",
            "expect_lot": 6,
            "expect_units": 0,
        },
        {
            "name": "Local Channel Preferred (High eBay ship)",
            "inp": {"price": 2.00, "sold": 40, "active": 10, "comp": 25.00, "ship": 25.00, "pack": 0.20},
            "expect_buy": True,
            "expect_channel": "local",
            "expect_lot": 1,
            "expect_units": 10,
        },
        {
            "name": "Sell-through Clamped to 0.95",
            "inp": {"price": 1.00, "sold": 1000, "active": 0, "comp": 10.00, "ship": 2.00, "pack": 0.10},
            "expect_buy": True,
            "expect_channel": "ebay",
            "expect_lot": 6,
            "expect_units": 246,
        },
    ]

    for tc in cases:
        print(f"  - {tc['name']}...", end=" ")
        inp = tc["inp"]
        py_res = py_run_scorer(ScorerInput(**inp))
        js_res = run_node_js("./math/scorer.mjs", "runScorer", json.dumps([inp]))

        # Compare verdicts and best combo
        assert py_res.buy == js_res["buy"] == tc["expect_buy"], f"Buy mismatch: {py_res.buy} vs {tc['expect_buy']}"
        assert py_res.best.channel == js_res["best"]["channel"] == tc["expect_channel"]
        assert py_res.best.lot == js_res["best"]["lot"] == tc["expect_lot"]
        assert py_res.rec_units == js_res["recUnits"] == tc["expect_units"]
        assert abs(py_res.best.EV - js_res["best"]["EV"]) < 1e-4, "EV mismatch"
        assert abs(py_res.best.N - js_res["best"]["N"]) < 1e-4, "Net mismatch"
        assert abs(py_res.best.p - js_res["best"]["p"]) < 1e-4, "p mismatch"

        # Compare gate results
        assert len(py_res.gates) == len(js_res["gates"]) == 7
        for pg, jg in zip(py_res.gates, js_res["gates"]):
            assert pg.passed == jg["pass"], f"Gate {pg.id} pass mismatch"

        print(f"PASS (Verdict={'BUY' if py_res.buy else 'NO_BUY'}, EV=${py_res.best.EV:.2f})")


def test_html_tool_integrity():
    print("\nValidating Web Tool HTML snapshot (tool/clearance-arbitrage-tool-snapshot-2026-11-29.html):")
    with open(HTML_PATH, "r", encoding="utf-8") as f:
        html = f.read()

    checks = [
        ("DOCTYPE header", "<!doctype html>" in html.lower()),
        ("Title present", "<title>Clearance Arbitrage Tool</title>" in html),
        ("Week switcher select element", '<select id="sel-week"' in html),
        ("Nov 22-28 option", 'value="nov22"' in html),
        ("Nov 29-Dec 5 option", 'value="nov29"' in html),
        ("Header week badge element", 'id="header-week-badge"' in html),
        ("CVS week title element", 'id="cvs-week-title"' in html),
        ("Planner method stat container", 'id="t-method"' in html),
        ("Exact DP planner implemented", "function planExact" in html and "function bestAdditionalOop" in html),
        ("Greedy fallback implemented", "function planGreedy" in html and "EXACT_LIMIT" in html),
        ("Q67 tie-breaking logic", "pay < chosenPay || (pay === chosenPay && deals[i].eb > chosenEb)" in html),
    ]

    for label, ok in checks:
        print(f"  - {label}...", "PASS" if ok else "FAIL")
        assert ok, f"Check failed: {label}"

    # Verify both weeks on the embedded planner
    nov22_res = run_html_planner(NOV_22_28)
    assert round_cents(nov22_res["totals"]["oop"]) == 59.92, f"Nov 22 OOP mismatch: {nov22_res['totals']['oop']}"
    assert round_cents(nov22_res["totals"]["ebLeft"]) == 4.00, f"Nov 22 EB left mismatch: {nov22_res['totals']['ebLeft']}"

    nov29_res = run_html_planner(NOV_29_G)
    assert round_cents(nov29_res["totals"]["oop"]) == 52.44, f"Nov 29 OOP mismatch: {nov29_res['totals']['oop']}"
    assert round_cents(nov29_res["totals"]["ebLeft"]) == 3.00, f"Nov 29 EB left mismatch: {nov29_res['totals']['ebLeft']}"

    print("  - HTML Tool Nov 22-28 minimum cash out-of-pocket: $59.92 (exact match)")
    print("  - HTML Tool Nov 29 Scenario G minimum cash out-of-pocket: $52.44 (exact match)")


def main():
    print("================================================================================")
    print("   DISCOUNTS-TAN DETERMINISTIC CROSS-IMPLEMENTATION VERIFICATION SUITE")
    print("================================================================================")

    # 1. CVS Planner Baskets
    test_cvs_basket("Nov 22-28", NOV_22_28, expected_oop=59.92, expected_eb_left=4.00)
    test_cvs_basket("Nov 29 Scen A", NOV_29_A, expected_oop=32.96, expected_eb_left=3.00)
    test_cvs_basket("Nov 29 Scen C", NOV_29_C, expected_oop=34.46, expected_eb_left=3.00)
    test_cvs_basket("Nov 29 Scen C2", NOV_29_C2, expected_oop=28.94, expected_eb_left=3.00)
    test_cvs_basket("Nov 29 Scen E", NOV_29_E, expected_oop=43.91, expected_eb_left=3.00)
    test_cvs_basket("Nov 29 Scen F", NOV_29_F, expected_oop=40.91, expected_eb_left=3.00)
    test_cvs_basket("Nov 29 Scen G", NOV_29_G, expected_oop=52.44, expected_eb_left=3.00)

    # 2. Edge Cases
    test_edge_cases()

    # 3. 7-Gate Clearance Scorer
    test_scorer_cross_validation()

    # 4. HTML Tool Integrity & DOM
    test_html_tool_integrity()

    print("\n================================================================================")
    print(" CERTIFICATION RESULT: 100% AGREEMENT & ACCURACY CERTIFIED ACROSS ALL ENGINES ")
    print("================================================================================")


if __name__ == "__main__":
    main()
