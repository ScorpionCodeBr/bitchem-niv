"""BitChem: payer/receiver disjointness window under pseudonyms (2026-12-16).

Previous round (08:13): recycling f to the reserve is honest->honest
insurance (cartel pays f=0 by dwelling, rented BTC 0.31%/yr << mu*);
cash compensation reclaimable by the payer at share rho dilutes the
deterrent (rho=0.25 lifts rotation 0.42 -> 0.66/T0 if ungrossed).
Declared hole: disjoint payer/receiver sets per cycle, but the same
actor alternates roles across cycles under distinct pseudonyms -- how
many cycles of separation W keep effective rho below what grossing f
tolerates?

Tested here on declared scenarios (anchors Q=2142, B_ref=26.8,
resid/lot 1.394, cap 0.42/T0, f(tau=0)=0.974, bond 2.32, locked
merged 2.68, asym 0.62-1.04, T0=7d, mu_cartel=0.31%/yr reference lending protocol wrapped BTC):
1) Pipeline: W-cycle separation forces W+1 identities to sustain one
   rotation cycle per T0; capital locked and its carry at mu_cartel
   vs the extra rotation profit Delta(rho) the reclaim buys.
2) Receiver aging A (position must pre-date the event by A cycles):
   pre-positioning carry vs harvest s*asym; break-even A.
3) Identity cost c_id per cycle that would break even vs Delta.
4) Compensation currency: cash (fungible, rho=s) vs time credit
   (dwell reduction next events; value proportional to holder mu,
   so cartel value / honest value = mu_cartel/mu_h). Dwell credit
   needed to offset asym at mu_h grid; bankability/expiry caveat.
5) Honest eligibility loss from W (random overlap, N band actors).
Not forward evidence; marco zero respected.
"""
import json, math
from pathlib import Path

RESID, CAP, BOND, B_REF, LOCKED = 1.394, 0.42, 2.32, 26.8, 2.68
F0 = RESID - CAP                       # 0.974 at tau=0
ASYM = (0.62, 1.04)
MU_C = 0.0031                          # reference lending protocol wrapped BTC borrow, 2026-12-16
T0_YR = 7 / 365
out = {}

def rotation(rho):                     # early-exit rate reclaiming rho of f
    return RESID - F0 * (1 - rho)

# 1) Pipeline cost of W-cycle separation. Sustaining 1 payer cycle/T0
#    with each identity barred from receiving for W cycles needs W+1
#    identities, each with LOCKED capital posted in its active cycle;
#    worst case all W+1 capitals locked simultaneously (declared).
out["pipeline"] = {}
for rho in (0.25, 0.5):
    delta = rotation(rho) - CAP        # extra profit/T0 reclaim buys
    out["pipeline"][f"rho={rho}"] = {"delta_profit_per_T0": round(delta, 3)}
    for W in (0, 1, 2, 4, 8, 16, 52, 260):
        cap_locked = (W + 1) * LOCKED
        carry = cap_locked * MU_C * T0_YR
        out["pipeline"][f"rho={rho}"][f"W={W}"] = {
            "identities": W + 1, "capital_locked": round(cap_locked, 1),
            "carry_per_T0": round(carry, 5),
            "carry_pct_of_delta": round(100 * carry / delta, 2)}
    # W that makes carry = delta
    out["pipeline"][f"rho={rho}"]["W_breakeven_years"] = round(
        delta / (LOCKED * MU_C * T0_YR) * 7 / 365, 1)

# 2) Receiver aging: harvest identity pre-positions s*B_ref + bond for
#    A cycles, collects s*asym at the event. Break-even A.
out["receiver_aging"] = {}
for s in (0.1, 0.5):
    cap = s * B_REF + BOND
    for a in ASYM:
        harvest = s * a
        carry_per_cycle = cap * MU_C * T0_YR
        out["receiver_aging"][f"s={s},asym={a}"] = {
            "capital": round(cap, 2), "harvest": round(harvest, 3),
            "carry_per_cycle": round(carry_per_cycle, 6),
            "A_breakeven_cycles": round(harvest / carry_per_cycle),
            "A_breakeven_years": round(harvest / carry_per_cycle * 7 / 365, 1)}

# 3) Per-cycle identity cost that breaks even (identity burned after
#    one payer+receiver round trip). Relative anchors: B_ref, S'=5.59.
out["identity_cost_breakeven"] = {
    f"rho={rho}": {"c_id_per_T0": round(rotation(rho) - CAP, 3),
                   "pct_of_B_ref": round(100 * (rotation(rho) - CAP) / B_REF, 2),
                   "pct_of_stake_Sprime": round(100 * (rotation(rho) - CAP) / 5.59, 1)}
    for rho in (0.1, 0.25, 0.5)}

# 4) Time-credit compensation: credit = dwell reduction of dtau T0 on
#    LOCKED capital next event(s). Value = mu*LOCKED*dtau*T0_YR.
#    dtau needed to offset asym; cartel/honest value ratio; effective
#    rho_cartel = s * ratio. Max spendable per event = tau_d=2.32.
out["time_credit"] = {}
for mu_h in (0.20, 0.95, 2.0, 8.16):
    val_per_tau = mu_h * LOCKED * T0_YR
    out["time_credit"][f"mu_h={mu_h}/yr"] = {
        "value_per_T0_credit": round(val_per_tau, 4),
        "dtau_needed_T0": {f"asym={a}": round(a / val_per_tau, 1) for a in ASYM},
        "events_to_spend_at_tau_d_2.32": {
            f"asym={a}": round(a / val_per_tau / 2.32, 1) for a in ASYM},
        "cartel_value_ratio": round(MU_C / mu_h, 5),
        "rho_eff_s0.5": round(0.5 * MU_C / mu_h, 5)}
# Cash f-credit contrast: waiving next f is worth min(credit, F0) to
# anyone, cartel included -> rho = s undiluted.
out["cash_credit_cartel_value"] = round(min(ASYM[1], F0), 3)

# 5) Honest eligibility loss: h=0.5 events/T0, early share e=0.5 ->
#    payer events 0.25/T0 spread over N band actors; a receiver is
#    barred if it paid within W cycles: p = 1-exp(-0.25*W/N).
out["honest_eligibility_loss_pct"] = {
    f"N={N}": {f"W={W}": round(100 * (1 - math.exp(-0.25 * W / N)), 2)
               for W in (1, 4, 16, 52)}
    for N in (20, 50)}

out["verdict"] = ("W/aging cannot price the cartel out: its capital "
                  "cost ~0 makes pipeline and pre-positioning carry "
                  "orders below Delta/harvest for any sane W; window "
                  "is null both ways (honest loss also small). Cash "
                  "compensation keeps rho=s; time-credit compensation "
                  "screens by mu (rho_eff ~ s*mu_c/mu_h ~ 0) but only "
                  "fully offsets asym for high-mu honest unless credit "
                  "is bankable across many events.")

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state" /
         "simulator_state" / "alarm_disjoint_window_2026-12-16.json")
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
