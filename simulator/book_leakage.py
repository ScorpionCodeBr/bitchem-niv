"""BitChem: vazamento/arbitragem entre livros segmentados (06:13, 14/12).

Proximo passo deixado em 05:43: o livro segmentado sobrevive a
arbitragem entre livros? O tomador com premio paga delta a mais pelo
produto distinto (nao congelavel/nativo em BTC). Se a elegibilidade
for imperfeita, uma fracao lambda do volume com premio escapa do
delta tomando no livro fungivel (perdendo parte do atributo, ou
obtendo-o por via indireta: tomar fungivel e trocar/encapsular).
Efeito: f_efetivo = f*(1-lambda); receita = delta*u*f_ef*q_p.
Testa lambda em {0;0,25;0,5;0,75} sobre os dois desenhos que fechavam
em 05:43 (f=0,5/p=2% e f=1/p=1%, u=0,85) e o custo de fiscalizacao
que anula o ganho: segmentar so vale se o custo de impedir o
vazamento (verificacao de elegibilidade, desenho do atributo como
excludente) for menor que a receita preservada.
Cenario leve/-50 direcionado, mesma oferta/equilibrio de 02:43-05:43.
Marco zero: hipotese declarada ancorada no BTC real de hoje
(US$ 46.951,06 as 09:11 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica. lambda e hipotese;
nenhuma moeda inventada tem tomadores hoje.
"""
import json
from pathlib import Path
import borrower_utilization as bu
from fiat_alternative import benefit_vs_fiat
from lambda_segment import INTENSITIES, SEGMENTS, bisect_min

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state/simulator_state/book_leakage_2026-12-14.json"


def sweep_f(benefits, weights, lam, u, f, p, kw):
    rows = []
    for i in range(41):
        delta = i * 0.00125
        r = bu.month(benefits, weights, lam, delta, u, f, p, "livros_segmentados", kw, 0.5)
        rows.append({"delta_aa": round(delta, 5), "D_final": round(r["demanda"], 4)})
    best = max(rows, key=lambda x: x["D_final"])
    cross = None
    for i in range(1, len(rows)):
        if rows[i - 1]["D_final"] < 0.50 <= rows[i]["D_final"]:
            cross = bisect_min(
                lambda dl: bu.month(benefits, weights, lam, dl, u, f, p,
                                    "livros_segmentados", kw, 0.5)["demanda"] >= 0.50,
                rows[i - 1]["delta_aa"], rows[i]["delta_aa"])
            break
    return {"D_final_maximo": best["D_final"], "delta_no_maximo_aa": best["delta_aa"],
            "delta_min_D_0.5": cross}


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
           "cenario": "leve/-50 direcionado, u=0,85, livros segmentados com vazamento",
           "resultados": {}}
    for f, p in ((0.5, 0.02), (1.0, 0.01), (0.5, 0.01), (0.25, 0.02)):
        for leak in (0.0, 0.25, 0.5, 0.75):
            f_ef = f * (1 - leak)
            out["resultados"][f"f{f}_p{p}_lambda{leak}"] = {
                "f_efetivo": f_ef, "produto_f_ef_x_p_pp": round(f_ef * p * 100, 3),
                **sweep_f(benefits, weights, lam, 0.85, f_ef, p, kw)}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in out["resultados"].items():
        print(k, "f_ef", v["f_efetivo"], "produto_pp", v["produto_f_ef_x_p_pp"],
              "Dmax", v["D_final_maximo"], "@", v["delta_no_maximo_aa"],
              "delta_0.50", v["delta_min_D_0.5"])


if __name__ == "__main__":
    main()
