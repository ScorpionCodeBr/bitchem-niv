"""BitChem 2026-12-16 15:13 - absorcao A endogena: A some no crash.

Rodada anterior: controlador dlnR/dia=clip(k*premio,-v,+v) sobrevive com
k baixo (0,1-0,2/dia) e v=2-5%/dia, condicionado a A=phi*D (absorcao
diaria de arbitragem): manipulacao so lucra se A<G*k (G=26,55-53,10) e
cascata estavel se v<A/584. Buraco nomeado: A nao e exogeno -- cai no
crash, justo quando v precisa subir; e medir A on-chain p/ adaptar k/v
pode ser washavel. Ancoras: Q=2142, divida=1401, densidade 0,379.
Cenarios declarados, nao evidencia forward. Fiat so termometro.
"""
import json, math
from pathlib import Path

Q, DEBT, DENS = 2142.0, 1401.0, 0.379
G = {b: b * DEBT * DENS for b in (0.05, 0.10)}      # 26,55 / 53,10
SALE_PER_V = 1.1 * DENS * DEBT                       # ~584 por unidade de v
OUT = {}

# 1) Por que A cai no crash (tres canais multiplicativos, declarados):
#  (a) capital de arbitragem K marcado em BTC: crash -30% => K x0,70;
#  (b) limite de inventario por VaR: I_max ~ K/(z*sigma*sqrt(tau));
#      sigma diaria 2%->6% => I_max x1/3 a mesmo K;
#  (c) LP retira profundidade D (perda p/ fluxo informado): x0,5.
#  A_crash/A_calmo = produto. Sem (c): 0,233; com (c): 0,117 (~1/9).
channels = {"K_marcado_BTC_-30pct": 0.70, "VaR_sigma_2_para_6pct": 2/6,
            "LP_retira_metade_D": 0.50}
OUT["canais_queda_A"] = {**channels,
    "produto_sem_LP": round(0.70 * 2/6, 3),
    "produto_com_LP": round(0.70 * 2/6 * 0.50, 3)}

# 2) O dilema com k/v FIXOS calibrados no calmo (D=10%Q, phi=0,2):
#  A_calmo=42,8; k=0,15, v=3%/dia. No crash A cai x0,117 -> 5,0.
#  k_max=A/G (bonus 10%) e v_max_cascata=A/584 desabam; v necessario
#  p/ fechar crash -30% em <=18 dias e >=2%/dia (rodada anterior).
A_calm = 0.2 * 0.10 * Q
rows = {}
for label, factor in (("calmo", 1.0), ("crash_sem_LP", 0.70*2/6),
                      ("crash_com_LP", 0.70*2/6*0.50),
                      ("crash_extremo_x0.05", 0.05)):
    A = A_calm * factor
    rows[label] = {"A": round(A, 2),
                   "k_max_bonus10": round(A / G[0.10], 3),
                   "k_max_bonus5": round(A / G[0.05], 3),
                   "v_max_cascata_pct_dia": round(100 * A / SALE_PER_V, 2),
                   "k_0.15_manipulavel_bonus10": A < G[0.10] * 0.15,
                   "v_3pct_cascata_instavel": 0.03 > A / SALE_PER_V}
OUT["dilema_kv_fixos_D10_phi0.2"] = rows
# Adaptar v p/ baixo no crash (seguir A) cobra area de desvio: fechar
# lnR=0,357 a v=0,85%/dia leva 42 dias, 36 acima de 5% (vs 17,8/15,3 a
# 2%). Adaptar k p/ baixo e barato (premio grande ja satura o teto);
# o conflito real e v: necessario sobe, seguro desce.
need = -math.log(0.70)
OUT["adaptar_v_para_baixo_cobra_desvio"] = {
    f"v_{v}": {"dias_p_fechar": round(need / v, 1),
               "dias_acima_5pct": round((need - 0.05) / v, 1),
               "area_pct_dias": round(100 * need * need / v / 2, 0)}
    for v in (0.0085, 0.02, 0.03, 0.05)}

# 3) Medir A on-chain p/ adaptar k (e so k): candidatos e custo de fingir.
#  Regra candidata: k = min(0,2, A_hat/(2*G10)) (margem 2x). Atacante
#  infla A_hat x2 por janela W=7 dias p/ dobrar k de 0,075->0,15 e
#  manipular com premio p=5% por T=7 dias: ganho extra/dia =
#  G10*(k2-k1)*p... ganho total = G10*dk*p*T. (Se A_true nao sustenta
#  nem k1, ganho e maior; aqui o caso marginal.)
gain_fake = G[0.10] * 0.075 * 0.05 * 7
fake = {"ganho_extra_referencia": round(gain_fake, 3)}
#  (i) volume/turnover: fingir fluxo A_calm/dia por W dias custa taxa
#      f sobre volume wash (ida e volta): custo=2*f*A*W.
for f in (0.001, 0.003, 0.01):
    fake[f"volume_wash_taxa_{f}"] = round(2 * f * A_calm * 7, 3)
#  (ii) profundidade travada (lock L dias, TWAP-min na janela): fingir
#       D_fake=D=214,2 por W+L dias custa carrego r*D*(W+L)/365 e
#       expoe o capital ao crash (perda esperada declarada: prob 10%
#       de -20% no periodo sobre metade em BTC => 1% de D).
D = 0.10 * Q
for lock in (0, 7, 30, 90):
    for r in (0.03, 0.10):
        fake[f"profundidade_travada_lock{lock}d_carrego{r}"] = round(
            D * r * (7 + lock) / 365, 3)
fake["profundidade_exposicao_crash_esperada"] = round(0.01 * D, 3)
#  (iii) absorcao realizada (decaimento do premio apos choque): lagging;
#        fingir exige criar o choque e absorve-lo de verdade -- o custo
#        e o proprio servico; mas mede o passado calmo, nao o crash.
OUT["custo_fingir_A_hat_x2_W7d"] = fake
# Leitura: volume e troco (0,60-6,0 vs ganho 1,39: taxa <=0,3% nao
# dissuade). Profundidade travada 30-90d custa carrego 0,65-5,70 +
# exposicao 2,14: dissuade no lock longo, mas (a) LP honesto cobra o
# lock no fee/spread (quem paga: usuario), (b) A_hat de profundidade
# travada mede ESTOQUE D, nao fluxo phi -- no crash D travado fica,
# phi cai: A_hat superestima A_true pelo canal (b) x3. Adaptar k por
# D_travado/3 (desconto de estresse pre-comprometido) corrige a media,
# nao a variancia.

# 4) Desacoplar velocidade de R da velocidade de VENDA da liquidacao:
#  R anda v=3%/dia (contabil), mas venda de colateral liquidado e
#  capada em s_max=A_crash/dia; resto entra em fila. Liquidacao gerada
#  = 584*v = 17,5/dia; A_crash=5,0 => fila cresce 12,5/dia.
#  Risco da fila: colateral 1,1x a divida; queda adicional >9,1% antes
#  da venda => bad debt sobre a fila. Fila de 7 dias = 87,6; queda
#  adicional declarada de 20% => buraco ~ (0,20-0,091)*fila/1,1.
queue = {}
for v in (0.02, 0.03, 0.05):
    gen = SALE_PER_V * v
    for A in (2.14, 5.0, 10.0):
        q7 = max(0.0, gen - A) * 7
        queue[f"v{v}_A{A}"] = {
            "geracao_dia": round(gen, 2), "fila_7d": round(q7, 1),
            "buraco_se_queda_extra_20pct": round(max(0.0, 0.20 - 1/11) * q7 / 1.1, 2),
            "buraco_se_queda_extra_40pct": round(max(0.0, 0.40 - 1/11) * q7 / 1.1, 2)}
OUT["desacoplar_R_da_venda_fila"] = queue
# Comparacao: sem desacoplar, venda forcada 17,5/dia contra A=5 empurra
# premio ~ (17,5-5)/D por dia (D_crash=107) = +11,7%/dia de premio
# ate o teto -- cascata que realimenta R (ganho de laco k*584/D=0,82
# a k=0,15, D=107; >1 se D<88). Com fila, o buraco vira risco de
# reserva/VOL limitado e precificavel (2,7-8,7 nos cenarios v=3%),
# nao espiral. Quem paga: reserva/VOL (buraco) e tomador na fila
# (bonus maior p/ comprador paciente). Comprador pre-comprometido
# (leilao em lote p/ detentores de bNIV/VOL com capital travado) e
# A pre-comprado: transforma absorcao endogena em contrato.
OUT["ganho_laco_crash"] = {f"k{k}_D{Dc}": round(k * SALE_PER_V / Dc, 2)
                           for k in (0.075, 0.15) for Dc in (43, 88, 107, 214)}

# 5) A pre-comprado: pagar premio de compromisso c%/ano sobre capital
#  travado K_c que compra liquidacoes em lote no crash. K_c=50
#  (2,3% de Q) cobre geracao de v=3% por ~3 dias sem A de mercado, ou
#  a fila de 7 dias inteira a v=2%. Custo calmo: c*K_c/ano; financiado
#  por demurrage delta sobre Q: delta=c*K_c/Q.
pre = {}
for Kc in (25, 50, 100):
    for c in (0.02, 0.05, 0.10):
        pre[f"K{Kc}_compromisso{c}"] = {
            "custo_ano": round(Kc * c, 2),
            "delta_sobre_Q_pct_ano": round(100 * Kc * c / Q, 3),
            "dias_geracao_v3_cobertos": round(Kc / (SALE_PER_V * 0.03), 1)}
OUT["A_precomprado_capital_comprometido"] = pre

path = (Path(__file__).resolve().parents[1] / "state" /
        "simulator_state" / "alarm_endogenous_absorption_2026-12-16.json")
path.write_text(json.dumps(OUT, indent=1, ensure_ascii=False))
print(json.dumps(OUT, indent=1, ensure_ascii=False))
