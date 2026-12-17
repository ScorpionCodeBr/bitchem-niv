"""BitChem alarm layer, option (a): deductible ("franquia") on the
collective slash (named next attack 2026-12-15 23:43).

Form closed 23:13: persistent identity + stake S per linked identity,
collective slash of the whole proven group, cap k=7 of M=21. Binding
case k=11 (gain vs cap 5.63/horizon, measured 22:13); S=5.12 at
scenario q_ext=0.1 (q*11*S = gain). Adjudication 23:43: accuser bond
C~S, window open while the judge discriminates (f<=0.1).

Question: does a deductible protect the honest operator from residual
false-proof rate f without reopening the gain from breaking the cap
(k=8..11)? Criterion pre-registered 23:43: exists X halving the honest
expected loss at f=0.05 with no k>7 net positive.

Three deductible shapes:
  1. Pool deductible X (absolute): slash = max(0, k*S - X). S is
     RESIZED to S' so deterrence at the binding k=11 is restored:
     q*(11*S' - X) = gain11  =>  S' = S + X/11. The honest operator
     falsely accused inside a group of size n_h loses per member
     max(0, S' - X/n_h). Protection is nonlinear in group size: an
     absolute X is worth X/n_h per member, so it shields small honest
     groups far more than the k=11 cheater group. At n_h=11 it is a
     pure rescaling (no relative protection at any X).
  2. Per-member deductible x: slash per member max(0, S - x). Pure
     rescaling of effective stake; halving honest loss halves the
     cheater's expected slash too, unless S doubles, which restores
     the honest loss. No free lunch, reported as the null.
  3. Group-size threshold (excess-only): slash only identities above
     the cap, (k-7)*S_e. Binding S_e*q = gain11/4 = 1.408, i.e.
     S_e = 14.08 at q=0.1 (2.75x S). Honest groups of size <=7 lose
     nothing to a false proof, but carry r*S_e is 2.75x. This is the
     extreme end of shape 1 (X = 7*S_e).

Declared scenario variables, never measured facts: f=0.05 false-proof
rate, r=0.01 carry per horizon, n_h = size of the group an honest
operator is falsely accused inside (1/3/7/11). Whistleblower bounty
b=0.25 of the actual slashed pool: at k=11 the pool is unchanged by
construction (11*S' - X = 11*S), so the bounty channel is untouched.
Splitting attack: the deductible must be per proven common-control
set, aggregated across accusations, or a controller partitions the
linked set to claim X several times -- noted, not modelled.
"""
import json
from pathlib import Path

NET = {6: -0.124, 7: -0.105, 8: -0.029, 9: 0.123, 10: 0.199, 11: 0.445}
CAP = 7
Q = 0.1            # scenario q_ext, sizing of S=5.12 (23:13)
S = 5.12
F = 0.05           # residual false-proof rate (criterion, 23:43)
R = 0.01           # carry per horizon (scenario)
B = 0.25


def gain(k):
    return k * NET[k] - CAP * NET[CAP]


def main():
    out = {"S": S, "q": Q, "f": F, "r": R, "gain_vs_cap": {k: round(gain(k), 3) for k in (8, 9, 10, 11)}}
    print("gain vs cap:", out["gain_vs_cap"])
    print("deterrence slack at S=5.12, no deductible: q*k*S - gain")
    for k in (8, 9, 10, 11):
        print(f" k={k}: {Q*k*S - gain(k):.3f}")

    # Shape 1: pool deductible X = alpha*S, S resized S' = S + X/11.
    # Honest per-member slash in false group n_h: S' - X/n_h
    #   = S * (1 + alpha/11 - alpha/n_h). Halving => alpha below.
    print("\nShape 1, pool deductible halving honest slash (f=0.05):")
    out["pool_deductible"] = {}
    base_cost = R * S + F * S
    for n_h in (1, 3, 7, 11):
        if n_h == 11:
            print(" n_h=11: impossivel (reescala pura, protecao relativa zero)")
            out["pool_deductible"]["11"] = {"possible": False}
            continue
        alpha = 0.5 / (1 / n_h - 1 / 11)
        X = alpha * S
        Sp = S + X / 11
        honest_slash = Sp - X / n_h
        cost = R * Sp + F * honest_slash
        # deterrence check all k>7 with resized S'
        margins = {k: Q * max(0.0, k * Sp - X) - gain(k) for k in (8, 9, 10, 11)}
        row = {"alpha_X_over_S": round(alpha, 3), "X": round(X, 2),
               "S_resized": round(Sp, 2), "S_increase_pct": round((Sp / S - 1) * 100, 1),
               "honest_slash_per_member": round(honest_slash, 2),
               "honest_expected_loss_f": round(F * honest_slash, 3),
               "honest_total_cost": round(cost, 3),
               "baseline_total_cost": round(base_cost, 3),
               "deterrence_margins": {k: round(v, 3) for k, v in margins.items()},
               "all_k_deterred": all(v >= -1e-9 for v in margins.values())}
        out["pool_deductible"][str(n_h)] = row
        print(f" n_h={n_h}: X={X:.2f} ({alpha:.2f}xS) S'={Sp:.2f} (+{(Sp/S-1)*100:.1f}%) "
              f"corte honesto/membro={honest_slash:.2f} custo total={cost:.3f} "
              f"(base {base_cost:.3f}) margens={row['deterrence_margins']}")

    # Fixed X = S (one operator's stake forgiven per proven set):
    X = S
    Sp = S + X / 11
    print(f"\nFixed rule X=S={X}: S'={Sp:.2f} (+{(Sp/S-1)*100:.1f}% carry)")
    out["fixed_X_equals_S"] = {"S_resized": round(Sp, 2), "honest_slash_by_n": {}}
    for n_h in (1, 3, 7, 11):
        hs = max(0.0, Sp - X / n_h)
        out["fixed_X_equals_S"]["honest_slash_by_n"][str(n_h)] = round(hs, 2)
        print(f" n_h={n_h}: corte/membro={hs:.2f} ({hs/S:.2f}x base), "
              f"perda esperada f=0.05: {F*hs:.3f} (base {F*S:.3f})")
    margins = {k: Q * max(0.0, k * Sp - X) - gain(k) for k in (8, 9, 10, 11)}
    out["fixed_X_equals_S"]["deterrence_margins"] = {k: round(v, 3) for k, v in margins.items()}
    print(" margens de dissuasao:", out["fixed_X_equals_S"]["deterrence_margins"])
    print(f" pool k=11 apos franquia: {11*Sp - X:.2f} = pool base {11*S:.2f}; "
          f"recompensa delator b*pool={B*(11*Sp-X):.2f} (inalterada)")

    # Shape 2 null: per-member deductible.
    print("\nShape 2, per-member deductible x=S/2: honest slash halves,")
    print(f" cheater k=11 expected slash q*11*(S-x)={Q*11*S/2:.2f} < gain {gain(11):.2f} -> reabre;")
    print(" dobrar S restaura dissuasao e restaura a perda honesta. Sem almoco gratis.")
    out["per_member_null"] = {"cheater_expected_slash_x_half": round(Q * 11 * S / 2, 2),
                              "gain11": round(gain(11), 2)}

    # Shape 3: excess-only threshold.
    Se = gain(11) / (4 * Q)
    print(f"\nShape 3, excess-only: S_e={Se:.2f} ({Se/S:.2f}x S), carry r*S_e={R*Se:.3f} "
          f"vs {R*S:.3f}; honesto n_h<=7 perde 0; n_h=11 perde/membro "
          f"{4*Se/11:.2f} (= S, igual a base)")
    out["excess_only"] = {"S_e": round(Se, 2), "multiple_of_S": round(Se / S, 2),
                          "carry": round(R * Se, 3),
                          "honest_slash_n11_per_member": round(4 * Se / 11, 2)}
    # Extortion threat under shape 1 fixed X=S, group n: f*max(0,n*S'-X)
    print("\nExtorsao (ameaca esperada total do grupo, f=0.05, X=S):")
    out["extortion_threat_X_equals_S"] = {}
    for n in (1, 3, 7, 11):
        t_new = F * max(0.0, n * Sp - X)
        t_base = F * n * S
        out["extortion_threat_X_equals_S"][str(n)] = {"new": round(t_new, 3), "base": round(t_base, 3)}
        print(f" n={n}: {t_new:.3f} vs base {t_base:.3f}")

    state = (Path(__file__).resolve().parents[1] / "state"
             / "simulator_state" / "alarm_deductible_2026-12-16.json")
    state.write_text(json.dumps(out, indent=1))
    print("\nsaved", state.name)


if __name__ == "__main__":
    main()
