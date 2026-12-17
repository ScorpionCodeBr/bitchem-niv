"""BitChem: reserva de piso sob mediana capturada -- maquiagem ou seguro? (2026-12-16).

Ataque nomeado as 12:43: o escrow de genese resolve o dinheiro do
bootstrap (R=1,46, 2,4% do stake), nao a selecao -- os 21 podem ser
11 leais plantados (03:43) e a reserva paga claims com aparencia de
solvencia enquanto a mediana capturada extrai por cunhagem d>0
(05:13: teto 5,63/horizonte, psi=5% limita a 0,54-2,14) ou resgate
barato d<-delta (04:43). Perguntas: (1) quanto tempo de normalidade
aparente R compra, e a que preco em extracao adiada? (2) o gatilho
de saida em massa (04:13) deve congelar/drenar a reserva antes que
ela financie a maquiagem -- e o que custa o falso positivo?
(3) quem adjudica o claim sob captura: se a mediana capturada
decide quem recebe, R e saque, nao seguro. Opcao (a) do autor do projeto.
Ancoras: R_alvo=1,461, deficit crash c*=0,5 0,730/T0, coverage
paygo 0,125, extracao teto 5,63/horizonte (psi: 0,54/1,07/2,14 a
delta=0,5/1/2%), stake 61,49, p_falso<=1,82%/horizonte (04:13),
custo de dreno honesto (1-c)/c=1,0/unidade a c*=0,5 (12:13).
Cenarios declarados, nao evidencia; marco zero respeitado.

Tres resultados estruturais:
1) R e pequeno demais para ser seguro contra captura e grande o
   bastante para ser maquiagem barata. R cobre 2 T0 de deficit
   honesto, mas so 0,26 horizonte de extracao no teto (0,68-2,7
   horizontes sob psi). Se pagar claims normalmente atrasa o
   gatilho de saida em Delta horizontes, o cartel ganha
   5,63*Delta (ou psi-limitado) gastando no maximo R=1,46 de
   dinheiro alheio (escrow dos 21, incluindo honestos): qualquer
   Delta>0,26 horizonte no teto -- ou >1,4 a delta=1% sob psi --
   torna a reserva subsidio liquido a captura. Maquiagem nao
   precisa durar: precisa durar um pouco.
2) O que desarma a maquiagem nao e congelar R no gatilho, e o
   gatilho nao depender da aparencia que R compra. Gatilho por
   sinal objetivo d (04:43/05:13: d<-delta + saida, d>0 +
   cunhagem>psi*Q) dispara igual com ou sem coverage bonita;
   gatilho so por fracao de saida e exatamente o que R suprime
   (coverage 0,5 vs 0,125 paygo segura o usuario marginal).
   Congelar R no disparo protege o resto (<=R) ao custo de falso
   positivo: p_falso=1,82% x deficit 0,73 = 0,013/horizonte
   esperado -- troco. Mas congelar sem distribuir pro-rata no
   shutdown recria corrida pos-gatilho; distribuir R pro-rata a
   todos os detentores (nao aos primeiros reclamantes) zera o
   valor de maquiagem E o de corrida: ninguem ganha saindo cedo
   nem fica porque o vizinho foi pago.
3) Sob captura, adjudicacao e o saque. Drenar R honestamente
   custa 1,0/unidade (12:13); se quem aprova claim e a mediana
   capturada (11/21), o cartel aprova os proprios claims e o
   custo cai ao custo de manufaturar o evento (f, 11:43: wash
   puro e nulo, claim<=pago -- mas sob captura o "pago" e
   ficticio: f cobrado pela mediana capturada pode ser
   devolvido/nao cobrado). Liberacao so por formula objetiva
   (12:43: irrevogavel + formula + sem reembolso) tem de valer
   tambem para o claim individual: claim = funcao de eventos
   on-chain verificaveis sem voto da mediana, senao R inteiro
   (1,46 = 26% de um horizonte de extracao, sem risco de
   gatilho) e o primeiro saque da captura, nao o ultimo seguro
   do honesto. Teto de saque por identidade nao salva (sybil,
   10:43); teto agregado por janela rho*R (12:13) limita a
   velocidade: rho=0,25 da ao gatilho >=4 janelas p/ disparar
   antes de R sumir.
"""
import json
from pathlib import Path

R, DEFICIT, COV_PAYGO, C_MAX = 1.461, 0.730, 0.125, 0.5
EXTRACT_CAP, STAKE, P_FALSE = 5.63, 61.49, 0.0182
PSI_EXTRACT = {0.005: 0.54, 0.01: 1.07, 0.02: 2.14}  # 05:13, psi=5%

out = {}
# 1) quanto tempo de maquiagem R compra vs extracao adiada
out["horizontes_R_sobre_extracao"] = {
    "teto_5.63": round(R / EXTRACT_CAP, 3),
    **{f"psi_delta_{d}": round(R / e, 2) for d, e in PSI_EXTRACT.items()},
}
out["delta_atraso_breakeven_horizontes"] = out["horizontes_R_sobre_extracao"]
out["ganho_cartel_atraso_1_horizonte"] = {
    "teto": EXTRACT_CAP, **{f"psi_{d}": e for d, e in PSI_EXTRACT.items()}}
out["R_como_pct_stake"] = round(100 * R / STAKE, 2)
# coverage aparente com/sem reserva no crash
out["coverage_aparente"] = {"paygo_sem_R": COV_PAYGO, "com_R_c*": C_MAX,
                            "razao": C_MAX / COV_PAYGO}
# 2) custo esperado do congelamento em falso positivo
out["custo_falso_congelamento_por_horizonte"] = round(P_FALSE * DEFICIT, 4)
out["custo_falso_vs_extracao_teto_pct"] = round(
    100 * P_FALSE * DEFICIT / EXTRACT_CAP, 3)
# 3) saque sob adjudicacao capturada vs dreno honesto; rho capa velocidade
out["dreno_honesto_custo_por_unidade"] = (1 - C_MAX) / C_MAX
out["saque_capturado"] = {"valor": R, "pct_um_horizonte_teto":
                          round(100 * R / EXTRACT_CAP, 1),
                          "janelas_ate_esvaziar_rho_0.25": 4,
                          "janelas_ate_esvaziar_rho_1": 1}

if __name__ == "__main__":
    print(json.dumps(out, indent=1, ensure_ascii=False))
    dest = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_captured_floor_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False))
