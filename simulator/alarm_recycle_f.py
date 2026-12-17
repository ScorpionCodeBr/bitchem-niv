"""BitChem: recycling the early-exit burn f to the reserve (2026-12-16).

Previous round (07:43): rotation cap lambda=0.25 (0.42/T0) is held by
dwell tau_d>=2.32 T0 with f=0, or by a per-cycle forfeit f on the
frontier f(tau)=1.394-0.42*(1+tau); dwell beats burn unless the shadow
price mu of locked crash liquidity exceeds mu* ~95-816%/yr. Declared
hole: if f is not burned but paid to a reserve that compensates the
honest asymmetric cost (<=1.04/event, 0.62-1.04 from 06:43), does
forgiveness self-finance, and does recycling reopen incentives
(provoke triggers to harvest f, claim rebates pseudonymously)?

Key selection effect tested: who pays f is endogenous. The cartel's
liquidity is rented BTC (reference lending protocol wrapped BTC 0.31%/yr, 2026-12-16), far below
mu*, so the cartel always chooses dwell and pays f=0. Only an honest
borrower whose crash mu exceeds mu* pays f. Reserve inflow is thus
honest->honest insurance, not cartel->honest compensation, exactly
when deterrence works. Self-financing arithmetic, rebate dilution
(net f = f*(1-rho) if payers reclaim share rho, gross-up needed),
pseudonymous claim share s by the cartel, and harvest bound for
manufactured compensation events are computed on declared scenarios.
Anchors: Q=2142, D=1428, B_ref=26.8, residual/lot 1.394, cap 0.42,
bond 2.32, honest asym 0.62-1.04. Not forward evidence.
"""
import json
from pathlib import Path

RESID, CAP, BOND, B_REF = 1.394, 0.42, 2.32, 26.8
ASYM = (0.62, 1.04)          # honest asymmetric cost per event (06:43)
MU_CARTEL = 0.0031           # reference lending protocol wrapped BTC borrow 2026-12-16
MU_STAR = (0.95, 8.16)       # break-even range from 07:43
out = {}

def f_of(tau):
    return max(0.0, RESID - CAP * (1 + tau))

# 1) Who pays f: choice between dwell (lock cost mu*locked*tau_years)
#    and early exit (pay f). locked merged kappa=10% -> 2.68, T0=7d.
locked, tau_full = 2.68, 2.32
yrs = tau_full * 7 / 365
out["who_pays_f"] = {
    f"mu={mu}": {"dwell_lock_cost": round(mu * locked * yrs, 4),
                 "f_at_tau0": round(f_of(0), 3),
                 "chooses": "dwell (f=0)" if mu * locked * yrs < f_of(0)
                            else "early exit (pays f)"}
    for mu in (MU_CARTEL, 0.0471, 0.50, 2.0, 8.16, 20.0)}
out["mu_star_range_pct_yr"] = [100 * MU_STAR[0], 100 * MU_STAR[1]]

# 2) Self-financing if (counterfactually) every cycle paid f at tau:
#    inflow per T0 = f/(1+tau); honest asym events h per T0 declared.
out["self_financing"] = {}
for tau in (0.0, 0.5, 1.0, 1.5, 2.0, 2.32):
    inflow = f_of(tau) / (1 + tau)
    out["self_financing"][f"tau={tau}"] = {
        "f": round(f_of(tau), 3), "inflow_per_T0": round(inflow, 3),
        "max_honest_events_per_T0_covered": {
            f"asym={a}": round(inflow / a, 3) for a in ASYM}}
# But with endogenous choice, cartel inflow is zero; inflow only from
# honest early-exiters: share e of honest events exit early paying f.
out["endogenous_inflow"] = {
    f"honest_events_h={h},early_share_e={e}": round(h * e * f_of(0), 3)
    for h in (0.1, 0.5, 1.0) for e in (0.1, 0.5)}
out["endogenous_note"] = ("cartel inflow = 0 (mu_cartel 0.31%/yr << mu*); "
                          "reserve is honest-funded insurance")

# 3) Rebate dilution: if compensation returns share rho of f to the
#    payer pool (or cartel claims share s pseudonymously), net deterrent
#    is f*(1-rho); gross f must rise by 1/(1-rho) to hold the cap, and
#    at rho->1 no finite f works. Rotation rate if gross f unchanged.
out["rebate_dilution"] = {
    f"rho={rho}": {"gross_f_needed_tau0": round(f_of(0) / (1 - rho), 3),
                   "gross_f_pct_of_B": round(100 * f_of(0) / (1 - rho) / B_REF, 2),
                   "rotation_rate_if_ungrossed": round((RESID - f_of(0) * (1 - rho)), 3),
                   "cap": CAP}
    for rho in (0.0, 0.25, 0.5, 0.75, 0.9)}

# 4) Harvest bound: compensation per event capped at asym<=1.04.
#    Manufacturing a claim requires a band position; cartel share s of
#    band collects s*comp while avoiding the cost by rented cure (~0).
#    But claim requires posting bond 2.32 (lost if no cure) and a real
#    crash sequence (cannot manufacture BTC crash; faking d is the
#    suppression itself, already capped at 0.42/T0). Net harvest/event
#    vs bond at risk and vs suppression cap.
out["harvest_bound"] = {
    f"cartel_band_share_s={s}": {
        "harvest_per_event": round(s * ASYM[1], 3),
        "bond_at_risk": BOND,
        "harvest_vs_bond": round(s * ASYM[1] / BOND, 3)}
    for s in (0.05, 0.10, 0.25, 0.50)}
out["harvest_condition"] = ("comp <= verified cost borne (bond posted + "
                            "cure) makes harvest <= 0; comp on nominal "
                            "asym without cost proof pays s*1.04/event")

# 5) Reserve adequacy: inflow (endogenous, h=0.5,e=0.5) vs outflow
#    h*asym; deficit per T0 and demurrage delta on Q=2142 to cover it
#    (ruler from operator-revenue round: delta 0.038-0.179%/horizon).
h, e = 0.5, 0.5
inflow = h * e * f_of(0)
out["reserve_adequacy"] = {
    f"asym={a}": {"inflow_per_T0": round(inflow, 3),
                  "outflow_per_T0": round(h * a, 3),
                  "coverage_pct": round(100 * inflow / (h * a), 1),
                  "deficit_per_T0": round(h * a - inflow, 3),
                  "delta_on_Q_pct_per_T0_to_cover": round(100 * (h * a - inflow) / 2142, 4)}
    for a in ASYM}

out["anchors"] = {"residual_per_lot": RESID, "cap_lambda025": CAP,
                  "bond": BOND, "B_ref": B_REF, "asym_range": ASYM,
                  "mu_cartel_wrapped_btc_lending": MU_CARTEL}
state = Path(__file__).resolve().parents[1] / "state" / "simulator_state" \
    / "alarm_recycle_f_2026-12-16.json"
state.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
