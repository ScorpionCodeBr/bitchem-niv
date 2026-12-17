"""BitChem alarm layer, option (a): who subsidises the bootstrap
without becoming owner of the median (named next attack
2026-12-16 02:43, after simultaneity-as-c_d).

Inherited form: M=21 median operators, cap k=7, S'=5.59, deductible
X=5.12, pool P=56.37 at k=11, collusion gain 5.63/horizon, honest
cost 0.102/operator/horizon (total 2.142), demurrage delta<=0.1%/
horizon on stock Q covers cost only at Q>=~38xP (01:13/02:13).
Bootstrap deficit D(Q) = total_cost - delta_max*Q must be paid by
someone until Q grows. Question: what control does paying buy?

Declared model (hypothesis, not forward evidence). Control is
decomposed into three distinct rights a subsidy can carry:
  (i)   liveness veto  -- revocable payment: stop paying, operators
        exit or delta must jump; the system halts, the median is
        not moved.
  (ii)  selection      -- discretionary per-operator payment: defund
        the disloyal, fund replacements; over horizons the median
        itself is replaced (capture by attrition).
  (iii) conditionality -- payment conditioned on the reported
        median: a bribe, bounded by the per-operator subsidy vs
        per-operator share of collusion gain and slash risk.
Payment with none of the three (irrevocable escrow, rule release
proportional to stake, hard sunset) buys no control during its
term -- but someone must still fund the escrow, and genesis
selection of the 21 is untouched by any subsidy design.

Real anchor fetched this round (2026-12-16): the reference DEX's only
protocol liquidity-mining programme (5M governance tokens/pool over two months,
end date published in advance) ended 2020-11-17; TVL fell 38%
within 24h and 43% from its high. Subsidised participation is
rented: measured stock during subsidy overstates organic stock,
so Q must be read net of the subsidy that attracted it.
"""
import json, math
from pathlib import Path

M, S_DED, P = 21, 5.59, 56.37
COST_OP, GAIN = 0.102, 5.63
TOTAL = M * COST_OP                 # 2.142 / horizon
DELTA_MAX = 0.001                   # 0.1%/horizon
Q_BREAKEVEN_XP = TOTAL / DELTA_MAX / P   # ~38


def deficit(q_xp):
    return max(0.0, TOTAL - DELTA_MAX * q_xp * P)


def main():
    out = {"deficit": {}, "escrow": {}, "growth_needed": {},
           "patron_burden": {}, "vol_pays": {}, "fragmented": {},
           "repayment": {}, "bribe_bound": {}}
    print(f"custo total {TOTAL:.3f}/horizonte; breakeven Q="
          f"{Q_BREAKEVEN_XP:.1f}xP a delta=0,1%\n")
    print("deficit D(Q) por horizonte:")
    for q in (1, 5, 10, 20, 38):
        d = deficit(q)
        out["deficit"][f"Q={q}xP"] = round(d, 3)
        print(f" Q={q:2d}xP: D={d:.3f} ({100*d/TOTAL:.0f}% do custo); "
              f"delta sem subsidio={100*TOTAL/(q*P):.2f}%/horizonte")

    print("\nescrow irrevogavel (paga D a Q=1xP constante, teto):")
    d1 = deficit(1)
    for t in (10, 30, 100, 365):
        esc = t * d1
        out["escrow"][f"T={t}"] = {"units": round(esc, 1),
                                   "xP": round(esc / P, 2),
                                   "x_total_stake": round(esc / (M * S_DED), 2)}
        print(f" T={t:3d} horizontes: {esc:.1f} unidades = "
              f"{esc/P:.2f}xP = {esc/(M*S_DED):.2f}x stake total dos 21")
    print(" crescimento de Q necessario p/ sair do subsidio no prazo:")
    for q0 in (1, 5, 10):
        for t in (30, 100, 365):
            g = (Q_BREAKEVEN_XP / q0) ** (1 / t) - 1
            out["growth_needed"][f"Q0={q0}xP T={t}"] = round(g, 4)
            print(f"  Q0={q0}xP T={t:3d}: {100*g:.1f}%/horizonte composto")

    print("\nquem paga sente quanto (Q=1xP, D=2,086):")
    for phi in (1.0, 0.5, 0.1):
        burden = d1 / (phi * P)
        out["patron_burden"][f"share={phi}"] = round(burden, 4)
        print(f" detentor com {100*phi:.0f}% de Q: D = "
              f"{100*burden:.1f}%/horizonte sobre o proprio estoque")
    print(" fundador sem Q: retorno e opcao/ideologia, nao fluxo; "
          "VOL pagando:")
    for vol_share in (0.025, 0.05, 0.10, 0.25):
        # nanocosm emergent VOL weight is 2.5% of wealth (forward)
        need = d1 / (vol_share * P)
        out["vol_pays"][f"vol_share={vol_share}"] = round(need, 4)
        print(f"  VOL={100*vol_share:.1f}% de Q: precisa ceder "
              f"{100*need:.0f}%/horizonte do proprio valor")

    print("\nsubsidio fragmentado (teto por patrono, perder o maior):")
    for cap in (0.5, 0.25, 0.1, 0.05):
        n_pat = math.ceil(1 / cap)
        hole = cap * d1
        delta_bump = hole / P      # at Q=1xP, extra delta to bridge
        out["fragmented"][f"cap={cap}"] = {
            "patrons_min": n_pat, "hole": round(hole, 3),
            "delta_bump_pct_at_Q1": round(100 * delta_bump, 3)}
        print(f" teto {100*cap:.0f}%: >={n_pat} patronos; perder o "
              f"maior abre {hole:.3f}/horizonte = +{100*delta_bump:.2f}pp "
              f"de delta a Q=1xP")

    print("\nsubsidio como emprestimo (reembolso do excedente futuro):")
    for q in (50, 100, 200):
        surplus = DELTA_MAX * q * P - TOTAL
        esc30 = 30 * d1
        out["repayment"][f"Q={q}xP"] = {
            "surplus": round(surplus, 3),
            "horizons_to_repay_T30_escrow": round(esc30 / surplus, 1)}
        print(f" Q={q}xP: excedente {surplus:.2f}/horizonte; escrow de "
              f"30 horizontes ({esc30:.0f}) reembolsa em "
              f"{esc30/surplus:.0f} horizontes; claim perpetuo sem teto "
              f"= dono da base tributaria")

    print("\nlimite do suborno via condicionalidade:")
    per_op_subsidy = d1 / M
    per_op_gain = GAIN / 11
    out["bribe_bound"] = {"per_op_subsidy": round(per_op_subsidy, 3),
                          "per_op_collusion_gain_k11": round(per_op_gain, 3),
                          "ratio": round(per_op_subsidy / per_op_gain, 3)}
    print(f" subsidio/operador={per_op_subsidy:.3f} vs ganho de conluio/"
          f"operador (k=11)={per_op_gain:.3f}: reter o subsidio paga "
          f"{100*per_op_subsidy/per_op_gain:.0f}% do ganho -- condicionalidade "
          f"sozinha nao compra a mediana se corte/prova funcionam; "
          f"o que ela compra e selecao por atricao e veto de vivacidade")
    print("\nleitura: pagar nao e ser dono; discricionariedade, "
          "revogabilidade e selecao sao. Escrow irrevogavel com "
          "regra e por-do-sol zera os tres durante o prazo -- e nao "
          "toca a selecao inicial dos 21.")
    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_bootstrap_subsidy_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2))
    print(f"salvo em {dest.name}")


if __name__ == "__main__":
    main()
