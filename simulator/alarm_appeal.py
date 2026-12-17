"""BitChem alarm layer, option (a): layered appeal for p_det
(named next attack 2026-12-15 23:43, after the deductible).

Inherited form: cap k=7 of M=21, persistent identity + collective
slash S=5.12 per linked identity, accused group 11, pool P=56.32,
accuser bounty b*P=14.08 (b=0.25), accuser bond C~S (23:43),
deductible X=S with S'=5.59 (00:13; pool at k=11 unchanged).
Tier-2 documentary proof goes to a jury of 7 (majority 4), juror
stake J=S, bribe price per juror p_det*J. Capture of a false
conviction pays b*P+V and at J=S only deters if p_det>0.69 (V=0).

Question: does a Kleros-style layered appeal (bigger jury on appeal,
appeal bond A) raise the effective capture cost enough to dispense
with J>>S? Pre-registered criterion (00:13): exists an appeal design
where capturing the FINAL decision costs more than b*P+V with J=S
and appeal bond A<=C.

Three capture paths, budgets differ by 4x -- this asymmetry is the
whole story:
  (i) False conviction, attacker bribes layer 1, honest victim
      appeals, attacker must ALSO capture the appeal jury.
      Cost (4+m2)*p_det*J, budget b*P+V. Only if appeal is
      DEFENCE-ONLY (only the accused may appeal a conviction).
  (ii) Symmetric appeal gives the attacker a second bite: lose
      layer 1 honestly, appeal, capture only the appeal jury.
      Cost m2*p_det*J, same budget. Appeal then merely relocates
      capture to the bigger jury.
  (iii) Guilty reversal: a truly linked group convicted honestly
      appeals and captures the appeal jury to reverse. It never
      paid layer-1 bribes. Cost m2*p_det*J, budget P (the whole
      slash avoided) = 4x the false-conviction bounty budget.
      The appeal bond does not deter this: the pool is already
      escrowed, and a successful capture returns the bond.
Any honest design must deter (iii) too, or appeal becomes the
cheater's escape hatch and q_ext collapses.

Variants measured:
  A. Defence-only appeal, jury N, majority m2: p_det threshold for
     (i) and for (iii), N in 7..91, V in {0,7}.
  B. Detection compounding: appeal overturn triggers audit of
     layer-1 votes, so a layer-1 bribed juror faces detection
     1-(1-p)^2 instead of p. Scenario, declared.
  C. Supermajority to reverse (theta=2/3, 3/4): capture needs
     theta*N jurors; cost is honest-victim reversal probability
     under per-juror accuracy a (binomial, declared scenario).
  D. Escalating ladder (Kleros): juries 7/15/31/63/127, appeal
     bond doubling A0,2A0,4A0,... with A0=S<=C. A guilty appellant
     capturing at round l burns the bonds of the rounds it lost:
     total = m_l*p_det*J + sum of lost bonds. The honest victim
     normally wins round 1 and never escalates; but an honest
     victim facing captured early rounds must post escalating
     bonds -- a wealth test, measured.
  E. Participation and funding: honest victim appeals iff
     q_a*saved > (1-q_a)*A (+fees); individual vs group-of-11
     saved slash. Juror stake locked N*J vs pool P; fee per juror
     covered by A<=C. Juror pool: M=21 operators cannot staff
     N>~19 disjoint from the parties, so N>=21 already requires
     an external juror institution (new institution, not free).

Declared scenario variables, never measured facts: p_det in
{0.1,0.25,0.5}, V in {0,7}, juror accuracy a in {0.8,0.9}.
"""
import json
import math
from pathlib import Path

S = 5.12
J = S
K_A = 11
P = K_A * S            # 56.32 pool
B = 0.25
BOUNTY = B * P         # 14.08
C = S                  # accuser bond ~S (23:43); A <= C required
M1 = 4                 # layer-1 majority (jury of 7)


def majority(n):
    return n // 2 + 1


def p_threshold(budget, jurors_bribed, price_mult=1.0):
    """p_det above which bribe cost jurors*p*J*mult exceeds budget."""
    return budget / (jurors_bribed * J * price_mult)


def binom_tail(n, k_min, a):
    return sum(math.comb(n, k) * a**k * (1 - a)**(n - k)
               for k in range(k_min, n + 1))


def main():
    out = {"S": S, "pool_P": round(P, 2), "bounty_bP": round(BOUNTY, 2),
           "C": C, "layer1_majority": M1}
    print(f"P={P:.2f} bP={BOUNTY:.2f} J=S={J} C={C}")
    print("baseline no appeal: false-conviction capture 4*p*J, "
          f"p*={p_threshold(BOUNTY, M1):.3f} (V=0), "
          f"{p_threshold(BOUNTY + 7, M1):.3f} (V=7); "
          f"false-acquittal capture budget P: p*={p_threshold(P, M1):.2f} "
          "(>1: impossivel com J=S)")

    # A. Defence-only appeal thresholds.
    print("\nA. Apelacao so da defesa, J=S: p_det minimo que dissuade")
    out["defence_only"] = {}
    for n in (7, 15, 21, 31, 51, 91):
        m2 = majority(n)
        row = {
            "m2": m2,
            "p_star_false_conv_V0": round(p_threshold(BOUNTY, M1 + m2), 3),
            "p_star_false_conv_V7": round(p_threshold(BOUNTY + 7, M1 + m2), 3),
            "p_star_symmetric_V0": round(p_threshold(BOUNTY, m2), 3),
            "p_star_guilty_reversal": round(p_threshold(P, m2), 3),
            "juror_stake_locked": round(n * J, 2),
            "stake_over_pool": round(n * J / P, 2),
        }
        out["defence_only"][str(n)] = row
        print(f" N={n:3d} m2={m2:3d}: falsa-condenacao p*={row['p_star_false_conv_V0']:.3f}"
              f" (V=7: {row['p_star_false_conv_V7']:.3f}); simetrica p*={row['p_star_symmetric_V0']:.3f};"
              f" reversao do culpado p*={row['p_star_guilty_reversal']:.3f};"
              f" stake jurados={row['juror_stake_locked']:.2f} ({row['stake_over_pool']:.2f}x pool)")

    # B. Detection compounding on layer-1 jurors.
    print("\nB. Deteccao composta (apelacao audita votos da camada 1):")
    out["detection_compounding"] = {}
    for p in (0.1, 0.25, 0.5):
        p_eff = 1 - (1 - p) ** 2
        for n in (21, 51):
            m2 = majority(n)
            cost = M1 * p_eff * J + m2 * p * J
            key = f"p={p},N={n}"
            out["detection_compounding"][key] = {
                "p_eff_layer1": round(p_eff, 3), "capture_cost": round(cost, 2),
                "beats_bP": cost > BOUNTY, "beats_bP_plus_V7": cost > BOUNTY + 7}
            print(f" p={p} N={n}: p_eff camada1={p_eff:.3f} custo captura falsa-condenacao"
                  f"={cost:.2f} vs bP={BOUNTY:.2f} / bP+7={BOUNTY+7:.2f}")

    # C. Supermajority to reverse.
    print("\nC. Supermaioria para reverter: limiar do culpado x reversao honesta")
    out["supermajority"] = {}
    for n in (21, 45, 91):
        for theta in (0.5, 2 / 3, 0.75):
            need = math.ceil(theta * n) if theta > 0.5 else majority(n)
            row = {"jurors_needed": need,
                   "p_star_guilty": round(p_threshold(P, need), 3)}
            for a in (0.8, 0.9):
                row[f"honest_reversal_a={a}"] = round(binom_tail(n, need, a), 4)
                row[f"false_reversal_a={a}"] = round(binom_tail(n, need, 1 - a), 6)
            out["supermajority"][f"N={n},theta={theta:.2f}"] = row
            print(f" N={n} theta={theta:.2f} precisa {need}: p*_culpado={row['p_star_guilty']:.3f}"
                  f" reversao honesta a=0.8:{row['honest_reversal_a=0.8']:.3f}"
                  f" a=0.9:{row['honest_reversal_a=0.9']:.3f}")

    # D. Escalating ladder.
    print("\nD. Escada Kleros (juri dobra, caucao de apelacao dobra, A0=S<=C):")
    out["ladder"] = {}
    juries = (7, 15, 31, 63, 127)
    for p in (0.1, 0.25, 0.5):
        sunk = 0.0
        rows = []
        for l, n in enumerate(juries):
            bond = C * 2**l
            total = majority(n) * p * J + sunk
            rows.append({"round": l + 1, "N": n, "bond_posted": round(bond, 2),
                         "sunk_bonds": round(sunk, 2),
                         "guilty_capture_total": round(total, 2),
                         "deterred_vs_P": total > P})
            print(f" p={p} rodada {l+1}: N={n} caucao={bond:.2f} queimadas={sunk:.2f}"
                  f" captura culpado total={total:.2f} vs P={P:.2f}"
                  f" {'DISSUADE' if total > P else 'nao dissuade'}")
            sunk += bond
        out["ladder"][str(p)] = rows

    # E. Participation / funding.
    print("\nE. Participacao da vitima honesta e financiamento:")
    saved_ind = 5.59   # S' with deductible X=S, accused alone (00:13)
    q_ind = C / (C + saved_ind)
    q_grp = C / (C + P)
    out["participation"] = {
        "q_a_min_individual_A_equals_C": round(q_ind, 3),
        "q_a_min_group11_A_equals_C": round(q_grp, 3),
        "guilty_free_option_f2_star": round(C / (P + C), 3),
        "fee_per_juror_covered_by_A": {str(n): round(C / n, 3)
                                        for n in (7, 21, 51, 91)},
    }
    print(f" vitima apela se q_a > {q_ind:.3f} (sozinha, salva {saved_ind})"
          f" ou > {q_grp:.3f} (grupo de 11, salva {P:.2f}), A=C={C}")
    print(f" culpado apela de graca (sem captura) se reversao erronea f2 >"
          f" {C/(P+C):.3f}; abaixo disso a caucao perdida dissuade apelacao frivola")
    for n in (7, 21, 51, 91):
        print(f" N={n}: caucao A=C cobre taxa/jurado ate {C/n:.3f}"
              f" (stake travado {n*J:.2f} = {n*J/P:.2f}x pool)")

    state = (Path(__file__).resolve().parents[1] / "state"
             / "simulator_state" / "alarm_appeal_2026-12-16.json")
    state.write_text(json.dumps(out, indent=1))
    print("\nsaved", state.name)


if __name__ == "__main__":
    main()
