"""BitChem: contaminacao reputacional do livro com premio (07:13, 14/12).

Proximo passo deixado em 06:43: se o livro com premio for percebido como
"livro dos congelaveis", quanto cai a alocacao de poupador/comerciante em
NIV/sNIV, e o subsidio (regua f x premio x (1-lambda) >= 0,99 p.p./ano)
compensa a perda de demanda dos perfis limpos?

Metodo: contrafactual sobre os 300 clientes do estado forward atual
(somente leitura; o estado oficial nao muda alem do avanco da rodada).
Replica a funcao de utilidade de nanocosm_forward.py sem ruido e soma uma
penalidade de estigma s (unidades de utilidade, hipotese declarada) sobre
NIV/sNIV, ponderada por sensibilidade de cada personalidade (hipotese
declarada: comerciante 1,0; poupador/conservador 0,8; fundo 0,6;
tomador 0,2; arbitrador 0,1; especulador 0,05; maximalista 0).
Escala de referencia: a penalidade atual de premium no modelo e
premium*6 (~0,19); s=0,25 equivale a ~4,2 p.p. de premium.
Compensacao via rendimento: na utilidade, rendimento entra como
yh*exp_ret*4, logo o rendimento extra que anula o estigma e
s*sensibilidade/(4*yh). Compara com os 0,99 p.p. da regua -- que ja tem
destino (financiar a estabilidade); desvia-lo ao poupador e dupla contagem.

Ancora real (termometro, nao evidencia sobre a NIV): apos as sancoes de
2022 ao Tornado Cash, transacoes diarias cairam 97%/91% nos contratos e
48% em todo o setor de privacidade rede de contratos de referência, embora ~70% do volume
pre-sancoes fosse nao ilicito (Cambridge Judge, 2026; Fed de St. Louis);
usuarios legitimos fugiram e migraram para prova de inocencia (Railgun
13%->71% do setor, 2022-2025). Em protocolos de privacidade sem triagem,
99-100% do volume estavel e a stablecoin CDP de referência, a que nao congela (análise pública on-chain).
Marco zero: cenario hipotetico declarado sobre o estado de hoje.
"""
import json, math
from pathlib import Path
from nanocosm import PERSONALITIES, ASSETS

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state/simulator_state/stigma_contamination_2026-12-14.json"

SENS = {"comerciante": 1.0, "poupador": 0.8, "conservador": 0.8,
        "fundo": 0.6, "tomador": 0.2, "arbitrador": 0.1,
        "especulador": 0.05, "maximalista": 0.0}
CLEAN = ("poupador", "comerciante", "conservador", "fundo")
SUBSIDY_PP = 0.99  # regua de 06:13/06:43, ja destinada a estabilidade


def target_weights(kind, premium, stigma):
    ra, sp, yh, mo, lq = PERSONALITIES[kind]
    perceived_vol = {"BTC": 0.49, "NIV": 0.17, "VOL": 1.05, "sNIV": 0.16, "bNIV": 0.25}
    exp_ret = {"BTC": 0.10, "NIV": 0.0, "VOL": 0.05, "sNIV": 0.027, "bNIV": 0.01}
    util = {}
    for a in ASSETS:
        u = (yh * exp_ret[a] * 4 - ra * perceived_vol[a] ** 2 * 2
             + sp * (0.5 - perceived_vol[a])
             - lq * (0.3 if a in ("sNIV", "bNIV") else 0))
        if a == "NIV":
            u -= premium * 6
        if a == "bNIV" and premium > -0.01:
            u -= 1.0
        if a in ("NIV", "sNIV"):
            u -= stigma * SENS[kind]
        util[a] = u
    mx = max(util.values())
    exps = {a: math.exp((util[a] - mx) * 2.2) for a in ASSETS}
    tot = sum(exps.values())
    return {a: exps[a] / tot for a in ASSETS}


def demand(clients, premium, stigma):
    """Alocacao-alvo ponderada por riqueza em NIV+sNIV, total e por perfil."""
    by_kind, tot_w, tot_d = {}, 0.0, 0.0
    for c in clients:
        if c["bankrupt"]:
            continue
        w = target_weights(c["kind"], premium, stigma)
        d = c["wealth"] * (w["NIV"] + w["sNIV"])
        tot_w += c["wealth"]; tot_d += d
        k = by_kind.setdefault(c["kind"], [0.0, 0.0])
        k[0] += c["wealth"]; k[1] += d
    return tot_d / tot_w, {k: v[1] / v[0] for k, v in by_kind.items()}


def main():
    fwd = json.loads((BASE / "state/simulator_state/nanocosm_forward.json").read_text())
    clients, premium = fwd["clients"], fwd["premium"]
    base_total, base_kind = demand(clients, premium, 0.0)
    out = {"rodada_forward": fwd["rounds"], "btc_usd_termometro": fwd["last_btc_usd"],
           "premium": round(premium, 4),
           "penalidade_premium_utilidade": round(premium * 6, 3),
           "demanda_base_niv_sniv": round(base_total, 4),
           "demanda_base_por_perfil": {k: round(v, 4) for k, v in base_kind.items()},
           "varredura_estigma": {}, "compensacao_rendimento": {}}
    for s in (0.1, 0.25, 0.5, 1.0):
        tot, kind = demand(clients, premium, s)
        out["varredura_estigma"][str(s)] = {
            "equivale_premium_pp": round(s / 6 * 100, 2),
            "demanda_total": round(tot, 4),
            "queda_total_pct": round((tot / base_total - 1) * 100, 1),
            "queda_por_perfil_pct": {k: round((kind[k] / base_kind[k] - 1) * 100, 1)
                                     for k in base_kind},
        }
    # Rendimento extra (p.p./ano em sNIV) que anula o estigma, por perfil,
    # e o estigma maximo que os 0,99 p.p. da regua comprariam.
    for kind in CLEAN:
        yh = PERSONALITIES[kind][2]
        out["compensacao_rendimento"][kind] = {
            "yield_hunger": yh, "sensibilidade": SENS[kind],
            "pp_para_anular_s0.25": round(0.25 * SENS[kind] / (4 * yh) * 100, 2),
            "pp_para_anular_s0.5": round(0.5 * SENS[kind] / (4 * yh) * 100, 2),
            "estigma_maximo_com_0.99pp": round(SUBSIDY_PP / 100 * 4 * yh / SENS[kind], 3),
        }
    # Estresse ancorado no setor real: a demanda limpa (quem financia o
    # livro via NIV/sNIV) cai 48% (setor de privacidade pos-sancoes) ou
    # 91% (contrato sancionado); tomadores com premio ficam, pois o
    # atributo vale mais para eles. O livro e limitado pelo financiamento:
    # f sobe ate o livro virar quase so o segmento com premio -- o estigma
    # se autorrealiza -- e a escala absoluta desaba.
    for drop in (0.48, 0.91):
        funding = 1 - drop            # financiamento limpo restante
        premium_vol = min(0.5, funding)  # f=0,5 original, racionado pelo fundo
        out.setdefault("estresse_ancorado", {})[str(drop)] = {
            "financiamento_restante_frac": round(funding, 3),
            "volume_com_premio_frac_do_livro_original": round(premium_vol, 3),
            "f_resultante": round(premium_vol / funding, 3),
            "subsidio_absoluto_frac_do_original": round(premium_vol / 0.5, 3),
        }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
