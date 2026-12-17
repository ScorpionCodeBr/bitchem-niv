"""Custo de capital da VOL: quem compra o colchão, e por quanto?

Rodada anterior: VOL com resgate instantâneo REPROVOU (fuga drena o
colchão); VOL surplus/secundário passou na solvência. Faltou precificar:
que fatia das taxas ela precisa receber para existir, e sobra margem
para o tomador emitir NIV?

Identidade central: o payoff da VOL por 1 NIV sênior é max(V - 1, 0),
com V = valor do pool. Isso é literalmente uma CALL sobre o pool de BTC
com strike no crédito sênior. Com espessura f, V0 = 1/(1-f), capital
júnior J = f/(1-f), alavancagem instantânea 1/f sobre o BTC.

Três réguas reais (2026-12-13, buscadas na rodada; fiat só termômetro):
- volatilidade realizada do BTC (365d): 49% a.a.;
- funding do perpétuo BTC (uma exchange de derivativos; outras inacessíveis da máquina):
  -0,00036% por 8h, ou seja ~-0,4% a.a. sobre o nocional — alavancagem
  longa hoje não paga funding, recebe um trocado;
- rendimento real de BTC emprestado ~0% a.a. e de stablecoin emprestada
  2,6-5,0% a.a. (agregador de dados DeFi, pools > US$ 50M) — piso do que um tomador
  pagaria para emitir uma moeda estável.

Parâmetros que inventamos (preços emergem): espessura f, aversão a
risco gama do comprador, taxa de estabilidade s cobrada do tomador.
Nenhuma porcentagem de rendimento é escolhida: s* é resolvida da
condição de indiferença do comprador contra as alternativas reais.
"""

from __future__ import annotations

import json
import math
import random
import statistics
from pathlib import Path

BTC_VOL = 0.49            # realizada real 365d (backtest)
FUNDING_ANN = -0.004      # real 2026-12-13: -0,00036%/8h anualizado
STABLE_SUPPLY = (0.026, 0.050)  # real agregador de dados DeFi: piso do custo do tomador
_CACHE_LOCAL = Path(__file__).resolve().parent / "btc_real_365d.json"
CACHE = (_CACHE_LOCAL if _CACHE_LOCAL.exists() else
         Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "btc_real_365d.json")


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def call_time_value(thickness: float, years: float = 1.0, sigma: float = BTC_VOL) -> dict:
    """VOL vendida pelo NAV (intrínseco) entrega de graça o valor-tempo
    da call. Quanto vale esse presente, por unidade de capital júnior?"""
    pool = 1.0 / (1.0 - thickness)
    strike = 1.0
    junior = pool - strike
    d1 = (math.log(pool / strike) + 0.5 * sigma**2 * years) / (sigma * math.sqrt(years))
    d2 = d1 - sigma * math.sqrt(years)
    call = pool * _norm_cdf(d1) - strike * _norm_cdf(d2)  # r ~ 0: BTC emprestado rende ~0 real
    return {
        "thickness": thickness,
        "leverage": round(1.0 / thickness, 3),
        "junior_per_niv": round(junior, 3),
        "call_value": round(call, 4),
        "intrinsic_nav": round(junior, 4),
        "time_value_per_junior_capital": round((call - junior) / junior, 4),
    }


def required_fee(thickness: float, sigma: float = BTC_VOL) -> dict:
    """Taxa de estabilidade s* (sobre o sênior, tudo para a VOL) que
    iguala o retorno log mediano da VOL ao de segurar o mesmo capital
    em BTC puro, com drift zero declarado.

    Arrastamento log da alavancagem: 0,5*(sigma_vol^2 - sigma_btc^2),
    sigma_vol = sigma/f. Esse é o preço do risco extra para um
    comprador que compara medianas; especulador que quer alavancagem
    compara com o perpétuo, não com BTC puro (ver perp_comparison).
    """
    junior = thickness / (1.0 - thickness)
    sigma_vol = sigma / thickness
    drag = 0.5 * (sigma_vol**2 - sigma**2)  # por unidade de capital júnior/ano
    s_star = drag * junior  # taxa sobre o sênior (1 unidade) que paga o drag
    return {
        "thickness": thickness,
        "sigma_vol": round(sigma_vol, 3),
        "log_drag_per_junior_capital": round(drag, 4),
        "required_stability_fee_on_senior": round(s_star, 4),
        "vol_yield_if_borrower_pays_stable_supply_range": [
            round(STABLE_SUPPLY[0] / junior, 4), round(STABLE_SUPPLY[1] / junior, 4)],
    }


def perp_comparison(thickness: float, funding_ann: float = FUNDING_ANN) -> dict:
    """A alternativa real do especulador: mesma alavancagem via perpétuo.
    Custo = funding sobre o nocional. Se funding <= 0, o perpétuo domina
    a VOL sem taxa; a VOL só vence se pagar taxa ou se o funding virar.
    """
    leverage = 1.0 / thickness
    junior = thickness / (1.0 - thickness)
    pool = 1.0 / (1.0 - thickness)
    perp_cost_per_capital = funding_ann * pool / junior  # funding*nocional/capital
    return {
        "thickness": thickness,
        "leverage": round(leverage, 3),
        "perp_funding_cost_per_capital_ann": round(perp_cost_per_capital, 4),
        "note": "funding real ~0/negativo: perpétuo é a régua barata hoje; "
                "VOL precisa de taxa ou de funding positivo para competir",
    }


def simulate_certainty_equivalent(thickness: float, fee_on_senior: float,
                                  gamma: float = 0.5, paths: int = 4000,
                                  seed: int = 11) -> dict:
    """Checa a fórmula fechada em Monte Carlo (1 ano, drift zero, vol
    real). Equivalente certo CRRA da VOL com taxa vs BTC puro, mesmo
    capital. Taxa entra como fluxo contínuo sobre o sênior, somado ao
    payoff júnior (simplificação declarada: sem reinvestimento)."""
    rng = random.Random(seed)
    pool0 = 1.0 / (1.0 - thickness)
    junior0 = pool0 - 1.0
    vol_wealth, btc_wealth = [], []
    for _ in range(paths):
        z = rng.gauss(0, 1)
        btc_mult = math.exp(-0.5 * BTC_VOL**2 + BTC_VOL * z)
        payoff = max(pool0 * btc_mult - 1.0, 0.0) + fee_on_senior
        vol_wealth.append(max(payoff, 1e-9) / junior0)
        btc_wealth.append(btc_mult)

    def ce(ws: list[float]) -> float:
        if gamma == 1.0:
            return math.exp(statistics.mean(math.log(w) for w in ws))
        return statistics.mean(w ** (1 - gamma) for w in ws) ** (1 / (1 - gamma))

    return {
        "thickness": thickness,
        "fee_on_senior": fee_on_senior,
        "gamma": gamma,
        "ce_vol": round(ce(vol_wealth), 4),
        "ce_btc": round(ce(btc_wealth), 4),
        "median_vol": round(statistics.median(vol_wealth), 4),
        "median_btc": round(statistics.median(btc_wealth), 4),
        "vol_wipeout_share": round(sum(1 for w in vol_wealth if w <= fee_on_senior / junior0 + 1e-9) / paths, 4),
    }


def real_btc_windows(thickness: float, horizon: int = 180) -> dict:
    """VOL (sem taxa) vs BTC puro nas janelas reais de 180 dias do ano
    cacheado: o comprador teria ganhado ou perdido contra a régua?"""
    prices = [px for _, px in json.loads(CACHE.read_text())]
    pool0 = 1.0 / (1.0 - thickness)
    junior0 = pool0 - 1.0
    rows = []
    for start in range(0, len(prices) - horizon, 7):
        mult = prices[start + horizon] / prices[start]
        vol_mult = max(pool0 * mult - 1.0, 0.0) / junior0
        rows.append((mult - 1, vol_mult - 1))
    return {
        "thickness": thickness,
        "horizon_days": horizon,
        "windows": len(rows),
        "btc_median": round(statistics.median(r[0] for r in rows), 4),
        "vol_median": round(statistics.median(r[1] for r in rows), 4),
        "vol_worse_share": round(sum(1 for b, v in rows if v < b) / len(rows), 4),
    }


if __name__ == "__main__":
    out = {"call": [], "required_fee": [], "perp": [], "ce_check": [], "real_windows": []}
    for f in (0.25, 0.50, 0.75):
        out["call"].append(call_time_value(f))
        out["required_fee"].append(required_fee(f))
        out["perp"].append(perp_comparison(f))
        out["real_windows"].append(real_btc_windows(f))
    # Checagem: com s* da fórmula, mediana da VOL ~ mediana do BTC (f=0,75)
    s_star = required_fee(0.75)["required_stability_fee_on_senior"]
    out["ce_check"].append(simulate_certainty_equivalent(0.75, 0.0))
    out["ce_check"].append(simulate_certainty_equivalent(0.75, s_star))
    out["ce_check"].append(simulate_certainty_equivalent(0.75, STABLE_SUPPLY[1]))
    print(json.dumps(out, indent=1, ensure_ascii=False))
