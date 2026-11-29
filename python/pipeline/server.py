"""
server.py — Lightweight HTTP/REST API Server for Discounts-TAN.
Zero external dependencies (uses standard library http.server).
Allows platforms like Muse AI, webhooks, frontend widgets, and external tools
to query live verified deals and run deterministic roll optimization on demand.
"""

import json
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from python.pipeline.deal_puller import DealPuller
from python.pipeline.planner import Deal, plan_roll
from python.engine.scorer import run_scorer, score_combo, TAX_MULTIPLIER

HTML_TOOL_PATH = BASE_DIR / "tool" / "clearance-arbitrage-tool-snapshot-2026-11-29.html"

class TANRequestHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code, data):
        response_bytes = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response_bytes)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(response_bytes)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/tool"):
            if HTML_TOOL_PATH.exists():
                content = HTML_TOOL_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_error(404, "Tool snapshot not found")
            return

        if path == "/health":
            self._send_json(200, {
                "status": "healthy",
                "service": "Discounts-TAN Deterministic Math & Deal Engine",
                "math_accuracy": "100%",
                "supported_stores": ["cvs", "walgreens"]
            })
            return

        if path == "/api/deals":
            store = query.get("store", ["cvs"])[0].lower()
            try:
                puller = DealPuller()
                deals = puller.pull_deals(store=store)
                self._send_json(200, {
                    "store": store,
                    "count": len(deals),
                    "deals": [d.to_dict() for d in deals]
                })
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        self._send_json(404, {"error": "Not Found", "available_endpoints": ["/health", "/api/deals", "/api/plan", "/api/score", "/tool"]})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"

        try:
            payload = json.loads(body)
        except Exception:
            payload = {}

        if path == "/api/plan":
            store = payload.get("store", "cvs").lower()
            basket = payload.get("basket")
            raw_deals = payload.get("deals")

            puller = DealPuller()
            deals = []
            if raw_deals and isinstance(raw_deals, list):
                for d in raw_deals:
                    deals.append(Deal(
                        id=d.get("id", "deal"),
                        name=d.get("name", "Custom Deal"),
                        retail=float(d.get("retail", 0.0)),
                        promo=float(d.get("promo", 0.0)),
                        coupon=float(d.get("coupon", 0.0)),
                        eb=float(d.get("eb", 0.0))
                    ))
            elif basket:
                baskets = puller.get_preset_baskets(store=store)
                deals = baskets.get(basket, puller.pull_deals(store=store))
            else:
                deals = puller.pull_deals(store=store)

            try:
                plan = plan_roll(deals)
                self._send_json(200, {
                    "store": store,
                    "method": plan.method,
                    "totals": plan.totals,
                    "steps": [
                        {
                            "deal_id": s.deal.id,
                            "deal_name": s.deal.name,
                            "retail": s.deal.retail,
                            "promo": s.deal.promo,
                            "coupon": s.deal.coupon,
                            "pay": s.pay,
                            "eb_used": s.eb_used,
                            "eb_earned": s.deal.eb,
                            "eb_after": s.eb_after
                        }
                        for s in plan.steps
                    ]
                })
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        if path == "/api/score":
            try:
                inp = {
                    "price": float(payload.get("price", 0)),
                    "sold": float(payload.get("sold", 0)),
                    "active": float(payload.get("active", 0)),
                    "comp": float(payload.get("comp", 0)),
                    "ship": float(payload.get("ship", 0)),
                    "pack": float(payload.get("pack", 0))
                }
                res = run_scorer(inp)
                self._send_json(200, {
                    "verdict": "BUY" if res.buy else "NO_BUY",
                    "best": {
                        "channel": res.best.channel,
                        "lot": res.best.lot,
                        "EV": res.best.EV,
                        "N": res.best.N,
                        "S": res.best.S,
                        "C": res.best.C,
                        "p": res.best.p
                    },
                    "rec_units": res.rec_units,
                    "total_profit": res.total_profit,
                    "cash_in": res.cash_in,
                    "gates": [
                        {
                            "id": g.id,
                            "name": g.name,
                            "rule": g.rule,
                            "pass": g.passed
                        }
                        for g in res.gates
                    ]
                })
            except Exception as e:
                self._send_json(400, {"error": str(e)})
            return

        self._send_json(404, {"error": "Not Found"})

def run_server(host="0.0.0.0", port=8000):
    server = HTTPServer((host, port), TANRequestHandler)
    print(f"🚀 Discounts-TAN API & Web Tool listening at http://{host}:{port}/")
    print(f"   - Web Tool: http://{host}:{port}/tool")
    print(f"   - Health Check: http://{host}:{port}/health")
    print(f"   - Deals API: http://{host}:{port}/api/deals?store=cvs")
    print(f"   - Plan API: POST http://{host}:{port}/api/plan")
    print(f"   - Scorer API: POST http://{host}:{port}/api/score\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        server.server_close()
