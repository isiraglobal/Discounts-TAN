"""scorer.py — the Clearance Arbitrage 7-gate scorer.

DETERMINISTIC. No AI, no randomness, no network, no dates.
Same inputs -> same outputs, always. This file mirrors math/scorer.mjs
(100% exact math, 6% tax, salvage 15%, demand cap 25%, all 7 gates,
best EV selection over local/ebay x lots 1,2,3,4,6).

Spec: Adeola's MUSEAI_PACKAGE (2026-11-18), as implemented in the
Clearance Arbitrage Tool prototype (2026-11-20, audit-verified).

Formulas:
  C  = price * TAX                       cost per unit, tax included
  p  = sold90 / (sold90 + active)        sell-through, clamped .05-.95
  N  = [S*lot*(1-F) - f0 - ship - pack*lot] / lot    net per unit
  R  = C * SALVAGE                       salvage value if unsold
  EV = p*N + (1-p)*R - C                 expected value per unit

Channels:
  ebay : S = comp median,        F = 13.25%, f0 = $0.30, shipping applies
  local: S = 75% of comp median, F = 0,      f0 = $0,    no shipping

BUY only if ALL seven gates pass on the single best-EV
channel x lot combination. Lot sizes tested: 1 / 2 / 3 / 4 / 6.
"""

from dataclasses import dataclass
import math
from typing import Dict, List, Literal, Optional, Tuple, TypedDict, Union

TAX_MULTIPLIER = 1.06
SALVAGE_RATE = 0.15
DEMAND_CAP = 0.25  # never buy more than 25% of proven 90-day demand
LOT_SIZES = [1, 2, 3, 4, 6]
P_MIN = 0.05
P_MAX = 0.95


@dataclass(frozen=True)
class ChannelConfig:
    fee_rate: float
    fixed_fee: float
    price_factor: float
    shipping_applies: bool


CHANNELS: Dict[str, ChannelConfig] = {
    "ebay": ChannelConfig(fee_rate=0.1325, fixed_fee=0.30, price_factor=1.0, shipping_applies=True),
    "local": ChannelConfig(fee_rate=0.0, fixed_fee=0.0, price_factor=0.75, shipping_applies=False),
}


@dataclass
class ScorerInput:
    price: float
    sold: float
    active: float
    comp: float
    ship: float
    pack: float


@dataclass
class ComboScore:
    channel: str
    lot: int
    C: float
    p: float
    S: float
    N: float
    R: float
    EV: float


@dataclass
class GateResult:
    id: int
    name: str
    rule: str
    passed: bool


@dataclass
class ScorerResult:
    buy: bool
    best: ComboScore
    combos: List[ComboScore]
    gates: List[GateResult]
    rec_units: int
    total_profit: float
    cash_in: float


def score_combo(channel: str, lot: int, inp: Union[ScorerInput, dict]) -> ComboScore:
    """Score one channel x lot combination."""
    if isinstance(inp, dict):
        price = float(inp["price"])
        sold = float(inp["sold"])
        active = float(inp["active"])
        comp = float(inp["comp"])
        ship = float(inp["ship"])
        pack = float(inp["pack"])
    else:
        price = float(inp.price)
        sold = float(inp.sold)
        active = float(inp.active)
        comp = float(inp.comp)
        ship = float(inp.ship)
        pack = float(inp.pack)

    if channel not in CHANNELS:
        raise ValueError(f"unknown channel: {channel}")
    ch = CHANNELS[channel]

    C = price * TAX_MULTIPLIER
    denom = sold + active
    p_raw = (sold / denom) if denom > 0 else 0.0
    p = min(P_MAX, max(P_MIN, p_raw))
    S = comp * ch.price_factor
    shipping = ship if ch.shipping_applies else 0.0
    N = (S * lot * (1.0 - ch.fee_rate) - ch.fixed_fee - shipping - pack * lot) / lot
    R = C * SALVAGE_RATE
    EV = p * N + (1.0 - p) * R - C

    return ComboScore(
        channel=channel,
        lot=lot,
        C=C,
        p=p,
        S=S,
        N=N,
        R=R,
        EV=EV,
    )


def evaluate_gates(best: ComboScore, inp: Union[ScorerInput, dict], rec_units: int) -> List[GateResult]:
    """The seven gates, evaluated against the best combination."""
    if isinstance(inp, dict):
        sold = float(inp["sold"])
        comp = float(inp["comp"])
    else:
        sold = float(inp.sold)
        comp = float(inp.comp)

    return [
        GateResult(
            id=1,
            name="EV clears 60% of cost",
            rule="EV >= 0.60 * C",
            passed=bool(best.EV >= 0.60 * best.C),
        ),
        GateResult(
            id=2,
            name="Net doubles cost",
            rule="N / C >= 2.0",
            passed=bool(best.C > 0 and (best.N / best.C) >= 2.0),
        ),
        GateResult(
            id=3,
            name="One lot clears $8 over cost",
            rule="lot net - C*lot >= $8",
            passed=bool((best.N * best.lot - best.C * best.lot) >= 8.0),
        ),
        GateResult(
            id=4,
            name="Sell-through at least half",
            rule="p >= 0.50",
            passed=bool(best.p >= 0.50),
        ),
        GateResult(
            id=5,
            name="Proven demand",
            rule="sold90 >= 5",
            passed=bool(sold >= 5),
        ),
        GateResult(
            id=6,
            name="Bought cheap vs comps",
            rule="C <= 0.35 * comp median",
            passed=bool(best.C <= 0.35 * comp),
        ),
        GateResult(
            id=7,
            name="Units fit the demand cap",
            rule="units <= 0.25 * sold90",
            passed=bool(rec_units > 0 and rec_units <= DEMAND_CAP * sold),
        ),
    ]


def run_scorer(inp: Union[ScorerInput, dict]) -> ScorerResult:
    """Full scorer run: every channel x lot, best first, gates, verdict."""
    fields = ["price", "sold", "active", "comp", "ship", "pack"]
    inp_dict = inp if isinstance(inp, dict) else inp.__dict__

    for k in fields:
        if k not in inp_dict:
            raise ValueError(f"missing input: {k}")
        val = inp_dict[k]
        if not isinstance(val, (int, float)) or math.isnan(val) or val < 0:
            raise ValueError(f"invalid input: {k}")

    if inp_dict["price"] <= 0 or inp_dict["comp"] <= 0:
        raise ValueError("price and comp must be above $0")

    combos: List[ComboScore] = []
    for ch in CHANNELS:
        for lot in LOT_SIZES:
            combos.append(score_combo(ch, lot, inp_dict))

    # Sort descending by EV
    combos.sort(key=lambda c: c.EV, reverse=True)
    best = combos[0]

    max_units = math.floor(DEMAND_CAP * inp_dict["sold"])
    rec_units = math.floor(max_units / best.lot) * best.lot
    gates = evaluate_gates(best, inp_dict, rec_units)
    buy = all(g.passed for g in gates)

    return ScorerResult(
        buy=buy,
        best=best,
        combos=combos,
        gates=gates,
        rec_units=rec_units,
        total_profit=best.EV * rec_units,
        cash_in=best.C * rec_units,
    )
