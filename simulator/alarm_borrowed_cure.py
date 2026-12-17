"""BitChem: borrowed-liquidity cure under the leaky bucket (2026-12-16).

Previous round: exposure bucket E (dE/dt = B_inst/T0 - lam*E,
B_eff = max(B_inst, E)) caps rotating-wave residual at 1.78*lam/T0
(0.42/T0 at lam=0.25, 0.79/T0 at lam=0.5); pulsing does not beat it.
Declared hole: cure with borrowed liquidity -- cure and reopen zeroes
B_inst but not E; should E decay faster for a genuine cure, or does
that reopen rotation through the cure door?

Design tested: cure = top up collateral A = kappa*B (B = debt in the
suppressed band) to restore CR at the objective price, held for a
minimum dwell tau_d before withdrawal/reopening. Cartel rents the
top-up BTC at the real BTC borrow rate (reference lending protocol wrapped BTC variable borrow
0.31%/yr on 2026-12-16, utilization 1.8%; proposed floor 1.14%;
kink 2.75% at 80% utilization, 302.75% at 100%). Questions: (1) does
rent price deter cure-and-reopen? (2) if cure clears a fraction phi
of E (honest forgiveness), what dwell keeps rotation at the bucket
cap? (3) honest cost of dwell. Declared scenarios on the closed form
(Q=2142, D=1428, pi=13% reference CDP protocol anchor, B_ref=26.8, residual per lot
at full grace 1.39, collusion gain 5.63/horizon). Not forward
evidence. T0 (grace period) duration is declared, not observed:
1/7/30 days.
"""
import json, math
from pathlib import Path

Q, D, PI, GAIN, B_REF, P0 = 2142.0, 1428.0, 0.13, 5.63, 26.8, 0.40
RESID_LOT = B_REF * PI * P0          # 1.394 per lot at full grace
CAP = {0.25: 0.42, 0.5: 0.79}        # bucket caps per T0, prev round
out = {}

# 1) Rent cost of a borrowed cure vs the residual it protects.
#    A = kappa*B_ref rented for dwell tau (in T0 units); T0 in days.
#    Break-even annual borrow rate r* = RESID_LOT / (A * tau_years).
out["rent_cost"] = {}
for kappa in (0.01, 0.05, 0.10, 0.20):
    row = {}
    for t0_days in (1, 7, 30):
        for tau in (1.0, 2.3):
            a = kappa * B_REF
            yrs = tau * t0_days / 365
            row[f"T0={t0_days}d,tau={tau}T0"] = {
                "topup_A": round(a, 3),
                "rent_at_0.31pct": round(a * 0.0031 * yrs, 6),
                "rent_at_1.14pct_proposed": round(a * 0.0114 * yrs, 6),
                "rent_at_2.75pct_kink": round(a * 0.0275 * yrs, 6),
                "rent_at_302.75pct_full_util": round(a * 3.0275 * yrs, 4),
                "breakeven_rate_pct_yr": round(100 * RESID_LOT / (a * yrs), 1)}
    out["rent_cost"][f"kappa={kappa}"] = row

# Even the reference lending protocol kink at 100% utilization is a price, and the residual
# per lot is ~5.2% of band debt: rent only deters if r* is reachable.
# r* at kappa=0.10, T0=7d, tau=1: see table (~2700%/yr).

# 2) Cure-blind bucket (phi=0): cure-and-reopen changes nothing --
#    B_eff = max(B_inst, E) is still E, rate stays at the cap.
#    Cure-clearing bucket (phi>0): each cure wipes phi of E at rent
#    cost ~0, so rotation rate -> RESID_LOT / (1 + tau_d) per T0
#    (one lot per suppress+dwell cycle), independent of lam as
#    phi -> 1. Dwell needed to hold the lam cap: tau_d >= RESID/cap - 1.
out["cure_clearing"] = {}
for lam, cap in CAP.items():
    out["cure_clearing"][f"lam={lam}"] = {
        "bucket_cap_per_T0": cap,
        "rate_phi1_tau0": round(RESID_LOT, 3),
        "rate_phi1_tau0.5": round(RESID_LOT / 1.5, 3),
        "rate_phi1_tau1": round(RESID_LOT / 2, 3),
        "rate_phi1_tau2": round(RESID_LOT / 3, 3),
        "dwell_T0_to_hold_cap": round(RESID_LOT / cap - 1, 2),
        "vs_collusion_gain_at_tau0": round(RESID_LOT / GAIN, 3)}

# Partial clearing: steady E with cure every cycle (period 1+tau_d,
# B_inst=B_REF for 1 T0, cure wipes phi at cycle end). Simulate.
def clearing_rate(lam, phi, tau_d, cycles=4000):
    e, acc, t_acc = 0.0, 0.0, 0.0
    dt = 0.01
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
        e *= (1 - phi)  # cure at end of suppression
        for _ in range(steps_off):
            e += (-lam * e) * dt
            if c >= cycles // 2:
                t_acc += dt
    return acc / t_acc

out["partial_clearing_rate"] = {}
for lam in (0.25, 0.5):
    out["partial_clearing_rate"][f"lam={lam}"] = {
        f"phi={phi},tau={tau}": round(clearing_rate(lam, phi, tau), 3)
        for phi in (0.25, 0.5, 0.75, 1.0) for tau in (0.0, 1.0, 2.3)}

# 3) Honest cost of dwell: top-up A locked tau_d. Priced at the
#    stablecoin borrow ruler (reference lending protocol USDC 4.33%/yr, 2026-12-16) as the
#    value of liquidity, vs honest asymmetric bucket cost <=1.04/event
#    (prev round) that cure-clearing would forgive.
out["honest_dwell_cost"] = {}
for kappa in (0.05, 0.10, 0.20):
    row = {}
    for t0_days in (7, 30):
        for tau in (0.76, 2.3):
            a = kappa * B_REF
            row[f"T0={t0_days}d,tau={tau}T0"] = round(
                a * 0.0433 * tau * t0_days / 365, 5)
    out["honest_dwell_cost"][f"kappa={kappa}"] = row

# 4) Snapshot cure: if cure is checked only at heartbeat instants,
#    one rented top-up A can be reused sequentially across N
#    positions (staggered checks) or flash-borrowed per check;
#    capital per position -> A/N, rent -> ~0 regardless of rate.
#    Cure must be sustained-CR over the dwell at the objective
#    price, not a snapshot. Reuse table: effective A per position.
out["snapshot_reuse"] = {f"N={n}": round(0.10 * B_REF / n, 4)
                         for n in (1, 5, 10, 50)}

# 5) Encumbrance: borrowing BTC on reference lending protocol needs own collateral at
#    81% max LTV, so renting A locks A/0.81 elsewhere -- but that
#    capital is the cartel's existing BTC, costed at the same
#    near-zero BTC carry. Source of cure funds (own vs borrowed)
#    is indistinguishable on-chain: any phi>0 is purchasable.
out["encumbrance"] = {"own_collateral_per_A": round(1 / 0.81, 3),
                      "A_at_kappa0.10": round(0.10 * B_REF, 3),
                      "own_locked": round(0.10 * B_REF / 0.81, 3)}

out["anchors"] = {"Q": Q, "D": D, "pi": PI, "B_ref": B_REF, "p0": P0,
                  "residual_per_lot": round(RESID_LOT, 3),
                  "btc_borrow_apy_lending_2026-12-16": 0.0031,
                  "btc_borrow_proposed_floor": 0.0114,
                  "usdc_borrow_apy_lending": 0.0433,
                  "collusion_gain": GAIN}
state = Path(__file__).resolve().parents[1] / "state" / "simulator_state" \
    / "alarm_borrowed_cure_2026-12-16.json"
state.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
