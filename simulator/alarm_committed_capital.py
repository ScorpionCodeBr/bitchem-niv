"""BitChem 2026-12-16 15:43 - compromisso K_c: promessa x colateral travado.

Rodada anterior: desacoplar R da venda (fila capada em A) + absorcao
pre-comprada K_c=50 a compromisso declarado de 5%/ano (delta=0,117%/ano
sobre Q) sobreviveu no papel. Buraco nomeado: compromisso sem colateral
travado e promessa que some no crash (o vendedor da opcao e o proprio
detentor de BTC, correlacionado); com colateral travado, em que ativo, a
que custo, e quem precifica o bonus da fila sem oraculo. Ancoras:
Q=2142, divida=1401, densidade 0,379, geracao v=3%/dia = 17,5/dia,
A_crash=5,0. Cenarios declarados, nao evidencia forward. Fiat so
termometro; preco primario em satoshis (R = sats/NIV).
"""
import json, math
from pathlib import Path

Q, DEBT, DENS = 2142.0, 1401.0, 0.379
GEN_V3 = 1.1 * DENS * DEBT * 0.03          # ~17,5/dia de liquidacao gerada
OUT = {}

# 1) A denominacao do preco da fila decide quem carrega a cauda.
# Lote: divida D (NIV), colateral C = 1,1*D*R_gatilho sats (CR_liq=1,1).
# (a) Preco fixo em sats do gatilho (paga D*R_gatilho, recebe 1,1x):
#     lucro do comprador = +10% em sats, independente da queda fiat
#     posterior do BTC. O buraco (R subiu, sistema recebeu sats a R
#     velho) fica com reserva/VOL: e o buraco da rodada anterior
#     (8,69 na fila de 7d se cair mais 20%). K_c compra VELOCIDADE,
#     nao seguro de cauda; correlacao do vendedor com o crash e
#     irrelevante em sats se ele quer sats (maximalista).
# (b) Preco no R corrente com bonus b (paga (1-b)*D*R_agora): comprador
#     carrega a cauda. Com R_agora/R_gatilho = 1+g, g = x/(1-x) para
#     queda adicional x do BTC, lucro/(D*R_gatilho) = 1,1-(1-b)(1+g).
#     Breakeven g* = 1,1/(1-b)-1.
rows = {}
for b in (0.0, 0.05, 0.10, 0.20):
    g_star = 1.1 / (1 - b) - 1
    rows[f"bonus_{b}"] = {
        "g_breakeven_pct": round(100 * g_star, 1),
        "x_breakeven_pct": round(100 * g_star / (1 + g_star), 1),
        "lucro_sobre_lote_x20pct": round(1.1 - (1 - b) * 1.25, 3),
        "lucro_sobre_lote_x40pct": round(1.1 - (1 - b) * (1 / 0.6), 3)}
OUT["denominacao_preco_fila"] = rows
# Leitura: bonus de 10% aguenta queda adicional de 18,2% ate o breakeven;
# a x=20% perde 2,5% do lote, a x=40% perde 40%. Bonus nao e detalhe:
# e a fronteira entre presenca (barata) e seguro de cauda (caro).

# 2) Promessa sem colateral: o vendedor foge quando a perda evitada
# supera penalidade + reputacao. K_c=50 integralmente aplicado a
# bonus b=10%: perda a x=20% ~ 2,5% de 50/0,9 ~ 1,4; a x=40% ~ 22,2.
# Penalidade que torna a promessa crivel ate x=20% e ~2,8% de K_c;
# ate x=40% e ~44% de K_c -- ou seja, crivel na cauda = colateral
# travado com outro nome. Penalidade = so a taxa de compromisso
# acumulada (5%/ano = 2,5/ano sobre 50) cobre o x=20% e nada alem.
for Kc in (50.0, 100.0):
    for x in (0.20, 0.40):
        loss = max(0.0, (0.9 / (1 - x) - 1.1)) * Kc / 0.9
        OUT[f"penalidade_crivel_K{int(Kc)}_x{int(x*100)}"] = {
            "perda_se_aplicado": round(loss, 2),
            "penalidade_min_pct_Kc": round(100 * loss / Kc, 1)}

# 3) Colateral travado: em que ativo? Obrigacao e pagar sats; o ativo
# travado tem de valer sats no crash.
# - BTC travado: casamento perfeito em sats (obrigacao e colateral na
#   mesma unidade); em termometro fiat cai 30% no crash, mas a
#   obrigacao em sats tambem nao sobe se o preco da fila e em sats
#   do gatilho ou bonus sobre R corrente com teto. Carrego: regua
#   protocolo de lending de referência BTC emprestado 0,31%/ano (rodadas anteriores) -- travar BTC
#   de quem ja detem BTC e barato; o preco do compromisso e cauda+
#   liquidez, nao carrego.
# - NIV/sNIV travado: estavel em termometro, mas correlacionado com
#   a solvencia do sistema (despegue de -10% no evento sistemico
#   corta K_c justo no uso) e trava estoque que sairia de circulacao
#   (contracao que ajuda o premio, mas cobra do detentor).
# - VOL/bNIV travado: beta ~2,2 (nanocosmo) => -30% BTC vira ~-66%
#   no junior; nominal necessario p/ entregar 50 no crash = 147.
# - Stablecoin fiat travada: entrega certa em termometro, mas importa
#   dependencia fiat (congelamento/emissor) como fiador do mecanismo
#   de estabilidade -- termometro vira fiador, contra o principio.
hair = {"BTC_em_sats": 1.0, "BTC_em_fiat_-30pct": 0.70,
        "NIV_despegue_-10pct": 0.90, "VOL_beta2.2_-30pct": 1 - 2.2 * 0.30}
OUT["nominal_p_entregar_50_no_crash"] = {
    k: round(50 / v, 1) for k, v in hair.items()}

# 4) K_c e estoque, absorcao e fluxo: vazao = K_c/tau, tau = tempo p/
# revender/reciclar o lote comprado. Geracao v=3% = 17,5/dia; com
# A_mercado_crash=5,0, o deficit e 12,5/dia. tau calmo 3d, crash 7d
# (revenda iliquida, declarado): K_c necessario = deficit*tau.
deficit = GEN_V3 - 5.0
OUT["Kc_estoque_vs_fluxo"] = {
    "geracao_v3_dia": round(GEN_V3, 2), "deficit_sobre_A_crash": round(deficit, 2),
    **{f"Kc_tau{tau}d": round(deficit * tau, 1) for tau in (1, 3, 7, 14)},
    **{f"vazao_K50_tau{tau}d": round(50 / tau, 2) for tau in (1, 3, 7, 14)}}
# K_c=50 com tau=7d entrega 7,1/dia < deficit 12,5: fila cresce mesmo
# com compromisso honrado. Cobrir o deficit a tau=7d pede K_c=87,6
# (a propria fila de 7 dias da rodada anterior -- nao e coincidencia).

# 5) Preco justo: separar presenca de cauda. Cenario declarado de um
# evento/ano com prob. p: queda adicional x apos o gatilho com
# distribuicao {0%: 0,5; 10%: 0,3; 20%: 0,15; 40%: 0,05} condicional
# ao evento. Compra forcada a bonus fixo b=10% sobre K_c aplicado:
# E[lucro|lote] e E[perda truncada]. Leilao com bonus livre zera o
# E[lucro] por construcao (bonus sobe ate compensar) -- compromisso
# de PRESENCA (mostrar-se e dar lance no piso) nao vende cauda; so o
# teto de bonus b_max vende cauda, e so alem do breakeven dele.
dist = {0.0: 0.5, 0.10: 0.3, 0.20: 0.15, 0.40: 0.05}
for b in (0.05, 0.10, 0.20):
    e_profit = sum(p * (1.1 - (1 - b) / (1 - x)) for x, p in dist.items())
    e_loss = sum(p * max(0.0, (1 - b) / (1 - x) - 1.1)
                 for x, p in dist.items())
    OUT[f"compra_forcada_bonus{b}"] = {
        "E_lucro_sobre_lote_evento": round(e_profit, 4),
        "E_perda_truncada_evento": round(e_loss, 4),
        **{f"taxa_justa_cauda_p{p}_pct_Kc_ano":
           round(100 * p * e_loss / (1 - b), 2) for p in (0.1, 0.25)}}
# A b=10%, E[lucro] condicional ao evento e positivo (o bonus paga a
# cauda media); a taxa de 5%/ano da rodada anterior so e cara/barata
# conforme p e conforme o teto b_max: sem teto (leilao livre), 5%/ano
# compra presenca+velocidade, nao seguro; com teto b_max=10% e
# p=0,25, a cauda esperada e fracao de 1%/ano de K_c -- o resto do
# preco e liquidez/tau e correlacao, nao perda esperada.
# Nota: b e desconto ADICIONAL sobre a divida, alem do excesso de
# colateral de 10% (b=0 ja e o bonus padrao de liquidacao). O b de
# equilibrio sob a distribuicao declarada, E[1/(1-x)]=1,104, e
# b*=1-1,1/1,104=0,38%: o excesso padrao quase exatamente paga a
# cauda media declarada; o que o leilao precifica alem disso e
# variancia (desvio-padrao do lucro ~15,6% do lote a b*) e liquidez,
# nao perda esperada. Leilao em lote sem oraculo: lances em sats por
# lote (colateral em sats e divida sao on-chain; piso = (1-b_max)*
# D*R_corrente com R do controlador, interno); bonus livre descobre
# b, teto b_max decide quanta cauda volta p/ fila/reserva.
_e = sum(p / (1 - x) for x, p in dist.items())
_b_star = 1 - 1.1 / _e
OUT["bonus_equilibrio_leilao"] = {
    "E_1_sobre_1_menos_x": round(_e, 4), "b_star_pct": round(100 * _b_star, 2),
    "desvio_padrao_lucro_lote_a_b_star": round(
        sum(p * (1.1 - (1 - _b_star) / (1 - x)) ** 2
            for x, p in dist.items()) ** 0.5, 4)}

# 6) Custo total com K_c dimensionado pelo fluxo (87,6 a tau=7d):
for Kc in (50.0, 87.6, 122.5):
    for c in (0.02, 0.05, 0.10):
        OUT[f"custo_K{Kc}_compromisso{c}"] = {
            "custo_ano": round(Kc * c, 2),
            "delta_sobre_Q_pct_ano": round(100 * Kc * c / Q, 3)}
# Mesmo K_c=122,5 (tau=7d sem A de mercado) a 10%/ano: delta=0,57%/ano
# sobre Q. Caro nao e o delta; caro e concentrar o vendedor: se os
# vendedores de K_c sao os 21 operadores ou detentores de VOL, o
# no-show correlaciona com captura/crash. Teto por vendedor (ex.:
# <=10% de K_c) exige >=10 vendedores com identidade+stake (opcao a)
# e penalidade travada em BTC >= perda evitada ate o x do teto.

path = (Path(__file__).resolve().parents[1] / "state" /
        "simulator_state" / "alarm_committed_capital_2026-12-16.json")
path.write_text(json.dumps(OUT, indent=1, ensure_ascii=False))
print(json.dumps(OUT, indent=1, ensure_ascii=False))
