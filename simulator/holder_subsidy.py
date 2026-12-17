"""BitChem: subsidio ao detentor como compra de largura (03:43, 14/12).

Pergunta deixada em 03:13: largura vence intensidade; o nicho
maximalista+comerciante segura ~0,33-0,36, nao o nucleo de 0,74.
Desenho que paga o detentor mirando o segmento marginal: quanto de
subsidio (%/ano sobre D) move D_final de ~0,36 para 0,50 (e 0,74) no
combinado leve/forte, sangria -50% (e -75% no leve), e quem paga?

Tres desenhos, mesma oferta/equilibrio de 02:43/03:13 (participacao
absoluta, tau=1 p.p., beneficio vs fiat rendendo -3,25%/ano, lambdas
base por segmento, rendimento sNIV sem dupla contagem, M=10):
(i) uniforme: todo detentor recebe s %/ano alem do rendimento do
spread; (ii) direcionado marginal: so conservador/poupador/fundo/
especulador (lambda base 0,5-2%/ano) recebem s; nicho e
tomador/arbitrador nao; (iii) direcionado amplo: todos exceto o
nicho maximalista/comerciante.
Custo contabil: custo_aa_sobre_D = s * D_elegivel_participante / D
(no mes final e no inicial); custo sobre demanda potencial =
s * D_elegivel_participante. Fontes pagadoras comparadas com o
custo: spread liquido real do tomador (1,19%/ano, ja comprometido
com escrow/rendimento), capital VOL no nanocosmo forward
(alocacao emergente), e emissao (imposto sobre o proprio detentor:
uniforme financiado por emissao e neutro por construcao; so o
direcionado redistribui do nicho para o marginal).

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.485,87 as 06:59 UTC de 14/12, reference exchange BTC/USDT via
market-data feed; fiat so termometro), nao evidencia historica. Nenhuma
moeda inventada tem compradores hoje; lambda e subsidio sao
hipoteses/parametros declarados, nao precos.
"""
import json
import math
from pathlib import Path

from escrow_offer import NET_SPREAD
from fiat_alternative import TAU, benefit_vs_fiat, fee_pi_cached
from lambda_segment import INTENSITIES, SEGMENTS, bisect_min

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "holder_subsidy_2026-12-14.json")

DESIGNS = {
    "uniforme": None,  # todos elegiveis
    "marginal": {"conservador", "poupador", "fundo", "especulador"},
    "amplo_sem_nicho": {"conservador", "poupador", "fundo",
                        "especulador", "tomador", "arbitrador"},
    "so_nicho_controle": {"maximalista", "comerciante"},
}


def equilibrium_detail(m0, p_t, terms, a, b, c):
    """terms: lista (peso, beneficio+lambda+subsidio, elegivel).
    Devolve D, taxa, rendimento, D_elegivel_participante."""
    def parts(d):
        fee, pi, d_max, _pool, _segs = fee_pi_cached(
            m0, p_t, max(d, 1e-9), a, b, c)
        if fee is None:
            return None, None, None, d_max
        hy = max(0.0, NET_SPREAD - 2 * max(pi, 0.0))
        part = [(w / (1 + math.exp(-(v + hy - fee) / TAU)), elig)
                for w, v, elig in terms]
        return (sum(p for p, _e in part), fee, hy,
                sum(p for p, e in part if e))
    lo, hi = 0.0, 1.0
    g_hi = parts(hi)[0]
    if g_hi is None:
        _f, _p, d_max, _pool, _s = fee_pi_cached(m0, p_t, 1.0, a, b, c)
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


def run(benefits, weights, lam, eligible, subsidy, a, b, c,
        drop=0.5, months=24, m0=10):
    terms = [(weights[k],
              benefits[k] + lam[k]
              + (subsidy if eligible is None or k in eligible else 0.0),
              eligible is None or k in eligible)
             for k in weights]
    rows = []
    for t in range(months + 1):
        p_t = (1 - drop) ** (t / months)
        d, fee, hy, elig_d, capped = equilibrium_detail(
            m0, p_t, terms, a, b, c)
        rows.append({
            "mes": t, "demanda": round(d, 4),
            "taxa_detentor_aa": round(fee, 5),
            "rendimento_spread_aa": round(hy, 5),
            "demanda_elegivel": round(elig_d, 4),
            "custo_subsidio_sobre_D_aa": round(
                subsidy * elig_d / d, 5) if d > 0 else None,
            "custo_subsidio_sobre_potencial_aa": round(
                subsidy * elig_d, 5),
            "teto_fisico": capped})
    return {"linhas": rows, "demanda_inicial": rows[0]["demanda"],
            "demanda_final": rows[-1]["demanda"],
            "taxa_final_aa": rows[-1]["taxa_detentor_aa"],
            "custo_final_sobre_D_aa":
                rows[-1]["custo_subsidio_sobre_D_aa"],
            "custo_inicial_sobre_D_aa":
                rows[0]["custo_subsidio_sobre_D_aa"],
            "custo_final_sobre_potencial_aa":
                rows[-1]["custo_subsidio_sobre_potencial_aa"]}


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    clients = [cl for cl in fwd["clients"] if not cl["bankrupt"]]
    holdings, vol_alloc, wealth_tot = {}, 0.0, 0.0
    for cl in clients:
        holdings[cl["kind"]] = holdings.get(cl["kind"], 0.0) + \
            cl["wealth"] * (cl["w"]["NIV"] + cl["w"]["sNIV"])
        vol_alloc += cl["wealth"] * cl["w"]["VOL"]
        wealth_tot += cl["wealth"]
    tot = sum(holdings.values())
    weights = {k: v / tot for k, v in holdings.items()}
    benefits = benefit_vs_fiat()
    lam = SEGMENTS["base"]

    scenarios, thresholds = {}, {}
    for design, eligible in DESIGNS.items():
        for int_name in ("combinado_leve", "combinado_forte"):
            kw = INTENSITIES[int_name]
            for drop in ((0.5, 0.75) if int_name == "combinado_leve"
                         else (0.5,)):
                for s in (0.0, 0.01, 0.02, 0.033, 0.05):
                    key = (f"{design}_{int_name}_-{int(drop*100)}"
                           f"_M10_s{s:.1%}")
                    scenarios[key] = run(benefits, weights, lam,
                                         eligible, s, drop=drop, **kw)
                entry = {}
                for target in (0.50, 0.74):
                    s_min = bisect_min(
                        lambda s, eligible=eligible, kw=kw,
                        drop=drop, target=target: run(
                            benefits, weights, lam, eligible, s,
                            drop=drop, **kw)["demanda_final"] >= target,
                        0.0, 0.20)
                    entry[f"subsidio_min_D_final_{target}"] = s_min
                    if s_min is not None:
                        r = run(benefits, weights, lam, eligible,
                                s_min, drop=drop, **kw)
                        entry[f"custo_final_sobre_D_em_{target}"] = \
                            r["custo_final_sobre_D_aa"]
                        entry[f"custo_inicial_sobre_D_em_{target}"] = \
                            r["custo_inicial_sobre_D_aa"]
                        entry[f"D_inicial_em_{target}"] = \
                            r["demanda_inicial"]
                thresholds[f"{design}_{int_name}_-{int(drop*100)}_M10"] \
                    = entry

    res = {"rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "spread_liquido_real_aa": NET_SPREAD,
           "alocacao_vol_nanocosmo": round(vol_alloc / wealth_tot, 4),
           "demanda_potencial_sobre_riqueza": round(tot / wealth_tot, 4),
           "composicao_demanda_potencial": {
               k: round(v, 4) for k, v in weights.items()},
           "lambda_base_hipoteses": lam,
           "desenhos_elegiveis": {
               k: sorted(v) if v else "todos"
               for k, v in DESIGNS.items()},
           "limiares_subsidio": thresholds,
           "cenarios": scenarios}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print("pesos:", {k: round(v, 3) for k, v in weights.items()},
          "VOL/riqueza:", round(vol_alloc / wealth_tot, 4),
          "potencial/riqueza:", round(tot / wealth_tot, 4))
    for name, e in thresholds.items():
        print(name, json.dumps(e))
    for name, r in scenarios.items():
        if name.endswith("_s0.0%") or "_s3.3%" in name:
            print(f"{name}: D0={r['demanda_inicial']:.3f} "
                  f"D24={r['demanda_final']:.3f} "
                  f"taxa24={r['taxa_final_aa']:.2%} "
                  f"custo24/D={r['custo_final_sobre_D_aa']:.2%}")


if __name__ == "__main__":
    main()
