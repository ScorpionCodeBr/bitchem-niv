"""BitChem 2026-12-16 18:43 -03: premio honesto sob v_subida lento (buraco 18:13).

Pergunta: se demanda real chega antes da profundidade, quanto descola a
NIV, cunhagem elastica (tomador novo) substitui profundidade de pool
como defesa do premio, e como precificar desconto d da cura por terceiro
sem oraculo de fiat?

Modelo declarado (hipotese, nao evidencia forward; marco zero):
Q=2142, D=profundidade de um lado do pool CPMM, v_eff=v*min(1,D/D_min),
v=3%/dia, D_min=12% de Q (18:13, n=4). Choque de demanda Delta (% de Q)
quer NIV adicional. Canais: (1) pool CPMM, (2) cunhagem por tomador novo
que trava CR*R sats, cunha 1 NIV e vende a R(1+p); breakeven p* = carrego
do capital travado no horizonte + premio de risco de liquidacao (vol BTC
49%/ano declarada no nanocosmo; liquidacao CR 1,5->1,1 = queda 26,7% em
fiat -- nota: em sats o risco e R subir, fiat so entra via quem mede
riqueza em fiat) + taxa delta. (3) R subindo a v_eff fecha o gap em
ln(1+p)/ln(1+v_eff) dias se demanda for denominated em sats.
Cura: terceiro aporta 0,1*divida*R sats, recebe claim senior face
0,1*(1+d) em sats sobre colateral pos-cura 1,2 (em unidades divida*R).
Em sats, preco fiat do BTC e irrelevante: risco e R derivar (teto
3%/dia) durante a janela tau e falha de sistema/entrega.
"""
import json, math
from pathlib import Path
from statistics import NormalDist
N = NormalDist()
Q, D_MIN_FRAC, V = 2142.0, 0.12, 0.03
out = {"anchors": {"Q": Q, "D_min_pct_Q": 12.0, "v_pct_day": 3.0}}

# 1) Pool sozinho: comprar Delta de NIV do CPMM (reserva NIV=D em valor)
out["pool_only_premium_pct"] = {}
for dfrac in (0.01, 0.025, 0.05):
    D = dfrac * Q; row = {}
    for delta_frac in (0.02, 0.05, 0.10, 0.20):
        delta = delta_frac * Q
        row[f"Delta={delta_frac*100:.0f}%Q"] = (
            "impossivel (Delta>=D)" if delta >= D
            else round(((D/(D-delta))**2 - 1)*100, 1))
    out["pool_only_premium_pct"][f"D={dfrac*100:.1f}%Q"] = row

# 2) Breakeven do cunhador: p* por horizonte e regua de carrego
# capital proprio imobilizado = (CR-1)*R por NIV (recebe R(1+p) na venda,
# deve R; trava CR*R). Carrego sobre capital proprio + perda esperada de
# liquidacao (excesso 10% sobre divida se cair abaixo de CR 1,1) + delta 0,2%.
out["mint_breakeven_premium_pct"] = {}
for cr in (1.3, 1.5, 2.0):
    for carry_name, carry in (("lending0.31%", 0.0031), ("funding7.9%", 0.079)):
        for horizon in (30, 90):
            t = horizon/365; sigma = 0.49*math.sqrt(t)
            drop = 1 - 1.1/cr
            p_liq = N.cdf((math.log(1-drop) + 0.5*sigma**2)/sigma)
            p_star = carry*(cr-1)*t + p_liq*0.10 + 0.002
            out["mint_breakeven_premium_pct"][f"CR{cr}_{carry_name}_{horizon}d"] = {
                "p_star_pct": round(p_star*100, 2),
                "p_liquidacao_pct": round(p_liq*100, 2)}

# 3) Velocidade: fluxo de cunhagem capado (capital/chegada de tomadores)
# preenche Delta; premio medio pago pelos compradores se p cai linear de
# p0 (pool) ao p* do cunhador; e dias p/ R fechar gap p a v_eff.
out["fill_and_R_close"] = {}
for dfrac in (0.01, 0.025, 0.05):
    v_eff = V*min(1, dfrac/D_MIN_FRAC)
    out["fill_and_R_close"][f"D={dfrac*100:.1f}%Q"] = {
        "v_eff_pct_day": round(v_eff*100, 3),
        "days_R_closes_p5pct": round(math.log(1.05)/math.log(1+v_eff), 1),
        "days_R_closes_p20pct": round(math.log(1.20)/math.log(1+v_eff), 1)}
for flow_frac in (0.005, 0.01, 0.025, 0.05):
    out["fill_and_R_close"][f"mint_flow={flow_frac*100:.1f}%Q/day"] = {
        "days_fill_Delta10pctQ": round(0.10/flow_frac, 1),
        "BTC_locked_CR1.5_pct_Q": round(0.10*1.5*100, 1)}

# 4) Desconto d da cura por terceiro, precificado em sats (sem oraculo):
# claim senior face 0,1(1+d), colateral 1,2; perde so se R subir tanto que
# divida total (1,0*(1+g)) + face > colateral 1,2, i.e. g > 0,2-0,1(1+d),
# ou falha de sistema (p_falha x LGD). d justo = p_perda*LGD/(1-p_perda*LGD)
# aprox; tabela por tau (g_max = (1,03)^tau - 1 no teto) e p_falha.
out["cure_discount"] = {}
for tau_days in (0.25, 1, 7, 30):
    g_max = 1.03**tau_days - 1
    out["cure_discount"][f"tau={tau_days}d"] = {
        "R_max_rise_pct": round(g_max*100, 2),
        "senior_claim_safe_up_to_d_pct": round(max(0.0, (0.2-g_max)/0.1-1)*100, 1)
        if g_max < 0.2 else 0.0}
for p_fail, lgd in ((0.001, 0.5), (0.01, 0.5), (0.05, 0.5), (0.01, 1.0)):
    el = p_fail*lgd
    out["cure_discount"][f"p_falha={p_fail}_LGD={lgd}"] = {
        "d_justo_pct": round(el/(1-el)*100, 2),
        "custo_tomador_por_unidade": round(0.1*el/(1-el), 4)}
# leilao de d com teto: se d de mercado > d_max, tomador prefere liquidacao
# (perde 0,10/unidade) -> d_max = 100% sobre o aporte de 0,1.
out["cure_discount"]["d_max_vs_liquidacao_pct"] = 100.0

p = Path(__file__).resolve().parents[1]/"state"/"simulator_state"/"alarm_honest_premium_mint_2026-12-16.json"
p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
