"""BitChem 2026-12-16 14:43 - ganho/teto de velocidade de R + 2o sinal interno.

Controlador declarado: dlnR/dia = clip(k*premio, -v, +v).
Ancoras das rodadas anteriores: Q=2142, divida=1401, densidade de
liquidacao 0.379 da divida por unidade de lnR (R +10% liquida 3,79%),
bonus de liquidacao 5-10%, profundidade do pool D = fracao de Q.
Cenarios declarados, nao evidencia forward. Fiat so termometro.
"""
import json, math
from pathlib import Path

Q, DEBT, DENS = 2142.0, 1401.0, 0.379
OUT = {}

# 1) Crash real declarado: BTC cai f num dia (ou d/dia por n dias);
#    R precisa subir ln(1/(1-f)). Com teto v/dia, tempo p/ fechar e
#    area de desvio (integral do depeg, em %-dias) que o detentor paga.
crash = {}
for f in (0.10, 0.30, 0.50):
    need = -math.log(1 - f)
    row = {}
    for v in (0.005, 0.01, 0.02, 0.05, 0.10):
        t = need / v
        # desvio em ln comeca em need e cai linearmente a v/dia: area=need*t/2
        row[f"v_{v}"] = {"dias_p_fechar": round(t, 1),
                         "area_desvio_pct_dias": round(100 * need * t / 2, 1),
                         "dias_acima_5pct": round(max(0.0, (need - 0.05)) / v, 1)}
    crash[f"queda_{f}"] = {"lnR_necessario": round(need, 3), **row}
OUT["crash_vs_teto_v"] = crash
# Se BTC segue caindo d/dia, R precisa andar d/(1-d) ao dia so p/ empatar:
OUT["v_minimo_p_empatar_queda_continua"] = {
    f"d_{d}": round(d / (1 - d), 4) for d in (0.01, 0.03, 0.05, 0.10)}

# 2) Manipulacao sustentada: premio p mantido; R anda min(k p, v)/dia.
#    Ganho/dia = bonus * divida liquidada/dia = b*DEBT*DENS*drift.
#    Custo/dia declarado = p * fluxo de arbitragem que vende no premio,
#    fluxo = phi * D (phi = rotacao diaria da profundidade, nao observavel).
#    phi* = rotacao minima que torna manipular deficitario.
manip = {}
for v in (0.005, 0.01, 0.02, 0.05, 0.10):
    for b in (0.05, 0.10):
        gain_day = b * DEBT * DENS * v
        row = {"ganho_por_dia": round(gain_day, 3)}
        for depth_frac in (0.02, 0.10, 0.50):
            D = depth_frac * Q
            for p in (0.02, 0.05):
                row[f"phi_estrela_D{depth_frac}_p{p}"] = round(gain_day / (p * D), 3)
        manip[f"v_{v}_bonus_{b}"] = row
OUT["manipulacao_sustentada"] = manip
# k sem teto: drift = k*p; k=0.2, p=5% -> 1%/dia (equivale v=1% no ganho,
# mas sem teto o manipulador escolhe p p/ acelerar: ganho/custo por dia
# = b*DEBT*DENS*k*p / (p*phi*D) independe de p -> k alto nao e punido
# pelo custo de sustentar, so o teto v limita a velocidade do saque.)
OUT["sem_teto_razao_ganho_custo"] = {
    f"k_{k}_D{df}_phi{phi}": round(0.05 * DEBT * DENS * k / (phi * df * Q), 2)
    for k in (0.2, 1.0) for df in (0.02, 0.10) for phi in (0.05, 0.2, 1.0)}

# 3) Cascata: R anda v/dia -> liquida DENS*v da divida/dia, vende
#    colateral ~1.1x isso. Impulso de premio/dia = venda/D.
#    Absorcao declarada phi*D/dia. Estavel se venda <= absorcao:
#    v_max_cascata = phi*D / (1.1*DENS*DEBT).
casc = {}
for df in (0.02, 0.10, 0.50):
    D = df * Q
    for phi in (0.05, 0.2, 1.0):
        casc[f"D{df}_phi{phi}"] = {
            "v_max_estavel": round(phi * D / (1.1 * DENS * DEBT), 4),
            "impulso_premio_por_1pct_R": round(1.1 * DENS * DEBT * 0.01 / D, 4)}
OUT["cascata"] = casc
# Ganho de laco sem teto: g = k * (dpremio/dlnR) = k*1.1*DENS*DEBT/D
OUT["ganho_laco_sem_teto"] = {
    f"k_{k}_D{df}": round(k * 1.1 * DENS * DEBT / (df * Q), 2)
    for k in (0.05, 0.2, 0.5) for df in (0.02, 0.10, 0.50)}

# 4) Segundo sinal: sinal do fluxo liquido de cunhagem.
#    Premio+ & cunhagem liquida- = fuga p/ estavel (BTC caindo): subir R.
#    Premio+ & cunhagem liquida+ = demanda/expansao: cunhar, R parado.
#    Acuracia declarada a do sinal; desvio esperado se premio=5%.
OUT["segundo_sinal_fluxo_cunhagem"] = {
    f"acuracia_{a}": {"desvio_esperado_pct": round(100 * (1 - a) * 0.05, 2),
                      "prob_resposta_errada": round(1 - a, 2)}
    for a in (0.5, 0.7, 0.85, 0.95)}
# Fingir o fluxo: wash mint/redeem de F=fQ pagando taxa de cunhagem;
# ou cunhar-e-segurar T dias com colateral CR e carrego declarado.
wash = {}
for fq in (0.01, 0.025, 0.05):
    F = fq * Q
    for fee in (0.001, 0.005):
        wash[f"F{fq}Q_taxa{fee}"] = round(F * fee, 3)
    for days, carry in ((7, 0.03), (30, 0.03), (30, 0.10)):
        wash[f"F{fq}Q_segurar{days}d_CR2_carrego{carry}"] = round(
            F * 2 * carry * days / 365, 3)
OUT["custo_fingir_fluxo"] = wash
OUT["ganho_referencia_bonus_5_10pct_R_mais_5pct"] = [
    round(b * DEBT * DENS * 0.05, 2) for b in (0.05, 0.10)]
# Sinal caro de verdade: fila de resgate/unstaking mede tempo, nao fluxo;
# fingir exige capital preso na fila pelo tempo da janela (custo acima com
# T=janela) E sem poder sair se R andar contra -- opcao vendida de graca.
# Spread sNIV/bNIV: mercado fino declarado D_b=1-5% de Q, mover spread
# 5% custa perda realizada ~0.5*0.05*D_b (como premio, 14:13).
OUT["custo_mover_spread_sniv_bniv_5pct"] = {
    f"Db_{df}Q": round(0.5 * 0.05 * df * Q, 3) for df in (0.01, 0.05)}

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state"
         / "simulator_state" / "alarm_r_speed_2026-12-16.json")
    p.write_text(json.dumps(OUT, indent=1, ensure_ascii=False))
    print(json.dumps(OUT, indent=1, ensure_ascii=False))
