"""BitChem alarm layer, option (a): simultaneity as c_d mechanism
(named next attack 2026-12-16 02:13, after bootstrap/c_id).

Question: can a simultaneous distinct challenge per identity (pseudonym
party / Idena-style ceremony) deliver the c_d >= 1.4075 units per extra
identity per horizon (= 25.2% of S'=5.59) needed if the documentary
channel collapses, without importing fiat identity?

Real anchors fetched this round (2026-12-16):
- Human captcha solving: US$0.95-2.00 per 1,000 reCAPTCHA v2 solves
  (Anti-Captcha, human workers; median speed 17s); hardest listed type
  (FunCaptcha/Arkose) US$3-50 per 1,000, median 46s. AI solvers
  US$0.60-0.80 per 1,000. The market already sells PARALLEL human
  attention: simultaneity is its normal mode, not a surcharge.
- Idena (live since 2019): scheduled synchronous ceremony, 2-min short
  session (6 flips) + 30-min long session (25-30 flips), ~fortnightly.
  Open AI flip-solvers reached ~71-80% accuracy vs Verified >=75% and
  Human >=92% thresholds. ~130 validated identities left by Jul 2026
  (from thousands at peak): the honest-side coordination cost is real.

Declared model (hypothesis, not forward evidence):
- Attacker cost per extra identity per horizon = n ceremonies *
  price per ceremony, where price is either (i) relayed solve price,
  or (ii) hired human time for the full ceremony duration at wage w.
- c_d needed in USD = 0.252 * stake_usd (1.4075/5.59 of S').
- Honest availability: if challenges are unpredictable and a miss
  feeds the false-accusation budget f<=0.05, per-challenge miss prob
  m must satisfy 1-(1-m)^n <= 0.05.
- AI pass prob: binomial, >=75% of 25 flips at per-flip accuracy a.
"""
import json, math
from pathlib import Path

S_DED, CD_UNITS = 5.59, 1.4075
CD_FRAC = CD_UNITS / S_DED          # 0.2518 of stake per horizon
SOLVE = {"AI reCAPTCHA": 0.0006, "humano reCAPTCHA": 0.002,
         "humano dificil (FunCaptcha teto)": 0.05}


def binom_tail(n, k_min, p):
    return sum(math.comb(n, k) * p**k * (1 - p)**(n - k)
               for k in range(k_min, n + 1))


def main():
    out = {"cd_delivered_vs_needed": {}, "max_stake_protected": {},
           "honest_availability": {}, "ai_pass": {}}
    print(f"c_d necessario = {CD_UNITS} unidades = {100*CD_FRAC:.1f}% do "
          "stake/horizonte/identidade extra\n")
    print("c_d entregue por simultaneidade agendada (relay de solves):")
    for name, price in SOLVE.items():
        for n in (1, 4, 12, 52):
            delivered = n * price
            stake_max = delivered / CD_FRAC
            out["max_stake_protected"][f"{name} n={n}"] = round(stake_max, 2)
            print(f" {name}: n={n:2d} cerimonias/horizonte -> "
                  f"US${delivered:.3f}/horizonte; protege stake ate "
                  f"US${stake_max:.2f}")
    print("\nse a cerimonia exige a pessoa inteira (32 min, Idena) a "
          "salario w:")
    for w in (1, 3, 10):
        for n in (4, 12):
            delivered = n * (32 / 60) * w
            stake_max = delivered / CD_FRAC
            out["max_stake_protected"][f"pessoa w={w} n={n}"] = round(stake_max, 2)
            print(f" w=US${w}/h n={n:2d}: US${delivered:.2f}/horizonte; "
                  f"stake maximo protegido US${stake_max:.0f}")
    print("\nfalta (stake US$1.000, c_d necessario US$252/horizonte):")
    for name, price in SOLVE.items():
        n_needed = CD_FRAC * 1000 / price
        out["cd_delivered_vs_needed"][name] = round(n_needed)
        print(f" {name}: precisaria de {n_needed:,.0f} cerimonias/"
              "horizonte")
    print("\ndisponibilidade honesta (desafio imprevisivel, falta entra "
          "no orcamento f<=0,05):")
    for n in (1, 4, 12, 52, 365):
        m_max = 1 - 0.95 ** (1 / n)
        out["honest_availability"][f"n={n}"] = round(m_max, 5)
        print(f" n={n:3d}: falta maxima por desafio {100*m_max:.2f}% "
              f"(sono de 8h sozinho = 33% se o horario for uniforme)")
    print("\nIA passando cerimonia longa (>=19/25 flips = 75%):")
    for a in (0.71, 0.75, 0.80, 0.92):
        p = binom_tail(25, 19, a)
        out["ai_pass"][str(a)] = round(p, 4)
        print(f" acuracia/flip {a}: P(passar)={p:.3f}")
    print("\nleitura: simultaneidade precifica atencao humana pelo "
          "salario minimo global; c_d necessario escala com o stake "
          "(25,2%). Os dois so se encontram em stake minusculo.")
    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_simultaneity_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2))
    print(f"salvo em {dest.name}")


if __name__ == "__main__":
    main()
