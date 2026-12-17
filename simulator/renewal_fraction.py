"""BitChem: fracao fixa do pool na venda da VOL (rodada 2026-12-13 07:43).

Candidata 1 da rodada 07:13. O strike absoluto (K=3,667) zerou o haircut
no crash+recuperacao, mas no caminho plano a call vira ATM sobre o pool
inteiro: premio 0,96/ano por NIV, que nenhum comprador paga tendo perp
com funding ~0 como alternativa. Hipotese: vender so uma fracao fixa f
do pool por ano (call sobre f*V, strike f*K_abs, pausa se V<2,5) mantem
premio relevante sem vender o pool inteiro.

Aviso de desenho: com payoff linear em f, premio/reserva/payoff escalam
quase linearmente; o teste mede o trade-off reserva x custo ao comprador
x residuo do tomador, e o premio por nocional contra a regua real de
funding do perp. Mesmos 5 caminhos declarados de renewal.py, sigma
0,666 e sensibilidade 0,49. Cenarios sao hipoteses, nao evidencia.
"""
import json
from pathlib import Path

from renewal import PATHS
from two_layer import bs_call

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "renewal_fraction_2026-12-13.json")
K_ABS = 4.0 - 1 / 3
PAUSE_BELOW = 2.5
FRACTIONS = [1.0, 1 / 3, 1 / 12, 1 / 52]


def run(path, sigma=0.666, f=1 / 12):
    v, reserve, premia, buyer_pnl, sales = 4.0, 0.0, [], 0.0, 0
    for r in path:
        price, k = 0.0, None
        if v >= PAUSE_BELOW:
            k = f * K_ABS
            price = f * bs_call(v, K_ABS, sigma, 1.0)
            premium = price - f * max(v - K_ABS, 0.0)
            reserve += premium
            premia.append(round(premium, 4))
            sales += 1
        v *= (1 + r)
        reserve *= (1 + r)
        if k is not None:
            payoff = min(f * max(v - K_ABS, 0.0), v)
            v -= payoff
            buyer_pnl += payoff - price
    senior = min(1.0, v + reserve)
    return {"vendas": sales, "premia_por_venda": premia,
            "pool_final": round(v, 4), "reserva_final": round(reserve, 4),
            "senior_recebe": round(senior, 4),
            "haircut_senior_pct": round(100 * (1 - senior), 2),
            "tomador_residuo": round(max(v - 1.0, 0.0), 4),
            "comprador_pnl_acumulado": round(buyer_pnl, 4)}


def main():
    rows = {}
    for name, path in PATHS.items():
        rows[name] = {f"f_{f:.4f}": run(path, f=f) for f in FRACTIONS}
        rows[name]["f_1/12_sigma_049"] = run(path, sigma=0.49, f=1 / 12)
        print(name)
        for m, r in rows[name].items():
            print(" ", m, json.dumps(r, ensure_ascii=False))
    OUT.write_text(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
