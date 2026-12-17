"""BitChem round 2026-12-13 10:13 -03: pre-committed contraction rule.

Declared hypothetical scenarios anchored at today's real BTC price; no
historical backtest, no invented coin price. Per 1 NIV at par, genesis pool
= 4.0 (CR 400%). After a BTC fall d, coverage C = 4*(1-d) per unit supply.

Three pre-declared responses to restore target coverage T=2.5:
 A shrink-at-par: redeem fraction f at par, f=(T-C)/(T-1); senior principal
   intact, supply shrinks, forced exit.
 B haircut-R: keep supply count, cut redemption value to C/T of par.
 C hybrid: shrink half the A fraction, haircut the rest.
Plus: path dependence (two -30% legs vs one -51%), recovery upside transfer,
first-mover race below 100% coverage, and the settlement-lag buffer a
haircut tier needs: trigger >= 1/(1-s) if BTC can fall s during settlement.
Real-market rulers carried from today's earlier rounds: spread 1.19%/yr,
USDC borrow 4.46%/yr, funding ~0/8h. Probabilities are NOT invented:
ex-ante discount is shown per unit of declared crash probability p.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "contraction_2026-12-13.json"
T = 2.5

def shrink_fraction(C, target=T):
    return max(0.0, (target - C) / (target - 1.0)) if C < target else 0.0

rows = []
for d in (0.30, 0.375, 0.50, 0.65, 0.75, 0.80):
    C = 4.0 * (1 - d)
    f = shrink_fraction(C)
    haircut = max(0.0, 1 - C / T) if C < T else 0.0
    # hybrid: shrink f/2 at par, then haircut remaining redemption value
    pool_h, supply_h = C - f / 2, 1 - f / 2
    haircut_h = max(0.0, 1 - (pool_h / supply_h) / T)
    rows.append({"btc_fall": d, "coverage": round(C, 3),
                 "A_shrink_fraction": round(f, 4),
                 "B_haircut_R": round(haircut, 4),
                 "C_hybrid_shrink": round(f / 2, 4),
                 "C_hybrid_haircut": round(haircut_h, 4)})

# Path dependence: -30% then -30% (total -51%) with contraction at each leg
# vs single -51% contraction. Contraction at par, target 2.5 (no trigger at
# C=2.8 after first -30%; trigger only on second leg C=1.96).
def contract(pool, supply, target=T):
    C = pool / supply
    if C >= target:
        return pool, supply, 0.0
    f = shrink_fraction(C, target) * supply
    return pool - f, supply - f, f

pool, supply, paid1 = contract(4 * 0.7, 1.0)
pool2, supply2, paid2 = contract(pool * 0.7, supply)
pool_s, supply_s, paid_s = contract(4 * 0.49, 1.0)
path = {"two_legs_supply_left": round(supply2, 4), "two_legs_paid_par": round(paid1 + paid2, 4),
        "single_supply_left": round(supply_s, 4), "single_paid_par": round(paid_s, 4)}

# Recovery: -50% contraction (f=1/3), then BTC doubles back to genesis.
f = shrink_fraction(2.0)
pool_after = (2.0 - f) * 2.0
supply_after = 1 - f
recovery = {"shrink_at_minus50": round(f, 4),
            "coverage_after_full_recovery": round(pool_after / supply_after, 3),
            "pool_surplus_over_par": round(pool_after - supply_after, 4),
            "no_contraction_coverage_after_recovery": 4.0}

# First-mover race: voluntary par redemption of x when coverage C.
race = []
for C in (1.4, 1.0, 0.8):
    for x in (0.1, 0.2, 0.4):
        if x < 1:
            race.append({"coverage_before": C, "redeemed_at_par": x,
                         "coverage_remaining": round((C - x) / (1 - x), 4)})

# Settlement-lag buffer: haircut tier trigger needed so coverage stays >=100%
# even if BTC falls s more before settlement completes.
buffer = {f"lag_fall_{int(s*100)}pct": round(1 / (1 - s), 4) for s in (0.2, 0.3, 0.4, 0.5)}

# Ex-ante discount per unit declared probability p of the -50% state:
# A: forced-exit cost ~ real spread 1.19% on the shrunk third, principal safe.
# B: haircut 20% on all units. Discount = p * loss; shown at p=0.10 declared.
ex_ante = {"declared_p_minus50": 0.10,
           "A_discount_pct": round(0.10 * f * 1.19, 4),
           "B_discount_pct": round(0.10 * 20.0, 3)}

result = {"date": "2026-12-13", "btc_usd_thermometer": 47723,
          "target_coverage": T, "rows": rows, "path_dependence": path,
          "recovery": recovery, "race": race, "settlement_buffer": buffer,
          "ex_ante_per_declared_p": ex_ante}
OUT.write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
