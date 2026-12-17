"""BitChem: lot-binding + issuance cap/expiry (2026-12-16).

Previous round (10:13): rented stake breaks carry screening; defence
must move to what rental cannot transfer. Named attack: bind credit
spend to the contemporaneous lot/position that generated it (buyer
without that lot cannot spend), plus aggregate issuance cap + expiry
as accepted-leakage bound.

Anchors unchanged: resid/lot 1.394, rotation cap 0.42/T0, f=0.974,
tau_d=2.32, LOCKED=2.68, asym 0.62-1.04/event, h=0.5/T0, spend
demand 0.58 units/T0, price cap 0.42/unit, T0=7d, issuance at
mu_ref=0.95 is 11-18x spend demand (09:13), funding ruler
+0.004..0.0076%/8h (longs pay shorts), rent ruler 4.71%/yr.
Option (a) decided by the project owner. Declared scenarios; not evidence.

Key structural fact: identity sale is key sale. Protocol sees the
same key, same lot, unbroken continuity -- lot-binding to lot ID
cannot distinguish seller from buyer. Binding only bites through
what the buyer must DO after buying: keep the lot open (carry,
hedgeable/rentable) or continue operating it (continuation value,
discounted at buyer's mu).
"""
import json
from pathlib import Path

RESID, CAP, F0, TAU_D, LOCKED = 1.394, 0.42, 0.974, 2.32, 2.68
ASYM, H = (0.62, 1.04), 0.5
T0_YR = 7 / 365
DEMAND = 0.25 * TAU_D              # 0.58 units/T0
PRICE_CAP = F0 / TAU_D             # 0.42/unit
ISSUANCE = (11 * DEMAND, 18 * DEMAND)   # units/T0 at mu_ref=0.95

out = {"demand": round(DEMAND, 3), "price_cap": round(PRICE_CAP, 3),
       "issuance_units_per_T0": [round(x, 2) for x in ISSUANCE]}

def rho_value(value_per_T0):
    return [round(value_per_T0 / (H * a), 3) for a in ASYM]

# 1) Lot-bound bankable credit + key sale: buyer inherits lot, must
# keep it open tau_post to spend. Extra cost vs frictionless:
# carry on lot equity E_eq for tau_post, but hedgeable (short perp
# RECEIVES funding ~4.4-8.3%/yr) and capital rentable at 4.71%/yr.
# Net unit price = PRICE_CAP - cost_per_identity/DEMAND... per unit
# of stock turned over: identity stock ceiling 2*tau_d units (09:43),
# flow DEMAND/T0. Cost amortised over units actually sold per T0.
out["lot_bound_key_sale"] = {}
for e_eq in (0.27, 1.0, LOCKED):          # lot equity scenarios
    for tau_post in (TAU_D, 4 * TAU_D):
        for carry in (0.0471, 0.95, 8.16):  # rent / honest mu / buyer mu
            cost = carry * e_eq * tau_post * T0_YR
            # hedge offset: short perp on LOCKED receives funding
            hedge_gain = 0.06 * LOCKED * tau_post * T0_YR
            net_unit = PRICE_CAP - max(cost - hedge_gain, 0.0) / DEMAND
            out["lot_bound_key_sale"][f"E={e_eq},tau={tau_post:.2f},carry={carry}"] = {
                "carry_cost": round(cost, 4),
                "hedge_funding_gain": round(hedge_gain, 4),
                "net_unit_price": round(net_unit, 4),
                "rho": rho_value(DEMAND * max(net_unit, 0.0))}

# 2) Issuance cap + expiry: flow sold F <= min(cap, demand, issuance).
# rho<=0.10 needs F*PRICE_CAP <= 0.10*h*asym. Expiry E only limits
# stock = issuance*E; with standing bid, flow = min(demand, issuance)
# regardless of E while issuance*E >= demand.
out["cap_for_rho_le_0.10"] = {}
for a in ASYM:
    f_max = 0.10 * H * a / PRICE_CAP
    out["cap_for_rho_le_0.10"][f"asym={a}"] = {
        "max_flow_units_per_T0": round(f_max, 3),
        "cap_as_share_of_issuance": [round(f_max / i, 4) for i in ISSUANCE],
        "honest_spend_coverage_if_all_cap_honest": round(f_max / DEMAND, 3)}
out["expiry_stock_vs_demand"] = {
    f"E={e}": {"stock_units": [round(i * e, 2) for i in ISSUANCE],
               "flow_to_standing_bid": round(min(DEMAND, ISSUANCE[0]), 3),
               "rho_standing_bid": rho_value(DEMAND * PRICE_CAP)}
    for e in (0.05, 0.25, 1.0, 4.0)}
# Expiry short enough to starve standing bid: E < DEMAND/issuance.
out["expiry_to_starve_bid_T0"] = [round(DEMAND / i, 3) for i in ISSUANCE]
# Honest usability at that E: asym events h=0.5/T0, P(event within E)
# ~ 1-exp(-h*E) -- credit usually expires before it can be spent.
import math
out["honest_use_prob_at_starving_expiry"] = [
    round(1 - math.exp(-H * DEMAND / i), 3) for i in ISSUANCE]

# 3) Continuation rebate (what survives): compensation paid as fee
# rebate R/T0 on the SAME lot for K horizons, forfeited on lot
# closure/novation. Key buyer must keep operating the lot K horizons
# to collect; value = PV at own mu. Screening ratio PV(mu_b)/PV(mu_h).
def annuity(mu, K):
    d = mu * T0_YR
    return sum(1 / (1 + d) ** t for t in range(1, K + 1))
out["continuation_rebate_pv_ratio"] = {}
for K in (4, 13, 26, 52, 104):
    out["continuation_rebate_pv_ratio"][f"K={K}"] = {
        "pv_honest_mu095_per_R": round(annuity(0.95, K), 2),
        "pv_buyer_mu816_per_R": round(annuity(8.16, K), 2),
        "ratio_buyer_over_honest": round(annuity(8.16, K) / annuity(0.95, K), 3),
        "ratio_mu095buyer": round(annuity(0.95, K) / annuity(0.95, K), 3)}
# R sized so honest PV = asym: R = asym/annuity(0.95,K); buyer value
# then = asym*ratio; rho if buyer still buys at that value, flow =
# h events/T0 (one rebate stream per event).
out["continuation_rebate_rho_if_bought"] = {}
for K in (13, 26, 52):
    ratio = annuity(8.16, K) / annuity(0.95, K)
    out["continuation_rebate_rho_if_bought"][f"K={K}"] = {
        "R_per_T0_for_asym_coverage": [round(a / annuity(0.95, K), 4) for a in ASYM],
        "buyer_value_per_event": [round(a * ratio, 3) for a in ASYM],
        "rho": [round(ratio, 3)] * 2}
# Cost: honest exiter (share phi_exit of victims) gets ~0 -- rebate
# compensates continuers, not exiters. Coverage = 1-phi_exit.
out["continuation_coverage_vs_exiter_share"] = {
    f"phi_exit={p}": round(1 - p, 2) for p in (0.25, 0.5, 0.75)}

out["verdict"] = (
    "Lot-binding bankable credit fails against key sale: protocol "
    "sees same key+lot, continuity unbroken; buyer inherits lot and "
    "post-spend dwell carry is hedgeable (short perp receives "
    "funding ~6%/yr on LOCKED) and capital rentable at 4.71%/yr, "
    "so net unit price stays ~0.40-0.42 and rho ~0.45-0.79 at "
    "mu_b=8.16 -- binding converts credit market into lot market "
    "without screening. Issuance cap bounds rho only by rationing: "
    "rho<=0.10 needs flow <=0.074-0.124 units/T0 = 0.7-1.9% of "
    "issuance (6.4-10.4/T0) and only 13-21% of honest spend demand "
    "0.58/T0 even if cartel gets none; price rationing lets high-mu "
    "cartel outbid honest. Expiry alone is null vs standing bid "
    "(flow=min(demand,issuance) while stock>=demand); expiry short "
    "enough to starve bid (E<0.06-0.09 T0) leaves honest use "
    "probability 3-4% per credit. What survives: continuation "
    "rebate on same lot, forfeited on closure -- buyer must operate "
    "lot K horizons, PV ratio buyer/honest 0.47 (K=13) to 0.19 "
    "(K=52, 0.30 at K=26) at mu_b=8.16 vs 0.95, so rho if bought falls to ratio "
    "itself; but it compensates continuers only, exiter share "
    "phi_exit gets ~0 (coverage 1-phi_exit), and R must be funded "
    "from same reserve. Rotation remains capped 0.42/T0 by bucket "
    "E regardless: leakage is compensation redistribution, not "
    "attack throughput. Next attack: continuation-rebate farming "
    "(wash lots kept alive / sybil continuers harvesting R, "
    "manufactured asym events) and funding R under crash-correlated "
    "issuance.")

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state" /
         "simulator_state" / "alarm_lot_binding_2026-12-16.json")
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
