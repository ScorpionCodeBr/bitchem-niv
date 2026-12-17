"""BitChem: transferability/expiry of dwell-time credit (2026-12-16).

Previous round (08:43): disjointness window W is null vs cartel;
what screens is compensation currency -- time credit (dwell tau_d
reduction) is worth mu*LOCKED*dtau, so cartel/honest value ratio
mu_c/mu_h ~ 0.0004-0.016. Declared holes: (1) transferable credit
re-fungibilizes via secondary market (cartel sells to high-mu
honest, rho returns at market price); (2) intransferible credit
needs expiry E vs moderate-mu coverage and patient-cartel stock;
(3) spending credit shortens tau_d of the spender -- interaction
with rotation cap if spender is the patient rotator itself.

Declared scenarios, anchors Q=2142, resid/lot 1.394, cap 0.42/T0,
f(tau=0)=0.974, tau_d=2.32, LOCKED=2.68, asym 0.62-1.04/event,
h=0.5 events/T0, early share e=0.5 (0.25 early lots/T0), T0=7d,
mu_c=0.31%/yr (reference lending protocol wrapped BTC). Credit issued per event denominated at
reference mu_ref: dtau = asym/(mu_ref*LOCKED*T0_YR). Spend capacity
per early lot = tau_d units; aggregate demand 0.25*2.32=0.58 u/T0.
Not forward evidence; marco zero respected.
"""
import json
from pathlib import Path

RESID, CAP, F0, TAU_D, LOCKED = 1.394, 0.42, 0.974, 2.32, 2.68
ASYM, H, EARLY = (0.62, 1.04), 0.5, 0.25
T0_YR = 7 / 365
DEMAND = EARLY * TAU_D                      # units/T0 spendable
out = {"demand_units_per_T0": round(DEMAND, 3)}

def val(mu):                                # cash value of 1 unit
    return mu * LOCKED * T0_YR

# 1) Issuance vs spend capacity, by denomination mu_ref.
out["issuance"] = {}
for mu_ref in (0.20, 0.95, 8.16):
    for a in ASYM:
        dtau = a / val(mu_ref)
        rate = H * dtau
        out["issuance"][f"mu_ref={mu_ref},asym={a}"] = {
            "dtau_per_event": round(dtau, 1),
            "issuance_units_per_T0": round(rate, 2),
            "x_demand_capacity": round(rate / DEMAND, 1),
            "cartel_share_s_below_which_supply_binds":
                round(DEMAND / rate, 3)}

# 2) Transferable: cartel drip-sells into demand capacity at price
#    = value to marginal buyer mu_m (capped by f/tau_d per unit).
#    Revenue/T0 = min(cartel supply rate, DEMAND)*price; rho_eff =
#    revenue / (asym rate H*asym). s=0.5, mu_ref=0.95 issuance.
out["transferable"] = {}
for mu_m in (0.20, 0.95, 2.0, 8.16):
    price = min(val(mu_m), F0 / TAU_D)
    for a in ASYM:
        supply = 0.5 * H * (a / val(0.95))
        rev = min(supply, DEMAND) * price
        out["transferable"][f"mu_marginal={mu_m},asym={a}"] = {
            "price_per_unit": round(price, 4),
            "cartel_supply_units_per_T0": round(supply, 2),
            "revenue_per_T0": round(rev, 3),
            "rho_eff": round(rev / (H * a), 3)}
# Expiry E under transferability: fresh supply each event already
# exceeds demand for s above threshold in (1), so expiry cannot cut
# the sales rate; it only destroys honest stock. Record threshold.
out["expiry_transferable_note"] = (
    "sales rate = DEMAND whenever s*issuance >= DEMAND; expiry "
    "binds only below s thresholds in issuance block")

# 3) Intransferible + expiry E (T0): honest actor faces an
#    early-exit decision every K T0, spends <=tau_d each; coverage
#    of asym = min(1, (E/K)*tau_d / dtau_needed(mu_h)).
out["intransferible_coverage"] = {}
for mu_h in (0.20, 0.95, 8.16):
    for a in ASYM:
        need = a / val(mu_h)
        out["intransferible_coverage"][f"mu_h={mu_h},asym={a}"] = {
            "dtau_needed": round(need, 1),
            **{f"E={E},K={K}": round(min(1.0, (E / K) * TAU_D / need), 2)
               for E in (4, 13, 52) for K in (4, 20)}}

# 4) Spender interaction: credit spent cuts tau_d, so rotation
#    rate (RESID-f)/(1+tau_eff) rises even though time is worth
#    ~0 to cartel in carry terms -- throughput value != carry
#    value. f=0 branch (dwell instead of fee).
out["rotation_vs_credit_spent"] = {
    f"credit={c}": round(RESID / (1 + max(TAU_D - c, 0.0)), 3)
    for c in (0.0, 0.58, 1.16, 1.74, 2.32)}
out["rotation_cap"] = CAP
# Bucket fix: charge exposure E as if full tau_d had elapsed
# (credit buys exit, not exposure relief); then rate stays capped
# while honest early exit is still compensated in time.

out["verdict"] = (
    "Transferable time credit re-fungibilizes up to demand "
    "capacity: rho_eff 0.05-0.09 if marginal buyer mu=0.95/yr, "
    "0.47-0.78 if mu=8.16/yr demand exists at 0.58 u/T0; expiry "
    "cannot help while fresh cartel supply exceeds demand "
    "(s>~0.07 at mu_ref=0.95). Intransferible credit keeps "
    "rho~0 but moderate-mu (0.95) coverage needs E/K large: "
    "full cover only at E=52,K=4; mu=0.20 never fully covered. "
    "Spending credit as tau_d cut breaks rotation cap by "
    "throughput (1.39/T0 at full spend vs cap 0.42) regardless "
    "of cartel carry value -- credit must not relieve bucket "
    "exposure E. Surviving design: intransferible, long/no "
    "expiry, spendable against dwell only with E charged at "
    "full tau_d; residual: mu distribution of real demand "
    "unobservable, moderate-mu coverage partial by construction.")

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state" /
         "simulator_state" / "alarm_time_credit_transfer_2026-12-16.json")
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
