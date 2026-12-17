"""BitChem: rotating waves vs a leaky exposure bucket (2026-12-16).

Previous round: grace shrinking in the instantaneous suppressed band
B caps the liquidation-avoidance residual at ~1.78 per event,
independent of the cartel's pseudonymous borrower share s. Declared
hole: rotating waves -- suppress lots of <=B_ref sequentially, each
with full grace, if B is instantaneous. Named attack: aggregate B
in a leaky window (exposure bucket), how much rotation survives per
grace period T0, and the honest cost of two nearby honest crashes.

Design tested: exposure E (debt units), dE/dt = B_inst/T0 - lam*E
(T0=1), grace set by B_eff = max(B_inst, E), T = T0*min(1, B_ref/B_eff),
p_rec(T) = 1-exp(-T/tau), p_rec(T0)=0.4 (declared, as before).
Throughput: one lot of B_inst debt processed per T0 of suppression
(each lot needs ~a grace period suppressed to earn the recovery
option); residual rate = throughput * pi * p_rec(B_eff).
Declared scenarios on the closed form (Q=2142, D=1428, pi=13% reference CDP protocol
anchor, B_ref=26.8 honest band, collusion gain 5.63/horizon).
Not forward evidence.
"""
import json, math
from pathlib import Path

Q, D, PI, GAIN, B_REF, P0 = 2142.0, 1428.0, 0.13, 5.63, 26.8, 0.40
TAU = -1.0 / math.log(1 - P0)
out = {}

def p_rec(b_eff):
    return 1 - math.exp(-min(1.0, B_REF / b_eff) / TAU) if b_eff > 0 else P0

# 1) No bucket: rotation restores the undefended residual. Lots of
#    B_REF each earn B_REF*pi*P0; processing share s takes s*D/B_REF
#    grace periods of sustained suppression.
out["rotation_no_bucket"] = {}
for s in (0.05, 0.10, 0.20):
    lots = s * D / B_REF
    out["rotation_no_bucket"][f"s={s}"] = {
        "lots_of_B_ref": round(lots, 2),
        "grace_periods_sustained": round(lots, 2),
        "residual_total": round(s * D * PI * P0, 2),
        "residual_per_lot": round(B_REF * PI * P0, 2)}

# 2) Bucket, sustained rotation at B_inst=B_REF: E_ss = B_REF/lam.
#    lam>=1 never shrinks grace (rotation indefinite at the cap);
#    lam<1 shrinks it. Steady residual rate and time for E to cross
#    B_REF (volume processed at full grace before the shrink bites).
out["bucket_sustained"] = {}
for lam in (0.1, 0.25, 0.5, 1.0, 2.0):
    e_ss = B_REF / lam
    rate = B_REF * PI * p_rec(max(B_REF, e_ss))  # per T0
    t_cross = (-math.log(1 - lam) / lam) if lam < 1 else None
    out["bucket_sustained"][f"lam={lam}"] = {
        "E_steady": round(e_ss, 1),
        "p_rec_steady": round(p_rec(max(B_REF, e_ss)), 3),
        "residual_rate_per_T0": round(rate, 3),
        "asymptotic_cap_1.78lam": round(PI * B_REF * lam / TAU, 3),
        "T0_until_shrink": round(t_cross, 2) if t_cross else None,
        "volume_at_full_grace": round(B_REF * t_cross, 1) if t_cross else None}

# 3) Pulsing: rotate in bursts, pause while E leaks. Simulate the
#    cartel's best duty cycle / period (B_inst=B_REF when on) over a
#    long run; residual rate = mean(B_inst)*pi*p_rec(B_eff(t)).
#    Linear bucket => mean E = mean(B_inst)/lam; the question is
#    whether burst timing beats the steady cap via p_rec nonlinearity.
def pulse_rate(lam, duty, period, steps_per=200, periods=400):
    dt = period / steps_per
    e, acc, t_acc = 0.0, 0.0, 0.0
    for k in range(periods * steps_per):
        phase = (k % steps_per) / steps_per
        b = B_REF if phase < duty else 0.0
        e += (b - lam * e) * dt
        if k >= periods * steps_per // 2:  # discard warm-up
            acc += b * PI * p_rec(max(b, e)) * dt
            t_acc += dt
    return acc / t_acc

out["pulse_best"] = {}
for lam in (0.1, 0.25, 0.5, 1.0):
    best = max((pulse_rate(lam, duty, period), duty, period)
               for duty in (0.1, 0.2, 0.3, 0.5, 0.7, 1.0)
               for period in (0.5, 1.0, 2.0, 4.0, 8.0))
    steady_at_duty_lam = B_REF * lam * PI * P0  # duty=lam, E=B_REF
    out["pulse_best"][f"lam={lam}"] = {
        "best_residual_rate_per_T0": round(best[0], 3),
        "duty": best[1], "period_T0": best[2],
        "steady_duty_eq_lam_rate": round(steady_at_duty_lam, 3)}

# 4) Honest cost, two nearby honest crashes. Honest band B_h present
#    for a delay h (heartbeat-scale), twice, separated by delta.
#    Incremental cost of the second crash vs the same crash alone:
#    B_h*pi*(p_rec(B_h) - p_rec(max(B_h, E_residual+build))).
#    E after first: (B_h/lam)(1-exp(-lam*h)); decays exp(-lam*delta).
out["honest_double_crash"] = {}
for b_h, h in ((B_REF, 0.1), (B_REF, 1.0), (71.4, 0.25), (142.8, 0.25)):
    row = {}
    for lam in (0.1, 0.25, 0.5, 1.0):
        e1 = (b_h / lam) * (1 - math.exp(-lam * h))
        costs = {}
        for delta in (0.5, 1.0, 2.0):
            e_res = e1 * math.exp(-lam * delta)
            # E during second crash peaks at its end; grace is set
            # when suppression starts, so use E at start (declared;
            # using peak would only raise cost where E>B_h).
            costs[f"delta={delta}"] = round(
                b_h * PI * (p_rec(b_h) - p_rec(max(b_h, e_res))), 3)
        row[f"lam={lam}"] = {"E_after_first": round(e1, 1), **costs}
    out["honest_double_crash"][f"B_h={b_h},h={h}"] = row

# 4b) Asymmetric honest sequence: a big sustained honest band, then
#     a small honest crash while E is still loaded. This is where
#     the bucket actually bills the honest borrower.
out["honest_asymmetric"] = {}
for b1, h, b2 in ((142.8, 0.25, B_REF), (71.4, 1.0, B_REF),
                  (142.8, 1.0, B_REF), (142.8, 2.0, B_REF)):
    row = {}
    for lam in (0.1, 0.25, 0.5, 1.0):
        e1 = (b1 / lam) * (1 - math.exp(-lam * h))
        row[f"lam={lam}"] = {"E_after_first": round(e1, 1), **{
            f"delta={d}": round(b2 * PI * (p_rec(b2) - p_rec(
                max(b2, e1 * math.exp(-lam * d)))), 3)
            for d in (0.5, 1.0, 2.0, 4.0)}}
    out["honest_asymmetric"][f"B1={b1},h={h},B2={b2}"] = row

# 5) Frontier: lam trades cartel rotation cap against honest
#    forgiveness. Rotation residual rate at best pulse vs the
#    collusion gain, and honest E half-life.
out["frontier"] = {}
for lam in (0.1, 0.25, 0.5, 1.0):
    out["frontier"][f"lam={lam}"] = {
        "E_half_life_T0": round(math.log(2) / lam, 2),
        "max_avg_throughput_at_full_grace_per_T0": round(B_REF * lam, 2),
        "pulse_residual_rate_per_T0":
            out["pulse_best"][f"lam={lam}"]["best_residual_rate_per_T0"],
        "vs_collusion_gain_5.63": round(
            out["pulse_best"][f"lam={lam}"]["best_residual_rate_per_T0"] / GAIN, 3)}

out["anchors"] = {"Q": Q, "D": D, "pi": PI, "B_ref": B_REF, "p0": P0,
                  "collusion_gain": GAIN}
state = Path(__file__).resolve().parents[1] / "state" / "simulator_state" \
    / "alarm_rotating_waves_2026-12-16.json"
state.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
