"""BitChem: precificar a promessa de postar como put de reposicao (23:43).

Pergunta deixada em 23:13: a promessa do travador de repor ate cobertura
1,0 na sangria vale quanto como opcao, a regua de IVOL de hoje (~66%)?
Iguala os 234,0 de reserva BTC travada? O premio cabe no spread liquido
real de 1,19%/ano, a que escala de pool?

Contabilidade identica as rodadas anteriores: demanda D=702, d=40%,
escrow de genese E0=D/(1-d)=1.170 (quantidade Q0 de BTC valendo 1.170 na
genese). Cobertura 1,0 e cruzada quando o preco relativo p cai a
D/E0=0,6. Duas versoes da promessa:

1. Injecao terminal (europeia): no vencimento T o travador posta
   max(0, D - E0*p_T) em unidade estavel. Isso e exatamente uma put
   sobre o valor do escrow, strike D, nocional E0 -- put sobre p com
   strike 0,6. Precificada por Black-Scholes com vol = IVOL real de
   hoje (65,89%, leitura de 23:13; sem leitura nova nesta rodada) e
   r=0 (funding do perpetuo ~0 hoje); sensibilidade r=3,8%/ano (regua
   real de estavel emprestado).
2. Reposicao mensal cobertura-1 (a do margin call eficiente de 23:13):
   posta a cada mes o que falta para cobertura 1,0 e o postado fica.
   Total postado = max(0, D - E0*min_t p_t): uma put lookback sobre o
   minimo do caminho. Sempre >= a europeia; a diferenca e o preco de
   manter cobertura em todo instante em vez de so no vencimento.
   Precificada por Monte Carlo risk-neutral (GBM, mesma vol, passos
   mensais) -- cenario hipotetico declarado, nao evidencia.

Comparadores: (a) travar hoje a reserva BTC do sinistro (234,0 de
genese, identidade de 23:13: escrow d=40% + 234 = escrow d=50%), cujo
custo anual e pi* da curva de oferta de 19:43 sobre os 234 extras;
(b) o spread liquido real de 1,19%/ano sobre D, que e o orcamento total
para remunerar travador + seguro. Premio anualizado = premio BS / T
sobre D (aproximacao declarada; premio pago a vista em estavel).
Tambem: vol de breakeven em que o premio anualizado iguala o spread, e
o que o travador recebe liquido se vender a put e o BTC cair -50% na
sangria declarada (payoff 117 contra premio acumulado).

Marco zero: hipotese declarada ancorada no BTC real de hoje
(US$ 47.857,57 as 02:41 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica. Nenhuma moeda inventada
tem compradores hoje; demanda, oferta e o mercado da put sao hipoteses
declaradas. Quem venderia a put e a pergunta: o proprio travador
(covered, ja esta longo no escrow) ou terceiro (risco de credito no
estado em que ela e exercida, licao de 23:13).
"""
import json, math, random
from pathlib import Path
from statistics import NormalDist

from escrow_offer import DEMAND, NET_SPREAD, pi_star

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "replenishment_put_2026-12-13.json"
D = DEMAND
D_FRAC = 0.40
E0 = D / (1 - D_FRAC)          # 1.170
STRIKE_P = D / E0              # 0,6
IVOL = 0.6589                  # leitura real de 23:13 (exchange de opções de referência)
RESERVE_BTC = 234.0            # reserva do sinistro, identidade de 23:13
N = NormalDist().cdf


def bs_put(S, K, T, vol, r=0.0):
    d1 = (math.log(S / K) + (r + vol ** 2 / 2) * T) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    return K * math.exp(-r * T) * N(-d2) - S * N(-d1)


def european(T, vol=IVOL, r=0.0):
    # put sobre valor do escrow: S=E0, K=D
    prem = bs_put(E0, D, T, vol, r)
    return {"T_anos": T, "vol": vol, "r": r, "premio_total": round(prem, 1),
            "premio_sobre_demanda": round(prem / D, 4),
            "premio_anualizado_sobre_demanda": round(prem / T / D, 5),
            "cabe_no_spread_1_19": prem / T / D <= NET_SPREAD}


def lookback_mc(T, vol=IVOL, r=0.0, paths=60000, seed=13):
    rng = random.Random(seed)
    steps = int(T * 12)
    dt = T / steps
    drift = (r - vol ** 2 / 2) * dt
    sd = vol * math.sqrt(dt)
    tot_eur = tot_lb = 0.0
    for _ in range(paths):
        p, pmin = 1.0, 1.0
        for _ in range(steps):
            p *= math.exp(drift + sd * rng.gauss(0, 1))
            pmin = min(pmin, p)
        tot_eur += max(0.0, D - E0 * p)
        tot_lb += max(0.0, D - E0 * pmin)
    disc = math.exp(-r * T)
    eur, lb = tot_eur / paths * disc, tot_lb / paths * disc
    return {"T_anos": T, "europeia_mc": round(eur, 1),
            "lookback_mensal": round(lb, 1),
            "lookback_sobre_europeia": round(lb / eur, 3) if eur else None,
            "lookback_anualizado_sobre_demanda": round(lb / T / D, 5)}


def breakeven_vol(T, budget_aa=NET_SPREAD):
    lo, hi = 0.01, 2.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if bs_put(E0, D, T, mid) / T / D < budget_aa:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 4)


def main():
    eur = [european(T) for T in (1, 2, 3)]
    eur_r = european(2, r=0.038)
    lb = [lookback_mc(T) for T in (1, 2, 3)]
    # custo anual de travar os 234 extras (pi* marginal aprox: pi* do alvo
    # total menos pi* do escrow, sobre o travado; e pi* x 234 simplificado)
    lock_cost = {}
    for m in (5, 10, 20, 50):
        pi_e = pi_star(m, target=E0)
        pi_t = pi_star(m, target=E0 + RESERVE_BTC)
        if pi_e is None or pi_t is None:
            lock_cost[f"M{m}"] = None
            continue
        incr = pi_t * (E0 + RESERVE_BTC) - pi_e * E0
        lock_cost[f"M{m}"] = {
            "pi_escrow_aa": round(pi_e, 5), "pi_com_reserva_aa": round(pi_t, 5),
            "custo_incremental_reserva_aa": round(incr, 2),
            "custo_incremental_sobre_demanda_aa": round(incr / D, 5)}
    # sangria declarada -50% em 24m: payoff terminal 117; premio BS 2a
    prem2 = bs_put(E0, D, 2, IVOL)
    bleed = {"payoff_sangria_menos50": round(max(0.0, D - E0 * 0.5), 1),
             "premio_bs_2a": round(prem2, 1),
             "travador_liquido_se_sangria": round(prem2 - max(0.0, D - E0 * 0.5), 1),
             "reserva_btc_genese": RESERVE_BTC,
             "premio_sobre_reserva": round(prem2 / RESERVE_BTC, 3)}
    # vol menor (regime calmo hipotetico declarado) p/ sensibilidade
    sens = {f"vol_{int(v*100)}": european(2, vol=v) for v in (0.30, 0.45, IVOL)}
    res = {"demanda": D, "escrow_genese": E0, "strike_p": STRIKE_P,
           "ivol": IVOL, "spread_liquido_aa": NET_SPREAD,
           "europeia": eur, "europeia_2a_r38": eur_r, "lookback": lb,
           "vol_breakeven_spread": {f"T{T}": breakeven_vol(T) for T in (1, 2, 3)},
           "custo_travar_reserva_234": lock_cost, "sangria": bleed,
           "sensibilidade_vol_2a": sens}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for e in eur:
        print(f"EUR T={e['T_anos']}a premio={e['premio_total']} "
              f"({e['premio_sobre_demanda']:.1%} de D) anualizado="
              f"{e['premio_anualizado_sobre_demanda']:.2%}/ano cabe_spread={e['cabe_no_spread_1_19']}")
    for l in lb:
        print(f"LB  T={l['T_anos']}a europeia_mc={l['europeia_mc']} lookback={l['lookback_mensal']} "
              f"({l['lookback_sobre_europeia']}x) anualizado={l['lookback_anualizado_sobre_demanda']:.2%}/ano")
    print("vol_breakeven", res["vol_breakeven_spread"])
    print("lock_cost", json.dumps(lock_cost))
    print("sangria", bleed)
    print("sens", {k: v["premio_anualizado_sobre_demanda"] for k, v in sens.items()})


if __name__ == "__main__":
    main()
