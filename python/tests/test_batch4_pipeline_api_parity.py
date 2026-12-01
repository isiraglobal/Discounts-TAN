"""Batch 4: Pipeline, Instructions, API Server & JS/Python Cross-Parity (~275 tests)."""

import json
import math
import random
import subprocess
import threading
import time
from http.client import HTTPConnection
from http.server import HTTPServer
from pathlib import Path
import pytest

from python.engine.cvs_planner import CVSDeal as Deal, plan_roll
from python.engine.scorer import run_scorer
from python.pipeline.deal_puller import DealSchemaError, validate_deal_schema
from python.pipeline.instructions import format_instructions_html, format_instructions_markdown
from python.pipeline.planner import Deal as PipelineDeal, plan_roll as pipeline_plan_roll
from python.pipeline.server import TANRequestHandler

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


# 1. Deal Schema Validation Fuzzing (70 tests: 35 valid + 35 invalid)
@pytest.mark.parametrize("idx", range(35))
def test_schema_validation_valid_deals(idx):
    d = {
        "id": f"deal-{idx}",
        "name": f"Valid Product {idx}",
        "retail": round(5.0 + idx * 0.75, 2),
        "promo": round(4.0 + idx * 0.5, 2),
        "coupon": round((idx % 4) * 1.0, 2),
        "eb": float(idx % 10),
    }
    validate_deal_schema(d)
    assert d["coupon"] <= d["promo"] + 1e-9


@pytest.mark.parametrize("idx", range(35))
def test_schema_validation_invalid_deals(idx):
    base = {"id": "d1", "name": "Product", "retail": 10.0, "promo": 8.0, "coupon": 2.0, "eb": 3.0}
    case = idx % 7
    if case == 0:
        del base["id"]
    elif case == 1:
        del base["promo"]
    elif case == 2:
        base["name"] = "   "
    elif case == 3:
        base["retail"] = -1.0
    elif case == 4:
        base["promo"] = -0.5
    elif case == 5:
        base["coupon"] = "two"
    else:
        base["eb"] = -3.0

    with pytest.raises(DealSchemaError):
        validate_deal_schema(base)


# 2. Markdown & HTML Instructions Rendering Stress (60 tests)
@pytest.mark.parametrize("seed", range(30))
@pytest.mark.parametrize("store", ["cvs", "walgreens"])
def test_instructions_rendering_accuracy(seed, store):
    rng = random.Random(seed)
    n = 2 + (seed % 5)
    deals = [
        PipelineDeal(
            id=f"item-{i}",
            name=f"Store Item {seed}-{i}",
            retail=round(rng.uniform(5.0, 20.0), 2),
            promo=round(rng.uniform(4.0, 15.0), 2),
            coupon=round(rng.uniform(0.0, 3.0), 2),
            eb=float(rng.choice([2, 3, 4, 5])),
        )
        for i in range(n)
    ]
    plan = pipeline_plan_roll(deals)
    md = format_instructions_markdown(plan, store=store)
    html = format_instructions_html(plan, store=store)

    assert f"${plan.totals['oop']:.2f}" in md
    assert f"${plan.totals['oop']:.2f}" in html
    assert store.upper() in md.upper()
    assert store.upper() in html.upper()
    for step in plan.steps:
        assert step.deal.name in md
        assert step.deal.name in html


# 3. Live API Server Batch Tests (60 tests: 30 /api/plan + 30 /api/score)
@pytest.fixture(scope="module")
def api_port():
    server = HTTPServer(("127.0.0.1", 0), TANRequestHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.05)
    yield port
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize("seed", range(30))
def test_api_plan_batch(api_port, seed):
    rng = random.Random(seed + 4000)
    deals_payload = [
        {
            "id": f"api_{i}",
            "name": f"API Deal {i}",
            "retail": round(rng.uniform(6.0, 20.0), 2),
            "promo": round(rng.uniform(5.0, 16.0), 2),
            "coupon": round(rng.uniform(0.0, 3.0), 2),
            "eb": float(rng.choice([2, 4, 5, 6])),
        }
        for i in range(3)
    ]
    expected = plan_roll([Deal(**d) for d in deals_payload])

    conn = HTTPConnection("127.0.0.1", api_port)
    body = json.dumps({"store": "cvs", "deals": deals_payload}).encode()
    conn.request("POST", "/api/plan", body, headers={"Content-Type": "application/json"})
    res = conn.getresponse()
    assert res.status == 200
    data = json.loads(res.read().decode())
    assert math.isclose(data["totals"]["oop"], expected.totals.oop, abs_tol=1e-9)


@pytest.mark.parametrize("seed", range(30))
def test_api_score_batch(api_port, seed):
    rng = random.Random(seed + 5000)
    inp = {
        "price": round(rng.uniform(2.0, 25.0), 2),
        "sold": rng.randint(1, 50),
        "active": rng.randint(0, 40),
        "comp": round(rng.uniform(15.0, 80.0), 2),
        "ship": round(rng.uniform(3.0, 12.0), 2),
        "pack": 0.50,
    }
    expected = run_scorer(inp)

    conn = HTTPConnection("127.0.0.1", api_port)
    conn.request("POST", "/api/score", json.dumps(inp).encode(), headers={"Content-Type": "application/json"})
    res = conn.getresponse()
    assert res.status == 200
    data = json.loads(res.read().decode())
    assert data["verdict"] == ("BUY" if expected.buy else "NO_BUY")
    assert math.isclose(data["best"]["EV"], expected.best.EV, rel_tol=1e-9)


# 4. Python vs Node.js (math/*.mjs) Cross-Parity Batch (85 tests)
@pytest.fixture(scope="module")
def js_parity_results():
    """Run all 85 JS evaluations in a single fast Node.js invocation."""
    rng = random.Random(9000)
    cases = []
    for i in range(45):
        n = 2 + (i % 5)
        deals = [
            {
                "id": f"p{i}_{j}",
                "name": f"Deal {j}",
                "retail": round(rng.uniform(5.0, 25.0), 2),
                "promo": round(rng.uniform(4.0, 20.0), 2),
                "coupon": round(rng.uniform(0.0, 4.0), 2),
                "eb": float(rng.choice([2, 3, 4, 5, 6, 8])),
            }
            for j in range(n)
        ]
        cases.append({"type": "plan", "deals": deals})

    for i in range(40):
        inp = {
            "price": round(rng.uniform(2.0, 20.0), 2),
            "sold": rng.randint(2, 60),
            "active": rng.randint(0, 30),
            "comp": round(rng.uniform(12.0, 75.0), 2),
            "ship": round(rng.uniform(3.0, 15.0), 2),
            "pack": 0.50,
        }
        cases.append({"type": "score", "inp": inp})

    js_script = """
    import { planRoll } from './math/planner.mjs';
    import { runScorer } from './math/scorer.mjs';
    const cases = JSON.parse(process.argv[1]);
    const out = cases.map(c => {
        if (c.type === 'plan') {
            const r = planRoll(c.deals);
            return { oop: r.totals.oop, ebLeft: r.totals.ebLeft, effective: r.totals.effective };
        } else {
            const r = runScorer(c.inp);
            return { buy: r.buy, ev: r.best.EV, lot: r.best.lot, channel: r.best.channel };
        }
    });
    console.log(JSON.stringify(out));
    """
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_script, json.dumps(cases)],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    js_outputs = json.loads(proc.stdout)
    return list(zip(cases, js_outputs))


@pytest.mark.parametrize("idx", range(45))
def test_python_js_planner_parity(js_parity_results, idx):
    case, js_res = js_parity_results[idx]
    py_res = plan_roll([Deal(**d) for d in case["deals"]])
    assert math.isclose(py_res.totals.oop, js_res["oop"], abs_tol=1e-9)
    assert math.isclose(py_res.totals.eb_left, js_res["ebLeft"], abs_tol=1e-9)
    assert math.isclose(py_res.totals.effective, js_res["effective"], abs_tol=1e-9)


@pytest.mark.parametrize("idx", range(40))
def test_python_js_scorer_parity(js_parity_results, idx):
    case, js_res = js_parity_results[45 + idx]
    py_res = run_scorer(case["inp"])
    assert py_res.buy == js_res["buy"]
    assert py_res.best.lot == js_res["lot"]
    assert py_res.best.channel == js_res["channel"]
    assert math.isclose(py_res.best.EV, js_res["ev"], rel_tol=1e-9)
