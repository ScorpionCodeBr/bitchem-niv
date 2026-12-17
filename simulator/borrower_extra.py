"""BitChem: tomador pagando spread extra delta (04:43, 14/12).

Pergunta deixada em 04:13: redistribuir entre detentores tem teto
D_final=0,464 (leve/-50%); reserva pre-acumulada compra 0,50 mas
cobra anos de largura em tempos bons e nao tem denominacao neutra.
Ultimo pagador externo identificado: o tomador, pagando delta
%/ano acima do spread liquido real de 1,19%/ano. Aqui delta entra
no equilibrio com elasticidade declarada, varrida (nao fato):

  q(delta) = ((NET+delta)/NET)^(-eps),  eps em {0;0,5;1;2;4}
  M_efetivo = 10*q  (volume de tomadores/pool que sustenta o
  escrow encolhe quando o custo total do tomador sobe; eps=0 e o
  controle sem elasticidade, dinheiro externo gratis).

Dois usos do delta, mesma oferta/equilibrio de 02:43-04:13
(participacao absoluta, tau=1 p.p., beneficio vs fiat rendendo
-3,25%/ano, lambdas-base, M=10, sangrias -50%/-75% em 24 meses):
(i) geral: spread total NET+delta reduz a taxa / sobe o rendimento
    de todos (fee=max(0,2pi-(NET+delta)), hy=max(0,NET+delta-2pi));
(ii) direcionado: delta e carimbado para o subsidio marginal
    (elegiveis de 03:43), orcamento fechado s*D_elegivel=delta*D,
    taxa/rendimento ficam no spread original. s e endogeno
    (ponto fixo mensal), como o imposto t de 04:13, mas o pagador
    esta fora do conjunto de detentores.

Em paralelo, a denominacao da reserva de 04:13 quantificada:
estoque em BTC para pagar o mesmo fluxo estavel s*D_elegivel(t)
durante a sangria = integral de pagamento(t)/p_t dt, contra o
estoque em unidade estavel = integral de pagamento(t) dt.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.371 as 07:41 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica. Nenhuma moeda
inventada tem compradores hoje; delta e eps sao hipoteses
declaradas, nao precos nem medicoes.
"""
import json
import math
from pathlib import Path

from escrow_offer import NET_SPREAD
from fiat_alternative import TAU, benefit_vs_fiat, fee_pi_cached
from holder_subsidy import DESIGNS
from lambda_segment import INTENSITIES, SEGMENTS, bisect_min

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "borrower_extra_2026-12-14.json")
ELIGIBLE = DESIGNS["marginal"]
EPS_SWEEP = (0.0, 0.5, 1.0, 2.0, 4.0)


def q_factor(delta, eps):
    return ((NET_SPREAD + delta) / NET_SPREAD) ** (-eps)


def equilibrium(m_eff, p_t, terms, spread_total, kw):
    """terms: (peso, beneficio+lambda+addon, elegivel).
    Devolve D, taxa, rendimento, D_elegivel, teto_fisico."""
    def parts(d):
        _fee0, pi, d_max, _pool, _segs = fee_pi_cached(
            m_eff, p_t, max(d, 1e-9), **kw)
        if pi is None:
            return None, None, None, d_max
        fee = max(0.0, 2 * max(pi, 0.0) - spread_total)
        hy = max(0.0, spread_total - 2 * max(pi, 0.0))
        part = [(w / (1 + math.exp(-(v + hy - fee) / TAU)), elig)
                for w, v, elig in terms]
        return (sum(p for p, _e in part), fee, hy,
                sum(p for p, e in part if e))
    lo, hi = 0.0, 1.0
    if parts(hi)[0] is None:
        _f, _pi, d_max, _p, _s = fee_pi_cached(m_eff, p_t, 1.0, **kw)
        hi = min(1.0, 0.999 * d_max)
        if parts(hi)[0] is not None and parts(hi)[0] > hi:
            d = hi
            _tot, fee, hy, elig = parts(d)
            return d, fee, hy, elig, True
    for _ in range(50):
        mid = (lo + hi) / 2
        tot = parts(mid)[0]
        if tot is None or tot <= mid:
            hi = mid
        else:
            lo = mid
    d = (lo + hi) / 2
    _tot, fee, hy, elig = parts(d)
    return d, fee, hy, elig, False


def month(benefits, weights, lam, delta, eps, mode, p_t, kw):
    m_eff = 10.0 * q_factor(delta, eps)
    if mode == "geral":
        terms = [(weights[k], benefits[k] + lam[k],
                  k in ELIGIBLE) for k in weights]
        d, fee, hy, elig, capped = equilibrium(
            m_eff, p_t, terms, NET_SPREAD + delta, kw)
        s = None
    else:  # direcionado: s*D_elegivel = delta*D, ponto fixo
        s = 0.0
        for _ in range(80):
            terms = [(weights[k],
                      benefits[k] + lam[k]
                      + (s if k in ELIGIBLE else 0.0),
                      k in ELIGIBLE) for k in weights]
            d, fee, hy, elig, capped = equilibrium(
                m_eff, p_t, terms, NET_SPREAD, kw)
            s_new = delta * d / elig if elig > 0 else 0.0
            if abs(s_new - s) < 1e-10:
                s = s_new
                break
            s = 0.5 * s + 0.5 * s_new
        terms = [(weights[k],
                  benefits[k] + lam[k]
                  + (s if k in ELIGIBLE else 0.0),
                  k in ELIGIBLE) for k in weights]
        d, fee, hy, elig, capped = equilibrium(
            m_eff, p_t, terms, NET_SPREAD, kw)
    part = {k: weights[k] / (1 + math.exp(
        -(benefits[k] + lam[k]
          + ((s or 0.0) if (mode == "direcionado"
                            and k in ELIGIBLE) else 0.0)
          + hy - fee) / TAU)) for k in weights}
    return {"demanda": d, "taxa_detentor_aa": fee,
            "rendimento_spread_aa": hy, "demanda_elegivel": elig,
            "subsidio_s_aa": s, "M_efetivo": m_eff,
            "q_volume": q_factor(delta, eps), "teto_fisico": capped,
            "participacao_por_segmento": part}


def run(benefits, weights, lam, delta, eps, mode, kw, drop=0.5,
        months=24):
    rows = []
    for m in range(months + 1):
        p_t = (1 - drop) ** (m / months)
        r = month(benefits, weights, lam, delta, eps, mode, p_t, kw)
        r["mes"] = m
        rows.append(r)
    return {"linhas": rows,
            "demanda_inicial": rows[0]["demanda"],
            "demanda_final": rows[-1]["demanda"],
            "taxa_final_aa": rows[-1]["taxa_detentor_aa"],
            "subsidio_final_aa": rows[-1]["subsidio_s_aa"],
            "participacao_final_por_segmento":
                rows[-1]["participacao_por_segmento"]}


def reserve_btc_ratio(benefits, weights, lam, kw, drop, s_good):
    """Estoque em BTC vs em unidade estavel para o fluxo de 04:13
    (s bruto sem pagador durante a sangria, D_elegivel mensal)."""
    from subsidy_financing import month_net
    pays, prices = [], []
    for m in range(25):
        p_t = (1 - drop) ** (m / 24)
        r = month_net(benefits, weights, lam, s_good, p_t, kw,
                      financed=False)
        pays.append(s_good * r["demanda_elegivel"])
        prices.append(p_t)
    stock_stable = sum(0.5 * (pays[i] + pays[i + 1]) / 12
                       for i in range(24))
    stock_btc_units = sum(
        0.5 * (pays[i] / prices[i] + pays[i + 1] / prices[i + 1]) / 12
        for i in range(24))
    return {"s_bruto_aa": s_good,
            "estoque_unidade_estavel": round(stock_stable, 5),
            "estoque_em_BTC_valor_inicial": round(stock_btc_units, 5),
            "razao_BTC_sobre_estavel": round(
                stock_btc_units / stock_stable, 3)}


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
           "elegiveis_marginal": sorted(ELIGIBLE),
           "elasticidades_declaradas_eps": list(EPS_SWEEP)}

    # varredura delta x eps x modo no mes final (equilibrio mensal)
    # + delta minimo para D_final 0,50/0,74 quando alcancavel
    results = {}
    for name, kw, drop in (("leve_-50", leve, 0.5),
                           ("forte_-50", forte, 0.5),
                           ("leve_-75", leve, 0.75)):
        entry = {}
        for mode in ("geral", "direcionado"):
            for eps in EPS_SWEEP:
                sweep = []
                for i in range(25):
                    delta = i * 0.0025
                    r = month(benefits, weights, lam, delta, eps,
                              mode, 1 - drop, kw)
                    sweep.append({
                        "delta_aa": round(delta, 4),
                        "custo_total_tomador_aa": round(
                            NET_SPREAD + delta, 4),
                        "q_volume": round(r["q_volume"], 4),
                        "M_efetivo": round(r["M_efetivo"], 3),
                        "D_final": round(r["demanda"], 4),
                        "taxa_final_aa": round(
                            r["taxa_detentor_aa"], 5),
                        "subsidio_s_aa": (round(r["subsidio_s_aa"], 5)
                                          if r["subsidio_s_aa"]
                                          is not None else None)})
                best = max(sweep, key=lambda x: x["D_final"])
                cell = {"varredura_delta": sweep,
                        "D_final_maximo": best["D_final"],
                        "delta_no_maximo_aa": best["delta_aa"]}
                for target in (0.50, 0.74):
                    # D(delta) nao e monotono com elasticidade:
                    # primeiro cruzamento da varredura, depois
                    # bissecao so dentro do bracket que cruza.
                    cross = None
                    for i in range(1, len(sweep)):
                        if (sweep[i - 1]["D_final"] < target
                                <= sweep[i]["D_final"]):
                            cross = bisect_min(
                                lambda dl, eps=eps, mode=mode,
                                kw=kw, drop=drop, target=target:
                                month(benefits, weights, lam, dl,
                                      eps, mode, 1 - drop,
                                      kw)["demanda"] >= target,
                                sweep[i - 1]["delta_aa"],
                                sweep[i]["delta_aa"])
                            break
                    cell[f"delta_min_D_{target}"] = cross
                entry[f"{mode}_eps{eps}"] = cell
        results[name] = entry
    out["tomador_paga_delta"] = results

    # trajetoria completa do caso central: leve/-50, eps=1 e eps=2,
    # delta que alcanca 0,50 no direcionado (se alcancar)
    traj = {}
    for mode in ("geral", "direcionado"):
        for eps in (0.5, 1.0):
            dl = results["leve_-50"][f"{mode}_eps{eps}"][
                "delta_min_D_0.5"]
            if dl is not None:
                r = run(benefits, weights, lam, dl, eps, mode, leve,
                        drop=0.5)
                traj[f"{mode}_eps{eps}_delta{dl}"] = {
                    "D_inicial": round(r["demanda_inicial"], 4),
                    "D_final": round(r["demanda_final"], 4),
                    "taxa_final_aa": round(r["taxa_final_aa"], 5),
                    "subsidio_final_aa": (
                        round(r["subsidio_final_aa"], 5)
                        if r["subsidio_final_aa"] is not None
                        else None),
                    "participacao_final_por_segmento": {
                        k: round(v, 4) for k, v in
                        r["participacao_final_por_segmento"].items()}}
    out["trajetoria_caso_central_leve_-50"] = traj

    # reserva denominada em BTC (s de 04:13: 2,27%/ano leve/-50)
    out["reserva_denominacao"] = {
        "leve_-50": reserve_btc_ratio(benefits, weights, lam, leve,
                                      0.5, 0.0227),
        "leve_-75": reserve_btc_ratio(benefits, weights, lam, leve,
                                      0.75, 0.0227)}

    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    # resumo legivel no stdout
    for name in results:
        for key, cell in results[name].items():
            print(name, key, "Dmax", cell["D_final_maximo"],
                  "@delta", cell["delta_no_maximo_aa"],
                  "delta_0.50", cell["delta_min_D_0.5"],
                  "delta_0.74", cell["delta_min_D_0.74"])
    print(json.dumps(out["trajetoria_caso_central_leve_-50"],
                     indent=1, ensure_ascii=False))
    print(json.dumps(out["reserva_denominacao"], indent=1,
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
