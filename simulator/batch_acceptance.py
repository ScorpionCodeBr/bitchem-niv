"""BitChem rodada 2026-12-14 13:13 -03: aceitacao da janela de lote.

Proximo passo de 12:43. Achado anterior: lote de N=3-6 semanas derruba
q_efetivo para dentro da fronteira no regime calmo, mas correlacao
rho=0,5 na crise arruina em todos os N. Pergunta: o comerciante (alto
giro, segundo na sequencia de adocao) aceita a janela? E uma fila de
prioridade paga (quem liquida ja paga taxa que alimenta a reserva)
financia a cauda rho=0,5 sem h acima da tolerancia?

Modelo declarado (hipotese, nao evidencia; marco zero):
- Retencao do segmento = logistica do onus efetivo por ciclo contra o
  valor v que o comerciante atribui a liquidacao semanal. v e parametro
  de demanda declarado em cenarios (0,05/0,10/0,20 %/ciclo), nao preco
  inventado: a pergunta e quem compraria, por que e a que preco.
  Onus sem prioridade = custo de espera de 12:43 (regua real 3,8%/ano).
  Com prioridade, fracao urgente u paga taxa f = m x desconto evitado
  (m=1 e o teto racional sem urgencia; m>1 so se houver premio de
  urgencia declarado) e o resto espera: onus = (1-u)*espera + u*f_ciclo.
- Receita da taxa (% do estoque total/ciclo) = estoque alto giro retido
  x liquidacoes/ciclo x fracao liquida x u x f. Vai para a reserva.
- Cauda: deficit/ciclo em rho=0,5 = custo_mix(q_ef(N,0,5)) - tolerancia
  0,20%/ciclo (h nao pode passar da tolerancia do poupador). Mede-se
  quantos ciclos de taxa em tempo calmo pre-financiam 1 p.p. de reserva
  e se a taxa cobre o deficit enquanto a crise dura.
- Criterios pre-registrados na rodada anterior: retencao >=80% do
  segmento, q_ef calmo <=0,57% (fronteira com margem de 20%), taxa
  financiando a cauda sem h acima da tolerancia.
"""
import json, math
from pathlib import Path
from exit_spiral import cost_per_cycle
from spin_batch import q_eff, wait_cost_pct_per_cycle, Q_TARGET, TOL, RULER_YR

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "batch_acceptance_2026-12-14.json"
SHARE_HIGH = 0.30
S_LOGIT = 0.0005  # dispersao declarada da retencao: 0,05 p.p./ciclo


def fee_per_liquidation(n_weeks, mult):
    """Taxa por liquidacao prioritaria: m x desconto de espera media."""
    return mult * RULER_YR * (n_weeks / 2) / 52


def fee_revenue_pct(n_weeks, retention, urgent, mult):
    """Receita % do estoque total por ciclo (30 dias)."""
    liq_per_cycle = (52 / 12) / n_weeks
    frac_liquida = 1 / math.sqrt(n_weeks)
    rev = (SHARE_HIGH * retention * liq_per_cycle * frac_liquida
           * urgent * fee_per_liquidation(n_weeks, mult))
    return 100 * rev


def burden_pct(n_weeks, urgent, mult, kappa=0.0):
    """Onus efetivo do comerciante, % do estoque dele por ciclo.

    kappa = valor da imediatidade (%/ciclo por semana de espera maxima),
    parametro de demanda declarado: sem ele, o custo de carrego por
    ciclo CAI com N (netting) e janela maior pareceria sempre melhor --
    paradoxo que esconde que liquidacao semanal pode ser o produto.
    Quem usa a fila de prioridade nao paga kappa na fracao urgente.
    """
    wait = wait_cost_pct_per_cycle(n_weeks)  # ja em %
    if urgent == 0:
        return wait + kappa * n_weeks
    liq_per_cycle = (52 / 12) / n_weeks
    frac_liquida = 1 / math.sqrt(n_weeks)
    fee_ciclo = 100 * liq_per_cycle * frac_liquida * fee_per_liquidation(n_weeks, mult)
    return (1 - urgent) * (wait + kappa * n_weeks) + urgent * fee_ciclo


def retention(n_weeks, value_pct, urgent=0.0, mult=1.0, kappa=0.0):
    onus = burden_pct(n_weeks, urgent, mult, kappa) / 100
    return 1 / (1 + math.exp((onus - value_pct / 100) / S_LOGIT))


def main():
    res = {"retencao_sem_prioridade": {}, "prioridade": {}, "cauda": {}}
    print("== retencao sem fila de prioridade ==")
    for v in (0.05, 0.10, 0.20):
        row = {}
        for n in (1, 2, 3, 4, 6, 8, 12):
            r = retention(n, v)
            row[f"N{n}"] = {"retencao_pct": round(100 * r, 1),
                            "onus_pct_ciclo": round(burden_pct(n, 0, 1), 4),
                            "q_ef_pct": round(100 * q_eff(n), 3)}
            print(f"v={v:.2f}% N={n} ret={100*r:.1f}% onus={burden_pct(n,0,1):.3f}% q_ef={100*q_eff(n):.3f}%")
        res["retencao_sem_prioridade"][f"v_{v}pct"] = row

    print("== fila de prioridade (v=0,10%/ciclo) ==")
    for n in (3, 4, 6, 8):
        for urgent in (0.10, 0.25, 0.50):
            for mult in (1, 3, 5):
                r = retention(n, 0.10, urgent, mult)
                rev = fee_revenue_pct(n, r, urgent, mult)
                key = f"N{n}_u{urgent}_m{mult}"
                res["prioridade"][key] = {
                    "retencao_pct": round(100 * r, 1),
                    "onus_pct_ciclo": round(burden_pct(n, urgent, mult), 4),
                    "receita_taxa_pct_ciclo_estoque_total": round(rev, 4)}
                print(f"N={n} u={urgent} m={mult} ret={100*r:.1f}% receita={rev:.4f}%/ciclo")

    print("== cauda rho=0,5: deficit vs taxa ==")
    for n in (3, 4, 6, 8, 12):
        custo_cauda = 100 * cost_per_cycle(SHARE_HIGH, q_eff(n, 0.5))
        deficit = custo_cauda - 100 * TOL
        # melhor receita com retencao>=80% e m<=3 (premio de urgencia plausivel declarado)
        best = None
        for urgent in (0.10, 0.25, 0.50):
            for mult in (1, 3):
                r = retention(n, 0.10, urgent, mult)
                if r >= 0.80:
                    rev = fee_revenue_pct(n, r, urgent, mult)
                    if best is None or rev > best[0]:
                        best = (rev, urgent, mult, r)
        res["cauda"][f"N{n}"] = {
            "q_ef_rho05_pct": round(100 * q_eff(n, 0.5), 3),
            "custo_mix_rho05_pct_ciclo": round(custo_cauda, 4),
            "deficit_vs_tolerancia_pp_ciclo": round(deficit, 4),
            "melhor_receita_ret80_m<=3": (None if best is None else {
                "receita_pct_ciclo": round(best[0], 4), "u": best[1],
                "m": best[2], "retencao_pct": round(100 * best[3], 1),
                "cobertura_do_deficit_pct": round(100 * best[0] / deficit, 1) if deficit > 0 else None,
                "ciclos_calmos_para_1pp_reserva": round(1.0 / best[0], 1) if best[0] > 0 else None})}
        print(f"N={n} custo_rho05={custo_cauda:.3f}% deficit={deficit:.3f}pp "
              f"melhor_taxa={best}")
    print("== valor da imediatidade kappa (v=0,20%/ciclo, sem prioridade) ==")
    res["kappa"] = {}
    for kappa in (0.0, 0.01, 0.02, 0.03):
        row = {}
        for n in (1, 2, 3, 4, 6, 8, 12):
            r = retention(n, 0.20, kappa=kappa)
            row[f"N{n}"] = {"retencao_pct": round(100 * r, 1),
                            "onus_pct_ciclo": round(burden_pct(n, 0, 1, kappa), 4)}
            print(f"kappa={kappa} N={n} ret={100*r:.1f}% onus={burden_pct(n,0,1,kappa):.3f}%")
        res["kappa"][f"kappa_{kappa}"] = row
    print("== melhor taxa com retencao>=80% por cenario de demanda ==")
    res["melhor_taxa"] = {}
    for v, kappa in ((0.10, 0.0), (0.20, 0.0), (0.20, 0.01), (0.20, 0.02)):
        for n in (3, 4, 6, 8):
            custo_cauda = 100 * cost_per_cycle(SHARE_HIGH, q_eff(n, 0.5))
            deficit = custo_cauda - 100 * TOL
            best = None
            for urgent in (0.10, 0.25, 0.50):
                for mult in (1, 3, 5):
                    r = retention(n, v, urgent, mult, kappa)
                    if r >= 0.80:
                        rev = fee_revenue_pct(n, r, urgent, mult)
                        if best is None or rev > best[0]:
                            best = (rev, urgent, mult, r)
            key = f"v{v}_kappa{kappa}_N{n}"
            res["melhor_taxa"][key] = (None if best is None else {
                "receita_pct_ciclo": round(best[0], 4), "u": best[1], "m": best[2],
                "retencao_pct": round(100 * best[3], 1),
                "deficit_cauda_pp": round(deficit, 4),
                "cobertura_deficit_pct": round(100 * best[0] / deficit, 1),
                "ciclos_para_1pp_reserva": round(1.0 / best[0], 1)})
            print(key, res["melhor_taxa"][key])
    OUT.write_text(json.dumps(res, indent=1))
    print("salvo", OUT.name)


if __name__ == "__main__":
    main()
