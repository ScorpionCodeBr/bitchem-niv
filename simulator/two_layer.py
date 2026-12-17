"""BitChem: desenho em duas camadas (proposto na rodada 2026-12-13 05:43).

Por 1 NIV (crédito sênior = 1): pool de BTC vale V0 = cobertura (4,0).
- Núcleo travado do tomador (nêutron): camada júnior não negociável,
  absorve perdas depois da fatia fina e antes do sênior.
- VOL fina vendida (píon): fatia equity de espessura e (primeira perda),
  payoff = max(V - (V0 - e), 0). É uma CALL sobre o pool com strike
  K = V0 - e. Vendida pelo preço de Black-Scholes, o valor-tempo acima
  do NAV (e) é prêmio que vai para a reserva — vender o upside para
  financiar o colchão de queda.

Parâmetros inventados (tese): cobertura, e, prazo do contrato.
Réguas reais: volatilidade do BTC (sensibilidade declarada; passado
não é evidência, marco zero 2026-12-13), funding do perpétuo como
custo da alternativa do especulador, rendimento de BTC emprestado ~0.
Nenhum preço é inventado: o prêmio emerge de Black-Scholes sobre a
volatilidade-régua; os resultados de crise são aritmética de payoff.
"""
from __future__ import annotations

import json
import math
import random
import statistics
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "two_layer_2026-12-13.json")


def norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_call(s: float, k: float, sigma: float, t: float, r: float = 0.0) -> float:
    if t <= 0 or sigma <= 0:
        return max(s - k, 0.0)
    d1 = (math.log(s / k) + (r + 0.5 * sigma**2) * t) / (sigma * math.sqrt(t))
    d2 = d1 - sigma * math.sqrt(t)
    return s * norm_cdf(d1) - k * math.exp(-r * t) * norm_cdf(d2)


def analyse(coverage=4.0, equity=1 / 3, sigma=0.49, t=1.0, funding_aa=0.0055):
    """Por 1 NIV. equity = espessura da VOL fina vendida."""
    v0, k = coverage, coverage - equity
    price = bs_call(v0, k, sigma, t)
    premium = price - equity  # valor-tempo acima do NAV -> reserva
    # Crise instantânea: BTC cai x. CORREÇÃO (rodada 06:13): o prêmio é
    # guardado em BTC, logo cai junto — pool = (v0 + prêmio)*(1-x).
    # Tratá-lo como valor estável superestimava a proteção.
    def senior_haircut(drop, with_premium=True):
        pool = (v0 + (premium if with_premium else 0.0)) * (1 - drop)
        return max(0.0, 1.0 - pool)
    # Monte Carlo 1 ano, drift 0 (hipótese declarada), vol = régua.
    rng = random.Random(13)
    buyer_ret, hair_with, hair_without, wipe = [], [], [], 0
    for _ in range(20000):
        v = v0 * math.exp(-0.5 * sigma**2 * t + sigma * math.sqrt(t) * rng.gauss(0, 1))
        payoff = max(v - k, 0.0)
        buyer_ret.append(payoff / price - 1)
        if payoff == 0:
            wipe += 1
        hair_with.append(max(0.0, 1.0 - v * (1 + premium / v0)))
        hair_without.append(max(0.0, 1.0 - v))
    return {
        "coverage": coverage, "equity_thickness": round(equity, 4),
        "sigma_ruler": sigma, "term_years": t,
        "bs_price_per_niv": round(price, 4),
        "premium_to_reserve_per_niv": round(premium, 4),
        "premium_pct_of_senior_per_year": round(premium * 100, 2),
        "premium_pct_of_equity_capital": round(premium / equity * 100, 1),
        "buyer_wipeout_pct_mc": round(wipe / 200, 1),
        "buyer_median_return_pct_mc": round(statistics.median(buyer_ret) * 100, 1),
        "senior_haircut_btc_-50%_with": round(senior_haircut(0.50), 4),
        "senior_haircut_btc_-75%_with": round(senior_haircut(0.75), 4),
        "senior_haircut_btc_-75%_without": round(senior_haircut(0.75, False), 4),
        "senior_haircut_btc_-80%_with": round(senior_haircut(0.80), 4),
        "mc_senior_haircut_any_pct_with": round(
            100 * sum(h > 0 for h in hair_with) / len(hair_with), 2),
        "mc_senior_haircut_any_pct_without": round(
            100 * sum(h > 0 for h in hair_without) / len(hair_without), 2),
        "perp_funding_ruler_aa": funding_aa,
    }


def main():
    rows = []
    for sigma in (0.30, 0.49, 0.70):
        rows.append(analyse(sigma=sigma))
    for equity in (0.25, 1 / 3, 0.5, 1.0):
        rows.append(analyse(equity=equity))
    for t in (0.25, 0.5):
        rows.append(analyse(t=t))
    OUT.write_text(json.dumps(rows, indent=1))
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
