# CVS Planner update — Nov 22–28, 2026 — READY TO APPLY (not applied)

Prepared 2026-11-22. The live tool at `~/workspace/ts-spaces/clearance-arbitrage-tool/index.html`
still carries the Nov 15–21, 2026 week (badge line 144, heading line 233, DEALS array line 376).
That week ended Nov 21. Nothing below has been applied to the artifact and nothing has been
published or sent to buyers — applying it is Adeola's call.

## Source for the new deals

Assistant message 2026-11-21T21:08:25Z (assistant-msg-ea9129b1-3d22-ceb2-8f44-acf8125fa875):
Nov 22–28 deals checked from two coupon-site deal roundups of the actual CVS ad.
Caveat carried from that message: these are roundups, NOT verified in Adeola's own CVS app.
A quick in-app check is still needed before this is presented to buyers as fact.

## Deals confirmed for Nov 22–28 in that source

| Deal | Terms from source | Planner entry |
|---|---|---|
| Colgate | 2 for $12, $5 off 2 digital — pay $7, get $6 ExtraBucks | Identical to existing entry — no change |
| Conair | $14.99 items earn $10 ExtraBucks | Identical to existing entry — no change |
| Tide / Gain | $12.99, in spend $25 get $8 ExtraBucks | 2 × $12.99 = $25.98 promo, eb 8; coupon amount NOT stated in source — do not carry last week's $4-each coupon forward without an in-app check |
| Charmin / Bounty | $9.99, in spend $25 get $8 ExtraBucks | Bundle of 3 × $9.99 = $29.97 promo, eb 8; coupon NOT stated in source |
| Head & Shoulders | 2 at $6.99, get $4 ExtraBucks | 2 × $6.99 = $13.98 promo, coupon 0 (none stated), eb 4 — NEW entry |
| Gift cards | Spend $100 on select cards, get $20 ExtraBucks, in-store | EXCLUDE from the roll planner: gift cards are not merchandise for resale and a $100 outlay breaks the roll math. Note only. |

## Deals in the current (Nov 15–21) array with NO carry-over evidence

KISS Nail Files, L'Oréal Revitalift, Philips Norelco Trimmer, Nivea Body Wash,
Pampers Sensitive Wipes, Irish Spring / Softsoap, Old Spice Deodorant, Tide PODS bundle.
The Nov 22–28 source does not mention them. Under the anti-hallucination rule they must be
REMOVED in the swap unless the in-app check confirms they continue — not silently kept.

## Modeled roll for the confirmed set (planner's own greedy logic, all deals checked)

Sequence cheapest-cash-first, ExtraBucks rolled into the next transaction:

1. Colgate — pay $7.00, earn $6 EB (balance $6)
2. Head & Shoulders — $13.98 − $6 EB = pay $7.98, earn $4 EB (balance $4)
3. Conair — $14.99 − $4 EB = pay $10.99, earn $10 EB (balance $10)
4. Tide/Gain ×2 — $25.98 − $10 EB = pay $15.98, earn $8 EB (balance $8)
5. Charmin/Bounty ×3 — $29.97 − $8 EB = pay $21.97, earn $8 EB (balance $8)

Totals: $96.92 shelf value, $63.92 out of pocket, $8 ExtraBucks left over.
This is modeled planning math from the roundup terms above — not register-verified,
and it assumes no coupons on Tide/Gain, Head & Shoulders, or Charmin/Bounty because
the source stated none. Any in-app coupons would lower the out-of-pocket figure.

## Exact changes needed in index.html when Adeola says go

1. Line 144 week badge: `NOV 15–21, 2026` → `NOV 22–28, 2026`
2. Line 233 heading: `Nov 15–21, 2026` → `Nov 22–28, 2026`
3. Line 263 footer note: same date swap
4. DEALS array (line 376): keep `colgate` and `conair` unchanged; replace `tide` with a
   Tide/Gain entry (promo 25.98, coupon 0 pending in-app check, eb 8); add `headshoulders`
   (promo 13.98, coupon 0, eb 4) and `charminbounty` (promo 29.97, coupon 0, eb 8);
   remove the eight no-carry-over deals listed above; rebuild DEFAULT_ON to match.
5. Re-run the planner logic on the new array and check the sequence totals against the
   modeled totals above before publishing.

## Still Adeola's calls (unchanged, not part of this swap)

- Create the Whop product himself (sign-in stalled on Muse's side) — sales pack is at
  `toolkit-sell-today-pack-2026-11-20.md` in this folder.
- Price: $29 or $15.
