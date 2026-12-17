"""BitChem alarm layer, option (a): mirror trigger d>+delta
(named next attack 2026-12-16 04:43, after trigger statistic).

Inherited: one-sided trigger (d<-delta AND mass exit) separates
capture from panic by sign, because honest crash lag gives d>0 and
honest rally lag gives d<0 without mass exit. False-trigger budget
p_falso <= 1.82%/horizon (else honest cost at least doubles:
p*S' <= 0.102, S'=5.59). Q=38P=2142 minimum scale, collusion gain
5.63/horizon, 11 operators' stake at risk 61.49.

Question: extraction in the opposite direction -- inflate the BTC
median (d>0) to mint/borrow against overvalued collateral or dodge
liquidations. Its mirror trigger (d>+delta AND mass exit) has as
false mode exactly the honest crash: lagging median above spot
(d>0 by construction) WITH panic exit. Both conjuncts fire together,
so the conjunction that saved the d<0 side is worthless here.

Priced here (declared scenarios, not forward evidence; marco zero
intact; sigma_d, conditional exit/mint probabilities and turnover
are not observable without a NIV market):
 1. Keeping the exit conjunct on the mirror side forces delta_+
    well above delta_-: p_falso = P(d>delta) * q_exit|crash, with
    q_exit|crash >> q_exit|rally. Extraction migrates to the loose
    side, and minting is a STOCK (one-shot capacity delta*Q), not
    the turnover-bounded flow delta*tau*Q of the d<0 side.
 2. Flip the conjunct instead: mirror trigger = (d>+delta) AND
    (net minting in window > psi*Q). Honest crash collapses
    minting; inflating the median only pays if you mint/borrow
    against it. Sign separation is restored by swapping the flow
    that must accompany the deviation.
 3. Residual hole: liquidation avoidance extracts without minting
    (deferral/option value, bad debt only if BTC falls further);
    its observable (suppressed liquidations under the objective
    reference) also occurs honestly in a crash, so it cannot carry
    the same conjunction. Bounded, not closed, here.

Real anchors fetched this round (2026-12-16): BTC fell 1.27% in one
hour to US$ 44,400 at 06:33 UTC (reference exchange BTC/USDT); Dec 15 range
43,675-46,185 (~5.4%). A median lagging even a fraction of such a
move sits >0.5% above spot -- the deviation a production reference-oracle
BTC/USD feed tolerates by design (0.5% threshold, 1h heartbeat,
fetched 04:43 round). Fiat is thermometer only.
"""
import json
from pathlib import Path
from statistics import NormalDist

N = NormalDist()
S_DED, COST_OP, GAIN, P = 5.59, 0.102, 5.63, 56.37
P_FALSE_MAX = COST_OP / S_DED          # 0.01825
Q38 = 38 * P
STAKE11 = 61.49


def delta_for(q_cond, sigma):
    """delta s.t. P(d>delta)*q_cond = P_FALSE_MAX."""
    p_dev = P_FALSE_MAX / q_cond
    if p_dev >= 0.5:
        return 0.0, p_dev
    return N.inv_cdf(1 - p_dev) * sigma, p_dev


def main():
    out = {}
    print(f"p_falso maximo={100*P_FALSE_MAX:.2f}%/horizonte; "
          f"Q=38P={Q38:.0f}; ganho conluio={GAIN}; stake 11={STAKE11}\n")

    print("1) espelho com conjuncao de SAIDA (a que serviu p/ d<0):")
    print("   p_falso = P(d>delta) * q_saida|desvio; rally q baixo, "
          "crash q alto (cenarios declarados)")
    out["exit_conjunct"] = {}
    for label, qs in (("d<0 rally", (0.02, 0.05, 0.10)),
                      ("d>0 crash", (0.30, 0.50, 0.80))):
        for q in qs:
            row = {}
            for sigma in (0.0025, 0.005):
                d, p_dev = delta_for(q, sigma)
                row[f"sigma={sigma}"] = round(d, 5)
            out["exit_conjunct"][f"{label} q={q}"] = row
            print(f" {label} q_saida={q:.2f}: P(d>delta)="
                  f"{100*P_FALSE_MAX/q:.1f}% -> delta="
                  f"{100*row['sigma=0.0025']:.2f}% (sigma 0,25%) / "
                  f"{100*row['sigma=0.005']:.2f}% (sigma 0,50%)")
    print("   ou seja: manter a conjuncao de saida forca delta_+ "
          "muito maior que delta_- (ou delta_- poderia ser ~0 e o "
          "04:43 foi conservador); a extracao migra p/ o lado frouxo.")

    print("\n2) cunhar e ESTOQUE, nao fluxo: capacidade de uma vez "
          "= delta*Q (colateral superestimado em delta),")
    print("   contra sangria d<0 = delta*tau*Q por horizonte:")
    out["one_shot_mint"] = {}
    for delta in (0.005, 0.01, 0.02, 0.0287):
        cap = delta * Q38
        out["one_shot_mint"][f"delta={delta}"] = {
            "capacity": round(cap, 2),
            "horizons_of_gain": round(cap / GAIN, 2),
            "frac_stake11": round(cap / STAKE11, 3)}
        print(f" delta={100*delta:.2f}%: capacidade {cap:.2f} = "
              f"{cap/GAIN:.1f} horizontes de ganho, "
              f"{100*cap/STAKE11:.0f}% do stake dos 11")
    print(f"   delta que iguala o stake: {100*STAKE11/Q38:.2f}% -- "
          "abaixo disso o gatilho, se disparar, ainda dissuade; o "
          "problema e ele disparar no crash honesto antes.")

    print("\n3) virar a conjuncao: espelho = (d>+delta) E (cunhagem "
          "liquida na janela > psi*Q).")
    print("   Crash honesto derruba cunhagem; inflar a mediana so "
          "paga cunhando/tomando contra ela.")
    out["mint_conjunct"] = {}
    for q in (0.02, 0.05, 0.10):
        d, _ = delta_for(q, 0.005)
        out["mint_conjunct"][f"q_mint_crash={q}"] = round(d, 5)
        print(f" q_cunhagem|crash={q:.2f} (cenario): delta_+="
              f"{100*d:.2f}% a sigma_d=0,50% -- de volta a ordem do "
              "delta_-; a assimetria era da conjuncao, nao do sinal.")
    print("   teto de extracao sob psi (lucro ~ delta*cunhado; "
          "cunhar X contra colateral que vale X/(1+delta)):")
    out["mint_cap"] = {}
    for psi in (0.02, 0.05, 0.10):
        row = {}
        for delta in (0.005, 0.01, 0.02):
            profit = delta * psi * Q38
            row[f"delta={delta}"] = round(profit, 2)
        out["mint_cap"][f"psi={psi}"] = row
        print(f" psi={100*psi:.0f}% de Q/horizonte: lucro maximo "
              + ", ".join(f"{k}: {v:.2f}" for k, v in row.items())
              + f" (teto de conluio {GAIN})")
    x_needed = GAIN / 0.005
    print(f"   p/ extrair o teto {GAIN}/horizonte a delta=0,5% "
          f"precisa cunhar {x_needed:.0f} = {100*x_needed/Q38:.0f}% "
          "de Q por horizonte -- fluxo enorme e observavel; e o "
          "psi que o pega, nao o delta.")

    print("\n4) buraco residual: evitar liquidacao nao cunha. "
          "Beneficio = adiamento/opcao;")
    print("   bad debt so se o BTC cair mais. Observavel (liquidacoes "
          "suprimidas vs referencia")
    print("   objetiva) tambem ocorre honestamente no crash (mediana "
          "atrasada), logo nao carrega")
    print("   a mesma conjuncao. Limitado pela banda de posicoes a "
          "delta do limiar, nao fechado aqui.")
    out["residual"] = ("liquidation avoidance extracts without "
                       "minting; suppressed-liquidation observable "
                       "also fires honestly in crash lag")

    print("\nveredito: o espelho com conjuncao de saida e frouxo por "
          "construcao (delta_+ >> delta_-")
    print("e cunhar e estoque delta*Q, nao fluxo); a defesa correta "
          "e assimetrica na CONJUNCAO,")
    print("nao (so) no delta: saida acompanha d<0, cunhagem acompanha "
          "d>0 -- cada lado exige o")
    print("fluxo que a extracao daquele lado precisa e o panico "
          "honesto nao faz. Resta evitar")
    print("liquidacao, que nao cunha nem sai: proximo ataque.")
    out["verdict"] = ("mirror trigger with exit conjunct is loose by "
                      "construction; flip conjunct to net minting "
                      "restores sign separation; liquidation "
                      "avoidance remains open")
    path = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_mirror_trigger_2026-12-16.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"\nsalvo: {path.name}")


if __name__ == "__main__":
    main()
