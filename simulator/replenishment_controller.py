"""BitChem round 2026-12-13 09:13 -03: anticyclical replenishment controller.

Declared hypothetical scenario anchored on today's real BTC price, not
historical evidence (marco zero). Per 1 NIV senior liability, pool starts
at CR 400% (4.0 in BTC-value units). After a declared BTC crash, coverage
falls. Question: how large must a burned borrower fee (spread in NIV,
burned) be to restore coverage to a target in 1/3/5 years, and does that
fee fit today's real rulers (market spread 1.19%/yr, USDC borrow 4.46%/yr)?
Compare with instant partial liquidation (sell collateral, burn liability).
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "replenishment_controller_2026-12-13.json")

RULERS = {"spread_mercado": 0.0119, "spread_2pct": 0.02, "borrow_usdc": 0.0446}
CRASHES = [-0.30, -0.50, -0.65, -0.75]
TARGETS = [2.5, 3.0, 4.0]  # coverage ratios to restore
YEARS = [1, 3, 5]


def coverage_after_burn(pool, fee, years):
    """Liability shrinks by fee/yr (burned); pool unchanged in BTC terms."""
    return pool / (1 - fee) ** years


def required_fee(pool, target, years):
    """Annual burned fee so coverage reaches target in `years`."""
    if pool >= target:
        return 0.0
    # pool / (1-f)^years = target  ->  f = 1 - (pool/target)^(1/years)
    return 1 - (pool / target) ** (1 / years)


def liquidation_fraction(pool, target):
    """Fraction of liability to extinguish by selling collateral at par
    (1 unit of pool value burns 1 unit of liability) to reach target now.
    (pool - x) / (1 - x) = target -> x = (target - pool)/(target - 1)."""
    if pool >= target:
        return 0.0
    return (target - pool) / (target - 1)


def main():
    rows = []
    for crash in CRASHES:
        pool = 4.0 * (1 + crash)
        row = {"crash": crash, "pool": round(pool, 3), "coverage": pool,
               "haircut_if_redeemed_now": round(max(0.0, 1 - pool), 4),
               "coverage_after_1y_at_rulers": {
                   k: round(coverage_after_burn(pool, f, 1), 3)
                   for k, f in RULERS.items()},
               "required_burned_fee": {}, "liquidation_fraction": {}}
        for t in TARGETS:
            row["required_burned_fee"][str(t)] = {
                str(y): round(required_fee(pool, t, y), 4) for y in YEARS}
            row["liquidation_fraction"][str(t)] = round(
                liquidation_fraction(pool, t), 4)
        rows.append(row)
    result = {"scenario": "declared hypothetical, anchored 2026-12-13",
              "btc_usd": 47739.08, "rulers_per_year": RULERS, "rows": rows}
    OUT.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
