"""VOL: tranche júnior absorvedora sobre o pool de BTC da NIV.

Tese testada nesta rodada (Fase 3, adversarial):

O colateral excedente dos tomadores JÁ é, economicamente, uma tranche
júnior: com cobertura de 400%, o pool vale 4x o crédito sênior (NIV) e os
75% restantes são o colchão que absorve a queda do BTC antes de qualquer
haircut na NIV. A VOL apenas torna esse colchão um token negociável.

A pergunta adversarial: tornar o colchão líquido cria um risco novo que o
colchão travado não tem — a FUGA. Se o detentor da VOL pode resgatar no
pool a qualquer momento pelo NAV, na crise ele sai primeiro, o colchão
afina exatamente quando é necessário e o haircut chega à NIV mais cedo.
Três regimes de resgate da VOL são comparados:

- instant:  resgate imediato no pool pelo NAV (fuga drena o colchão);
- notice30: aviso prévio de 30 dias, NAV na data do pagamento (a fuga
            fica na fila e continua absorvendo durante a queda);
- secondary: sem resgate no pool; quem quer sair vende no mercado
            secundário com desconto (o colchão não drena; quem paga é
            quem vende, via preço).

Unidades: o crédito sênior é 1 unidade interna por NIV (ponto focal do
sistema, não peg em fiat). O índice externo (fiat) só mede o valor do
pool V = BTC_travado * preço_BTC. Júnior J = max(V - crédito_sênior, 0).
Haircut sênior só existe se V < crédito_sênior, ou seja, queda do pool
maior que a espessura f = J/V inicial — sem fuga.

Hipóteses declaradas (não são preços inventados; são parâmetros de
comportamento variados em grade): fração da VOL que tenta fugir por dia
quando o pool já caiu mais de 10% do pico, e desconto secundário
proporcional à pressão de fuga acumulada. Preços da VOL emergem do NAV
residual; o desconto secundário é hipótese de liquidez, declarada.
"""

from __future__ import annotations

import json
import math
import random
import statistics
from dataclasses import dataclass


@dataclass
class VolParams:
    thickness: float = 0.75       # f = J/V inicial (0.75 <=> cobertura 400%)
    regime: str = "instant"       # instant | notice30 | secondary | surplus
    flee_per_day: float = 0.05    # fração do júnior que tenta sair/dia em estresse
    stress_drawdown: float = 0.10 # fuga começa após queda >10% do pico do pool
    notice_days: int = 30
    days: int = 365
    btc_vol: float = 0.49         # vol realizada real do BTC (backtest 365d)
    crash_size: float = 0.0       # ex.: -0.50 aplicado ao longo de crash_days
    crash_days: int = 90
    crash_start: int = 30
    seed: int = 1


def run_vol(p: VolParams) -> dict:
    rng = random.Random(p.seed)
    senior_claim = 1_000_000.0                     # unidades internas (NIV)
    pool = senior_claim / (1.0 - p.thickness)      # V0
    btc_locked = pool / 100.0                      # BTC no pool (preço inicial 100)
    btc_price = 100.0
    junior_tokens = pool - senior_claim            # VOL emitida a NAV 1
    peak_pool = pool
    queue: list[tuple[int, float]] = []            # (dia_pagamento, tokens)
    fled_tokens = 0.0
    min_thickness = p.thickness
    junior_wiped_day: int | None = None
    secondary_discount_max = 0.0
    flee_pressure = 0.0

    for day in range(1, p.days + 1):
        ret = (-0.5 * p.btc_vol**2) / 365 + p.btc_vol / math.sqrt(365) * rng.gauss(0, 1)
        if p.crash_size and p.crash_start <= day < p.crash_start + p.crash_days:
            ret += math.log1p(p.crash_size) / p.crash_days
        btc_price *= math.exp(ret)
        pool = btc_locked * btc_price
        peak_pool = max(peak_pool, pool)
        junior_value = max(pool - senior_claim, 0.0)
        nav = junior_value / junior_tokens if junior_tokens > 0 else 0.0
        if junior_value <= 0 and junior_wiped_day is None:
            junior_wiped_day = day

        in_stress = pool < peak_pool * (1.0 - p.stress_drawdown)
        if in_stress and junior_tokens > 0 and nav > 0:
            want = junior_tokens * p.flee_per_day
            if p.regime == "instant":
                pay = want * nav
                btc_locked -= pay / btc_price
                junior_tokens -= want
                fled_tokens += want
                pool = btc_locked * btc_price
            elif p.regime == "notice30":
                queued = sum(t for _, t in queue)
                want = min(want, max(junior_tokens - queued, 0.0))
                if want > 0:
                    queue.append((day + p.notice_days, want))
            elif p.regime == "surplus":
                # Correção pós-reprovação: resgate só do EXCEDENTE acima da
                # espessura-alvo. Em estresse (espessura abaixo do alvo) o
                # resgate no pool fecha sozinho, sem decisão discricionária;
                # a saída vira secundário. Em tempo bom, sai pelo NAV.
                excess = junior_value - p.thickness * pool
                if excess > 0:
                    pay = min(want * nav, excess)
                    tokens_out = pay / nav if nav > 0 else 0.0
                    btc_locked -= pay / btc_price
                    junior_tokens -= tokens_out
                    fled_tokens += tokens_out
                    pool = btc_locked * btc_price
            elif p.regime == "secondary":
                # Não drena o pool. Pressão de venda vira desconto de preço
                # (hipótese de liquidez declarada: desconto satura em 90%).
                flee_pressure += p.flee_per_day
                discount = 1.0 - math.exp(-2.0 * flee_pressure)
                secondary_discount_max = max(secondary_discount_max, min(discount, 0.90))
                fled_tokens += want  # vendeu no secundário; token segue existindo

        if p.regime == "notice30":
            due = [t for d, t in queue if d <= day]
            queue = [(d, t) for d, t in queue if d > day]
            for tokens in due:
                junior_value = max(btc_locked * btc_price - senior_claim, 0.0)
                nav_now = junior_value / junior_tokens if junior_tokens > 0 else 0.0
                pay = tokens * nav_now
                btc_locked -= pay / btc_price
                junior_tokens -= tokens
                fled_tokens += tokens
            pool = btc_locked * btc_price

        if pool > 0:
            min_thickness = min(min_thickness, max(pool - senior_claim, 0.0) / pool)

    pool = btc_locked * btc_price
    senior_paid = min(pool, senior_claim)
    haircut = 1.0 - senior_paid / senior_claim
    junior_value = max(pool - senior_claim, 0.0)
    return {
        "thickness": p.thickness,
        "regime": p.regime,
        "flee_per_day": p.flee_per_day,
        "crash_size": p.crash_size,
        "senior_haircut": round(haircut, 4),
        "junior_nav_final": round(junior_value / junior_tokens, 4) if junior_tokens > 0 else 0.0,
        "junior_wiped": junior_wiped_day is not None,
        "min_thickness": round(min_thickness, 4),
        "fled_share": round(min(fled_tokens / (pool and (senior_claim / (1 - p.thickness) - senior_claim)), 1.0), 4),
        "secondary_discount_max": round(secondary_discount_max, 4),
        "btc_price_final": round(btc_price, 2),
    }


def sweep(paths: int = 100) -> list[dict]:
    """Grade pré-registrada: espessura x regime x fuga x crash."""
    out = []
    for thickness in (0.25, 0.50, 0.75):
        for crash in (-0.30, -0.50, -0.75):
            for regime in ("instant", "notice30", "secondary"):
                for flee in (0.0, 0.02, 0.10):
                    rows = [
                        run_vol(VolParams(thickness=thickness, regime=regime,
                                          flee_per_day=flee, crash_size=crash, seed=s))
                        for s in range(1, paths + 1)
                    ]
                    haircuts = sorted(r["senior_haircut"] for r in rows)
                    out.append({
                        "thickness": thickness,
                        "crash_size": crash,
                        "regime": regime,
                        "flee_per_day": flee,
                        "paths": paths,
                        "haircut_paths": sum(1 for h in haircuts if h > 0.001),
                        "median_haircut": round(statistics.median(haircuts), 4),
                        "p90_haircut": round(haircuts[int(0.9 * len(haircuts))], 4),
                        "junior_wiped_paths": sum(1 for r in rows if r["junior_wiped"]),
                        "median_min_thickness": round(statistics.median(r["min_thickness"] for r in rows), 4),
                        "median_secondary_discount_max": round(
                            statistics.median(r["secondary_discount_max"] for r in rows), 4),
                    })
    return out


if __name__ == "__main__":
    print(json.dumps(sweep(paths=100), indent=1, ensure_ascii=False))
