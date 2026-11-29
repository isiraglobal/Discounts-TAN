# math/ — the deterministic core

This directory is the heart of the system and it is kept separate on
purpose: the math can be reviewed, tested, and improved without
touching the tool, the landing page, or the content.

## The contract

1. **Deterministic.** Same inputs, same outputs, always. No AI, no
   randomness, no network calls, no clock, no dates inside the math.
2. **No invented inputs.** A coupon that is not verified is entered
   as 0. A figure the math needs and does not have is an error, not
   a guess.
3. **Modeled is not verified.** Outputs are computations from the
   official ad and coupon terms. A register total outranks a model
   every time; when they differ, the scoreboard prints both.
4. **One source of truth.** `scorer.mjs` and `planner.mjs` are the
   canonical implementations. The web tool embeds a copy of this
   logic — when a file here changes, the tool copy must be re-synced
   and the change noted in the commit.

## Files

- `scorer.mjs` — the 7-gate clearance scorer (spec: Adeola's
  MUSEAI_PACKAGE, 2026-11-18). BUY only if all seven gates pass on
  the best-EV channel × lot: EV ≥ 0.60×C · N/C ≥ 2.0 · lot net −
  C×lot ≥ $8 · p ≥ 0.50 · sold90 ≥ 5 · C ≤ 0.35 × comp median ·
  units ≤ 0.25 × sold90.
- `planner.mjs` — the CVS ExtraBucks roll planner. Exact search
  (subset DP) minimizes cash fronted; effective cost is
  order-invariant, so ordering decides cash vs. stranded ExtraBucks.
  A greedy fallback covers baskets over 12 deals and labels itself.
  **Finding, 2026-11-29:** the original greedy sequencer strands
  ExtraBucks. On the Nov 29 Scenario G basket it produced $59.44
  out of pocket where a hand-built order reached $54.44 and the
  exact optimum is $52.44; on the Nov 22–28 basket it produced the
  recorded $63.92 where the optimum is $59.92. Effective cost is
  identical in every ordering — the greedy only ever wastes cash
  fronted, never the total. The greedy now survives only as the
  labeled large-basket fallback. The web tool still embeds the
  greedy — re-sync pending, do not quote tool sequences where the
  order changes the cash fronted.
- `test/` — pinned tests. Expected values come from independently
  recorded results (the tool's 2026-11-20 build audit, the applied
  Nov 22–28 swap, the two-source-verified Nov 29 re-dig), never from
  the code's own current output.

## Run the tests

```sh
cd math
node --test
```

All tests must pass before any change to this directory is merged.
If a change alters an expected value, the commit must say which
recorded result changed and why — silently updating a pinned number
is how models drift into fiction.

## Known limits

- Tax is a flat 6% in the scorer's cost (C = price × 1.06) and is
  not modeled per-transaction in the planner (ExtraBucks cannot pay
  tax at CVS).
- The planner assumes ExtraBucks can be tendered exactly; a register
  may consume a tendered ExtraBucks balance in full.
- The scorer's worked examples from the original spec package
  (e.g. the CeraVe lot-6 BUY) are not yet pinned as tests — their
  full input sets were never recorded. Add them when the inputs are.
