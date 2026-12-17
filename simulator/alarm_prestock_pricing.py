"""BitChem: pricing the cartel's pre-positioned borrower stock (2026-12-16).

Previous round: cure-or-burn on persistence-without-fall caps the
liquidation-avoidance residual at the grace-recovery option,
s*D*pi*p_rec, but the cartel's borrower share s is pseudonymous and
unbounded (s=10% already beats the collusion gain per event).
Named attack: price the stock -- pi growing in size/age, dynamic
CR_liq, grace shrinking in the suppressed band. Declared scenarios
on the closed form (M=21, Q=38*P=2142, D=Q/1.5=1428, pi0=13% reference CDP protocol
anchor, collusion gain 5.63/horizon, honest band ref 26.8 from the
05:43 round). Not forward evidence.
"""
import json, math
from pathlib import Path

Q, D, PI0, GAIN, B_REF = 2142.0, 1428.0, 0.13, 5.63, 26.8
SHARES = (0.05, 0.10, 0.20)
P0 = 0.40  # baseline grace-recovery probability (declared, mid 0.3-0.5)

out = {}

# 1) pi growing in position size: two failures.
# (a) Per-position convex pi is split away pseudonymously: pi(x)=pi0+kappa*x/D,
#     split into n pieces -> surcharge falls as 1/n.
kappa = 1.0
out["pi_split"] = {f"s={s}": {f"n={n}": round(PI0 + kappa * s / n, 4)
                              for n in (1, 10, 100)} for s in SHARES}
# (b) Aggregate pi(B) raises the prize: residual is proportional to pi,
#     so pricing via penalty pays the suppressor more, not less.
out["pi_aggregate_prize"] = {}
for s in SHARES:
    B = s * D
    pi_agg = PI0 + kappa * B / D
    out["pi_aggregate_prize"][f"s={s}"] = {
        "B": round(B, 1), "pi_agg": round(pi_agg, 4),
        "residual_base": round(s * D * PI0 * P0, 2),
        "residual_pi_agg": round(s * D * pi_agg * P0, 2)}

# 2) Grace shrinking in aggregate suppressed band: T = T0*min(1, B_REF/B).
#    p_rec(T) = 1-exp(-T/tau), calibrated p_rec(T0)=P0 (declared).
tau = -1.0 / math.log(1 - P0)  # in units of T0
out["grace_shrink"] = {}
for s in SHARES:
    B = s * D
    t_ratio = min(1.0, B_REF / B)
    p = 1 - math.exp(-t_ratio / tau)
    out["grace_shrink"][f"s={s}"] = {
        "B": round(B, 1), "T_over_T0": round(t_ratio, 3),
        "p_rec": round(p, 3),
        "residual": round(s * D * PI0 * p, 2),
        "residual_no_shrink": round(s * D * PI0 * P0, 2)}
# Honest cost: a purely honest crash with the same aggregate band loses
# the same recovery option on B_REF of honest suppressed debt.
out["grace_honest_cost"] = {}
for s in SHARES:
    B = s * D
    p = 1 - math.exp(-min(1.0, B_REF / B) / tau)
    out["grace_honest_cost"][f"B={round(B)}"] = round(B_REF * PI0 * (P0 - p), 2)

# 3) Cure bond on the trigger state, not on size: when persistence-without-
#    fall triggers, suppressed positions post a bond (pro-rata to debt,
#    rate rising in aggregate B/D so splitting does not help), refunded on
#    cure/recovery, forfeited to reserve otherwise. Net cartel EV zero when
#    (1-p)*bond = s*D*pi*p  ->  bond/debt = pi*p/(1-p), independent of s.
out["cure_bond"] = {}
for p in (0.3, 0.4, 0.5):
    rate = PI0 * p / (1 - p)
    out["cure_bond"][f"p={p}"] = {
        "bond_rate_on_debt": round(rate, 4),
        **{f"bond_s={s}": round(s * D * rate, 2) for s in SHARES}}
# Honest cost of the bond: honest positions only post it if falsely
# triggered; q_cond=0.02-0.10 (05:43 round) on B_REF honest debt, and
# forfeit only if they also fail to cure (declared 1-p=0.6).
rate_mid = PI0 * P0 / (1 - P0)
out["cure_bond_honest_expected_forfeit"] = {
    f"q={q}": round(q * B_REF * rate_mid * (1 - P0), 3) for q in (0.02, 0.10)}
# Age escalation: bond rate doubles per heartbeat of continued persistence
# beyond the reach window; cartel must cure fast or post exponentially.
out["bond_age_escalation_rate"] = {
    f"heartbeats={h}": round(rate_mid * 2 ** h, 4) for h in range(5)}

# 4) Dynamic CR_liq: raising the threshold by dCR when B is large liquidates
#    honest debt in the dCR band (uniform CR density over width 0.8, 05:43)
#    and does not shrink the cartel share s.
out["dynamic_cr_honest_cost"] = {}
for dcr in (0.02, 0.05, 0.10):
    honest_debt_hit = D * dcr / 0.8
    out["dynamic_cr_honest_cost"][f"dCR={dcr}"] = {
        "honest_debt_liquidated": round(honest_debt_hit, 1),
        "honest_penalty": round(honest_debt_hit * PI0, 2)}

out["anchors"] = {"Q": Q, "D": D, "pi0": PI0, "collusion_gain": GAIN,
                  "B_ref_honest": B_REF, "p0": P0}
state = Path(__file__).resolve().parents[1] / "state" / "simulator_state" \
    / "alarm_prestock_pricing_2026-12-16.json"
state.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
