"""BitChem: lambda por segmento (03:13, 14/12).

Pergunta deixada em 02:43: lambda uniforme escondia a distribuicao.
Trocar "quanto vale a soberania em media" por "quanta gente precisa
valoriza-la": (i) lambdas declarados por personalidade do nanocosmo
(hipoteses, nao precos nem fatos), pesos = composicao da demanda
potencial do forward; (ii) mistura de dois pontos: fracao f da
demanda potencial com lambda alto, resto com lambda baixo, e f
minimo para D_final >= 0,50 e >= 0,74; (iii) fator de escala sobre
o vetor-base de segmentos.

Mesma oferta/equilibrio de fiat_alternative (02:43): participacao
absoluta logistica((beneficio + lambda_k + rendimento - taxa)/tau),
tau=1 p.p., beneficio vs fiat rendendo 3,3%/ano ~ -3,25%/ano,
rendimento sNIV sem dupla contagem, M=10, sangrias -50%/-75% em
24 meses, combinado leve e forte (e controle na mistura).

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.563,21 as 06:11 UTC de 14/12, exchange de referência BTC/USDT via
feed de mercado; fiat so termometro), nao evidencia historica. Nenhuma
moeda inventada tem compradores hoje; lambda por segmento e
hipotese declarada, nao medicao de demanda.
"""
import json
import math
from pathlib import Path

from escrow_offer import NET_SPREAD
from fiat_alternative import TAU, benefit_vs_fiat, fee_pi_cached

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "lambda_segment_2026-12-14.json")

# Hipoteses declaradas (%/ano): quem nao tem acesso bancario ou
# precifica congelamento/confisco alto paga lambda alto; quem tem
# conta em dolar rendendo paga pouco; tomador/arbitrador ~0 (usam
# a moeda como instrumento, nao como soberania).
SEGMENTS = {
    "base": {"maximalista": 0.10, "comerciante": 0.07,
             "conservador": 0.02, "poupador": 0.01, "fundo": 0.005,
             "especulador": 0.02, "tomador": 0.0, "arbitrador": 0.0},
    "nicho_puro": {"maximalista": 0.10, "comerciante": 0.07,
                   "conservador": 0.0, "poupador": 0.0, "fundo": 0.0,
                   "especulador": 0.0, "tomador": 0.0,
                   "arbitrador": 0.0},
    "amplo": {"maximalista": 0.10, "comerciante": 0.07,
              "conservador": 0.05, "poupador": 0.04, "fundo": 0.03,
              "especulador": 0.03, "tomador": 0.01,
              "arbitrador": 0.01},
    "pessimista": {"maximalista": 0.05, "comerciante": 0.03,
                   "conservador": 0.005, "poupador": 0.0,
                   "fundo": 0.0, "especulador": 0.005,
                   "tomador": 0.0, "arbitrador": 0.0},
}
INTENSITIES = {
    "controle": dict(a=0.0, b=0.0, c=0.0),
    "combinado_leve": dict(a=0.4, b=0.02, c=0.0),
    "combinado_forte": dict(a=0.8, b=0.04, c=0.4),
}


def equilibrium(m0, p_t, terms, a, b, c):
    """terms: lista (peso, beneficio+lambda). D* mensal."""
    def gap(d):
        fee, pi, d_max, _pool, _segs = fee_pi_cached(
            m0, p_t, max(d, 1e-9), a, b, c)
        if fee is None:
            return None, None, d_max
        hy = max(0.0, NET_SPREAD - 2 * max(pi, 0.0))
        part = sum(w / (1 + math.exp(-(v + hy - fee) / TAU))
                   for w, v in terms)
        return part - d, fee, hy
    lo, hi = 0.0, 1.0
    g_hi, fee_hi, _ = gap(hi)
    if g_hi is None:
        _f, _p, d_max, _pool, _s = fee_pi_cached(m0, p_t, 1.0, a, b, c)
        hi = min(1.0, 0.999 * d_max)
        g_hi, fee_hi, _ = gap(hi)
        if g_hi is not None and g_hi > 0:
            return hi, fee_hi, True
    for _ in range(50):
        mid = (lo + hi) / 2
        g, _fee, _hy = gap(mid)
        if g is None or g <= 0:
            hi = mid
        else:
            lo = mid
    d = (lo + hi) / 2
    _g, fee, _hy = gap(d)
    return d, fee, False


def run(terms, a, b, c, drop=0.5, months=24, m0=10):
    rows = []
    for t in range(months + 1):
        p_t = (1 - drop) ** (t / months)
        d, fee, capped = equilibrium(m0, p_t, terms, a, b, c)
        rows.append({"mes": t, "demanda": round(d, 4),
                     "taxa_detentor_aa": round(fee, 5),
                     "teto_fisico": capped})
    return {"linhas": rows, "demanda_inicial": rows[0]["demanda"],
            "demanda_final": rows[-1]["demanda"],
            "taxa_final_aa": rows[-1]["taxa_detentor_aa"]}


def segment_terms(benefits, weights, lam_by_kind, scale=1.0):
    return [(weights[k], benefits[k] + scale * lam_by_kind[k])
            for k in weights]


def mixture_terms(benefit, f, lam_hi, lam_lo):
    return [(f, benefit + lam_hi), (1 - f, benefit + lam_lo)]


def bisect_min(ok, lo, hi):
    if not ok(hi):
        return None
    for _ in range(28):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return round(hi, 4)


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
    benefit = sum(weights[k] * benefits[k] for k in weights)

    scenarios = {}
    for seg_name, lam in SEGMENTS.items():
        terms = segment_terms(benefits, weights, lam)
        mean_lam = sum(weights[k] * lam[k] for k in weights)
        for int_name, kw in INTENSITIES.items():
            for drop in (0.5, 0.75):
                key = f"{seg_name}_{int_name}_-{int(drop*100)}_M10"
                scenarios[key] = run(terms, drop=drop, **kw)
                scenarios[key]["lambda_medio_ponderado_aa"] = \
                    round(mean_lam, 5)

    # fator de escala sobre o vetor-base para segurar o nucleo
    scale_thresholds = {}
    for int_name, kw in INTENSITIES.items():
        for drop in (0.5, 0.75):
            entry = {}
            for target in (0.50, 0.74):
                entry[f"escala_min_D_final_{target}"] = bisect_min(
                    lambda s, kw=kw, drop=drop, target=target: run(
                        segment_terms(benefits, weights,
                                      SEGMENTS["base"], s),
                        drop=drop, **kw)["demanda_final"] >= target,
                    0.0, 5.0)
            scale_thresholds[f"{int_name}_-{int(drop*100)}_M10"] = entry

    # mistura de dois pontos: quanta gente com lambda alto basta?
    mixture = {}
    for int_name, kw in INTENSITIES.items():
        for lam_hi in (0.056, 0.08, 0.10, 0.15):
            for lam_lo in (0.0, 0.01, 0.02):
                entry = {}
                for target in (0.50, 0.74):
                    entry[f"f_min_D_final_{target}"] = bisect_min(
                        lambda f, kw=kw, lam_hi=lam_hi,
                        lam_lo=lam_lo, target=target: run(
                            mixture_terms(benefit, f, lam_hi, lam_lo),
                            drop=0.5, **kw)["demanda_final"] >= target,
                        0.0, 1.0)
                # D inicial/final com f = peso real max+comerciante
                f_nicho = weights["maximalista"] + weights["comerciante"]
                r = run(mixture_terms(benefit, f_nicho, lam_hi, lam_lo),
                        drop=0.5, **kw)
                entry["f_nicho_max_comerciante"] = round(f_nicho, 4)
                entry["D_inicial_em_f_nicho"] = r["demanda_inicial"]
                entry["D_final_em_f_nicho"] = r["demanda_final"]
                mixture[f"{int_name}_-50_M10_hi{lam_hi:.1%}"
                        f"_lo{lam_lo:.0%}"] = entry

    res = {"rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "beneficio_medio_vs_fiat_aa": round(benefit, 5),
           "composicao_demanda_potencial": {
               k: round(v, 4) for k, v in weights.items()},
           "lambda_por_segmento_hipoteses": SEGMENTS,
           "cenarios_segmento": scenarios,
           "limiares_escala_base": scale_thresholds,
           "mistura_dois_pontos": mixture}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print("pesos:", {k: round(v, 3) for k, v in weights.items()})
    for name, r in scenarios.items():
        print(f"{name}: lam_med={r['lambda_medio_ponderado_aa']:.2%} "
              f"D0={r['demanda_inicial']:.3f} "
              f"D24={r['demanda_final']:.3f} "
              f"taxa24={r['taxa_final_aa']:.2%}/ano")
    print("escala base:", json.dumps(scale_thresholds, indent=1))
    print("mistura:", json.dumps(mixture, indent=1))


if __name__ == "__main__":
    main()
