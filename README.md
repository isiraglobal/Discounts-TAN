# Department Store Discounts — Clearance Arbitrage Toolkit

The whole system in one repo: the deterministic deal math, the
prototype tool, the weekly CVS planner data, the landing page, the
Whop storefront copy, the content engine, and the launch operations.

The product: one finished CVS plan per week — which items, in which
transaction order, which digitals to clip, and what you pay at each
step — computed deterministically from the official weekly ad and
coupon terms. No deal-hunting by the buyer, no math in the aisle.

Storefront: https://whop.com/department-store-discounts/
Landing page: https://muse.ai/s/toolkit-landing-page-v6-ds6xqxcxyxdxx7yr/a9E_eGRmHVGidgeCCitSY5DcXsroHKzyuRr7zNdoTdY
Contact: Transactionactionnetwork@gmail.com

## Layout

- **`math/`** — the deterministic core, kept separate on purpose:
  `scorer.mjs` (7-gate clearance scorer), `planner.mjs` (ExtraBucks
  roll planner), pinned tests, and the math contract. Review and
  improve the math here without touching anything else.
- **`tool/`** — snapshot of the live prototype web tool (Clearance
  Scorer + CVS Deal Planner). Its embedded math is a copy of
  `math/`; `math/` wins any disagreement.
- **`weeks/`** — the weekly planner datasets and digs: what was
  offered, what the sources said, what was verified, what was cut.
- **`landing-page/`** — the v6 landing page copy and design system
  (the live page itself is a hosted artifact; this is its record).
- **`storefront/`** — Whop product copy and launch pack for the six
  live products (Week Pass $15 · Monthly $29/mo · Annual $199/yr ·
  Lifetime $399 · Bundle waitlist · Free Deal of the Week $0).
- **`content/`** — the content engine: launch packs (EN/ES), ad
  prompts v1 and the research-revised v2, post drafts.
- **`ops/`** — launch roadmap, the master's calibration Q&A, and
  the operating decisions. The calibration in `ops/` governs tone
  for everything public: calm, level, no hype, no invented figures.

## The honesty rules (non-negotiable, from the calibration)

- Every figure is computed from the official ad and coupon terms,
  or it does not appear.
- A coupon is published only with two independent sources, or it is
  modeled at the conservative figure and labeled.
- Modeled totals are labeled modeled. The first register receipt
  outranks every model; the scoreboard prints plan vs. register vs.
  what changed, and a miss week is free to its buyers automatically.
# Discounts-TAN
