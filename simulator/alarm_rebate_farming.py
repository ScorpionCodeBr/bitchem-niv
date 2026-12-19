"""BitChem: farming the continuation rebate (2026-12-16).

Previous round (10:43): what survived rental/hedge/key-sale was a
continuation rebate R/T0 for K horizons on the lot that suffered the
asym cost, forfeited on closure (PV at mu_h=0.95 sized = asym
0.62-1.04; buyer at mu=8.16 values it at ratio 0.47/0.30/0.19 for
K=13/26/52). Named attack: farm it -- wash lots kept alive, sybil
continuers, manufactured asym events -- and fund R when issuance is
crash-correlated. Option (a) decided by the project owner. Declared scenarios,
anchors unchanged (resid 1.394, rotation cap 0.42/T0, f=0.974,
tau_d=2.32, LOCKED=2.68, h=0.5 events/T0, rent 4.71%/yr, T0=7d).
Not evidence; marco zero respected.

Core asymmetry: asym is a SUBJECTIVE cost (mu_h x locked x time).
Rebate sized to mu_h=0.95 is cash. A farmer whose true mu is the
rental rate 0.0471 bears ~5% of asym, discounts the rebate stream
at ~0, and collects nominal R*K = 1.13-1.56x asym. Compensating a
subjective cost in cash, at the honest mu, pays low-mu farmers to
manufacture eligibility. Only objective cash costs (f actually
paid, penalties actually paid) are farm-proof caps, because the
farmer must pay them to collect at most the same.
"""
import json
from pathlib import Path

ASYM, H, F0, LOCKED = (0.62, 1.04), 0.5, 0.974, 2.68
MU_H, RENT = 0.95, 0.0471
T0_YR = 7 / 365

def annuity(mu, K):
    d = mu * T0_YR
    return sum(1 / (1 + d) ** t for t in range(1, K + 1))

out = {}

# 1) Manufactured eligibility / band-sitting farmer at rental mu.
# Bears asym*(RENT/MU_H) (same locked x time, cheaper capital),
# collects PV at RENT of stream sized PV_honest = asym.
out["farmer_rental_mu"] = {}
for K in (13, 26, 52):
    R = [a / annuity(MU_H, K) for a in ASYM]
    pv_farmer = [r * annuity(RENT, K) for r in R]
    cost_farmer = [a * RENT / MU_H for a in ASYM]
    out["farmer_rental_mu"][f"K={K}"] = {
        "R_per_T0": [round(r, 4) for r in R],
        "nominal_RxK_over_asym": round(K / annuity(MU_H, K), 3),
        "pv_collected_over_asym": round(annuity(RENT, K) / annuity(MU_H, K), 3),
        "cost_borne_over_asym": round(RENT / MU_H, 3),
        "net_profit_per_event": [round(p - c, 3) for p, c in zip(pv_farmer, cost_farmer, strict=True)],
        "net_over_asym": round(annuity(RENT, K) / annuity(MU_H, K) - RENT / MU_H, 3)}

# 2) Splitting: R fixed per lot -> n sybil lots each collect R.
# R pro-rata to lot debt -> farmer adds wash debt W to capture share
# W/(W+E_h) of a capped pool; carry on equity fraction eq of W at
# rent for K horizons (must continue), hedge funding ignored (it
# only helps the farmer). Break-even share vs pool PV = asym.
out["splitting_and_wash_debt"] = {
    "fixed_R_per_lot": "unbounded: n lots -> n*R, cost ~n*epsilon lot",
    "prorata_pool_capture": {}}
for E_h in (LOCKED, 10.0, 38.0):
    for share in (0.25, 0.5, 0.75):
        W = share / (1 - share) * E_h
        for eq in (0.27, 1.0):
            carry = RENT * eq * W * 26 * T0_YR  # K=26 continuation
            gain = [share * a * annuity(RENT, 26) / annuity(MU_H, 26) for a in ASYM]
            out["splitting_and_wash_debt"]["prorata_pool_capture"][
                f"E_h={E_h},share={share},eq={eq}"] = {
                "wash_debt_W": round(W, 2), "carry_K26": round(carry, 4),
                "gain_per_event": [round(g, 3) for g in gain],
                "profitable": bool(gain[0] > carry)}

# 3) Stacking / deliberate band-sitting: repeated events on same lot.
# Uncapped stacking harvest per T0 = h * PV_farmer(asym). Capped at
# one stream: harvest = R/T0. Compare rented carry on LOCKED/T0.
carry_locked_t0 = RENT * LOCKED * T0_YR
out["band_sitting"] = {"rented_carry_LOCKED_per_T0": round(carry_locked_t0, 4),
                       "honest_mu_carry_LOCKED_per_T0": round(MU_H * LOCKED * T0_YR, 4)}
for K in (13, 26, 52):
    R = [a / annuity(MU_H, K) for a in ASYM]
    out["band_sitting"][f"K={K}"] = {
        "R_per_T0": [round(r, 4) for r in R],
        "R_over_rented_carry": [round(r / carry_locked_t0, 1) for r in R],
        "uncapped_stacking_harvest_per_T0": [
            round(H * a * annuity(RENT, K) / annuity(MU_H, K), 3) for a in ASYM]}

# 4) Fee-rebate cap (rebate <= fees actually paid on lot that T0):
# fee rate on LOCKED needed to absorb R; demurrage ruler delta
# 0.038-0.179%/horizon on Q (01:13) applied to lot gives far less.
out["fee_cap"] = {}
for K in (13, 26, 52):
    R = [a / annuity(MU_H, K) for a in ASYM]
    out["fee_cap"][f"K={K}"] = {
        "fee_rate_on_LOCKED_per_T0_needed": [round(r / LOCKED, 4) for r in R],
        "annualised": [round(r / LOCKED / T0_YR, 3) for r in R],
        "coverage_at_delta_0.1pct_per_T0": [round(0.001 * LOCKED / r, 3) for r in R]}

# 5) Crash-correlated funding. Steady outflow/T0 = h*K*R (streams
# overlap). Funded by f inflow h_f*F0 if cartel rotation is what
# pays f; honest crash: asym events multiply, f inflow does not.
out["funding"] = {}
for K in (13, 26, 52):
    R = [a / annuity(MU_H, K) for a in ASYM]
    outflow = [H * K * r for r in R]
    out["funding"][f"K={K}"] = {
        "steady_outflow_per_T0": [round(o, 3) for o in outflow],
        "f_inflow_base_hF": round(H * F0, 3),
        "outflow_over_f_inflow": [round(o / (H * F0), 2) for o in outflow],
        "honest_crash_x4_events_f_x0.5_ratio": [
            round(4 * o / (0.5 * H * F0), 2) for o in outflow],
        "liability_stock_created_per_crash_T0_x4": [
            round(4 * H * K * r, 2) for r in R]}
# Pay-as-you-go variant: rebate pool per window = f actually
# collected; coverage of asym in honest crash falls pro-rata.
out["paygo_coverage_honest_crash"] = {
    f"events_x{m}_f_x{g}": round(min(1.0, g / m), 3)
    for m in (2, 4) for g in (0.5, 1.0)}

out["verdict"] = (
    "Continuation rebate is farmable in proportion to how subjective "
    "the compensated cost is: sized at mu_h=0.95, a rental-mu farmer "
    "bears 5.0% of asym and collects PV 1.13-1.52x asym (K=13..52), "
    "net +1.08..1.47x asym per manufactured/band-sat event. Fixed R "
    "per lot is unbounded under splitting; pro-rata pool cap bounds "
    "the total but wash debt at rented carry captures share "
    "profitably at equity fraction 0.27 in 8 of 9 cells (only "
    "E_h=38/share=0.75 fails: carry 0.72 vs gain 0.58-0.97); "
    "full-equity wash fails from E_h=10/share=0.75 up -- leverage "
    "plus rented carry is the farming engine, scale the brake. "
    "Band-sitting pays R=7.7-37x rented carry on LOCKED even capped "
    "at one stream, so the liquidation band becomes a subsidised "
    "position clustering lots at the threshold. Fee-cap (rebate <= "
    "fees paid) is farm-proof but covers only 3-14% of R at delta "
    "0.1%/T0 -- absorbing R needs 36-177%/yr fee on LOCKED. Funding: "
    "steady outflow 0.35-0.81/T0 vs f inflow 0.49/T0 base (ratio "
    "0.72-1.66); honest crash (events x4, f x0.5) ratio 5.8-13.3, "
    "liability stock 1.4-3.2 created per crash T0 -- obligations "
    "are long (K) and crash-born, income is procyclical. What "
    "survives: rebate capped at OBJECTIVE cash cost actually paid "
    "on that lot (f/penalty, verifiable, farmer pays to collect), "
    "one stream per lot, pro-rata pool funded pay-as-you-go from f "
    "collected in-window (solvent by construction; honest-crash "
    "coverage falls to 12.5-50% -- procyclical honesty). Subjective "
    "mu-asym itself stays uncompensated, as before: it is the price "
    "of the band, not a reimbursable. Rotation still capped "
    "0.42/T0 by bucket E. Next attack: objective-cost cap gaming "
    "(wash f: pay f to self via operator/cartel fee recycling, "
    "penalty manufacture with hedged liquidation) and whether "
    "paygo procyclicality breaks the honest-continuation incentive "
    "exactly when continuation matters (crash exit cascade).")

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state" /
         "simulator_state" / "alarm_rebate_farming_2026-12-16.json")
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
