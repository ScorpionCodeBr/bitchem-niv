"""Price the recovery option embedded in pre-committed contraction.

Hypothesis declared, anchored on today's real BTC; no history is evidence.
Per 1 NIV at par: genesis pool 4.0 (CR 400%), contraction target 250%.
At BTC -50% the pool is worth 2.0 and contraction A redeems x at par with
(2-x)/(1-x)=2.5, i.e. x=1/3, paid IN BTC (redemption asset of the design).
Real rulers from 2026-12-13: market spread 1.19%/yr, perp funding ~0.
Probabilities below are declared hypotheses, not estimates.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "recovery_option_2026-12-13.json"
SPREAD = 0.0119  # real ruler, per year

def contract(pool_value, target=2.5):
    x = (target - pool_value) / (target - 1.0)
    return x, pool_value - x, 1.0 - x

def main():
    x, pool_after, supply_after = contract(2.0)  # BTC -50%
    rows = {}
    for recovery_factor in (1.5, 2.0, 3.0):
        # Exited senior holds the BTC received; stayer keeps par claim.
        exited_btc_held = x * recovery_factor
        senior_total = supply_after + exited_btc_held
        pool_recovered = pool_after * recovery_factor
        equity_with = pool_recovered - supply_after
        equity_without = 4.0 * (recovery_factor / 2.0) - 1.0  # pool 4 at genesis price
        rows[f"recovery_x{recovery_factor}"] = {
            "senior_total_if_holds_btc": round(senior_total, 4),
            "senior_gain_vs_no_contraction": round(senior_total - 1.0, 4),
            "pool_equity_with_contraction": round(equity_with, 4),
            "pool_equity_without": round(equity_without, 4),
            "equity_transfer_to_exited_senior": round(equity_without - equity_with, 4),
        }
    # Expected values under declared probabilities (1-year horizon).
    ev = {}
    for p_crash in (0.05, 0.10, 0.20):
        for p_rec in (0.3, 0.5, 0.7):
            gain_hold = p_crash * p_rec * x * (2.0 - 1.0)      # BTC doubles back
            cost_sell = p_crash * x * SPREAD                    # sells BTC at once, pays spread on x
            ev[f"p_crash{p_crash}_p_rec{p_rec}"] = {
                "ev_gain_if_holds_btc_pct": round(gain_hold * 100, 3),
                "ev_cost_if_sells_at_once_pct": round(cost_sell * 100, 4),
                "spread_extra_needed_if_sells_bps_yr": round(cost_sell * 10000, 2),
                "spread_senior_could_pay_if_holds_bps_yr": round(gain_hold * 10000, 1),
            }
    # VOL thickness that would avoid contraction entirely at -50%:
    # junior equity E added at genesis (in BTC) must keep (4+E)/2 / 1 >= 2.5
    vol_needed = 2 * 2.5 - 4.0
    result = {
        "hypothesis": "contraction A at BTC -50%, redemption in BTC, recovery scenarios; probabilities declared, not estimated",
        "x_redeemed": round(x, 4), "pool_after": round(pool_after, 4),
        "supply_after": round(supply_after, 4),
        "recovery": rows, "expected_values_1y": ev,
        "vol_equity_per_niv_to_avoid_contraction_at_minus50": vol_needed,
        "note": "Sign flips with holder behaviour: holding the redemption BTC captures the recovery; selling at once costs only the real spread on the redeemed third.",
    }
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
