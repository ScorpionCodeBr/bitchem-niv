"""BitChem: referencia objetiva unica -- se d/claim/shutdown nao precisam
da mediana, por que a mediana precifica? (2026-12-16).

Ataque nomeado as 13:13. Decomposicao das funcoes dos 21:
(1) reportar preco externo do BTC (mediana), (2) ordenar/transmitir,
(3) adjudicar claim, (4) disparar shutdown, (5) ancora de identidade/
stake (opcao (a) do autor do projeto). Claim por formula e gatilho por d ja
tiraram (3)/(4) do voto. Resta: trocar (1) pela "referencia objetiva"
que define d. Tres encarnacoes possiveis, precificadas:
 A) feed externo confiavel (tipo oráculo de referência BTC/USD: limiar de desvio
    0,5% + heartbeat 1h, buscado em 04:43): erro projetado vira erro
    de preco; cunhagem contra colateral superavaliado e ESTOQUE
    delta*Q, nao fluxo. E denominacao fiat + dependencia de
    vivacidade alheia: termometro vira termostato do colateral.
 B) pool on-chain BTC/NIV (TWAP endogeno): manipulavel com capital
    ~delta*profundidade; reflexivo no crash (liquidez some quando
    o preco mais importa).
 C) relayers que trazem o preco de fora com stake: e a mediana com
    outro nome -- economia zero.
Alarme tolera delta 0,5-2% (e um limiar); preco nao: o mesmo delta
que o alarme perdoa e extracao de estoque se precificar.
O que sobra p/ os 21 rebaixados a ordenar/transmitir: censura/atraso
(MEV de ordenacao = epsilon*tau*Q por horizonte) e vivacidade
(refem limitado pelo desconto de saida/fork). Stake necessario cai
com o ganho censuravel; custo honesto 0,102/op/horizonte escala com
S' (carry 1,82%/horizonte), logo Q minimo p/ demurrage<=0,1% cai na
mesma proporcao -- mas so se a saida/fork for permissionless, senao
o refem vale o desconto da fila sobre o estoque liquido.
Ancoras: Q=38P=2142 (P=56,37), stake 11 ops=61,49, S'=5,59/op,
custo 0,102/op/horizonte, extracao teto 5,63/horizonte, R=1,46,
fracao liquida 0,654, desconto fila 7% (12:13). Cenarios declarados
(tau, epsilon, profundidade), nao evidencia; marco zero respeitado.
"""
import json
from pathlib import Path

P, Q, STAKE11, S_DED, COST_OP = 56.37, 38 * 56.37, 61.49, 5.59, 0.102
EXTRACT_CAP, R, LIQUID, QUEUE_DISC = 5.63, 1.461, 0.654, 0.07
CARRY = COST_OP / S_DED  # 1,82%/horizonte

out = {}
# A) erro de feed precificando: estoque delta*Q vs stake/extracão
out["estoque_delta_Q"] = {
    f"delta_{d}": {"Q38": round(d * Q, 2), "Q100P": round(d * 100 * P, 2),
                   "pct_stake11_Q38": round(100 * d * Q / STAKE11, 1),
                   "horizontes_extracao_teto": round(d * Q / EXTRACT_CAP, 2)}
    for d in (0.005, 0.01, 0.02)}
# alarme vs preco: mesmo delta, fluxo tau-limitado vs estoque
out["fluxo_vs_estoque_delta_1pct"] = {
    f"tau_{t}": {"fluxo_por_horizonte": round(0.01 * t * Q, 3),
                 "estoque": round(0.01 * Q, 2),
                 "razao_estoque_fluxo": round(1 / t, 1)}
    for t in (0.01, 0.05, 0.2)}
# B) TWAP endogeno: capital p/ mover delta ~ delta*profundidade (AMM x*y=k,
# ordem de grandeza); profundidade como fracao de Q
out["capital_mover_twap_delta_1pct"] = {
    f"prof_{f}_de_Q": round(0.01 * f * Q, 3) for f in (0.02, 0.1, 0.5)}
out["capital_mover_twap_vs_stake11_pct"] = {
    f"prof_{f}_de_Q": round(100 * 0.01 * f * Q / STAKE11, 2)
    for f in (0.02, 0.1, 0.5)}
# ordenacao apenas: ganho de censura/MEV epsilon*tau*Q por horizonte
out["ganho_ordenacao_por_horizonte"] = {
    f"tau_{t}_eps_{e}": round(e * t * Q, 3)
    for t in (0.01, 0.05, 0.2) for e in (0.001, 0.005)}
# stake p/ dissuadir 11 coludidos: ganho/horizonte x horizontes ate corte
# (p_det=1 no limite; com p_det<1 escala 1/p_det, como antes)
for g in (0.054, 0.54, 2.14, EXTRACT_CAP):
    out.setdefault("stake11_necessario_por_ganho", {})[f"ganho_{g}"] = {
        "1_horizonte": round(g, 2), "10_horizontes": round(10 * g, 2),
        "vs_atual_61.49_pct_10h": round(100 * 10 * g / STAKE11, 1)}
# refem de vivacidade sem fork: desconto da fila sobre estoque liquido
out["refem_sem_fork"] = round(QUEUE_DISC * LIQUID * Q, 2)
out["refem_sem_fork_vs_stake11"] = round(QUEUE_DISC * LIQUID * Q / STAKE11, 2)
# custo honesto e Q minimo se stake cair a fracao f (carry proporcional)
out["stake_frac_custo_Qmin"] = {
    f"f_{f}": {"custo_total_21_horizonte": round(21 * COST_OP * f, 3),
               "Qmin_demurrage_0.1pct": round(21 * COST_OP * f / 0.001, 0),
               "Qmin_sobre_P": round(21 * COST_OP * f / 0.001 / P, 1)}
    for f in (1.0, 0.5, 0.25, 0.1)}
out["carry_pct_horizonte"] = round(100 * CARRY, 2)

if __name__ == "__main__":
    print(json.dumps(out, indent=1, ensure_ascii=False))
    dest = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_objective_reference_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False))
