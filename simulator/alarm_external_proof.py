"""BitChem alarm layer, option (a) form (project-owner decision 2026-12-15 23:10 -03):
persistent identity + stake slashable ONLY on external proof of common
control, cap k=7 of M=21, pure median. Behavioural detection has q~0
(2026-12-15 22:43), so this script does NOT assume a detector. It sizes
the stake from the measured collusion gains (2026-12-15 22:13 grid,
slow collusion p=0.125, net per member per 480j horizon) as a function
of q_ext = probability per horizon that external proof of common
control above the cap actually emerges and is upheld. q_ext is a
declared scenario variable, never a measured fact.

Two slash scopes:
  excess-only: only identities above the cap lose S  -> S >= gain/(q*(k-7))
  linked-all : every identity proven under common control loses S
               -> S >= gain/(q*k)   (collective slash of the linked group)
where gain = total net at k minus total net at the cap k=7 (-0.74).

Whistleblower channel (endogenous q): a fraction b of the slashed pool
is paid to whoever brings the external proof. A nominee ("laranja")
who knows of the common control can defect and claim b*k*S; to keep
m nominees silent the controller must pay each at least the expected
bounty they forgo, so silence costs >= m*b*k*S per horizon in the
limiting race (only the first defector is paid, which weakens each
nominee's outside option by the chance another defects first -- the
script reports both the naive bound and a race-discounted bound where
each nominee values the bounty at b*k*S/m).
Honest cost: carry r*S + false-proof rate f*S per horizon, compared
with the honest operator's current confiscation 0.444/horizon.
"""
import json
from pathlib import Path

# Measured 2026-12-15 22:13 (alarm_cap_frontier): k -> net per member
NET = {6: -0.124, 7: -0.105, 8: -0.029, 9: 0.123, 10: 0.199, 11: 0.445}
CAP = 7
HONEST_CONFISCATION = 0.444  # per horizon, out of regime (22:13)
BRUTO_IID = 7.00             # per horizon gross, iid fabricator (22:13)

def total(k):
    return k * NET[k]

def main():
    out = {"cap": CAP, "net_per_member": NET, "rows": []}
    print("k  total  gain_vs_cap  marginal_gain  S*q excess-only  S*q linked-all")
    prev = total(CAP)
    for k in (8, 9, 10, 11):
        gain = total(k) - total(CAP)
        marg = total(k) - prev
        prev = total(k)
        row = {"k": k, "total": round(total(k), 3), "gain_vs_cap": round(gain, 3),
               "marginal_gain": round(marg, 3),
               "S_times_q_excess_only": round(gain / (k - CAP), 3),
               "S_times_q_linked_all": round(gain / k, 3)}
        out["rows"].append(row)
        print(k, row["total"], row["gain_vs_cap"], row["marginal_gain"],
              row["S_times_q_excess_only"], row["S_times_q_linked_all"])
    # Binding constraint = max over k of S*q needed
    bind_excess = max(r["S_times_q_excess_only"] for r in out["rows"])
    bind_linked = max(r["S_times_q_linked_all"] for r in out["rows"])
    out["binding_S_times_q"] = {"excess_only": bind_excess, "linked_all": bind_linked}
    print("binding S*q: excess-only", bind_excess, " linked-all", bind_linked)
    print("\nS required by q_ext scenario (linked-all / excess-only):")
    out["S_by_q"] = {}
    for q in (0.5, 0.25, 0.1, 0.05, 0.01):
        s_linked, s_excess = bind_linked / q, bind_excess / q
        out["S_by_q"][str(q)] = {"linked_all": round(s_linked, 2),
                                 "excess_only": round(s_excess, 2)}
        print(f" q={q}: S_linked={s_linked:.2f}  S_excess={s_excess:.2f}"
              f"  (linked = {s_linked/BRUTO_IID:.2f}x bruto iid,"
              f" {s_linked/HONEST_CONFISCATION:.1f}x confisco honesto/horizonte)")
    print("\nHonest cost per horizon at S (linked-all sizing), carry r + false-proof f:")
    out["honest_cost"] = {}
    for q in (0.25, 0.1, 0.05):
        S = bind_linked / q
        for r, f in ((0.01, 0.001), (0.01, 0.01), (0.038, 0.001)):
            cost = (r + f) * S
            out["honest_cost"][f"q={q},r={r},f={f}"] = round(cost, 3)
            print(f" q={q} S={S:.2f} r={r} f={f}: custo={cost:.3f}"
                  f" = {cost/HONEST_CONFISCATION:.2f}x confisco atual")
    print("\nWhistleblower: bounty b of slashed pool k*S (k=11), m=4 nominees above cap.")
    print("Silence cost to controller per horizon vs gain 5.63 (k=11 vs cap):")
    out["whistleblower"] = {}
    gain11 = total(11) - total(CAP)
    for S in (2.05, 5.12, 10.24):  # linked-all S at q=0.25/0.1/0.05 approx
        for b in (0.25, 0.5):
            bounty = b * 11 * S
            naive = 4 * bounty            # pay each nominee full bounty value
            race = 4 * bounty / 4         # each values it at bounty/m (first only)
            out["whistleblower"][f"S={S},b={b}"] = {
                "bounty": round(bounty, 2), "silence_naive": round(naive, 2),
                "silence_race_discounted": round(race, 2), "gain11": round(gain11, 2)}
            print(f" S={S} b={b}: recompensa={bounty:.2f} silencio_ingenuo={naive:.2f}"
                  f" silencio_corrida={race:.2f} ganho={gain11:.2f}")
    # S at which race-discounted silence alone (b=0.25) eats the whole gain:
    # race silence = b*11*S = gain -> S = gain/(11*b)
    for b in (0.25, 0.5):
        print(f" S minimo p/ silencio (corrida, b={b}) >= ganho: {gain11/(11*b):.2f}")
        out[f"S_silence_race_b{b}"] = round(gain11 / (11 * b), 2)
    state = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "alarm_external_proof_2026-12-15.json"
    state.write_text(json.dumps(out, indent=1))
    print("saved", state.name)

if __name__ == "__main__":
    main()
