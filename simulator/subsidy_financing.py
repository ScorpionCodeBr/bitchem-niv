"""BitChem: feedback de financiamento do subsidio marginal (04:13, 14/12).

Pergunta deixada em 03:43: subsidio direcionado ao segmento marginal
segura D_final=0,50 na sangria leve por custo contabil de
0,84%/ano sobre D, mas entrou como dinheiro novo, sem pagador.
Aqui o pagador entra no equilibrio, em tres fontes:

(a) Emissao: imposto de diluicao t sobre TODOS os detentores,
    t*D = s*D_elegivel (orcamento fechado a cada mes). Liquido:
    elegivel recebe s-t, nao elegivel paga -t. t e endogeno
    (depende de D e D_elegivel do equilibrio): ponto fixo mensal.
(b) Desvio do spread: custo c=s*D_elegivel/D sai do spread liquido;
    rendimento ao detentor cai e/ou taxa sobe de c no total, para
    todos. Liquido identico a (a) por construcao algebrica
    (hy'-fee' = hy-fee-c); o codigo verifica a identidade em vez
    de fingir que sao desenhos diferentes. O que muda e a
    narrativa de quem assina o cheque, nao o caixa de ninguem.
(c) Reserva pre-acumulada: durante a sangria ninguem paga (s bruto
    de 03:43), mas a reserva precisa ter sido acumulada antes,
    retendo levy l sobre os detentores em tempos bons (p_t=1).
    Mede: estoque necessario (integral de s*D_elegivel na sangria
    de 24 meses), anos de retencao a l = hy (100% do rendimento do
    spread), hy/2, e l necessario para acumular em 2/5/10 anos,
    com o dano de participacao do levy em tempos bons.

Mesma oferta/equilibrio de 02:43-03:43 (participacao absoluta,
tau=1 p.p., beneficio vs fiat rendendo -3,25%/ano, lambdas-base
por segmento, rendimento sNIV sem dupla contagem, M=10, sangrias
-50%/-75% em 24 meses, combinado leve/forte). Elegiveis =
conservador/poupador/fundo/especulador (desenho marginal de 03:43).

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.552,39 as 07:11 UTC de 14/12, exchange de referência BTC/USDT via
feed de mercado; fiat so termometro), nao evidencia historica. Nenhuma
moeda inventada tem compradores hoje; lambda, subsidio e levy sao
hipoteses/parametros declarados, nao precos.
"""
import json
import math
from pathlib import Path

from escrow_offer import NET_SPREAD
from fiat_alternative import TAU, benefit_vs_fiat
from holder_subsidy import DESIGNS, equilibrium_detail
from lambda_segment import INTENSITIES, SEGMENTS, bisect_min

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "subsidy_financing_2026-12-14.json")
ELIGIBLE = DESIGNS["marginal"]


def terms_for(benefits, weights, lam, addon):
    """addon: dict kind -> %/ano somado ao beneficio+lambda."""
    return [(weights[k], benefits[k] + lam[k] + addon.get(k, 0.0),
             k in ELIGIBLE) for k in weights]


def month_net(benefits, weights, lam, s, p_t, kw, financed=True):
    """Equilibrio mensal com orcamento fechado se financed.

    financed=True: t=s*D_elig/D cobrado de todos (emissao/spread).
    financed=False: s bruto, pagador externo (reserva na sangria).
    """
    t = 0.0
    for _ in range(80):
        addon = {k: (s if k in ELIGIBLE else 0.0) - t for k in weights}
        d, fee, hy, elig_d, capped = equilibrium_detail(
            10, p_t, terms_for(benefits, weights, lam, addon), **kw)
        t_new = s * elig_d / d if (financed and d > 0) else 0.0
        if abs(t_new - t) < 1e-10:
            t = t_new
            break
        t = 0.5 * t + 0.5 * t_new
    addon = {k: (s if k in ELIGIBLE else 0.0) - t for k in weights}
    d, fee, hy, elig_d, capped = equilibrium_detail(
        10, p_t, terms_for(benefits, weights, lam, addon), **kw)
    part = {}
    for k in weights:
        v = benefits[k] + lam[k] + addon[k] + hy - fee
        part[k] = weights[k] / (1 + math.exp(-v / TAU))
    return {"demanda": d, "taxa_detentor_aa": fee,
            "rendimento_spread_aa": hy, "demanda_elegivel": elig_d,
            "imposto_t_aa": t, "teto_fisico": capped,
            "participacao_por_segmento": part}


def run(benefits, weights, lam, s, kw, drop=0.5, months=24,
        financed=True):
    rows = []
    for m in range(months + 1):
        p_t = (1 - drop) ** (m / months)
        r = month_net(benefits, weights, lam, s, p_t, kw, financed)
        r["mes"] = m
        rows.append(r)
    # estoque de reserva: integral trapezoidal de s*D_elig (anos)
    stock = sum(0.5 * s * (rows[i]["demanda_elegivel"]
                           + rows[i + 1]["demanda_elegivel"]) / 12
                for i in range(months))
    return {"linhas": rows,
            "demanda_inicial": rows[0]["demanda"],
            "demanda_final": rows[-1]["demanda"],
            "taxa_final_aa": rows[-1]["taxa_detentor_aa"],
            "imposto_inicial_aa": rows[0]["imposto_t_aa"],
            "imposto_final_aa": rows[-1]["imposto_t_aa"],
            "liquido_elegivel_final_aa":
                s - rows[-1]["imposto_t_aa"],
            "estoque_reserva_necessario": stock,
            "participacao_final_por_segmento":
                rows[-1]["participacao_por_segmento"]}


def good_times(benefits, weights, lam, levy, kw):
    """Tempos bons (p_t=1): levy l sobre todos, sem subsidio."""
    addon = {k: -levy for k in weights}
    d, fee, hy, elig_d, capped = equilibrium_detail(
        10, 1.0, terms_for(benefits, weights, lam, addon), **kw)
    return {"demanda": d, "taxa_detentor_aa": fee,
            "rendimento_spread_aa": hy,
            "acumulacao_aa": levy * d}


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    clients = [cl for cl in fwd["clients"] if not cl["bankrupt"]]
    holdings = {}
    for cl in clients:
        holdings[cl["kind"]] = holdings.get(cl["kind"], 0.0) + \
            cl["wealth"] * (cl["w"]["NIV"] + cl["w"]["sNIV"])
    tot = sum(holdings.values())
    weights = {k: v / tot for k, v in holdings.items()}
    benefits = benefit_vs_fiat()
    lam = SEGMENTS["base"]
    leve = INTENSITIES["combinado_leve"]
    forte = INTENSITIES["combinado_forte"]

    out = {"rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "spread_liquido_real_aa": NET_SPREAD,
           "composicao_demanda_potencial": {
               k: round(v, 4) for k, v in weights.items()},
           "elegiveis_marginal": sorted(ELIGIBLE)}

    # (a)=(b): D_final(s) financiado NAO e monotono (imposto expulsa
    # o nicho); varredura no mes final (equilibrio mensal estatico)
    # em vez de bissecao, que devolveria null enganoso.
    thresholds = {}
    for name, kw, drop in (("leve_-50", leve, 0.5),
                           ("forte_-50", forte, 0.5),
                           ("leve_-75", leve, 0.75)):
        sweep = []
        for i in range(33):
            s = i * 0.0025
            r = month_net(benefits, weights, lam, s, 1 - drop, kw,
                          financed=True)
            sweep.append({"s_bruto_aa": round(s, 4),
                          "D_final": round(r["demanda"], 4),
                          "imposto_final_aa": round(
                              r["imposto_t_aa"], 5),
                          "taxa_final_aa": round(
                              r["taxa_detentor_aa"], 5)})
        best = max(sweep, key=lambda x: x["D_final"])
        r_best = month_net(benefits, weights, lam,
                           best["s_bruto_aa"], 1 - drop, kw,
                           financed=True)
        entry = {"varredura_s_financiado": sweep,
                 "s_otimo_aa": best["s_bruto_aa"],
                 "D_final_maximo_financiado": best["D_final"],
                 "imposto_final_no_otimo_aa":
                     best["imposto_final_aa"],
                 "liquido_elegivel_no_otimo_aa": round(
                     best["s_bruto_aa"]
                     - best["imposto_final_aa"], 5),
                 "participacao_final_no_otimo": {
                     k: round(v, 4) for k, v in
                     r_best["participacao_por_segmento"].items()}}
        for target in ((0.50, 0.74) if name == "leve_-50"
                       else (0.50,)):
            entry[f"alcanca_D_{target}_financiado"] = bool(
                best["D_final"] >= target)
            entry[f"s_bruto_min_sem_pagador_D_{target}"] = bisect_min(
                lambda s, kw=kw, drop=drop, target=target: run(
                    benefits, weights, lam, s, kw, drop=drop,
                    financed=False)["demanda_final"] >= target,
                0.0, 0.30)
        thresholds[name] = entry
    out["financiado_vs_sem_pagador"] = thresholds

    # participacao final sem subsidio (quem o imposto expulsa?)
    r0 = run(benefits, weights, lam, 0.0, leve, drop=0.5,
             financed=True)
    out["sem_subsidio_leve_-50"] = {
        "D_inicial": round(r0["demanda_inicial"], 4),
        "D_final": round(r0["demanda_final"], 4),
        "participacao_final_por_segmento": {
            k: round(v, 4) for k, v in
            r0["participacao_final_por_segmento"].items()}}

    # (c) reserva: estoque para o caso bom de 03:43 (leve/-50, 0,50)
    s_good = thresholds["leve_-50"][
        "s_bruto_min_sem_pagador_D_0.5"]
    r_res = run(benefits, weights, lam, s_good, leve, drop=0.5,
                financed=False)
    stock = r_res["estoque_reserva_necessario"]
    g0 = good_times(benefits, weights, lam, 0.0, leve)
    hy_good = g0["rendimento_spread_aa"]
    reserve = {"s_bruto": s_good,
               "estoque_necessario_sobre_potencial": round(stock, 5),
               "estoque_sobre_D_final": round(
                   stock / r_res["demanda_final"], 3),
               "tempos_bons_sem_levy": {
                   k: round(v, 5) for k, v in g0.items()}}
    for label, levy in (("reter_100pct_hy", hy_good),
                        ("reter_50pct_hy", hy_good / 2),
                        ("levy_1pct_aa", 0.01)):
        g = good_times(benefits, weights, lam, levy, leve)
        reserve[label] = {
            "levy_aa": round(levy, 5),
            "D_tempos_bons": round(g["demanda"], 4),
            "acumulacao_aa_sobre_potencial": round(
                g["acumulacao_aa"], 5),
            "anos_para_acumular": round(
                stock / g["acumulacao_aa"], 2)
            if g["acumulacao_aa"] > 0 else None}
    for years in (2, 5, 10):
        levy_min = bisect_min(
            lambda l, years=years: good_times(
                benefits, weights, lam, l, leve)["acumulacao_aa"]
            * years >= stock, 0.0, 0.03)
        entry = {"levy_min_aa": levy_min}
        if levy_min is not None:
            g = good_times(benefits, weights, lam, levy_min, leve)
            entry["D_tempos_bons"] = round(g["demanda"], 4)
        reserve[f"acumular_em_{years}_anos"] = entry
    out["reserva_pre_acumulada"] = reserve

    # dano por unidade transferida: levy em tempos bons vs imposto
    # na sangria, mesmo fluxo anual sobre o potencial
    flow = s_good * r_res["linhas"][-1]["demanda_elegivel"]
    out["fluxo_final_sangria_sobre_potencial_aa"] = round(flow, 5)

    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
