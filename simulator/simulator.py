"""Simulador da stablecoin independente lastreada em BTC.

Ideia central:
- A moeda NÃO mira em fiat. Fiat entra só como índice externo de medição.
- O lastro é BTC sobrecolateralizado; o resgate é em BTC.
- O preço interno de resgate R (BTC/moeda) flutua devagar.
- O controlador mexe em juros de emissão e rendimento de travamento conforme
  o prêmio/desconto do mercado contra o preço interno.

Variantes:
- reflexive:      R cai quando há prêmio (lógica uma moeda reflexiva histórica clássica).
- tracking: R persegue devagar o preço de mercado em BTC/moeda
            (transfere volatilidade do BTC para tomadores/reserva).
- fixed:    R fixo em BTC/moeda (controle: herda volatilidade do BTC).
- unbacked: sem lastro; contração depende de títulos de contração críveis.

Isto é um modelo econômico agregado para prova de conceito, não um contrato
nem uma promessa de estabilidade. Demanda, liquidez e comportamento são
hipóteses explícitas nos cenários.
"""

from __future__ import annotations

import json
import math
import random
import statistics
from dataclasses import asdict, dataclass, field

# Fatia 19 (2026-12-17): constantes do nucleo vem do arquivo unico
# params_v1.py (mesma pasta), sem mudar valor numerico algum.
from params_v1 import get as _param_get


@dataclass
class Params:
    variant: str = "tracking"          # reflexive | tracking | fixed | unbacked
    collateral_ratio: float = 4.0      # cobertura inicial do cofre
    reserve_ratio: float = 0.25        # reserva de seguro / valor emitido
    days: int = 1825                   # 5 anos
    btc_vol: float = 0.45              # volatilidade anual do BTC vs índice
    btc_drift: float = 0.0
    demand_vol: float = 0.25           # volatilidade anual da demanda
    demand_drift: float = 0.0
    demand_mean_reversion: float = 0.002  # por dia, rumo ao nível inicial
    crash_day: int | None = None
    crash_size: float = 0.0            # ex.: -0.75
    crash_days: int = 365
    demand_shock_day: int | None = None
    demand_shock_size: float = 0.0     # ex.: -0.50 ou +1.00
    demand_shock_days: int = 90
    redemption_cap_daily: float = 0.005    # teto de variação de R por dia
    # abaixo disso, liquidação gradual; valor congelado em params_v1
    # ("cr_liquidacao" = 1.5, mesmo numero de antes da migracao)
    liquidation_ratio: float = _param_get("cr_liquidacao")
    seed: int = 1
    supply_gain: float = 0.35        # velocidade da oferta elástica
    max_daily_flow: float = 0.02     # teto de emissão/queima por dia
    redemption_gain: float = 0.10    # velocidade de R rumo ao mercado
    ema_speed: float = 0.001         # velocidade do ponto focal interno
    reserve_buyback_frac: float = 0.02  # fração da reserva usada/dia
    demand_elasticity: float = 0.0   # demanda reage a desconto/prêmio e juros
    burn_multiplier: float = 1.0     # controlador assimétrico: defesa > ataque
    external_btc_returns: tuple | None = None  # retornos reais do BTC (backtest)
    borrower_supply_daily_frac: float | None = None  # oferta de tomador novo/dia; None = max_daily_flow (premissa declarada, burst hard 2026-12-17: cenario de crise deve testar 0)


@dataclass
class State:
    day: int = 0
    btc: float = 100.0                 # preço do BTC no índice externo
    demand: float = 1_000_000.0        # valor que o público quer deter
    supply: float = 1_000_000.0        # moedas em circulação
    redemption_btc: float = 0.01       # R: BTC por moeda no resgate
    collateral_btc: float = 40_000.0   # BTC travado pelos tomadores
    reserve_btc: float = 2_500.0       # BTC do fundo de seguro
    bad_debt: float = 0.0              # moedas sem cobertura de resgate
    liquidated_coins: float = 0.0
    redeemed_coins: float = 0.0
    minted_coins: float = 0.0
    min_coverage: float = 4.0
    price_history: list[float] = field(default_factory=list)
    price_ema: float = 1.0  # ponto focal interno: média longa do próprio preço

    @property
    def price(self) -> float:
        """Preço da moeda no índice externo (só medição)."""
        return self.demand / self.supply

    @property
    def redemption_value(self) -> float:
        return self.redemption_btc * self.btc

    @property
    def coverage(self) -> float:
        """BTC do cofre / BTC prometido no resgate."""
        promised = self.supply * self.redemption_btc
        return self.collateral_btc / promised if promised > 0 else math.inf


def initial_state(p: Params) -> State:
    s = State()
    if p.variant == "unbacked":
        s.collateral_btc = 0.0
        s.reserve_btc = 0.0
        s.min_coverage = 0.0
    else:
        s.collateral_btc = p.collateral_ratio * s.supply * s.redemption_btc
        s.reserve_btc = p.reserve_ratio * s.supply * s.redemption_btc
        s.min_coverage = p.collateral_ratio
    s.price_history.append(s.price)
    return s


def _shock_factor(day: int, start: int | None, size: float, span: int) -> float:
    if start is None or size == 0 or day < start or day >= start + span:
        return 0.0
    return math.log1p(size) / span


def step(s: State, p: Params, rng: random.Random) -> None:
    s.day += 1

    # --- mundo externo: BTC e demanda (índice fiat só mede) ---
    if p.external_btc_returns is not None and s.day - 1 < len(p.external_btc_returns):
        btc_ret = p.external_btc_returns[s.day - 1]
    else:
        btc_ret = (
            (p.btc_drift - 0.5 * p.btc_vol**2) / 365
            + p.btc_vol / math.sqrt(365) * rng.gauss(0, 1)
            + _shock_factor(s.day, p.crash_day, p.crash_size, p.crash_days)
        )
    s.btc *= math.exp(btc_ret)

    demand_ret = (
        p.demand_drift / 365
        + p.demand_vol / math.sqrt(365) * rng.gauss(0, 1)
        + _shock_factor(
            s.day, p.demand_shock_day, p.demand_shock_size, p.demand_shock_days
        )
        + p.demand_mean_reversion * math.log(1_000_000.0 / s.demand)
    )
    if p.demand_elasticity:
        focal_premium = math.log(s.price / s.price_ema)
        demand_ret += p.demand_elasticity * (-0.02 * focal_premium)
    s.demand *= math.exp(demand_ret)

    price = s.price
    # Dois sinais distintos:
    # - premium_supply: preço vs média longa do próprio preço (ponto focal
    #   interno, sem fiat). Guia emissão/contração da oferta.
    # - premium_redemption: mercado em BTC/moeda vs preço interno de resgate.
    #   Guia o ajuste de R. Um crash do BTC eleva este prêmio sem que a
    #   demanda pela moeda tenha mudado; responder emitindo faria a moeda
    #   cair junto com o BTC no índice externo.
    premium = math.log(price / s.price_ema)
    premium_redemption = 0.0 if p.variant == "unbacked" else math.log(price / s.redemption_value)
    s.price_ema *= math.exp(p.ema_speed * premium)

    # --- controlador de juros ---
    borrow_rate = max(-0.20, min(0.50, 0.05 - 1.2 * premium))
    holder_yield = max(0.0, min(0.30, 0.02 - 1.0 * premium))

    # Arbitragem de emissão é fraca em crash do BTC (tomador não quer travar
    # BTC caindo); arbitragem de resgate é forte (piso). Por isso os pesos
    # do prêmio de resgate diferem entre emitir e queimar.
    mint_signal = premium + 0.3 * premium_redemption
    burn_signal = premium + 1.0 * premium_redemption

    # --- oferta elástica ---
    if mint_signal > 0.01:
        # Moeda escassa/cara: emitir contra BTC novo.
        borrower_cap = p.max_daily_flow if p.borrower_supply_daily_frac is None else p.borrower_supply_daily_frac
        mint_frac = min(p.max_daily_flow, borrower_cap, p.supply_gain * mint_signal + max(0.0, -borrow_rate) / 365)
        mint = s.supply * mint_frac
        if p.variant == "unbacked":
            s.supply += mint
            s.minted_coins += mint
        else:
            # Tomadores travam BTC na razão alvo para emitir.
            s.collateral_btc += mint * s.redemption_btc * p.collateral_ratio
            s.supply += mint
            s.minted_coins += mint
    elif burn_signal < -0.01:
        # Moeda sobrando/barata: contrair via resgate/recompra/títulos.
        burn_frac = min(p.max_daily_flow, -p.supply_gain * p.burn_multiplier * burn_signal + holder_yield / 3650)
        burn = s.supply * burn_frac
        if p.variant == "unbacked":
            # Sem lastro, contrair exige vender promessa futura; em pânico
            # (desconto grande) a credibilidade desaba.
            credibility = max(0.05, 1.0 + 4.0 * premium)
            burn *= credibility
            s.supply -= burn
            s.redeemed_coins += burn
        else:
            # Resgate: queima moeda, paga R BTC do cofre.
            affordable = s.collateral_btc / s.redemption_btc
            burn = min(burn, affordable, s.supply * 0.05)
            s.collateral_btc -= burn * s.redemption_btc
            s.supply -= burn
            s.redeemed_coins += burn
            # Reserva recompra em desconto forte (>2%).
            if premium < -0.02 and s.reserve_btc > 0:
                spend_btc = min(s.reserve_btc * p.reserve_buyback_frac, s.reserve_btc)
                bought = spend_btc * s.btc / price
                bought = min(bought, s.supply * 0.01)
                spend_btc = bought * price / s.btc
                s.reserve_btc -= spend_btc
                s.supply -= bought
                s.redeemed_coins += bought

    # --- taxas de empréstimo alimentam a reserva ---
    if p.variant != "unbacked" and borrow_rate > 0:
        fee_coins = s.supply * borrow_rate / 365
        # Taxa e paga pelo tomador: debita do colateral, credita na reserva.
        # (Correcao burst hard 2026-12-17: antes criava BTC do nada.)
        fee_btc = min(fee_coins * s.redemption_btc * 0.5, s.collateral_btc)
        s.collateral_btc -= fee_btc
        s.reserve_btc += fee_btc

    # --- preço interno de resgate R ---
    if p.variant == "reflexive":
        dln_r = max(-p.redemption_cap_daily, min(p.redemption_cap_daily, -0.02 * premium_redemption))
    elif p.variant == "tracking":
        dln_r = max(-p.redemption_cap_daily, min(p.redemption_cap_daily, p.redemption_gain * premium_redemption))
    else:
        dln_r = 0.0
    s.redemption_btc *= math.exp(dln_r)

    # --- liquidação gradual se a cobertura enfraquecer ---
    if p.variant != "unbacked" and s.coverage < p.liquidation_ratio:
        # Leiloa BTC do cofre para comprar e queimar dívida até restaurar
        # parte da cobertura, no máximo 2% da oferta por dia.
        target_burn = s.supply * 0.02
        burn = min(target_burn, s.supply * 0.05)
        # Comprar moeda no mercado custa price/btc BTC por moeda. So liquida
        # se recomprar abaixo do resgate R (melhora a cobertura); a premio,
        # liquidar piora a cobertura (correcao burst hard 2026-12-17).
        if price / s.btc >= s.redemption_btc:
            burn = 0.0
        cost_btc = burn * price / s.btc
        if cost_btc > s.collateral_btc:
            burn = s.collateral_btc * s.btc / price
            cost_btc = s.collateral_btc
        s.collateral_btc -= cost_btc
        s.supply -= burn
        s.liquidated_coins += burn
        if s.coverage < 1.0:
            s.bad_debt = max(s.bad_debt, s.supply - s.collateral_btc / s.redemption_btc)

    s.supply = max(s.supply, 1.0)
    s.collateral_btc = max(s.collateral_btc, 0.0)
    s.reserve_btc = max(s.reserve_btc, 0.0)
    s.min_coverage = min(s.min_coverage, s.coverage if p.variant != "unbacked" else 0.0)
    s.price_history.append(s.price)


def run(p: Params) -> dict:
    rng = random.Random(p.seed)
    s = initial_state(p)
    for _ in range(p.days):
        step(s, p, rng)
    prices = s.price_history
    returns = [math.log(prices[i] / prices[i - 1]) for i in range(1, len(prices))]
    vol = statistics.pstdev(returns) * math.sqrt(365) if returns else 0.0
    peak = prices[0]
    max_dd = 0.0
    for x in prices:
        peak = max(peak, x)
        max_dd = min(max_dd, x / peak - 1)
    years = p.days / 365
    return {
        "variant": p.variant,
        "collateral_ratio": p.collateral_ratio,
        "final_price_index": round(prices[-1], 4),
        "drift_per_year": round(prices[-1] ** (1 / years) - 1, 4),
        "annual_volatility": round(vol, 4),
        "max_drawdown": round(max_dd, 4),
        "min_price": round(min(prices), 4),
        "max_price": round(max(prices), 4),
        "final_coverage": round(s.coverage, 3) if p.variant != "unbacked" else None,
        "min_coverage": round(s.min_coverage, 3),
        "bad_debt_coins": round(s.bad_debt, 1),
        "liquidated_coins": round(s.liquidated_coins, 1),
        "reserve_btc": round(s.reserve_btc, 1),
        "supply": round(s.supply, 1),
        "btc_final": round(s.btc, 2),
    }


SCENARIOS: dict[str, dict] = {
    "base": {},
    "btc_crash_75": {"crash_day": 365, "crash_size": -0.75, "crash_days": 365},
    "btc_flash_50": {"crash_day": 365, "crash_size": -0.50, "crash_days": 30},
    "demand_collapse": {
        "demand_shock_day": 365,
        "demand_shock_size": -0.50,
        "demand_shock_days": 90,
    },
    "demand_boom": {
        "demand_shock_day": 365,
        "demand_shock_size": 1.00,
        "demand_shock_days": 90,
    },
    "combined_crisis": {
        "crash_day": 365,
        "crash_size": -0.75,
        "crash_days": 365,
        "demand_shock_day": 365,
        "demand_shock_size": -0.50,
        "demand_shock_days": 90,
    },
}


# Teto declarado de caminhos por combinacao (2026-12-18): o uso
# documentado e 20 (reduzido) ou 200 (completo, varios minutos);
# 2.000 = 10x o completo, ainda limitado, sem bloquear pesquisa
# maior em chamadas separadas. Zero/negativo estourava IndexError
# e contagem absurda rodava sem limite de tempo/memoria.
CAMINHOS_TETO = 2000


def _validar_caminhos(paths) -> int:
    if isinstance(paths, bool) or not isinstance(paths, int) \
            or not 1 <= paths <= CAMINHOS_TETO:
        raise ValueError(
            f"--paths deve ser inteiro entre 1 e {CAMINHOS_TETO} "
            f"(documentado: 20 ou 200); recebido {paths!r}")
    return paths


def monte_carlo(variant: str, collateral_ratio: float, scenario: str, paths: int = 200) -> dict:
    _validar_caminhos(paths)
    rows = []
    for seed in range(1, paths + 1):
        p = Params(
            variant=variant,
            collateral_ratio=collateral_ratio,
            seed=seed,
            **SCENARIOS[scenario],
        )
        rows.append(run(p))

    def pct(key: str, q: float) -> float:
        vals = sorted(r[key] for r in rows if r[key] is not None)
        return round(vals[min(len(vals) - 1, int(q * len(vals)))], 4)

    return {
        "variant": variant,
        "collateral_ratio": collateral_ratio,
        "scenario": scenario,
        "paths": paths,
        "median_final_price": pct("final_price_index", 0.5),
        "p10_final_price": pct("final_price_index", 0.1),
        "p90_final_price": pct("final_price_index", 0.9),
        "median_volatility": pct("annual_volatility", 0.5),
        "median_max_drawdown": pct("max_drawdown", 0.5),
        "worst_max_drawdown": pct("max_drawdown", 0.05),
        "paths_with_bad_debt": sum(1 for r in rows if r["bad_debt_coins"] > 0),
        "median_min_coverage": pct("min_coverage", 0.5),
    }


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--paths", type=int, default=200)
    args = ap.parse_args()
    try:
        _validar_caminhos(args.paths)
    except ValueError as erro:
        ap.error(str(erro))
    results = []
    for variant, cr in [("tracking", 4.0), ("tracking", 6.0), ("reflexive", 4.0), ("fixed", 4.0), ("unbacked", 0.0)]:
        for scenario in SCENARIOS:
            results.append(monte_carlo(variant, cr, scenario, paths=args.paths))
    print(json.dumps(results, indent=2, ensure_ascii=False))
