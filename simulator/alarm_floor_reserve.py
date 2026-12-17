"""BitChem: reserva de piso como alvo + janelas de saida (2026-12-16).

Ataque nomeado as 11:43: o amortecedor da cascata paygo (piso de
coverage 0,5-0,8 financiado por reserva pre-acumulada) vira alvo?
Governanca do saque, corrida ao piso no crash, quem decide o piso;
e saida em janelas/lotes quebra o feedback de eventos (eta via
desenho)? Opcao (a) do autor do projeto. Ancoras: f=0,974, h=0,5 eventos/T0,
inflow calmo H=h*f=0,487/T0, claims calmos = H (coverage 1), crash
honesto eventos x4 / f x0,5 (inflow 0,244, claims 1,948, coverage
paygo 0,125), aluguel BTC 0,31%/ano, stake total dos 21 = 61,49,
ganho de conluio 5,63/horizonte, T0=7d. Cenarios declarados, nao
evidencia; marco zero respeitado.

Tres resultados estruturais:
1) Piso alto e barato de drenar. Claim e tetado no f pago; piso c*
   paga c* por unidade paga quando o paygo seca. Drenar 1 unidade
   da reserva custa (1-c*)/c* liquido ao manufaturador: c*=0,5
   custa 1,00/unidade; c*=0,8 custa 0,25. O piso que melhor segura
   a cascata e o que mais subsidia o dreno manufaturado -- e a
   colheita de forfeiture phi*H (11:43) soma por cima.
2) Reserva finita + servico sequencial = corrida (Diamond-Dybvig
   em miniatura): quem reivindica cedo recebe c*, quem espera
   recebe 0,125 quando a reserva acaba. Pro-rata dentro da janela
   mata a corrida DENTRO da janela; entre janelas, so um teto de
   liberacao por T0 (rate limit) transforma o penhasco em rampa --
   ao preco de o piso prometido virar piso decrescente declarado.
3) Janela/lote de saida nao muda o ganho do loop (eta*eps>=1 segue
   divergindo, so mais devagar); o que muda e teto de vazao: capa
   a velocidade da cascata e da tempo a reserva/controlador, mas a
   pressao represada sai pelo preco (desconto secundario), que
   alimenta a banda/eventos por outra porta. Quantidade capada,
   preco livre: o feedback troca de variavel, nao some.
Governanca: saque discricionario por maioria 11/21 poe preco na
reserva inteira (R de 4 T0 de crash a c*=0,8 ~ 5,26, ~1 horizonte
de ganho de conluio, contra stake 61,49 se o saque for gatilho
objetivo de corte/saida em massa). Formula objetiva + liberacao
com teto + mudanca de parametro com timelock maior que a janela
de saida e o desenho que sobrevive; quem decide c* continua sendo
parametro de genese, nao voto -- voto sobre c* e voto sobre o
tamanho do subsidio ao dreno.
"""
import json
from pathlib import Path

F0, H_RATE = 0.974, 0.5
H = H_RATE * F0                 # inflow calmo = claims calmos = 0.487
INFLOW_CRASH = H * 0.5          # f x0,5
CLAIMS_CRASH = H * 4            # eventos x4
COV_PAYGO_CRASH = INFLOW_CRASH / CLAIMS_CRASH   # 0.125
STAKE_TOTAL, COLLUSION = 61.49, 5.63
RENT_BTC = 0.0031
T0_YR = 7 / 365

out = {"ancoras": {"H": H, "inflow_crash": INFLOW_CRASH,
                   "claims_crash": CLAIMS_CRASH,
                   "coverage_paygo_crash": COV_PAYGO_CRASH}}

# 1) Custo do piso: deficit/T0 de crash, reserva p/ D T0, tempo de
#    construcao raspando fracao s do inflow calmo (coverage calma
#    cai a 1-s: quem financia e o reclamante calmo).
out["piso_custo_e_construcao"] = {}
for c in (0.5, 0.65, 0.8):
    deficit = c * CLAIMS_CRASH - INFLOW_CRASH
    row = {"deficit_por_T0_crash": round(deficit, 4),
           "custo_dreno_por_unidade_reserva": round((1 - c) / c, 4)}
    for D in (1, 2, 4):
        R = D * deficit
        row[f"D={D}T0"] = {
            "reserva_R": round(R, 4),
            "R_vs_ganho_conluio_horizonte": round(R / COLLUSION, 3),
            "R_vs_stake_total": round(R / STAKE_TOTAL, 4),
            "carrego_R_BTC_por_ano": round(R * RENT_BTC, 5),
            "T0_calmos_p_skim_10pct": round(R / (0.10 * H), 1),
            "T0_calmos_p_skim_25pct": round(R / (0.25 * H), 1),
        }
    out["piso_custo_e_construcao"][f"c*={c}"] = row
out["coverage_calma_com_skim"] = {f"s={s}": 1 - s for s in (0.10, 0.25)}

# 2) Corrida ao piso: crash dura D T0, reserva cobre D_res < D.
#    Sequencial: fracao D_res/D dos claims recebe c*, resto 0,125.
#    Esperar custa (c*-0,125) por unidade -- incentivo a reivindicar
#    ja, mesmo sem precisar. Com teto de liberacao rho*R_restante/T0
#    o piso decai exponencial em vez de penhasco.
out["corrida_e_rampa"] = {}
for c in (0.5, 0.8):
    deficit = c * CLAIMS_CRASH - INFLOW_CRASH
    for D, D_res in ((4, 1), (4, 2), (8, 2)):
        out["corrida_e_rampa"][f"c*={c},crash={D}T0,reserva={D_res}T0"] = {
            "fracao_claims_no_piso_sequencial": round(D_res / D, 3),
            "perda_esperar_por_unidade": round(c - COV_PAYGO_CRASH, 4),
            "coverage_media": round((D_res * c + (D - D_res) * COV_PAYGO_CRASH) / D, 4),
        }
    # rampa: liberacao rho do restante/T0, R = 2 T0 de deficit
    R = 2 * deficit
    for rho in (0.25, 0.5):
        covs, rest = [], R
        for _ in range(4):
            rel = rho * rest
            covs.append(round((INFLOW_CRASH + rel) / CLAIMS_CRASH, 4))
            rest -= rel
        out["corrida_e_rampa"][f"c*={c},rampa_rho={rho}"] = {
            "coverage_por_T0_crash": covs, "reserva_restante": round(rest, 4)}

# 3) Dreno manufaturado sob teto de liberacao: manufaturar claim
#    paga f, recebe c*f; lucro so se somar forfeiture. Drenar R
#    inteiro custa R*(1-c)/c liquido e leva R/(teto/T0) T0.
out["dreno_manufaturado"] = {}
for c in (0.5, 0.8):
    deficit = c * CLAIMS_CRASH - INFLOW_CRASH
    R = 2 * deficit
    out["dreno_manufaturado"][f"c*={c}"] = {
        "R_2T0": round(R, 4),
        "custo_liquido_drenar_R": round(R * (1 - c) / c, 4),
        "T0_minimos_sob_teto_deficit": 2,
        "nota": "custo liquido >0 sempre; dreno e sabotagem paga, "
                "nao lucro -- salvo forfeiture phi*H somado (11:43)"}

# 4) Janela de saida: loop x_{t+1}=g*x_t, g=eta*eps. Janela de W T0
#    aplica o ganho 1x por janela: divergencia por T0 = g^(1/W).
#    Teto de vazao q_max/T0 capa eventos novos a eta*q_max*claims;
#    fila de saida com demanda d/T0 cresce (d-q_max)/T0 e o desconto
#    secundario (declarado: fila de 1 T0 de claims ~ desconto da
#    ordem do custo de esperar c*-0,125) realimenta a banda.
out["janela_saida"] = {}
for g in (1.2, 2.0):
    out["janela_saida"][f"g={g}"] = {
        f"W={W}T0_crescimento_por_T0": round(g ** (1 / W), 4)
        for W in (1, 2, 4)}
for q in (0.10, 0.25):
    for d in (0.5, 0.9):
        out["janela_saida"][f"vazao_q={q},demanda={d}"] = {
            "fila_cresce_por_T0_frac_claims": round(max(d - q, 0), 3),
            "T0_p_esvaziar_demanda_total": round(d / q, 2) if d > q else 1}

# 5) Governanca: saque discricionario 11/21 vs formula objetiva.
#    Timelock L T0 p/ mudar c*/regra: dreno maximo no timelock sob
#    teto de liberacao = L*deficit (pode ser R inteiro se L>=D_res).
out["governanca"] = {}
for c in (0.5, 0.8):
    deficit = c * CLAIMS_CRASH - INFLOW_CRASH
    out["governanca"][f"c*={c}"] = {
        "saque_discricionario_valor_R_2T0": round(2 * deficit, 4),
        "stake_em_risco_se_gatilho_objetivo": STAKE_TOTAL,
        "razao_stake_sobre_R": round(STAKE_TOTAL / (2 * deficit), 1),
        "dreno_max_timelock_4T0_sob_teto": round(4 * deficit, 4)}

if __name__ == "__main__":
    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_floor_reserve_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(json.dumps(out, indent=2, ensure_ascii=False))
