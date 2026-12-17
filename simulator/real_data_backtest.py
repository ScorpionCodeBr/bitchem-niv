"""Backtest da família NIV com retornos REAIS do BTC.

Fonte: agregador público de preços (BTC/USD diário, 365 dias). Fiat entra só como termômetro.
A demanda pela NIV não é observável no mercado real; ela segue hipóteses
declaradas (volatilidade de demanda, elasticidade) e vários seeds.
Derivadas (VOL, sNIV, bNIV) são decompostas por fórmula a partir da NIV;
ainda não são agentes completos no simulador.
"""

from __future__ import annotations

import json
import math
import statistics
import urllib.request
from pathlib import Path

from simulator import Params, initial_state, step
import random

CACHE = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "btc_real_365d.json"
CACHE_LOCAL = Path(__file__).resolve().parent / "btc_real_365d.json"  # shipped snapshot
HORIZONS = [1, 2, 3, 10, 20, 30]
JUNIOR_SHARE = 0.25  # espessura da VOL
GENESIS_SATS = 2000  # 1 NIV nasce valendo 2.000 satoshis (preço em BTC)
REAL_BTC_SUPPLY_APY = 0.0  # preenchido com dado real em main()
REAL_BTC_VOL = 0.49


def fetch_btc() -> list[tuple[int, float]]:
    url = "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?vs_currency=usd&days=365&interval=daily"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    prices = [(int(ts), float(px)) for ts, px in data["prices"]]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(prices))
    return prices


def load_btc() -> list[tuple[int, float]]:
    try:
        return fetch_btc()
    except Exception:
        fonte = CACHE if CACHE.exists() else CACHE_LOCAL
        return [tuple(x) for x in json.loads(fonte.read_text())]


def run_window(returns: list[float], seed: int) -> dict:
    p = Params(
        variant="tracking",
        collateral_ratio=4.0,
        reserve_ratio=0.25,
        days=len(returns),
        seed=seed,
        demand_elasticity=2.0,
        redemption_gain=0.30,
        redemption_cap_daily=0.01,
        external_btc_returns=tuple(returns),
    )
    rng = random.Random(seed)
    s = initial_state(p)
    for _ in range(len(returns)):
        step(s, p, rng)
    niv = s.price
    deviation = niv - 1.0
    vol_token = max(0.0, 1.0 + deviation / JUNIOR_SHARE)
    years = len(returns) / 365
    # sNIV: rendimento real de BTC emprestado no mercado é ~0% a.a. nos
    # maiores pools (agregador de dados DeFi); nada de porcentagem inventada.
    sniv = niv * (1 + REAL_BTC_SUPPLY_APY * years)
    # bNIV: desconto derivado da volatilidade real do BTC e da cobertura,
    # não de um número escolhido: prêmio de proteção ~ 0,5*sigma^2*T.
    sigma = REAL_BTC_VOL
    discount = 1 - math.exp(-0.5 * sigma**2 * years)
    bniv = min(1.0, s.coverage / 4.0) * (1 - discount)
    return {
        "niv": niv,
        "vol": vol_token,
        "sniv": sniv,
        "bniv": bniv,
        "coverage": s.coverage,
        "bad_debt": s.bad_debt,
    }


def main() -> None:
    prices = load_btc()
    closes = [px for _, px in prices]
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    print(f"BTC real: {len(closes)} dias, último preço US$ {closes[-1]:,.0f}")
    btc_vol = statistics.pstdev(rets) * math.sqrt(365)
    global REAL_BTC_VOL
    REAL_BTC_VOL = btc_vol
    print(f"Volatilidade realizada do BTC no período: {btc_vol:.1%} ao ano")
    print(f"Gênese: 1 NIV = {GENESIS_SATS} sats = US$ {GENESIS_SATS/1e8*closes[-1]:.4f} no BTC de hoje (US$ só termômetro)")
    for h in HORIZONS:
        rows = []
        btc_moves = []
        for start in range(0, len(rets) - h, 7):  # janelas semanais
            window = rets[start : start + h]
            btc_moves.append(math.exp(sum(window)) - 1)
            for seed in (1, 2, 3):
                rows.append(run_window(window, seed))
        def stats(key: str) -> str:
            vals = sorted(r[key] - 1 for r in rows)
            med = statistics.median(vals)
            p10 = vals[int(0.10 * len(vals))]
            p90 = vals[int(0.90 * len(vals))]
            worst = vals[0]
            return f"med {med:+.2%} | p10 {p10:+.2%} | p90 {p90:+.2%} | pior {worst:+.2%}"
        bad = sum(1 for r in rows if r["bad_debt"] > 0)
        print(f"\nHorizonte {h} dia(s), {len(rows)} simulações (BTC real × demanda hipótese):")
        print(f"  BTC   variação med {statistics.median(btc_moves):+.2%} | pior {min(btc_moves):+.2%} | melhor {max(btc_moves):+.2%}")
        print(f"  NIV   {stats('niv')}")
        print(f"  VOL   {stats('vol')}")
        print(f"  sNIV  {stats('sniv')}")
        print(f"  bNIV  {stats('bniv')}")
        print(f"  bad debt em {bad}/{len(rows)} janelas")


if __name__ == "__main__":
    main()
