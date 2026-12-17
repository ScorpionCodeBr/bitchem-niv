"""BitChem rodada 2026-12-16 18:13 -03: profundidade minima do pool do
premio no bootstrap + cura do tomador offline (buraco nomeado as 17:43).

Pergunta: R por formula le o premio interno; pool raso torna falsificar
barato (breakeven 1,2% do K_c a custo 0,05/dia). Quanta profundidade
minima faz o custo de sustentar premio manipulado superar o ganho
capado pela vazao, quem fornece essa profundidade no inicio sem virar
dono disfarcado, e como cura tomador offline/sem liquidez em 2-6h?

Modelo declarado (nao evidencia forward; marco zero respeitado):
pool CPMM NIV/BTC com profundidade D = valor de um lado (TVL=2D).
Empurrar o preco +p e o arbitrador restaurar custa ao manipulador,
por episodio, L(D,p) = D*(sqrt(1+p)-1)^2 * 2  (ida e volta contra a
curva; aproximacao declarada). Sustentacao diaria: arbitragem honesta
restaura o preco uma vez ao dia (declarado; se restaura n vezes, custo
multiplica por n e D_min divide por n). Ganho capado: excesso 10%
sobre vazao de exercicio E=12,5/dia = 1,25/dia (17:43). Falsificar
CR0=1,2 pede R +9,1% = 2,9 dias ao teto v=3%/dia, com premio sustentado
p >= limiar que move R no teto (grid p=2/5/9%).
"""
import json, math
from pathlib import Path

Q, KC, EXCESS = 2142.0, 120.0, 0.10
E_FLOW = 12.5                      # vazao de exercicio/dia (17:43)
GAIN_DAY = EXCESS * E_FLOW         # 1,25/dia
DAYS_CR12 = math.log1p(1.2/1.1-1)/math.log1p(0.03)   # 2,9 dias
STAKE11 = 61.49
out = {"anchors": {"Q": Q, "K_c": KC, "excess_pct": 10.0,
                   "flow_per_day": E_FLOW, "gain_per_day": GAIN_DAY,
                   "days_false_CR0_1.2": round(DAYS_CR12, 2)}}

def sustain_cost_day(D, p, restores_per_day=1):
    return restores_per_day * 2 * D * (math.sqrt(1+p)-1)**2

# 1) Profundidade minima: custo/dia > ganho/dia capado.
out["min_depth"] = {}
for p in (0.02, 0.05, 0.09):
    for n in (1, 4, 24):
        dmin = GAIN_DAY / sustain_cost_day(1.0, p, n)
        out["min_depth"][f"p={p}_restores={n}/dia"] = {
            "D_min": round(dmin, 1), "D_min_pct_Q": round(dmin/Q*100, 1),
            "TVL_pct_Q": round(2*dmin/Q*100, 1)}
# custo/dia em profundidades plausiveis de bootstrap (p=5%, n=1 e n=4)
out["sustain_cost_at_depth"] = {}
for frac in (0.005, 0.01, 0.025, 0.05, 0.10):
    D = frac * Q
    out["sustain_cost_at_depth"][f"D={frac*100:.1f}%Q"] = {
        "D": round(D, 1),
        "cost_day_p5_n1": round(sustain_cost_day(D, 0.05, 1), 3),
        "cost_day_p5_n4": round(sustain_cost_day(D, 0.05, 4), 3),
        "gain_day": GAIN_DAY,
        "falsify_profitable_n1": sustain_cost_day(D, 0.05, 1) < GAIN_DAY}

# 2) Alternativas a profundidade bruta (bootstrap nao tem 47% de Q em LP):
# (a) vazao proporcional a profundidade: E(D) tal que ganho/dia <= custo/dia
#     em D=1%Q, p=5%, n=4 -> E_max; tempo p/ drenar K_c nesse teto.
# (b) v_R escalado pela profundidade: v_eff = v*min(1, D/D_min) alonga os
#     dias de falsificacao (custo total = custo/dia x dias) sem LP novo.
# (c) TWAP/mediana do premio em janela T: manipulador sustenta T dias
#     antes de R sequer comecar a subir no teto.
D_BOOT = 0.01 * Q
cost_boot = sustain_cost_day(D_BOOT, 0.05, 4)
out["alternatives_at_D_1pctQ"] = {
    "cost_day_p5_n4": round(cost_boot, 4),
    "E_max_flow_for_breakeven": round(cost_boot/EXCESS, 3),
    "days_to_exercise_Kc_at_E_max": round(KC/(cost_boot/EXCESS), 1),
    "note": "vazao so-profundidade estrangula a liquidacao honesta"}
for frac in (0.01, 0.025, 0.05):
    D = frac*Q
    dmin = GAIN_DAY/sustain_cost_day(1.0, 0.05, 4)
    v_eff = 0.03*min(1.0, D/dmin)
    days = math.log1p(1.2/1.1-1)/math.log1p(v_eff)
    out["alternatives_at_D_1pctQ"][f"v_scaled_D={frac*100:.1f}%Q"] = {
        "v_eff_pct_day": round(v_eff*100, 3),
        "days_to_falsify_CR12": round(days, 1),
        "total_sustain_cost": round(sustain_cost_day(D, 0.05, 4)*days, 3),
        "gain_one_wave_capped": GAIN_DAY}
for T in (1, 3, 7):
    out["alternatives_at_D_1pctQ"][f"TWAP_{T}d"] = {
        "extra_sustain_cost": round(cost_boot*T, 4),
        "vs_gain_day": GAIN_DAY}

# 3) Quem fornece D no inicio: LP subsidiado vs liquidez do protocolo.
# Custo do LP: IL em queda k do BTC (CPMM) + carrego perdido vs reference lending protocol
# 0,31%/ano, menos taxas (volume bootstrap ~0 declarado). Subsidio que
# cobre IL+carrego por horizonte (30d) sobre D=2,5%Q e 5%Q; fonte:
# demurrage delta sobre Q (01:13) -> delta necessario por horizonte.
out["lp_subsidy"] = {}
for frac in (0.025, 0.05):
    D = frac*Q
    for k in (0.7, 0.5):
        il = abs(2*math.sqrt(k)/(1+k)-1)          # fracao do TVL
        cost = il*2*D + 0.0031*2*D*30/365
        out["lp_subsidy"][f"D={frac*100:.1f}%Q_BTCx{k}"] = {
            "IL_pct_TVL": round(il*100, 2), "cost_30d": round(cost, 2),
            "delta_needed_pct_Q_30d": round(cost/Q*100, 3)}
# liquidez do protocolo (POL): escrow de genese dos 21 (12:43: 2,4% do
# stake) nao compra D=5%Q; POL via delta acumulado leva quantos horizontes
out["lp_subsidy"]["genesis_escrow_vs_D"] = {
    "escrow_2.4pct_stake": round(0.024*STAKE11, 2),
    "D_2.5pctQ_TVL": round(2*0.025*Q, 1),
    "escrow_covers_pct_TVL": round(0.024*STAKE11/(2*0.025*Q)*100, 1)}

# 4) Cura do tomador offline: tres desenhos.
# (a) escrow de cura pre-autorizado do proprio tomador: buffer b sobre a
#     divida; cobre aporte p/ restaurar CR 1,1->1,2 (0,1 x divida*R) se
#     b>=10%; carrego do buffer a reference lending protocol 0,31% vs funding 7,9% APR.
# (b) cura por terceiro com desconto d: estranho aporta A=0,1*divida*R e
#     recebe claim senior A*(1+d) sobre o colateral; lucro do estranho
#     vs liquidar (excesso 10% sobre divida*R inteiro): capital necessario
#     e 10x menor; d maximo que ainda sai mais barato que liquidar p/
#     o tomador (perda liquidacao = 10% divida*R; perda cura = d*A).
# (c) auto-cura por venda de fatia do colateral pelo contrato: sem
#     liquidez externa se vende no pool raso -> impacto de preco da fatia
#     s sobre D; fatia p/ restaurar CR vendendo colateral e pagando divida.
out["offline_cure"] = {}
for b in (0.05, 0.10, 0.20):
    out["offline_cure"][f"escrow_buffer_{int(b*100)}pct"] = {
        "covers_topup_CR11_to_12": b >= 0.10,
        "carry_cost_pct_debt_year_lending": round(b*0.31, 3),
        "carry_cost_pct_debt_year_funding": round(b*7.9, 2)}
A = 0.10  # aporte por unidade divida*R
for d in (0.02, 0.05, 0.10, 0.20):
    out["offline_cure"][f"third_party_discount_{int(d*100)}pct"] = {
        "stranger_capital_per_unit": A,
        "borrower_loss_per_unit": round(d*A, 4),
        "vs_liquidation_loss": EXCESS,
        "stranger_return_on_capital_pct": d*100}
out["offline_cure"]["capital_cure_vs_liquidate"] = {
    "cure_capital_for_flow_12.5": round(A*E_FLOW, 2),
    "liquidation_capital_for_flow_12.5": E_FLOW,
    "ratio": round(E_FLOW/(A*E_FLOW), 1)}
# auto-cura: vender fatia s do colateral (CR=1,1) p/ pagar divida ate
# CR=1,2 sem impacto: (1,1-s)/(1-s)=1,2 -> s=0,5 da divida*R (!); com
# impacto no pool D, perda extra ~ s^2/(2D) por unidade de divida*R.
s = (1.2-1.1)/(1.2-1)  # fracao da divida*R vendida
out["offline_cure"]["self_cure_slice"] = {"slice_per_unit_debtR": round(s, 3)}
for frac in (0.01, 0.05):
    D = frac*Q
    out["offline_cure"][f"self_cure_impact_D={frac*100:.0f}%Q_flow12.5"] = {
        "impact_loss": round((s*E_FLOW)**2/(2*D), 3),
        "vs_excess_saved": round(EXCESS*E_FLOW, 2)}

if __name__ == "__main__":
    dest = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_premium_bootstrap_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
