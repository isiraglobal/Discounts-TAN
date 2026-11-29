import json
import threading
import time
from http.client import HTTPConnection
from python.pipeline.server import TANRequestHandler
from http.server import HTTPServer

def test_api_server_endpoints():
    server = HTTPServer(("127.0.0.1", 8912), TANRequestHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.1)

    try:
        conn = HTTPConnection("127.0.0.1", 8912)

        # 1. Health check
        conn.request("GET", "/health")
        res = conn.getresponse()
        assert res.status == 200
        data = json.loads(res.read().decode())
        assert data["status"] == "healthy"
        assert data["math_accuracy"] == "100%"

        # 2. Deals endpoint
        conn.request("GET", "/api/deals?store=cvs")
        res = conn.getresponse()
        assert res.status == 200
        deals_data = json.loads(res.read().decode())
        assert deals_data["store"] == "cvs"
        assert deals_data["count"] > 0

        # 3. Plan endpoint POST (preset scenario_g)
        body = json.dumps({"store": "cvs", "basket": "scenario_g"}).encode()
        conn.request("POST", "/api/plan", body, headers={"Content-Type": "application/json"})
        res = conn.getresponse()
        assert res.status == 200
        plan_data = json.loads(res.read().decode())
        assert plan_data["totals"]["oop"] == 52.44

        # 3b. Plan endpoint POST (custom deal list matching Nov 22-28)
        nov22_custom = [
            {"id": "colgate", "name": "Colgate", "retail": 12.00, "promo": 12.00, "coupon": 5.00, "eb": 6.00},
            {"id": "conair", "name": "Conair", "retail": 14.99, "promo": 14.99, "coupon": 0.00, "eb": 10.00},
            {"id": "tidegain", "name": "Tide", "retail": 25.98, "promo": 25.98, "coupon": 0.00, "eb": 8.00},
            {"id": "charmin", "name": "Charmin", "retail": 29.97, "promo": 29.97, "coupon": 0.00, "eb": 8.00},
            {"id": "hs", "name": "H&S", "retail": 13.98, "promo": 13.98, "coupon": 0.00, "eb": 4.00},
        ]
        body2 = json.dumps({"store": "cvs", "deals": nov22_custom}).encode()
        conn.request("POST", "/api/plan", body2, headers={"Content-Type": "application/json"})
        res2 = conn.getresponse()
        assert res2.status == 200
        plan_data2 = json.loads(res2.read().decode())
        assert plan_data2["totals"]["oop"] == 59.92

        # 4. Score endpoint POST
        score_body = json.dumps({
            "price": 4.00,
            "sold": 24,
            "active": 6,
            "comp": 22.00,
            "ship": 5.50,
            "pack": 0.50
        }).encode()
        conn.request("POST", "/api/score", score_body, headers={"Content-Type": "application/json"})
        res = conn.getresponse()
        assert res.status == 200
        score_data = json.loads(res.read().decode())
        assert score_data["verdict"] == "BUY"
        assert score_data["best"]["lot"] == 6

    finally:
        server.shutdown()
        server.server_close()
