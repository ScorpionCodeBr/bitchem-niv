"""BitChem: confianca binaria do capital externo e transparencia do CR.

Pergunta deixada pela rodada de 12:13: phi(delta) suave e generoso; a
confianca real pode ser binaria (se temer bad debt, phi ~ 0 a qualquer
desconto). Esta rodada modela o comprador externo como degrau: ele entra
somente se a razao de colateral (CR) PERCEBIDA pos-crash passar de um
limiar T; dentro, aceita comprar com a mesma curva suave de antes
(phi = 1-exp(-delta/delta0), delta0=5% central). Transparencia = CR
percebido igual ao verdadeiro (sigma ~ 0); opacidade = erro lognormal
de percepcao com sigma varrido.

Ancora declarada: CR de genese 400% (desenho NIV); crash de -x% leva o
CR verdadeiro a 400%*(1-x) com divida constante em poder de compra
(cenario declarado, nao evidencia; marco zero respeitado). Crash
varrido: -30/-50/-70/-80% => CR 280/200/120/80%. O ultimo e bad debt
de verdade (CR<100%): ai opacidade que atrai comprador e transferencia
de perda para o externo, nao liquidez saudavel -- medimos isso.

Fila como probabilidade: pool externo dividido em N=50 compradores
iguais; cada um entra com probabilidade p = P(CR percebido > T)
(analitico lognormal). Capacidade a desconto delta = interno
(alfa=25%, como em 12:13) + pool * (fracao que entrou) * phi(delta).
Probabilidade de fila = P(capacidade a delta=20% < oferta de saida),
binomial exata. Desconto de limpeza esperado usa p no lugar da fracao.
Nenhum preco inventado: desconto emerge da oferta de saida do nanocosmo
forward (rodada atual) e das curvas declaradas/varridas.
"""
import json
import math
from math import comb
from pathlib import Path

from niv_c_auction import clients, SPREAD_REAL, SHRINK

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "trust_binary_2026-12-13.json"

CR_GENESIS = 4.0
ALPHA = 0.25
DELTA0 = 0.05
N_BUYERS = 50


def norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def p_enter(cr_true, threshold, sigma):
    if sigma <= 1e-9:
        return 1.0 if cr_true > threshold else 0.0
    return 1 - norm_cdf((math.log(threshold) - math.log(cr_true)) / sigma)


def clearing(cs, exit_vol, pool, frac_in):
    internal = [(SPREAD_REAL + c["ra"] * 0.01, ALPHA * c["dry"]) for c in cs]
    for i in range(0, 2001):
        delta = i * 0.0001
        cap = sum(v for thr, v in internal if thr <= delta)
        cap += pool * frac_in * (1 - math.exp(-delta / DELTA0)) if delta > 0 else 0.0
        if cap >= exit_vol:
            return delta
    return None


def prob_queue(cs, exit_vol, pool, p):
    internal_max = ALPHA * sum(c["dry"] for c in cs)
    per_buyer = pool / N_BUYERS * (1 - math.exp(-0.20 / DELTA0))
    need = exit_vol - internal_max
    if need <= 0:
        return 0.0
    k_min = math.ceil(need / per_buyer) if per_buyer > 0 else N_BUYERS + 1
    if k_min > N_BUYERS:
        return 1.0
    return sum(comb(N_BUYERS, k) * p**k * (1 - p) ** (N_BUYERS - k)
               for k in range(0, k_min))


def main():
    state, cs = clients()
    stable_total = sum(c["stable"] for c in cs)
    exit_vol = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
    grid = []
    for crash in (0.30, 0.50, 0.70, 0.80):
        cr_true = CR_GENESIS * (1 - crash)
        for threshold in (1.10, 1.30, 1.50, 1.80):
            for sigma in (0.0, 0.10, 0.25, 0.50):
                p = p_enter(cr_true, threshold, sigma)
                for pool_mult in (0.5, 2.0):
                    pool = pool_mult * stable_total
                    delta = clearing(cs, exit_vol, pool, p)
                    grid.append({
                        "crash": crash, "cr_true": round(cr_true, 2),
                        "threshold_T": threshold, "sigma_perception": sigma,
                        "p_enter": round(p, 4), "pool_mult": pool_mult,
                        "clearing_discount": round(delta, 4) if delta is not None else None,
                        "prob_queue": round(prob_queue(cs, exit_vol, pool, p), 4),
                    })
    result = {"round": state["rounds"], "btc_usd_thermometer": state["last_btc_usd"],
              "stable_total": round(stable_total, 2),
              "exit_volume": round(exit_vol, 2),
              "anchors": {"cr_genesis": CR_GENESIS, "alpha_internal": ALPHA,
                          "delta0": DELTA0, "n_external_buyers": N_BUYERS,
                          "spread_real": SPREAD_REAL},
              "grid": grid}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"stable={stable_total:.1f} exit={exit_vol:.1f}")
    for g in grid:
        if g["pool_mult"] == 0.5 and g["threshold_T"] in (1.30, 1.80):
            print(g)


if __name__ == "__main__":
    main()
