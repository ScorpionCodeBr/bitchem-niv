"""BitChem: utilizacao real e fracao do segmento com premio (05:43, 14/12).

Proximo passo deixado em 05:13. Duas correcoes de realismo sobre
receita = delta*q (por unidade de demanda D):
(1) UTILIZACAO u: emprestimos = u*q*D, u em {0,81;0,85;0,88;1}
    (USDC protocolo de lending de referência observado 14/12: 85,2% uma L2, 81,5% outra L2).
    Receita = delta*u*q.
(2) FRACAO f: so f do volume de tomadores tem premio p
    (valoriza dever em NIV acima de USDC); o resto e fungivel
    (premio 0). Penhasco de 05:13: q=1 se delta<=premio, 0,2 acima.
    Dois desenhos de livro:
    - livro_unico: delta cobrado de todos. q_ef = f*q_p+(1-f)*q_0
      (q_0=0,2 se delta>0), M=10*q_ef, receita=delta*u*q_ef.
    - livros_segmentados: delta so no livro com premio (produto
      distinto: nao congelavel/nativo); fungivel paga taxa-base e
      fica (q=1), M=10, receita=delta*u*f*q_p.
    f em {0,1;0,25;0,5;1}, p em {0,5;1;2}%/ano.
Cenario leve/-50, direcionado, mesma oferta/equilibrio de
02:43-05:13. Marco zero: hipotese declarada ancorada no BTC real
de hoje (US$ 46.947,62 as 08:41 UTC de 14/12, exchange de referência BTC/USDT via
feed de mercado; fiat so termometro), nao evidencia historica. Nenhuma
moeda inventada tem tomadores hoje; u e observado no mercado fiat,
f e p sao hipoteses declaradas.
"""
import json, math
from pathlib import Path
import borrower_extra
from escrow_offer import NET_SPREAD
from fiat_alternative import TAU, benefit_vs_fiat
from holder_subsidy import DESIGNS
from lambda_segment import INTENSITIES, SEGMENTS, bisect_min

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state/simulator_state/borrower_utilization_2026-12-14.json"
ELIGIBLE = DESIGNS["marginal"]


def month(benefits, weights, lam, delta, u, f, p, book, kw, drop):
    q_p = 1.0 if delta <= p else 0.2
    if book == "livro_unico":
        q_0 = 1.0 if delta == 0 else 0.2
        q_ef = f * q_p + (1 - f) * q_0
        rev = delta * u * q_ef
    else:  # segmentados
        q_ef = 1.0
        rev = delta * u * f * q_p
    m_eff = 10.0 * q_ef
    s = 0.0
    for _ in range(80):
        terms = [(weights[k], benefits[k] + lam[k] + (s if k in ELIGIBLE else 0.0),
                  k in ELIGIBLE) for k in weights]
        d, fee, hy, elig, capped = borrower_extra.equilibrium(
            m_eff, 1 - drop, terms, NET_SPREAD, kw)
        s_new = rev * d / elig if elig > 0 else 0.0
        if abs(s_new - s) < 1e-10:
            s = s_new; break
        s = 0.5 * s + 0.5 * s_new
    return {"demanda": d, "subsidio_s_aa": s, "M_efetivo": m_eff,
            "receita_por_D_aa": rev}


def sweep(benefits, weights, lam, u, f, p, book, kw, drop=0.5):
    rows = []
    for i in range(41):
        delta = i * 0.00125
        r = month(benefits, weights, lam, delta, u, f, p, book, kw, drop)
        rows.append({"delta_aa": round(delta, 5), "D_final": round(r["demanda"], 4)})
    best = max(rows, key=lambda x: x["D_final"])
    cross = None
    for i in range(1, len(rows)):
        if rows[i-1]["D_final"] < 0.50 <= rows[i]["D_final"]:
            cross = bisect_min(
                lambda dl: month(benefits, weights, lam, dl, u, f, p, book, kw, drop)["demanda"] >= 0.50,
                rows[i-1]["delta_aa"], rows[i]["delta_aa"])
            break
    return {"D_final_maximo": best["D_final"], "delta_no_maximo_aa": best["delta_aa"],
            "delta_min_D_0.5": cross, "varredura": rows}


def main():
    fwd = json.loads((BASE / "state/simulator_state/nanocosm_forward.json").read_text())
    clients = [c for c in fwd["clients"] if not c["bankrupt"]]
    holdings = {}
    for c in clients:
        holdings[c["kind"]] = holdings.get(c["kind"], 0.0) + c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
    tot = sum(holdings.values())
    weights = {k: v / tot for k, v in holdings.items()}
    benefits, lam, kw = benefit_vs_fiat(), SEGMENTS["base"], INTENSITIES["combinado_leve"]
    out = {"rodada_forward": fwd["rounds"], "btc_usd_termometro": fwd["last_btc_usd"],
           "cenario": "leve/-50 direcionado", "resultados": {}}
    # (1) so utilizacao: f=1, p grande (q=1 na faixa)
    for u in (1.0, 0.88, 0.85, 0.81):
        out["resultados"][f"so_utilizacao_u{u}"] = sweep(benefits, weights, lam, u, 1.0, 0.05, "livros_segmentados", kw)
    # (2) fracao x premio, u=0,85, dois livros
    for book in ("livro_unico", "livros_segmentados"):
        for f in (0.1, 0.25, 0.5, 1.0):
            for p in (0.005, 0.01, 0.02):
                out["resultados"][f"{book}_f{f}_p{p}"] = sweep(benefits, weights, lam, 0.85, f, p, book, kw)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in out["resultados"].items():
        print(k, "Dmax", v["D_final_maximo"], "@", v["delta_no_maximo_aa"], "delta_0.50", v["delta_min_D_0.5"])


if __name__ == "__main__":
    main()
