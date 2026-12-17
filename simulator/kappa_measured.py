"""BitChem rodada 2026-12-14 13:43 -03: kappa medido com regua real.

Proximo passo de 13:13. Pergunta: qual e o kappa real (valor da
imediatidade) de um comerciante que gira semanalmente? Regua externa:
preco que o comerciante brasileiro ja paga por imediatidade --
antecipacao de recebiveis de cartao (dados BC via fontes publicas
consultadas nesta rodada):
- media PJ out/2026: 1,19%/mes (serie 25440 do BC);
- mediana entre 15 instituicoes, 13-19/11/2026: 1,34%/mes,
  faixa 0,77-3,61%/mes;
- credenciadoras (maquininha): 1,5-3,5%/mes declarados.
MDR medio credito 2,11% (1o sem/2026, BC) NAO entra: e preco do meio
de pagamento, nao da espera; desconto do pagamento instantâneo brasileiro de 2-5% (B2B) mistura MDR +
espera + risco, tambem fora da conta principal.

Metodo (hipotese declarada, marco zero; regua e termometro de demanda,
nao evidencia sobre a NIV):
- A taxa de antecipacao e o preco TOTAL de nao esperar ~30 dias:
  substitui a regua de carrego de 3,8%/ano no custo de espera de
  12:43/13:13 (sem somar kappa por cima: seria dupla contagem).
  kappa_equivalente = (onus_medido - onus_regua)/N, para comparar com
  a varredura de 13:13 (kappa <= ~0,01 era necessario).
- Retencao logistica identica a de 13:13, v = 0,05/0,10/0,20%/ciclo.
- Fila de prioridade reprecificada: taxa por liquidacao = preco de
  antecipacao pela espera media evitada (m=1 sobre a regua medida);
  receita e cobertura do deficit da cauda rho=0,5 recalculadas, com
  o onus do urgente usando a mesma taxa (coerencia interna).
- Objecao de selecao: quem antecipa revela valor >= preco; quem nao
  antecipa, valor <= preco. Sem a fracao que antecipa, a mediana da
  populacao nao e identificada -- cenarios declarados de fracao.
"""
import json, math
from pathlib import Path
from batch_acceptance import retention, burden_pct, fee_revenue_pct, SHARE_HIGH, S_LOGIT
from exit_spiral import cost_per_cycle
from spin_batch import q_eff, wait_cost_pct_per_cycle, TOL, RULER_YR

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "kappa_measured_2026-12-14.json"

# %/mes, fontes publicas BC/credenciadoras consultadas 2026-12-14
RATES_MO = {"bc_media_out26": 0.0119, "bc_mediana_nov26": 0.0134,
            "bc_min_nov26": 0.0077, "bc_max_nov26": 0.0361,
            "maquininha_baixa": 0.015, "maquininha_alta": 0.035}


def annual(rate_mo):
    return (1 + rate_mo) ** 12 - 1


def wait_burden_pct(n_weeks, rate_mo):
    """Custo de espera % estoque/ciclo com a regua medida no lugar
    dos 3,8%/ano (linear na regua, mesma formula de 12:43)."""
    return wait_cost_pct_per_cycle(n_weeks) * annual(rate_mo) / RULER_YR


def retention_measured(n_weeks, value_pct, rate_mo):
    onus = wait_burden_pct(n_weeks, rate_mo) / 100
    return 1 / (1 + math.exp((onus - value_pct / 100) / S_LOGIT))


def priority_measured(n_weeks, value_pct, rate_mo, urgent):
    """Fila de prioridade com taxa = preco de antecipacao da espera
    media evitada. Onus coerente: urgente paga a taxa; resto espera
    ao preco medido. Receita % estoque total/ciclo."""
    fee_liq = annual(rate_mo) * (n_weeks / 2) / 52  # fracao por liquidacao
    liq_ciclo = (52 / 12) / n_weeks
    frac_liquida = 1 / math.sqrt(n_weeks)
    fee_ciclo_pct = 100 * liq_ciclo * frac_liquida * fee_liq
    onus = (1 - urgent) * wait_burden_pct(n_weeks, rate_mo) + urgent * fee_ciclo_pct
    ret = 1 / (1 + math.exp((onus / 100 - value_pct / 100) / S_LOGIT))
    receita = 100 * SHARE_HIGH * ret * liq_ciclo * frac_liquida * urgent * fee_liq
    return ret, onus, receita


def main():
    res = {"reguas": {}, "retencao": {}, "prioridade_medida": {}, "selecao": {}}
    print("== reguas de imediatidade ==")
    for name, r in RATES_MO.items():
        res["reguas"][name] = {"pct_mes": round(100 * r, 2),
                               "pct_ano": round(100 * annual(r), 1),
                               "multiplo_regua_3p8": round(annual(r) / RULER_YR, 2)}
        print(name, res["reguas"][name])

    print("== retencao com espera precificada a regua medida (sem prioridade) ==")
    for name in ("bc_min_nov26", "bc_media_out26", "bc_mediana_nov26", "maquininha_alta"):
        r = RATES_MO[name]
        for v in (0.10, 0.20):
            row = {}
            for n in (1, 2, 3, 4, 6, 8, 12):
                ret = retention_measured(n, v, r)
                kappa_eq = (wait_burden_pct(n, r) - burden_pct(n, 0, 1)) / n
                row[f"N{n}"] = {"retencao_pct": round(100 * ret, 1),
                                "onus_pct_ciclo": round(wait_burden_pct(n, r), 4),
                                "kappa_equivalente": round(kappa_eq, 4)}
                print(f"{name} v={v} N={n} ret={100*ret:.1f}% "
                      f"onus={wait_burden_pct(n, r):.3f}% kappa_eq={kappa_eq:.4f}")
            res["retencao"][f"{name}_v{v}"] = row

    print("== prioridade reprecificada (taxa = antecipacao real, m=1) ==")
    for name in ("bc_media_out26", "bc_mediana_nov26"):
        r = RATES_MO[name]
        for n in (3, 4, 6, 8):
            deficit = 100 * cost_per_cycle(SHARE_HIGH, q_eff(n, 0.5)) - 100 * TOL
            for urgent in (0.25, 0.50):
                for v in (0.10, 0.20):
                    ret, onus, receita = priority_measured(n, v, r, urgent)
                    key = f"{name}_N{n}_u{urgent}_v{v}"
                    res["prioridade_medida"][key] = {
                        "retencao_pct": round(100 * ret, 1),
                        "onus_pct_ciclo": round(onus, 4),
                        "receita_pct_ciclo": round(receita, 4),
                        "deficit_cauda_pp": round(deficit, 4),
                        "cobertura_deficit_pct": round(100 * receita / deficit, 1),
                        "ciclos_para_1pp_reserva": round(1.0 / receita, 1)}
                    print(key, res["prioridade_medida"][key])

    # selecao: fracao a que antecipa ao preco p; resto valoriza <= p.
    # Cenario declarado: nao-antecipantes valorizam metade do preco.
    print("== selecao: kappa medio da populacao (cenario declarado) ==")
    r = RATES_MO["bc_media_out26"]
    for a in (0.2, 0.5, 0.8):
        # onus medio em N=4 se antecipantes pagam preco cheio e o resto metade
        onus_medio = wait_burden_pct(4, r) * (a + (1 - a) * 0.5)
        ret20 = 1 / (1 + math.exp((onus_medio / 100 - 0.0020) / S_LOGIT))
        res["selecao"][f"fracao_antecipa_{a}"] = {
            "onus_medio_N4_pct_ciclo": round(onus_medio, 4),
            "retencao_v020_pct": round(100 * ret20, 1)}
        print(a, res["selecao"][f"fracao_antecipa_{a}"])

    # Correcao adversarial: antecipacao incide sobre o fluxo BRUTO que
    # precisa sair do sistema (fornecedor/imposto/aluguel fora da NIV),
    # nao sobre o liquido do netting. Alfa = fracao das saidas do
    # comerciante que exige sair; 1-alfa circula dentro e so o liquido
    # espera. Fluxo semanal = estoque (giro 52); buffer de capital de
    # giro = alfa * fluxo * espera media; custo/ciclo = buffer x taxa
    # mensal medida. Onus total = alfa*bruto + (1-alfa)*liquido.
    print("== alfa: fracao das saidas que precisa sair do sistema ==")
    res["alfa"] = {}
    r = RATES_MO["bc_media_out26"]
    for n in (3, 4, 6, 8):
        bruto_pct = 100 * (n / 2) * r  # % do estoque/ciclo, alfa=1
        liquido_pct = wait_burden_pct(n, r)
        row = {"onus_bruto_alfa1_pct": round(bruto_pct, 3),
               "onus_liquido_alfa0_pct": round(liquido_pct, 4)}
        for alpha in (0.0, 0.02, 0.05, 0.10, 0.25, 0.50, 1.0):
            onus = alpha * bruto_pct + (1 - alpha) * liquido_pct
            ret = 1 / (1 + math.exp((onus / 100 - 0.0020) / S_LOGIT))
            row[f"alfa_{alpha}"] = {"onus_pct_ciclo": round(onus, 4),
                                    "retencao_v020_pct": round(100 * ret, 1)}
            print(f"N={n} alfa={alpha} onus={onus:.3f}% ret_v020={100*ret:.1f}%")
        # alfa maximo para retencao 80% com v=0,20: onus <= v - s*ln4
        onus_max = 0.20 - 100 * S_LOGIT * math.log(4)
        row["alfa_max_ret80_v020"] = round(
            max(0.0, (onus_max - liquido_pct) / (bruto_pct - liquido_pct)), 4)
        print(f"N={n} alfa_max_ret80={row['alfa_max_ret80_v020']}")
        res["alfa"][f"N{n}"] = row

    OUT.write_text(json.dumps(res, indent=1))
    print("salvo", OUT.name)


if __name__ == "__main__":
    main()
