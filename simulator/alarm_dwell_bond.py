"""BitChem: dwell x cure-bond interaction (2026-12-16).

Previous rounds: cure bond on the persistence trigger (06:13) zeroes
suppression EV at rate pi*p/(1-p) = 8.7% of band debt (p=0.4),
returned on cure/recovery, lost otherwise, doubling per heartbeat.
Dwell (07:13): if cure clears fraction phi of exposure E, rotation
rate is 1.39/(1+tau_d) per T0 and only dwell tau_d>=2.32 T0 holds
the lambda=0.25 bucket cap 0.42/T0, because borrowed cure rent ~0
(reference lending protocol wrapped BTC 0.31%/yr). Declared hole: both instruments charge the
same honest crash -- which (tau_d, bond) pair holds the rotation
cap at least honest cost, and can one be dropped?

Key structural point tested here: a bond refunded ON cure cannot
deter cure-and-reopen rotation (the cartel cures deterministically
with rented BTC and always recovers it; the probabilistic loss
(1-p)*bond that zeroed EV evaporates when cure is a choice). The
bond only prices rotation if part of it is burned/forfeited on
cure-or-reopen (fee f per cycle) or vests over the dwell. Frontier:
(RESID - f)/(1+tau_d) <= cap. Honest cost = f (certain, if curing)
+ shadow-liquidity cost mu * locked * time, locked = top-up A
(kappa*B) plus bond, or max(A, bond) if the top-up itself serves
as the bond (merged). Anchors: Q=2142, D=1428, pi=13%, B_ref=26.8,
residual/lot 1.39, caps 0.42 (lam=0.25) / 0.79 (lam=0.5), honest
asymmetric cost avoided by forgiveness <=1.04/event, reference lending protocol USDC
borrow 4.71%/yr and wrapped BTC borrow 0.31%/yr on 2026-12-16 as calm
liquidity rulers; mu (crash shadow price of locked liquidity) is
declared, not observed: 4.71%/50%/200%/yr scenarios. T0 declared
7/30 days. Not forward evidence.
"""
import json, math
from pathlib import Path

Q, D, PI, GAIN, B_REF, P0 = 2142.0, 1428.0, 0.13, 5.63, 26.8, 0.40
RESID = B_REF * PI * P0                    # 1.394 per lot
CAP = {0.25: 0.42, 0.5: 0.79}
BOND_RATE = PI * P0 / (1 - P0)             # 8.67% of B
BOND = BOND_RATE * B_REF                   # 2.32
HONEST_ASYM = 1.04                         # max avoided by forgiveness
out = {}

# 1) Refundable bond vs deterministic cure: EV of suppression if the
#    cartel chooses cure (bond returned w.p. 1, rent ~0) vs no cure.
out["bond_ev"] = {
    "bond_rate_pct_of_B": round(100 * BOND_RATE, 2),
    "bond_amount": round(BOND, 3),
    "ev_no_cure": round(RESID - (1 - P0) * BOND, 4),       # ~0 by design
    "ev_deterministic_cure": round(RESID, 3),              # bond back, rent~0
    "rotation_rate_refundable_bond_tau0": round(RESID, 3), # per T0, cap 0.42
}

# 2) Frontier f(tau): burn/forfeit per cure cycle needed to hold cap.
out["frontier_burn_f"] = {}
for lam, cap in CAP.items():
    out["frontier_burn_f"][f"lam={lam}"] = {
        f"tau={tau}": {"f": round(max(0.0, RESID - cap * (1 + tau)), 3),
                       "f_pct_of_B": round(100 * max(0.0, RESID - cap * (1 + tau)) / B_REF, 2),
                       "f_vs_honest_asym_avoided": round(max(0.0, RESID - cap * (1 + tau)) / HONEST_ASYM, 3)}
        for tau in (0.0, 0.5, 1.0, 1.5, 2.0, 2.32)}

# 3) Partial clearing phi: gross rotation rate (simulated, as 07:13),
#    then f needed at each tau to reach cap 0.42.
def clearing_rate(lam, phi, tau_d, cycles=4000):
    e, acc, t_acc, dt = 0.0, 0.0, 0.0, 0.01
    steps_on, steps_off = int(1 / dt), int(tau_d / dt)
    tau_rec = -1.0 / math.log(1 - P0)
    def p_rec(b_eff):
        return 1 - math.exp(-min(1.0, B_REF / b_eff) / tau_rec) if b_eff > 0 else P0
    for c in range(cycles):
        for _ in range(steps_on):
            e += (B_REF - lam * e) * dt
            if c >= cycles // 2:
                acc += B_REF * PI * p_rec(max(B_REF, e)) * dt
                t_acc += dt
        e *= (1 - phi)
        for _ in range(steps_off):
            e += (-lam * e) * dt
            if c >= cycles // 2:
                t_acc += dt
    return acc / t_acc

out["partial_phi"] = {}
for phi in (0.25, 0.5, 1.0):
    row = {}
    for tau in (0.0, 1.0, 2.32):
        gross = clearing_rate(0.25, phi, tau)
        row[f"tau={tau}"] = {"gross_rate": round(gross, 3),
                             "f_needed": round(max(0.0, (gross - 0.42) * (1 + tau)), 3)}
    out["partial_phi"][f"phi={phi}"] = row

# 4) Honest cost along the frontier: f + mu*locked*tau_years.
#    Locked separate = A + BOND; merged = max(A, BOND) (top-up is bond).
out["honest_cost"] = {}
for kappa in (0.05, 0.10, 0.20):
    a = kappa * B_REF
    for t0 in (7, 30):
        row = {}
        for tau in (0.0, 1.0, 2.32):
            f = max(0.0, RESID - 0.42 * (1 + tau))
            yrs = tau * t0 / 365
            row[f"tau={tau}"] = {
                "f": round(f, 3),
                "locked_separate": round(a + BOND, 2),
                "locked_merged": round(max(a, BOND), 2),
                "cost_mu4.71pct_merged": round(f + 0.0471 * max(a, BOND) * yrs, 4),
                "cost_mu50pct_merged": round(f + 0.50 * max(a, BOND) * yrs, 4),
                "cost_mu200pct_merged": round(f + 2.0 * max(a, BOND) * yrs, 4),
                "cost_mu50pct_separate": round(f + 0.50 * (a + BOND) * yrs, 4)}
        out["honest_cost"][f"kappa={kappa},T0={t0}d"] = row

# 5) Break-even shadow price mu*: dwell (tau=2.32, f=0) vs burn-only
#    (tau=0, f=0.97). mu* = f_saved / (locked * tau_years).
out["breakeven_mu_pct_yr"] = {}
for kappa in (0.05, 0.10, 0.20):
    a = kappa * B_REF
    for t0 in (7, 30):
        yrs = 2.32 * t0 / 365
        f_saved = RESID - 0.42
        out["breakeven_mu_pct_yr"][f"kappa={kappa},T0={t0}d"] = {
            "merged": round(100 * f_saved / (max(a, BOND) * yrs)),
            "separate": round(100 * f_saved / ((a + BOND) * yrs))}

# 6) Who actually pays both: bond posts only on (false) trigger,
#    q_cond=0.02-0.10 for honest; dwell binds only if honest cures
#    for forgiveness. Expected honest lock cost per crash event at
#    mu=50%, kappa=0.10, T0=7d, tau=2.32, merged vs separate; and
#    bond escalation must freeze at cure or it doubles per heartbeat
#    through the dwell (heartbeats per T0 declared: 4).
mu, yrs = 0.50, 2.32 * 7 / 365
out["expected_honest"] = {
    f"q={q}": {"bond_lock_expected_merged": round(q * mu * max(0.10 * B_REF, BOND) * yrs, 4),
               "bond_lock_expected_separate": round(q * mu * (0.10 * B_REF + BOND) * yrs, 4)}
    for q in (0.02, 0.05, 0.10)}
out["escalation_if_not_frozen"] = {
    f"heartbeats_in_dwell={h}": round(BOND * 2 ** h, 1) for h in (4, 9, 18)}

# 7) Cartel capital throughput: capital locked per lot through the
#    cycle (1+tau) T0; rotation profit per unit capital per T0.
out["cartel_capital"] = {}
for tau in (0.0, 2.32):
    locked = max(0.10 * B_REF, BOND)
    out["cartel_capital"][f"tau={tau}"] = {
        "locked_per_lot": round(locked, 2),
        "net_rate_per_T0": round(min(RESID / (1 + tau), 0.42) if tau else RESID - (RESID - 0.42), 3),
        "profit_per_locked_capital_per_T0": round(0.42 / locked, 3)}

out["anchors"] = {"Q": Q, "D": D, "pi": PI, "B_ref": B_REF, "p0": P0,
                  "residual_per_lot": round(RESID, 3),
                  "bond": round(BOND, 3), "collusion_gain": GAIN,
                  "usdc_borrow_lending_2026-12-16": 0.0471,
                  "wrapped_btc_borrow_lending_2026-12-16": 0.0031}
state = Path(__file__).resolve().parents[1] / "state" / "simulator_state" \
    / "alarm_dwell_bond_2026-12-16.json"
state.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
