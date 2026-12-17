"""Elemento de beta negativo (BitChem, buraco nº 2 da Tabela Bitiódica v0,
rodada 2026-12-16 23:13).

Pergunta: existe antipartícula interna — elemento que GANHA (em fiat-
termômetro e em BTC) quando o BTC cai — sem derivar de fiat, e quem paga?

Duas rotas, conservação sempre em BTC (o pool não cria BTC):
A) INTERNA (zero-sum): INV é tranche espelhada da VOL. Pool de BTC fixo;
   se o INV aprecia em BTC na queda, a tranche longa (VOL/cunhador)
   perde esse BTC. Tamanho máximo do INV é limitado pela espessura da
   tranche longa que aceita morrer no crash (peso emergente da VOL no
   nanocosmo: 2,5%).
B) EXTERNA (perp inverso coin-margined, margem em BTC, sem fiat):
   short perp paga/recebe funding real. Âncora real desta rodada:
   funding exchange de referência BTCUSDT +0,0054%/8h (longs pagam shorts, ~+5,9%/ano
   se persistir — não persiste; pago em 30d +0,2893% segundo agregador).
   Importa risco de venue/liquidação: dependência externa, limite honesto.

Payoff declarado do INV (hipótese, não preço inventado — parâmetro):
valor fiat do INV ∝ (P0/P)^gamma, gamma=0,5 ou 1,0, com teto de morte
na alta (como a VOL morre na queda, o INV morre na alta: colateral
limitado). Em BTC: reivindicação = notional_BTC * (P0/P)^(gamma+1)... 
não: valor_fiat = N_fiat*(P0/P)^gamma; em BTC divide por P:
claim_BTC = (N_fiat/P0) * (P0/P)^(gamma+1) = notional_BTC*(P0/P)^(gamma+1).
Cenários hipotéticos declarados ancorados no BTC real da rodada
(US$ 44.954,46), nunca evidência histórica (marco zero).
"""
import json, math
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state" /
       "simulator_state" / "inv_beta_negativo_2026-12-16.json")

P0 = 44954.46            # BTC real da rodada (exchange de referência via feed de mercado)
funding_8h = 0.000054    # +0,0054%/8h real (longs pagam shorts)
funding_apr = funding_8h * 3 * 365
funding_30d_pago = 0.002893  # agregado 30d (perpdexlist), ~3,5%/ano real.
vol_weight = 0.025       # peso emergente da VOL (nanocosmo, rodada 179)
sigma = 0.49             # vol percebida do BTC no nanocosmo (régua interna)

# --- Rota A: tamanho máximo interno -------------------------------------
# Pool normalizado = 100 (em BTC, a P0). Tranche longa absorvente =
# vol_weight*100 = 2,5. INV de notional x (BTC a P0), gamma dado.
# Crash d (P = P0*(1-d)): ganho extra do INV em BTC =
# x*((1/(1-d))^(gamma+1) - 1). Deve caber na tranche longa (que zera).
def max_inv(d, gamma, long_tranche=vol_weight * 100):
    return long_tranche / ((1 / (1 - d)) ** (gamma + 1) - 1)

rota_a = {}
for gamma in (0.5, 1.0):
    for d in (0.30, 0.50):
        rota_a[f"gamma{gamma}_crash{int(d*100)}"] = round(max_inv(d, gamma), 2)

# Se o pagador for o equity do cunhador (0,5 por unidade de NIV; NIV
# peso 47,7% do nanocosmo => equity ~23,9 por 100 de pool, declarado):
equity_cunhador = 0.5 * 47.7
rota_a_equity = {f"gamma{g}_crash{int(d*100)}":
                 round(max_inv(d, g, equity_cunhador), 2)
                 for g in (0.5, 1.0) for d in (0.30, 0.50)}

# --- Prêmio justo: régua put ATM (Black-Scholes aprox. 0,4*sigma*sqrt(T))
def put_atm(days):
    return 0.4 * sigma * math.sqrt(days / 365)

premios = {f"put_atm_{d}d": round(put_atm(d), 4) for d in (30, 90)}
# INV gamma=1 por 30d ~ put perpétua rolada: prêmio ~ put 30d; funding
# recebido no mesmo período (se persistir o de hoje / o pago em 30d):
funding_30d_hoje = funding_8h * 3 * 30

# --- Rota B: morte na alta ----------------------------------------------
# Short coin-margined com margem m (fração do notional em BTC): liquida
# quando alta a satisfaz perda_BTC = m. Perda em BTC do short inverso:
# notional_BTC * a/(1+a)... em BTC: PnL_BTC = N_btc*(1 - P0/P) p/ short
# de N contratos de US$1: a P=P0(1+a), PnL_BTC = -(N/P0)*a/(1+a).
def alta_que_liquida(margem):
    # a/(1+a) = margem  =>  a = margem/(1-margem)
    return margem / (1 - margem)

rota_b = {f"margem_{int(m*100)}pct_alta_liquidacao":
          round(alta_que_liquida(m), 3) for m in (0.25, 0.50)}
rota_b["margem_100pct_alta_liquidacao"] = "nunca (sem alavancagem)"
# margem 100% (sem alavancagem): nunca liquida por preço (a->infinito),
# mas o INV gamma=1 com colateral 1x perde metade do valor fiat se BTC
# dobra: é a VOL espelhada, morte lenta em vez de súbita.

# --- Quem compra, por quê, a que preço (hipótese declarada) -------------
# Cunhador: hedge do equity 0,5/NIV; comerciante: hedge de estoque em
# BTC; detentor de NIV: já tem beta 0,10, INV é redundante p/ ele.
# Demanda plausível ~ equity do cunhador (23,9/100) >> oferta interna
# máxima a gamma=1/crash50 (0,83/100): escassez estrutural interna.

result = {
    "btc_real_rodada_usd": P0,
    "funding_8h_real": funding_8h,
    "funding_apr_se_persistir": round(funding_apr, 4),
    "funding_30d_pago_agregado": funding_30d_pago,
    "rota_a_interna_max_inv_por_100_pool": rota_a,
    "rota_a_se_pagador_equity_cunhador": rota_a_equity,
    "premio_put_atm_regua": premios,
    "funding_30d_ao_nivel_de_hoje": round(funding_30d_hoje, 4),
    "rota_b_externa_alta_que_liquida": rota_b,
    "leitura": (
        "Antiparticula interna existe no papel mas e escassa por "
        "conservacao: com a tranche longa emergente (VOL 2,5/100), INV "
        f"gamma=1 que sobrevive a crash de 50% cabe so "
        f"{rota_a['gamma1.0_crash50']}/100 de pool; gamma=0,5 cabe "
        f"{rota_a['gamma0.5_crash50']}/100. Se o pagador for o equity do "
        f"cunhador (23,9/100 declarado), gamma=1/crash50 sobe a "
        f"{rota_a_equity['gamma1.0_crash50']}/100 — mas ai o hedge do "
        "cunhador e pago pelo proprio equity: nao e hedge, e re-rotulo. "
        "Premio justo pela regua put ATM 30d = "
        f"{premios['put_atm_30d']:.1%} do notional; funding real de hoje "
        f"pagaria {funding_30d_hoje:.2%} em 30d ao short (e o pago nos "
        f"ultimos 30d foi {funding_30d_pago:.2%}): a rota externa "
        "(perp inverso, margem BTC) financia o beta negativo ~10x mais "
        "barato que a put, ao preco de risco de venue e de o funding "
        "virar contra o short no crash (nao medido forward ainda). "
        "INV 1x sem alavancagem nunca liquida por preco: morre devagar "
        "na alta, espelho exato da VOL. Veredito: PASSOU COM RESSALVA "
        "como elemento gamma=0,5 capado pela tranche longa; beta "
        "negativo em escala so via venue externa (limite pos-v1.0) ou "
        "via pagador novo — o mesmo buraco do bootstrap."),
}
OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
print(json.dumps(result, indent=1, ensure_ascii=False))
