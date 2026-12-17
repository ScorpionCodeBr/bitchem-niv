"""BitChem: desconto minimo do comprador externo = put sobre o colateral.

Pergunta deixada pela rodada de 13:13: T so ligava/desligava a entrada
do comprador externo; quando ele entrava, o desconto era sempre o mesmo.
Comprador racional cobra tambem a perda esperada alem da margem: ele
compra 1 unidade de divida estavel por (1-delta), lastreada por CR_pos
unidades de colateral em BTC, e durante o prazo tau ate o resgate o BTC
multiplica por M lognormal. Resgate paga min(1, CR_pos*M); a perda
esperada dele e E[(1-CR_pos*M)+] = CR_pos * Put(K=1/CR_pos) de Black
com forward 1 (funding ~0 hoje). Esse e o desconto minimo neutro ao
risco; cobranca de capital/aversao entra como multiplicador lambda
declarado e varrido (1x/2x/3x) sobre o VALOR-TEMPO da put apenas
(delta_min = intrinseco + lambda*(put-intrinseco)): multiplicar a
perda certa ja embutida no CR<100% contaria o mesmo buraco duas
vezes. Lambda e hipotese, nunca fato.

Reguas reais de 2026-12-13 (buscadas nesta rodada):
- BTC US$ 47.493,85 (exchange de referência BTC/USDT via feed de mercado, 16:41 UTC; fiat so
  termometro).
- IVOL 66,67% a.a. as 16:22 UTC (ATM IV 60,13%, risk reversal 25d
  -12,65%: a IV da put downside fica ~ATM+6,3pp, ou seja o IVOL ja e
  boa regua da put que o comprador cobra; percentil 97 do ano).
- Vol realizada 30d 92,39% a.a. (estresse extremo declarado).
- Regime calmo declarado 42% a.a. (hipotese de regime das rodadas
  anteriores).
- Funding BTC perp: mediana +0,0020%/8h as 16:00 UTC (9 venues);
  forward ~ spot, deriva zero no modelo.

Crash declarado -50/-70/-80% sobre CR de genese 400% (CR pos
200/120/80%). Oferta de saida e caixa interno reusam o motor de
12:43/13:13 (transparencia, alfa interno 25%, delta0 5%). A curva de
capacidade externa vira phi(delta - delta_put): abaixo do preco da put
ninguem entra; acima, entra na mesma curva suave. Fila = desconto de
limpeza acima do teto declarado de 20% (vendedor nao aceita mais que
isso; hipotese declarada, nao fato). Comparacao direta com o portao
binario de 13:13 (entra so se CR_pos > exp(z*sigma*sqrt(tau))).
Nenhum preco inventado: o desconto emerge da vol real de hoje, do
prazo e da oferta de saida do nanocosmo forward.
"""
import json
import math
from pathlib import Path

from niv_c_auction import clients, SHRINK, SPREAD_REAL
from trust_binary import ALPHA, DELTA0, norm_cdf

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "residual_put_2026-12-13.json"

CR_GENESIS = 4.0
SIGMAS = {"calmo_42": 0.42, "ivol_hoje_6667": 0.6667, "rv30_9239": 0.9239}
TAUS_DAYS = {"1h": 1 / 24, "1d": 1.0, "7d": 7.0, "30d": 30.0}
LAMBDAS = (1.0, 2.0, 3.0)
DELTA_CAP = 0.20


def put_discount(cr_post, sigma, tau_days):
    """Perda esperada E[(1-CR*M)+], M lognormal forward 1, vol sigma."""
    t = tau_days / 365.0
    v = sigma * math.sqrt(t)
    if v <= 1e-12:
        return max(0.0, 1.0 - cr_post)
    k = 1.0 / cr_post  # strike sobre M
    d1 = (math.log(1.0 / k) + 0.5 * v * v) / v
    d2 = d1 - v
    put_on_m = k * norm_cdf(-d2) - norm_cdf(-d1)
    return cr_post * put_on_m


def prob_shortfall(cr_post, sigma, tau_days):
    v = sigma * math.sqrt(tau_days / 365.0)
    if v <= 1e-12:
        return 1.0 if cr_post < 1.0 else 0.0
    # P(M < 1/CR), ln M ~ N(-v^2/2, v^2)
    return norm_cdf((math.log(1.0 / cr_post) + 0.5 * v * v) / v)


def clearing_with_put(cs, exit_vol, pool, delta_min):
    internal = [(SPREAD_REAL + c["ra"] * 0.01, ALPHA * c["dry"]) for c in cs]
    for i in range(0, 6001):
        delta = i * 0.0001
        cap = sum(v for thr, v in internal if thr <= delta)
        if delta > delta_min:
            cap += pool * (1 - math.exp(-(delta - delta_min) / DELTA0))
        if cap >= exit_vol:
            return delta
    return None


def main():
    state, cs = clients()
    stable_total = sum(c["stable"] for c in cs)
    exit_vol = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
    grid = []
    for crash in (0.50, 0.70, 0.80):
        cr_post = CR_GENESIS * (1 - crash)
        for sigma_name, sigma in SIGMAS.items():
            for tau_name, tau in TAUS_DAYS.items():
                put = put_discount(cr_post, sigma, tau)
                row = {"crash": crash, "cr_post": round(cr_post, 2),
                       "sigma_regime": sigma_name, "sigma": sigma,
                       "tau": tau_name,
                       "put_discount_risk_neutral": round(put, 4),
                       "prob_shortfall": round(prob_shortfall(cr_post, sigma, tau), 4),
                       "binary_gate_enters_95": bool(
                           cr_post > math.exp(1.645 * sigma * math.sqrt(tau / 365.0))),
                       "binary_gate_enters_99": bool(
                           cr_post > math.exp(2.33 * sigma * math.sqrt(tau / 365.0)))}
                intrinsic = max(0.0, 1.0 - cr_post)
                for lam in LAMBDAS:
                    dmin = min(intrinsic + lam * (put - intrinsic), 0.99)
                    for pool_mult in (0.5, 2.0):
                        delta = clearing_with_put(cs, exit_vol,
                                                  pool_mult * stable_total, dmin)
                        row[f"lambda{lam:g}_pool{pool_mult}"] = {
                            "delta_min": round(dmin, 4),
                            "clearing_discount": round(delta, 4) if delta is not None else None,
                            "queue_at_cap20": bool(delta is None or delta > DELTA_CAP)}
                grid.append(row)
    result = {"round": state["rounds"], "btc_usd_thermometer": state["last_btc_usd"],
              "stable_total": round(stable_total, 2),
              "exit_volume": round(exit_vol, 2),
              "anchors": {"cr_genesis": CR_GENESIS, "sigmas": SIGMAS,
                          "taus_days": TAUS_DAYS, "lambdas": list(LAMBDAS),
                          "delta_cap": DELTA_CAP,
                          "ivol_source": "exchange de opções de referência IVOL 66.67% 2026-12-13 16:22 UTC, ATM 60.13%, RR25 -12.65%",
                          "funding_btc_perp_median_8h": 0.000020},
              "grid": grid}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"stable={stable_total:.1f} exit={exit_vol:.1f}")
    for g in grid:
        if g["sigma_regime"] == "ivol_hoje_6667":
            print(g["crash"], g["tau"], "put", g["put_discount_risk_neutral"],
                  "Pshort", g["prob_shortfall"],
                  "gate95/99", g["binary_gate_enters_95"], g["binary_gate_enters_99"],
                  "L1p0.5", g["lambda1_pool0.5"], "L2p0.5", g["lambda2_pool0.5"],
                  "L3p0.5", g["lambda3_pool0.5"])


if __name__ == "__main__":
    main()
