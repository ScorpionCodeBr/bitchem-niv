"""BitChem rodada 2026-12-16 17:43 -03: o gatilho como ponto unico de
falha do desenho C (escrow timelock + exercicio atomico contra lote).

Pergunta nomeada as 17:13: se quem declara o lote liquidado for
capturado, o exercicio atomico executa fielmente a mentira e o LGD
volta a ser o do gatilho. Quem declara, a estatistica e objetiva e
replicavel por terceiros, quanto custa falsificar vs ganho de captura,
e janela de contestacao sem reabrir discricionariedade no crash?

Tese testada: gatilho de solvencia em satoshis nao precisa de
declarante. CR_sat = colateral_sats / (divida x R) e estado on-chain;
o contrato verifica a condicao, qualquer um "cutuca" (keeper
permissionless, como protocolo CDP de referência). Falsificar exige falsificar uma entrada:
colateral/divida (estado, nao falsificavel sem quebrar a cadeia) ou R.
Logo o SPOF nao e o gatilho, e quem move R. Se R e formula
deterministica do premio interno com teto de velocidade v, falsificar
e sustentar premio manipulado por dias observaveis; se R e voto da
mediana 11-de-21, o SPOF volta e o stake precisa cobrir o ganho.

Ancoras declaradas (nao evidencia forward): Q=2142, K_c=120, excesso
10%, CR_liq=1,1, v_R=3%/dia (rodada 14:43), stake dos 11 = 61,49,
q_ext=0,1 (opcao a), vol BTC 49%/ano (nanocosmo) e regime crash
6%/dia (rodada 15:13), custo de mover premio 5%: perda 0,05-1,34
(rodada 14:13). Marco zero respeitado; cenarios hipoteticos declarados.
"""
import json, math
from pathlib import Path

Q, KC, EXCESS = 2142.0, 120.0, 0.10
CR_LIQ, V_R = 1.1, 0.03          # limiar; teto de velocidade de R/dia
STAKE11, Q_EXT = 61.49, 0.10
out = {"anchors": {"Q": Q, "K_c": KC, "excess_pct": 10.0, "CR_liq": CR_LIQ,
                   "v_R_pct_day": 3.0, "stake_11": STAKE11, "q_ext": Q_EXT}}

# 1) Falsificar via R: para liquidar posicao honesta com CR0, R precisa
#    subir CR0/CR_liq - 1; ao teto v_R isso leva dias OBSERVAVEIS, nos
#    quais o tomador pode aportar colateral (custo = carrego do aporte)
#    ou sair. Ganho do falsificador-vendedor por lote = excesso 10%.
out["false_liquidation_via_R"] = {}
for cr0 in (1.15, 1.2, 1.3, 1.5, 2.0, 4.0):
    r_rise = cr0 / CR_LIQ - 1
    days = math.log1p(r_rise) / math.log1p(V_R)
    # aporte p/ restaurar CR0 apos a subida falsa, por unidade de divida*R
    topup = cr0 * r_rise  # em unidades de divida*R (sats)
    out["false_liquidation_via_R"][f"CR0={cr0}"] = {
        "R_rise_needed_pct": round(r_rise * 100, 1),
        "days_at_v_cap": round(days, 2),
        "borrower_topup_per_unit_debtR": round(topup, 3)}

# 2) Ganho maximo de uma onda falsa e dissuasao pelo stake.
#    Exercicio limitado pelo estoque K_c (vendedor paga divida*R, recebe
#    1,10x): ganho <= 10% x volume exercido. Sem teto de vazao, uma onda
#    usa K_c inteiro (ganho 12); com teto de exercicio/dia E (balde das
#    rodadas 06:43/14:43), ganho/dia = 10% x E. q* = ganho/(stake+ganho)
#    e a probabilidade de prova externa que torna falsificar EV-negativo
#    se o stake dos 11 e cortado integralmente.
out["false_wave_gain_vs_stake"] = {}
for label, vol in (("K_c_inteiro_120", KC), ("tranche_10", KC / 12),
                   ("vazao_12.5_dia", 12.5), ("balde_1.78_dia", 1.78)):
    gain = EXCESS * vol
    out["false_wave_gain_vs_stake"][label] = {
        "gain": round(gain, 3),
        "gain_over_stake11_pct": round(gain / STAKE11 * 100, 1),
        "q_star_deter": round(gain / (STAKE11 + gain), 4),
        "deterred_at_q_ext_0.1": gain / (STAKE11 + gain) <= Q_EXT}
# repeticao: ondas falsas repetidas sem deteccao acumulam; quantas ondas
# de K_c inteiro igualam o stake (a partir dai nem q=1 dissuade ex-post,
# so deteccao entre ondas)
out["false_waves_to_equal_stake"] = round(STAKE11 / (EXCESS * KC), 2)

# 3) R por formula (premio interno) vs R por voto da mediana.
#    Formula: sustentar premio +5% custa perda realizada 0,05-1,34 por
#    episodio (14:13, profundidade do pool); mas R sobe no maximo v/dia,
#    logo empurrar CR0=1,2 -> limiar pede +9,1% de R = ~2,9 dias de
#    premio sustentado; custo escala ~linear nos dias (declarado).
#    Ganho: excesso sobre lotes elegiveis; fracao elegivel f da divida
#    exercivel limitada a K_c. Breakeven f* onde ganho = custo.
out["R_by_formula_manipulation"] = {}
for days, cr0 in ((2.9, 1.2), (10.5, 1.5)):
    for cost_day in (0.05, 0.5, 1.34):
        cost = cost_day * days
        f_star = cost / (EXCESS * KC)   # fracao de K_c que precisa ser lote honesto
        out["R_by_formula_manipulation"][f"CR0={cr0},custo_dia={cost_day}"] = {
            "days_sustained": days, "cost": round(cost, 2),
            "breakeven_share_of_Kc_pct": round(f_star * 100, 1)}
# voto da mediana: custo de falsificar = captura (stake em risco x q_ext
# esperado = 6,15) contra ganho ate 12/onda -> EV positivo se q_ext=0,1
# e a onda usa K_c inteiro; com vazao 12,5/dia ganho 1,25 < 6,15.
out["R_by_median_vote"] = {
    "expected_slash_at_q_ext": round(Q_EXT * STAKE11, 2),
    "gain_full_Kc_wave": round(EXCESS * KC, 2),
    "gain_flow_capped_day": round(EXCESS * 12.5, 2)}

# 4) Janela de contestacao W (declarar -> esperar -> exercer; tomador
#    cura aportando/repagando). Custo honesto da espera: colateral pode
#    cair abaixo da divida (CR 1,1 -> 1,0 = queda 9,1%) durante W.
#    P(queda > 9,1% em W) normal declarada, vol calma 49%/ano e crash
#    6%/dia. Beneficio: cura falsa/griefing e erro de R sao revertidos
#    antes do exercicio; vendedor nao contesta (ele ganha o excesso),
#    quem contesta e o tomador -- direito de contestacao e dele.
def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))
out["contest_window"] = {}
for w_h in (1, 2, 6, 12, 24, 72, 168):
    sig_calm = 0.49 / math.sqrt(365 * 24) * math.sqrt(w_h)
    sig_crash = 0.06 / math.sqrt(24) * math.sqrt(w_h)
    out["contest_window"][f"W={w_h}h"] = {
        "P_breach_calm_pct": round(phi(-0.091 / sig_calm) * 100, 4),
        "P_breach_crash_pct": round(phi(-0.091 / sig_crash) * 100, 3)}
# bad debt esperado se breach: deficit medio alem de CR=1 ~ sigma_W/2
# declarado sobre volume em liquidacao 12,5/dia
out["contest_window_bad_debt"] = {}
for w_h in (6, 24, 168):
    sig = 0.06 / math.sqrt(24) * math.sqrt(w_h)
    p = phi(-0.091 / sig)
    out["contest_window_bad_debt"][f"W={w_h}h"] = {
        "expected_bad_debt_per_event_day": round(12.5 * p * sig / 2, 4)}

# 5) Supressao do gatilho (nao declarar liquidacao devida): keeper
#    permissionless com recompensa = fracao do excesso. Se recompensa
#    1% do lote, custo p/ sistema 0,125/dia a vazao 12,5; suprimir exige
#    censurar TODOS os keepers (mempool/sequenciador), nao 11 operadores.
#    Congestao no crash: taxa de rede x100 declarado sobre custo-base
#    0,001/lote ainda << recompensa 0,01/lote unitario.
out["keeper_suppression"] = {
    "keeper_reward_pct_of_lot": 1.0,
    "cost_per_day_at_flow_12.5": round(0.01 * 12.5, 3),
    "cost_per_event_14d": round(0.01 * 12.5 * 14, 2),
    "delta_pct_on_Q_per_event_yr_lam1": round(0.01 * 12.5 * 14 / Q * 100, 3),
    "gas_spike_x100_vs_reward": "custo 0,1/lote > recompensa 0,01: "
    "recompensa tem de escalar com taxa de rede ou ser % maior no crash"}

# 6) Griefing perto do limiar: CR oscila em torno de 1,1; declarar forca
#    aporte do tomador mesmo sem exercicio. Custo do tomador = carrego
#    do aporte (protocolo de lending de referência 0,31%/ano sobre aporte 0,1x divida*R por W=24h:
#    ~0,0000085/unidade) -- dinheiro e troco; custo real e liquidez
#    travada e atencao. Caucao do declarante so faz sentido contra
#    griefing repetido, nao contra falsidade (condicao objetiva nao
#    pode ser falsa); caucao reembolsavel na cura vira custo de capital
#    do keeper honesto e seca a cutucada no crash.
out["threshold_griefing"] = {
    "borrower_carry_cost_per_unit_W24h": round(0.1 * 0.0031 / 365, 8),
    "declarer_bond_verdict": "desnecessaria p/ falsidade (objetiva); "
    "so anti-griefing, e cobra do keeper honesto no crash"}

dst = (Path(__file__).resolve().parents[1] / "state" /
       "simulator_state" / "alarm_trigger_spof_2026-12-16.json")
dst.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
