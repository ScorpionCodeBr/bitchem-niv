"""BitChem: bootstrap da reserva de piso sem dono + c*(R) + desconto da fila (2026-12-16).

Ataque nomeado as 12:13: a reserva de piso (c*~0,5, R=1,46 p/ 2 T0 de
crash) leva 30-54 T0 calmos p/ existir a skim de 10%; antes disso o
piso e promessa vazia. Quem financia o bootstrap sem virar dono
(03:13: discricionariedade/revogabilidade/condicionalidade sao o
dono, nao o pagamento)? Piso que nasce baixo e sobe com R -- c*(R)
declarado -- resolve a promessa vazia ou cria corrida ao c*
decrescente? E o desconto secundario da fila de saida (12:13: teto
de vazao capa quantidade, pressao sai pelo preco) pode ser medido
ou capado sem oraculo de preco? Opcao (a) do autor do projeto. Ancoras:
f=0,974, H=0,487/T0, crash inflow 0,244 / claims 1,948 / coverage
paygo 0,125, deficit do piso c*=0,5 = 0,730/T0, R_alvo(2 T0)=1,461,
stake total 61,49, ganho de conluio 5,63/horizonte, aluguel BTC
0,31%/ano, mu_h=0,95/ano (regras anteriores), T0=7d. Cenarios
declarados, nao evidencia; marco zero respeitado.

Tres resultados estruturais:
1) Bootstrap barato existe, mas quem paga muda de nome, nao some.
   Escrow de genese dos 21 operadores: R_alvo=1,46 e 2,4% do stake
   total (0,070/operador, carrego ~0) -- troco contra o stake, e
   sem dono SE irrevogavel, liberacao so por formula e sem claim de
   reembolso (reembolso = dono da base, 03:13). Mas nao seleciona
   honestidade (03:43: plantar leais ja custa so carrego) e o
   operador que financia a reserva que paga claims contra ele mesmo
   tem incentivo a manter c* baixo -- c* tem de ser genese, nao voto
   (12:13). Skim frontal (s=0,5) constroi em 6 T0 (42d) contra 30 T0
   a s=0,1, ao preco de coverage calma 0,5 no inicio: o reclamante
   calmo inicial paga o seguro dos futuros, e com por-do-sol
   anunciado ele adia o claim se puder (claim e opcao de timing).
2) c*(R) declarado mata a promessa vazia e o subsidio ao dreno no
   bootstrap, mas c*(R) observavel decrescente e um convite a
   corrida entre janelas: reivindicar antes de R cair vale
   dc*/dR * dreno esperado. Pro-rata na janela + teto de liberacao
   rho*R (12:13) continuam necessarios; c*(R) sozinho troca penhasco
   de coverage por rampa de corrida.
3) Desconto da fila nao se capa sem o protocolo virar comprador
   (isso E a reserva) ou proibir transferencia (venda de identidade,
   09:43). Mede-se sem oraculo pelo comprimento da fila L (on-chain):
   espera W=L/q, desconto implicito ~mu*W. Usar o desconto de
   mercado como gatilho e manipulavel por wash (custo ~taxa, nao
   preco). O que capa e taxa de congestionamento phi(L) queimada/
   p/ reserva: sair ja custa phi, entao desconto secundario fica
   limitado a phi+espera. Mas a receita e troco (0,017-0,040/T0 de
   crash; 37-88 T0 p/ R_alvo): capa desconto, nao financia bootstrap.
   Preco do desenho: fila vira leilao de prioridade disfarcado;
   quem tem mu alto (precisa sair) paga quem espera.
"""
import json, math
from pathlib import Path

F0, H = 0.974, 0.487
INFLOW_CRASH, CLAIMS_CRASH = 0.244, 1.948
COV_PAYGO = 0.125
C_MAX = 0.5
DEFICIT = C_MAX * CLAIMS_CRASH - INFLOW_CRASH     # 0,730/T0
R_ALVO = 2 * DEFICIT                              # 1,461 (2 T0)
STAKE_TOTAL, COLLUSION = 61.49, 5.63
RENT_BTC, MU_H = 0.0031, 0.95
T0_YR = 7 / 365

out = {"ancoras": {"H": H, "deficit_piso_c05": round(DEFICIT, 4),
                   "R_alvo_2T0": round(R_ALVO, 4)}}

# 1) Fontes de bootstrap sem dono: tempo ate R_alvo, quem paga,
#    coverage calma durante a construcao.
out["bootstrap_fontes"] = {}
for s in (0.10, 0.25, 0.50, 0.75):
    out["bootstrap_fontes"][f"skim_s={s}"] = {
        "T0_ate_R_alvo": round(R_ALVO / (s * H), 1),
        "dias": round(R_ALVO / (s * H) * 7),
        "coverage_calma_durante": 1 - s,
        "custo_total_reclamantes_calmos": round(R_ALVO, 3)}
# Escrow de genese dos 21: fracao do stake, por operador, carrego.
out["bootstrap_fontes"]["escrow_genese_21"] = {
    "R_alvo": round(R_ALVO, 3),
    "pct_stake_total": round(100 * R_ALVO / STAKE_TOTAL, 2),
    "por_operador": round(R_ALVO / 21, 4),
    "stake_por_operador": round(STAKE_TOTAL / 21, 3),
    "carrego_anual_BTC_rent": round(R_ALVO * RENT_BTC, 5),
    "R_vs_ganho_conluio": round(R_ALVO / COLLUSION, 3),
    "condicao_sem_dono": "irrevogavel + liberacao so por formula + "
                         "sem claim de reembolso (03:13)"}
# Skim com por-do-sol anunciado: adiar claim de s=0,5 p/ depois do
# sunset (coverage 0,5 -> 0,9) vale 0,4/unidade; custo de esperar
# W T0 a mu: so nao adia quem tem mu > ln(0,9/0,5)/(W*T0_YR).
for W in (6, 12, 30):
    out["bootstrap_fontes"][f"adiar_claim_sunset_W={W}T0"] = {
        "ganho_por_unidade": 0.4,
        "mu_minimo_p_nao_adiar_por_ano": round(
            math.log(0.9 / 0.5) / (W * T0_YR), 2)}
# Demurrage delta sobre estoque Q financia R_alvo em D T0:
# delta = R/(Q*D); regua 01:13 delta<=0,1%/horizonte pede Q>=38P.
# Aqui em unidades de H: Q declarado como multiplo do inflow/T0.
out["bootstrap_fontes"]["demurrage"] = {}
for Q_mult in (10, 38, 100):
    Q = Q_mult * H
    out["bootstrap_fontes"]["demurrage"][f"Q={Q_mult}H"] = {
        "delta_por_T0_p_6T0_pct": round(100 * R_ALVO / (Q * 6), 3),
        "delta_por_T0_p_30T0_pct": round(100 * R_ALVO / (Q * 30), 3)}

# 2) c*(R) = COV_PAYGO + (C_MAX-COV_PAYGO)*min(1, R/R_ALVO).
#    Custo de dreno (1-c)/c no bootstrap vs maduro; coverage de crash
#    de 1 T0 com R parcial; premio de corrida entre janelas: se R cai
#    dR por T0 de crash (liberacao rho*R), c* cai dc = (C_MAX-COV)*
#    dR/R_ALVO; reivindicar 1 T0 antes vale dc por unidade.
out["c_de_R"] = {}
for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
    R = frac * R_ALVO
    c = COV_PAYGO + (C_MAX - COV_PAYGO) * frac
    out["c_de_R"][f"R={frac}R_alvo"] = {
        "c_estrela": round(c, 4),
        "custo_dreno_por_unidade": round((1 - c) / c, 3),
        "deficit_1T0_crash": round(max(c * CLAIMS_CRASH - INFLOW_CRASH, 0), 4)}
for rho in (0.25, 0.5, 1.0):
    dR = rho * R_ALVO
    dc = (C_MAX - COV_PAYGO) * dR / R_ALVO
    out["c_de_R"][f"corrida_rho={rho}"] = {
        "queda_c_por_T0_crash": round(dc, 4),
        "premio_reivindicar_1T0_antes_por_unidade": round(dc, 4),
        "comparacao": "esperar no sequencial custava 0,375-0,675 (12:13)"}

# 3) Fila de saida: teto de vazao q/T0, fila L, espera W=L/q T0.
#    Desconto implicito a mu: d = 1-exp(-mu*W*T0_YR). Taxa de
#    congestionamento phi(L) = phi_max*L/(L+L_half) queimada/p/
#    reserva: desconto secundario <= phi + espera residual; receita
#    da taxa em crash (demanda 0,5-0,9/T0 de 12:13) financia R.
out["fila_desconto"] = {}
for q in (0.10, 0.25):
    for L in (0.5, 1.0, 2.0):
        W = L / q
        row = {"espera_T0": W, "espera_dias": round(W * 7)}
        for mu in (0.20, MU_H, 8.16):
            row[f"desconto_mu={mu}_pct"] = round(
                100 * (1 - math.exp(-mu * W * T0_YR)), 2)
        out["fila_desconto"][f"q={q}_L={L}"] = row
# Wash p/ falsificar desconto-gatilho: vender a si mesmo com desconto
# d sobre volume V custa so taxa tau*V (preco volta); beneficio se o
# gatilho libera reserva/corta stake: teto = R_alvo. tau declarado.
out["fila_desconto"]["wash_gatilho"] = {}
for tau in (0.001, 0.01):
    out["fila_desconto"]["wash_gatilho"][f"taxa={tau}"] = {
        "volume_p_custo_0.1": round(0.1 / tau, 1),
        "beneficio_maximo_R_alvo": round(R_ALVO, 3)}
# Taxa de congestionamento: phi_max=0,2, L_half=1; receita/T0 em
# crash com vazao q e fila L (quem sai ja paga phi(L)).
out["fila_desconto"]["taxa_congestionamento"] = {}
for L in (0.5, 1.0, 2.0, 4.0):
    phi = 0.2 * L / (L + 1.0)
    out["fila_desconto"]["taxa_congestionamento"][f"L={L}"] = {
        "phi_por_unidade": round(phi, 4),
        "receita_T0_q025": round(phi * 0.25, 4),
        "T0_crash_p_financiar_R_alvo": round(R_ALVO / (phi * 0.25), 1)}

dest = (Path(__file__).resolve().parents[1] / "state" /
        "simulator_state" / "alarm_reserve_bootstrap_2026-12-16.json")
dest.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
