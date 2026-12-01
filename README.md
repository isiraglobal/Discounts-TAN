# Department Store Discounts — Clearance Arbitrage Toolkit

The whole system in one repo: the deterministic deal math (Python + JavaScript), automated weekly deal puller & email pipeline, live REST API for Muse AI, standalone browser tool, weekly CVS/Walgreens datasets, landing page, Whop storefront copy, content engine, and VPS deployment suite.

The product: one finished plan per week — which items, in which transaction order, which digitals to clip, and what you pay at each step — computed deterministically from the official weekly ad and coupon terms. No deal-hunting by the buyer, no math in the aisle.

- **Storefront:** https://whop.com/department-store-discounts/
- **Landing page:** https://muse.ai/s/toolkit-landing-page-v6-ds6xqxcxyxdxx7yr/a9E_eGRmHVGidgeCCitSY5DcXsroHKzyuRr7zNdoTdY
- **Contact:** Transactionactionnetwork@gmail.com

---

## Agent Routing: Where to Push & What Not to Touch

Use this table before deploying, syncing, or pushing changes so only the right files go to each destination:

| Folder / File | Purpose | Push to GitHub? | Deploy to VPS? | Send to Muse AI / Site? | Notes |
|---|---|---|---|---|---|
| **`python/engine/`** | Core deterministic math (`scorer.py`, `cvs_planner.py`, `walgreens_planner.py`) | **Yes** | **Yes** | Via API only | Single source of truth for Python calculations. |
| **`python/pipeline/`** | Deal puller, buyer instructions, emailer, and REST API (`server.py`) | **Yes** | **Yes** | Via API (`/api/*`) | Never expose `.env` or SMTP credentials to the site. |
| **`python/cli.py`** | CLI runner (`pull`, `plan`, `instructions`, `send-email`, `run-weekly`, `serve`) | **Yes** | **Yes** | **No** | Backend/VPS entrypoint only. |
| **`deploy/`** | `setup-vps.sh`, `Dockerfile`, `docker-compose.yml`, `systemd` service & timer | **Yes** | **Yes** | **No** | VPS infrastructure only. |
| **`tool/`** | Self-contained HTML/JS Clearance Scorer + CVS Exact DP Planner | **Yes** | Optional (`/tool`) | **Yes (Site Only)** | **Only** send/embed `tool/clearance-arbitrage-tool-snapshot-2026-11-29.html` when updating the live web tool on Muse AI. |
| **`landing-page/`** | v6 landing page HTML snapshot, copy, and design system | **Yes** | **No** | **Yes (Site Only)** | Hosted artifact record; push here only for landing page updates. |
| **`math/`** | Reference JS math (`scorer.mjs`, `planner.mjs`) & pinned tests | **Yes** | **No** | **No** | Keep in sync with `python/engine/` and `tool/`. |
| **`weeks/`** | Weekly circular digs & verified deal snapshots | **Yes** | **Yes** | **No** | Read by `deal_puller.py` on the VPS. |
| **`python/tests/` & `verification/`** | 1,150+ unit, stress, real-life, and cross-parity tests | **Yes** | Optional | **No** | Run before every push; never deploy to the public site. |
| **`storefront/` & `content/`** | Whop product copy, social posts, ad prompts | **Yes** | **No** | **No** | Whop / marketing channels only. |
| **`ops/`** | Launch roadmap, calibration Q&A, operating decisions | **Yes** | **No** | **No** | Internal governance; `ops/` tone rules govern all public copy. |
| **`.env`, `output/email_*.html`, `data/deals/*_current_deals.json`, `__pycache__/`, `.pytest_cache/`** | Secrets, generated email previews, runtime caches | **NEVER** | Local `.env` on VPS only | **NEVER** | Excluded by `.gitignore`. Never commit or expose publicly. |

### Quick Rules for AI Agents
1. **Updating the live site / Muse AI?** Only touch/send `tool/clearance-arbitrage-tool-snapshot-2026-11-29.html`, `landing-page/`, or point Muse AI to the VPS API endpoints (`/api/deals`, `/api/plan`, `/api/score`). Do **not** send `python/`, `deploy/`, `ops/`, or `tests/` to the site.
2. **Deploying to the VPS?** Only `python/`, `weeks/`, `deploy/`, and a local `.env` (copied from `deploy/.env.example`) are needed.
3. **Updating math?** Update `python/engine/`, `math/`, and `tool/` together, then run all tests + `verification/cross_validate.py` before committing.

---

## Quick Commands

### Run All Tests (1,167 total)
```bash
# Python unit, stress & real-life shopper tests (1,157 tests)
python3 -m pytest python/tests/ -q

# JavaScript reference math tests (10 tests)
node --test math/test/*.test.mjs

# Python vs. JS vs. Web Tool cross-parity check
python3 verification/cross_validate.py
```

### Run the Weekly Pipeline & CLI
```bash
python3 python/cli.py pull --store cvs
python3 python/cli.py plan --store cvs --basket scenario_g
python3 python/cli.py instructions --store cvs --format html
python3 python/cli.py run-weekly --dry-run
```

### Start the REST API Server (for Muse AI / Webhooks)
```bash
python3 python/cli.py serve --port 8000
# Endpoints: GET /health, GET /api/deals?store=cvs, POST /api/plan, POST /api/score, GET /tool
```

### Deploy on a Linux VPS
```bash
# 1-click native Ubuntu/Debian setup (installs systemd timer for Sunday 6:00 AM):
sudo bash deploy/setup-vps.sh

# Or via Docker Compose:
cp deploy/.env.example deploy/.env
docker compose -f deploy/docker-compose.yml up -d
```

---

## The Honesty Rules (non-negotiable, from `ops/`)

- Every figure is computed from the official ad and coupon terms, or it does not appear.
- A coupon is published only with two independent sources, or it is modeled at the conservative figure and labeled.
- Modeled totals are labeled modeled. The first register receipt outranks every model; the scoreboard prints plan vs. register vs. what changed, and a miss week is free to its buyers automatically.
