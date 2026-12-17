"""BitChem: teto real do tomador e correcao do denominador (05:13, 14/12).

CORRECAO a rodada de 04:43: 1,19%/ano NAO e o custo total do
tomador. E o spread liquido borrow-supply medido na genese
(USDC protocolo de lending de referência: borrow 4,47%/ano - supply ~3,28%/ano = 1,19 p.p.,
rodada de 13/12 08:13). A elasticidade de 04:43,
q=((1,19+delta)/1,19)^-eps, tratava delta como aumento sobre
1,19: delta=1,71%/ano parecia +144% de custo. Sobre o custo
total real e +38%. Aqui:

  B0 = 4,47%/ano (borrow total de referencia da genese; leitura
  fresca de 14/12 confirma a ordem: USDC borrow 4,26%/ano
  uma L2, 4,53% outra L2, ~4,4% rede de contratos de referência; supply 3,25-3,30%;
  spread 1,01-1,23 p.p. nos mercados grandes -- 1,19 segue
  dentro da faixa). BTC encapsulado borrow 0,31%/ano, supply <0,01%
  (mercado principal da rede de contratos): tomar BTC e barato porque quase ninguem
  toma; nao e a alternativa de quem precisa de moeda estavel.

Tres familias de q(delta), todas hipotese declarada:
(i) potencia corrigida: q=((B0+delta)/B0)^-eps, eps em
    {0,5;1;2;4} -- comparavel a 04:43, so o denominador muda.
(ii) teto duro suave: q=1 enquanto delta <= premio (o tomador
    valoriza o emprestimo em NIV -- nao congelavel, nativo em
    BTC, sem emissor fiat -- em `premio` %/ano acima da
    alternativa USDC); acima, q=((B0+delta)/(B0+premio))^-4.
    premio em {0;0,5;1;2}%/ano. premio=0 e o tomador fungivel
    puro: qualquer delta o coloca acima da alternativa.
(iii) penhasco: q=1 se delta<=premio, q=0,2 acima (80% foge
    para USDC, 20% cativo). Mesmo premio varrido.

SEGUNDA CORRECAO (a 04:43 e a primeira versao desta rodada):
a receita do delta tambem encolhe com a fuga. Em 04:43 q so
encolhia o pool M; a receita era delta*D integral mesmo com
80% dos tomadores fora -- subsidio crescendo sem pagador.
Aqui receita por unidade de demanda = delta*q (volume de
emprestimos = q*D), s*D_elegivel = delta*q*D no direcionado
e spread efetivo = 1,19+delta*q no geral. Onde q=1 (delta
abaixo do premio) nada muda; onde q<1, 04:43 superestimava.

Mesma oferta/equilibrio de 02:43-04:43 (participacao absoluta,
tau=1 p.p., beneficio vs fiat -3,25%/ano, lambdas-base, M=10*q,
sangrias -50%/-75% em 24 meses, direcionado = delta carimbado
ao subsidio marginal; geral = spread para todos). Delta minimo para
D_final=0,50 e 0,74 no leve/-50 (direcionado e geral), e
direcionado no forte/-50 e leve/-75.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.325,35 as 08:11 UTC de 14/12, exchange de referência BTC/USDT via
feed de mercado; fiat so termometro), nao evidencia historica. Nenhuma
moeda inventada tem compradores nem tomadores hoje; premio e
eps sao hipoteses declaradas, nao precos nem medicoes.
"""
import json
from pathlib import Path

import math

import borrower_extra
from escrow_offer import NET_SPREAD
from fiat_alternative import TAU, benefit_vs_fiat
from holder_subsidy import DESIGNS
from lambda_segment import INTENSITIES, SEGMENTS, bisect_min

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "borrower_ceiling_2026-12-14.json")
B0 = 0.0447  # borrow total USDC de referencia (genese, 13/12 08:13)


def make_q(family, param):
    if family == "potencia_corrigida":
        return lambda delta, _eps: ((B0 + delta) / B0) ** (-param)
    if family == "teto_suave":
        def q(delta, _eps):
            if delta <= param:
                return 1.0
            return ((B0 + delta) / (B0 + param)) ** (-4.0)
        return q
    if family == "penhasco":
        return lambda delta, _eps: 1.0 if delta <= param else 0.2
    raise ValueError(family)


SCENARIOS = ([("potencia_corrigida", e) for e in (0.5, 1.0, 2.0, 4.0)]
             + [("teto_suave", p) for p in (0.0, 0.005, 0.01, 0.02)]
             + [("penhasco", p) for p in (0.0, 0.005, 0.01, 0.02)])


ELIGIBLE = DESIGNS["marginal"]


def month_q(benefits, weights, lam, delta, mode, p_t, kw):
    """Como borrower_extra.month, mas receita = delta*q."""
    q = borrower_extra.q_factor(delta, 0.0)
    m_eff = 10.0 * q
    rev = delta * q  # por unidade de demanda D
    if mode == "geral":
        terms = [(weights[k], benefits[k] + lam[k],
                  k in ELIGIBLE) for k in weights]
        d, fee, hy, elig, capped = borrower_extra.equilibrium(
            m_eff, p_t, terms, NET_SPREAD + rev, kw)
        s = None
    else:
        s = 0.0
        for _ in range(80):
            terms = [(weights[k],
                      benefits[k] + lam[k]
                      + (s if k in ELIGIBLE else 0.0),
                      k in ELIGIBLE) for k in weights]
            d, fee, hy, elig, capped = borrower_extra.equilibrium(
                m_eff, p_t, terms, NET_SPREAD, kw)
            s_new = rev * d / elig if elig > 0 else 0.0
            if abs(s_new - s) < 1e-10:
                s = s_new
                break
            s = 0.5 * s + 0.5 * s_new
        terms = [(weights[k],
                  benefits[k] + lam[k]
                  + (s if k in ELIGIBLE else 0.0),
                  k in ELIGIBLE) for k in weights]
        d, fee, hy, elig, capped = borrower_extra.equilibrium(
            m_eff, p_t, terms, NET_SPREAD, kw)
    part = {k: weights[k] / (1 + math.exp(
        -(benefits[k] + lam[k]
          + ((s or 0.0) if (mode == "direcionado"
                            and k in ELIGIBLE) else 0.0)
          + hy - fee) / TAU)) for k in weights}
    return {"demanda": d, "taxa_detentor_aa": fee,
            "rendimento_spread_aa": hy, "demanda_elegivel": elig,
            "subsidio_s_aa": s, "M_efetivo": m_eff,
            "q_volume": q, "teto_fisico": capped,
            "participacao_por_segmento": part}


def sweep(benefits, weights, lam, mode, kw, drop):
    rows = []
    for i in range(25):
        delta = i * 0.0025
        r = month_q(benefits, weights, lam, delta, mode,
                    1 - drop, kw)
        rows.append({"delta_aa": round(delta, 4),
                     "custo_total_tomador_aa": round(B0 + delta, 4),
                     "q_volume": round(r["q_volume"], 4),
                     "M_efetivo": round(r["M_efetivo"], 3),
                     "D_final": round(r["demanda"], 4),
                     "subsidio_s_aa": (round(r["subsidio_s_aa"], 5)
                                       if r["subsidio_s_aa"] is not None
                                       else None)})
    best = max(rows, key=lambda x: x["D_final"])
    cell = {"varredura_delta": rows, "D_final_maximo": best["D_final"],
            "delta_no_maximo_aa": best["delta_aa"]}
    for target in (0.50, 0.74):
        cross = None
        for i in range(1, len(rows)):
            if rows[i - 1]["D_final"] < target <= rows[i]["D_final"]:
                cross = bisect_min(
                    lambda dl, mode=mode, kw=kw, drop=drop,
                    target=target: month_q(
                        benefits, weights, lam, dl, mode,
                        1 - drop, kw)["demanda"] >= target,
                    rows[i - 1]["delta_aa"], rows[i]["delta_aa"])
                break
        cell[f"delta_min_D_{target}"] = cross
    return cell


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    clients = [c for c in fwd["clients"] if not c["bankrupt"]]
    holdings = {}
    for c in clients:
        holdings[c["kind"]] = holdings.get(c["kind"], 0.0) + \
            c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
    tot = sum(holdings.values())
    weights = {k: v / tot for k, v in holdings.items()}
    benefits = benefit_vs_fiat()
    lam = SEGMENTS["base"]

    out = {"rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "spread_liquido_aa": NET_SPREAD,
           "borrow_total_referencia_aa": B0,
           "reguas_frescas_2026-12-14": {
               "usdc_borrow_l2_aa": 0.0426,
               "usdc_supply_l2_aa": 0.0325,
               "usdc_borrow_base_aa": 0.0453,
               "usdc_supply_base_aa": 0.0330,
               "wrapped_btc_borrow_reference_chain_core_aa": 0.0031,
               "wrapped_btc_supply_reference_chain_core_aa": 0.0001},
           "correcao": "1,19% e spread borrow-supply, nao custo "
                       "total do tomador (4,47%); denominador da "
                       "elasticidade de 04:43 estava errado"}

    results = {}
    for name, kw, drop, modes in (
            ("leve_-50", INTENSITIES["combinado_leve"], 0.5,
             ("direcionado", "geral")),
            ("forte_-50", INTENSITIES["combinado_forte"], 0.5,
             ("direcionado",)),
            ("leve_-75", INTENSITIES["combinado_leve"], 0.75,
             ("direcionado",))):
        entry = {}
        for family, param in SCENARIOS:
            borrower_extra.q_factor = make_q(family, param)
            for mode in modes:
                entry[f"{mode}_{family}_{param}"] = sweep(
                    benefits, weights, lam, mode, kw, drop)
        results[name] = entry
    out["tomador_com_teto"] = results
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for name, entry in results.items():
        for key, cell in entry.items():
            print(name, key, "Dmax", cell["D_final_maximo"],
                  "@delta", cell["delta_no_maximo_aa"],
                  "delta_0.50", cell["delta_min_D_0.5"],
                  "delta_0.74", cell["delta_min_D_0.74"])


if __name__ == "__main__":
    main()
