"""BitChem: rented/financed stake + receiver-only identity (2026-12-16).

Previous round (09:43): identity sale is screened by inherited locked
stake carry mu_b*S; S*~1.55 zeroes the sale, S'=5.59 operator stake
screens harder. Declared holes: (1) buyer rents/finances the stake
from a low-mu third party, re-fungibilizing carry at the rental rate;
(2) receiver-only identity with no stake accrues credit and sells
frictionless.

Anchors unchanged: resid/lot 1.394, cap 0.42/T0, f=0.974, tau_d=2.32,
LOCKED=2.68, asym 0.62-1.04/event, h=0.5/T0, demand 0.58 units/T0,
T0=7d, mu_c=0.31%/yr (reference lending protocol wrapped BTC), USDC lending ruler 4.71%/yr,
operator stake S'=5.59. Option (a) decided by the project owner.

Rental contract is trustless in principle: lender posts stake locked
in protocol, withdrawal bound to lender after timelock, slash burns
it; buyer cannot steal principal, only slash risk + opportunity cost
price the rent. Analogues: liquid staking (slashable stake rented at
~yield minus fee), vote markets. Protocol cannot distinguish owned
from borrowed BTC. Declared scenarios; not forward evidence.
"""
import json
from pathlib import Path

RESID, CAP, F0, TAU_D, LOCKED = 1.394, 0.42, 0.974, 2.32, 2.68
ASYM, H, EARLY = (0.62, 1.04), 0.5, 0.25
T0_YR = 7 / 365
DEMAND = EARLY * TAU_D                      # 0.58 units/T0
PRICE_CAP = F0 / TAU_D                      # 0.42/unit
S_STAR, S_OP = 1.55, 5.59
NET_FOR_RHO10 = 0.10 * H * ASYM[0] / DEMAND  # net price for rho<=0.10

out = {"demand_units_per_T0": round(DEMAND, 3),
       "price_cap_per_unit": round(PRICE_CAP, 3),
       "net_price_for_rho_le_0.10": round(NET_FOR_RHO10, 4)}

def rho(net):
    return [round(DEMAND * max(net, 0.0) / (H * a), 3) for a in ASYM]

# 1) Rented stake: buyer pays rental rate r (per yr on S) instead of
# carry mu_b*S. Net unit price at mu_b=8.16 (price cap binds):
# PRICE_CAP - r*S*T0_YR/DEMAND.
out["rented_stake_rho_mu816"] = {}
for S in (S_STAR, S_OP, 10.0):
    for r in (0.0031, 0.0471, 0.20, 1.0, 2.0, 8.16):
        net = PRICE_CAP - r * S * T0_YR / DEMAND
        out["rented_stake_rho_mu816"][f"S={S},r={r}"] = {
            "rent_per_unit": round(r * S * T0_YR / DEMAND, 4),
            "rho_eff": rho(net)}

# Rental rate that keeps rho<=0.10, and stake needed at market rents:
out["rental_rate_for_rho_le_0.10_per_yr"] = {
    f"S={S}": round((PRICE_CAP - NET_FOR_RHO10) * DEMAND / (S * T0_YR), 2)
    for S in (S_STAR, S_OP, 10.0, 50.0)}
out["stake_needed_at_market_rent_for_rho_le_0.10"] = {
    f"r={r}": round((PRICE_CAP - NET_FOR_RHO10) * DEMAND / (r * T0_YR), 1)
    for r in (0.0031, 0.0471, 0.20)}

# 2) What must lender believe? r = mu_lender + p_slash/T0_YR (+fee).
# p_slash per T0 implied by the screening rental rate:
out["implied_p_slash_per_T0_at_screening_rent"] = {
    f"S={S}": round(((PRICE_CAP - NET_FOR_RHO10) * DEMAND
                     / (S * T0_YR) - 0.0471) * T0_YR, 4)
    for S in (S_STAR, S_OP, 10.0)}
# Expected slash loss annualised at declared p per T0:
out["slash_premium_per_yr"] = {
    f"p_per_T0={p}": round(p / T0_YR, 3) for p in (0.001, 0.01, 0.05, 0.14)}

# 3) Aging defence: credit accrues only after stake locked A horizons.
# Rental cost of aging = r*S*A*T0_YR, vs one identity's stock value
# (ceiling 2*tau_d units at cap, 09:43) and vs per-T0 monetization.
STOCK_VAL = 2 * TAU_D * PRICE_CAP
out["aging_rental_cost_vs_stock_value"] = {}
for S in (S_STAR, S_OP):
    for r in (0.0471, 0.20):
        # horizons of aging whose rent equals full stock value
        out["aging_rental_cost_vs_stock_value"][f"S={S},r={r}"] = {
            "stock_value_ceiling2x": round(STOCK_VAL, 3),
            "aging_horizons_rent_equals_stock": round(
                STOCK_VAL / (r * S * T0_YR), 1)}

# 4) Receiver-only identity: share phi of asym recipients non-staked.
# Their credit sells frictionless (rho segment), rest screened to ~0
# at S>=S* owned. Leakage = phi * frictionless rho (mu_b=8.16/0.95).
def frictionless(mu_b):
    price = min(mu_b * LOCKED * T0_YR, PRICE_CAP)
    return [round(DEMAND * price / (H * a), 3) for a in ASYM]
out["receiver_only_leakage"] = {}
for phi in (0.1, 0.25, 0.5, 1.0):
    out["receiver_only_leakage"][f"phi={phi}"] = {
        "rho_mu816": [round(phi * x, 3) for x in frictionless(8.16)],
        "rho_mu095": [round(phi * x, 3) for x in frictionless(0.95)]}
# Cost of excluding receivers: they bear asym uncompensated; cost of
# including via stake-at-accrual: capital S vs position/asym, carry
# at mu_h=0.95 pre-posted vs mu=8.16 posted in crash.
out["stake_at_accrual_burden"] = {
    f"S={S}": {"S_over_LOCKED": round(S / LOCKED, 2),
               "S_over_asym": [round(S / a, 2) for a in ASYM],
               "carry_per_T0_mu095": round(0.95 * S * T0_YR, 4),
               "carry_per_T0_mu816": round(8.16 * S * T0_YR, 4),
               "expected_asym_per_T0": [round(H * a, 3) for a in ASYM]}
    for S in (S_STAR, S_OP)}

# 5) Stock cap proportional to stake: stock_max = alpha*S units.
# Aggregate monetization still demand-bound if cartel posts aggregate
# stake DEMAND/alpha... rental cost aggregate per T0 to carry stock
# turning over DEMAND units: S_agg = DEMAND/alpha (stock = 1 T0 of
# demand), rent = r*S_agg*T0_YR vs gross DEMAND*PRICE_CAP.
out["stock_cap_alpha"] = {}
for alpha in (0.5, 1.0, 3.0):       # units of credit per unit stake
    for r in (0.0471, 0.20):
        s_agg = DEMAND / alpha
        rent = r * s_agg * T0_YR
        gross = DEMAND * PRICE_CAP
        out["stock_cap_alpha"][f"alpha={alpha},r={r}"] = {
            "aggregate_stake": round(s_agg, 3),
            "rent_per_T0": round(rent, 4),
            "gross_per_T0": round(gross, 4),
            "rent_share_of_gross": round(rent / gross, 4)}

out["verdict"] = (
    "Rented stake breaks stake-carry screening at any plausible "
    "rental rate: keeping rho<=0.10 needs rent >=715%/yr at S*=1.55, "
    ">=198%/yr at operator stake 5.59, >=111%/yr even at S=10; at "
    "market rents (0.31% wrapped BTC to 4.71% USDC, even 20%/yr) rho "
    "returns to ~frictionless 0.47-0.79 at mu_b=8.16. At 4.71% rent "
    "the stake that screens is ~235 (vs asym ~1, LOCKED 2.68) -- "
    "absurd. Lender pricing only saves screening if implied "
    "p_slash/week >=13.7% (S*) or >=3.7% (S=5.59); for a clean "
    "identity p is far below, and the rental contract is trustless "
    "(withdrawal bound to lender, slash burns principal, buyer "
    "cannot steal it -- liquid-staking analogue), so the market "
    "will form and protocol cannot tell owned from borrowed BTC. "
    "Aging defence is weak: rent equals full stock value (1.95) "
    "only after ~1391 horizons at S*/4.71% (~386 at S=5.59, ~91 "
    "at S=5.59/20% rent). Stock cap alpha*S also fails aggregate: rent is "
    "<=1.8% of gross monetization at alpha<=3. Receiver-only channel: "
    "leakage = phi * frictionless rho (phi=0.25 already gives "
    "0.12-0.20 at mu=8.16); excluding receivers leaves them bearing "
    "asym, including via stake-at-accrual demands S=1.55 (58% extra "
    "capital over LOCKED, 1.5-2.5x the asym itself) -- carry is "
    "cheap pre-posted at mu_h=0.95 (0.028/T0 vs expected asym "
    "0.31-0.52/T0) but posting in crash at mu=8.16 costs 0.24/T0, "
    "and receivers are exactly those without spare capital. "
    "Conclusion: screening by lockup carry does not survive credit "
    "markets; defence must move to what rental cannot transfer -- "
    "binding credit spend to the contemporaneous lot/position that "
    "generated it, or capping aggregate issuance/expiry and "
    "accepting bounded leakage. Note rho is compensation leakage, "
    "not rotation: bucket E charged full tau_d still caps rotation "
    "at 0.42/T0. Next attack: lot-binding / contemporaneous credit "
    "under rented stake, and issuance-cap+expiry leakage bound.")

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state" /
         "simulator_state" / "alarm_rented_stake_2026-12-16.json")
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
