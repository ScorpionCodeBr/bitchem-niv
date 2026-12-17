"""BitChem rodada 2026-12-14 14:43 -03: desconto interno de recebivel datado.

Proximo passo de 14:13 (seguro de calendario / fila datada). Pergunta:
o comerciante vende o recebivel NIV com data de liquidacao conhecida
(lugar na janela de lote N=4) a um descontador interno, em vez de
esperar ou receber subsidio pago pelo poupador via h. O desconto de
equilibrio fica abaixo da regua de antecipacao (1,19%/mes, BC)? Quem
paga, quem recebe, e o que acontece quando rho/alpha sobem?

Correcao de enquadramento (antes da conta): vender o lugar na fila de
resgate E o mercado secundario NIV/BTC. Se houver comprador spot
liquido, a janela nao importa; o desconto e o preco de mercado da NIV
contra o par. Logo ha DOIS descontadores distintos, nao um:
 A) poupador interno: paga NIV spot, recebe NIV datada. Nao da saida
    do sistema; da imediatidade interna. Custo de oportunidade = regua
    real de emprestimo estavel 3,8%/ano (a mesma do sNIV). Ele RECEBE
    o desconto -- direcao oposta ao subsidio de 14:13, em que o
    poupador pagava via h.
 B) detentor de BTC: paga BTC, da saida (fracao alpha). Custo nao e
    ~0: ele troca BTC (retorno esperado declarado do nanocosmo,
    10%/ano; volatilidade percebida 49%/ano) por um credito datado em
    NIV, e ainda perde o premium spot (+1,91% hoje) se resgatar ao par.
    "BTC emprestado rende ~0" precifica emprestar BTC, nao vender BTC
    para segurar risco NIV datado. Confundir os dois subestima o
    desconto de saida por uma ordem de grandeza.

Modelo declarado (hipotese, nao evidencia; marco zero):
- N=4 semanas, espera media 2 semanas, ciclo 30 dias (52/12 semanas).
  Onus do comerciante = alpha*bruto + (1-alpha)*liquido (13:43/14:13),
  com a parte interna reprecificada a taxa do descontador A e a parte
  de saida a taxa do descontador B / regua de antecipacao.
- Capacidade: recebivel em aberto = fluxo/ciclo x espera media em
  ciclos. Saida bruta: alpha x vendas do segmento (estoque 30% x giro
  52/12 = 1,30x estoque total/ciclo); aberto = alpha x 0,60 do
  estoque total. Fila liquida interna: fluxo 0,1625/ciclo, aberto
  0,075. Estoques disponiveis = alocacao emergente do nanocosmo
  forward de hoje (BTC 17,6%, NIV spot 40,8%), nao parametro inventado.
- Cauda do descontador A: desconto por lote = 3,8% x 2/52 = 0,146%.
  Breakeven: p(haircut no lote) x haircut <= 0,146%. Cenarios de
  haircut declarados, nao precos inventados.
- Crise declarada: BTC -20% (estoque do descontador B encolhe),
  alpha dobra (mais saidas precisam sair), premium some. Capacidade
  pro-ciclica e medida, nao assumida.
"""
import json, math
from pathlib import Path
from acceptance_subsidy import burden_alpha
from batch_acceptance import SHARE_HIGH, S_LOGIT
from kappa_measured import RATES_MO, wait_burden_pct
from spin_batch import RULER_YR, TOL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "internal_discount_2026-12-14.json"
STATE = BASE / "state" / "simulator_state" / "nanocosm_forward.json"

N_WEEKS = 4
WAIT_WEEKS = N_WEEKS / 2
CYCLE_WEEKS = 52 / 12
BTC_EXP_YR = 0.10      # retorno esperado declarado no nanocosm_forward
BTC_VOL_YR = 0.49      # volatilidade percebida declarada no nanocosm


def retention(onus_pct, value_pct):
    return 1 / (1 + math.exp((onus_pct - value_pct) / (100 * S_LOGIT)))


def burden_mixed(alpha, rate_exit_mo, rate_internal_yr=RULER_YR):
    """Onus % estoque do comerciante/ciclo: saida (alpha) a taxa de
    antecipacao/descontador B; interno (1-alpha) ao custo do poupador A
    (liquido de 12:43 a 3,8%/ano, sem o multiplicador do comerciante)."""
    bruto = 100 * WAIT_WEEKS * rate_exit_mo
    # liquido interno: wait_burden_pct e linear na regua; regua do
    # poupador em %/mes equivalente a RULER_YR
    rate_saver_mo = (1 + RULER_YR) ** (1 / 12) - 1
    liquido = wait_burden_pct(N_WEEKS, rate_saver_mo)
    return alpha * bruto + (1 - alpha) * liquido, bruto, liquido


def main():
    state = json.loads(STATE.read_text())
    alive = [c for c in state["clients"] if not c["bankrupt"]]
    total = sum(c["wealth"] for c in alive)
    share = {a: sum(c["wealth"] * c["w"][a] for c in alive) / total
             for a in ("BTC", "NIV", "VOL", "sNIV", "bNIV")}
    btc_by_kind = {}
    for kind in sorted({c["kind"] for c in alive}):
        cs = [c for c in alive if c["kind"] == kind]
        btc_by_kind[kind] = round(
            sum(c["wealth"] * c["w"]["BTC"] for c in cs) / total, 4)
    premium = state["premium"]
    res = {"nanocosmo": {"rounds": state["rounds"],
                         "premium_pct": round(100 * premium, 3),
                         "share_pct": {k: round(100 * v, 1)
                                       for k, v in share.items()},
                         "btc_share_by_kind_pct": {
                             k: round(100 * v, 2)
                             for k, v in btc_by_kind.items()}},
           "descontador_A_poupador": {}, "retencao_mista": {},
           "capacidade": {}, "cauda_breakeven": {}, "crise": {}}
    print("nanocosmo", res["nanocosmo"])

    # A: desconto do poupador por lote e equivalente mensal
    disc_a = RULER_YR * WAIT_WEEKS / 52
    disc_a_mo = (1 + disc_a) ** (52 / WAIT_WEEKS / 12) - 1
    flow_liquid_cycle = SHARE_HIGH * (CYCLE_WEEKS / N_WEEKS) / math.sqrt(N_WEEKS)
    open_liquid = flow_liquid_cycle * WAIT_WEEKS / CYCLE_WEEKS
    income_a = flow_liquid_cycle * disc_a  # fracao estoque total/ciclo
    res["descontador_A_poupador"] = {
        "desconto_por_lote_pct": round(100 * disc_a, 4),
        "equivalente_pct_mes": round(100 * disc_a_mo, 4),
        "regua_antecipacao_pct_mes": round(100 * RATES_MO["bc_media_out26"], 2),
        "razao_regua_sobre_desconto": round(
            RATES_MO["bc_media_out26"] / disc_a_mo, 2),
        "fluxo_liquido_pct_estoque_total_ciclo": round(100 * flow_liquid_cycle, 3),
        "recebivel_aberto_pct_estoque_total": round(100 * open_liquid, 3),
        "participacao_necessaria_NIV_spot_pct": round(
            100 * open_liquid / share["NIV"], 1),
        "renda_transferida_comerciante_ao_poupador_pct_total_ciclo":
            round(100 * income_a, 4),
        "subsidio_1413_custo_pct_total_ciclo_alpha005_v020": 0.070}
    print("A", res["descontador_A_poupador"])

    # retencao com mercado misto vs esperar (13:43) vs subsidio (14:13)
    print("== retencao: interno a regua do poupador, saida a regua BC ==")
    for v in (0.0, 0.20):
        for alpha in (0.0, 0.02, 0.05, 0.10, 0.25):
            onus, bruto, liquido = burden_mixed(
                alpha, RATES_MO["bc_media_out26"])
            onus_wait = burden_alpha(N_WEEKS, alpha,
                                     RATES_MO["bc_media_out26"])
            key = f"v{v}_alfa{alpha}"
            res["retencao_mista"][key] = {
                "onus_misto_pct_ciclo": round(onus, 4),
                "onus_esperando_pct_ciclo": round(onus_wait, 4),
                "retencao_mista_pct": round(100 * retention(onus, v), 1),
                "retencao_esperando_pct": round(
                    100 * retention(onus_wait, v), 1)}
            print(key, res["retencao_mista"][key])
    # alfa maximo p/ retencao 80%: onus <= v - S*ln(4)
    for v in (0.0, 0.20):
        onus_max = v - 100 * S_LOGIT * math.log(4)
        _, bruto, liquido = burden_mixed(0.0, RATES_MO["bc_media_out26"])
        alfa_max = (onus_max - liquido) / (bruto - liquido)
        res["retencao_mista"][f"alfa_max_ret80_v{v}"] = round(alfa_max, 4)
        print(f"alfa_max ret80 v={v}: {alfa_max:.4f}")

    # B: piso do descontador BTC (sem premio de risco ainda)
    disc_b_floor = BTC_EXP_YR * WAIT_WEEKS / 52
    sigma_2wk = BTC_VOL_YR * math.sqrt(WAIT_WEEKS / 52)
    res["descontador_B_btc"] = {
        "piso_retorno_esperado_por_lote_pct": round(100 * disc_b_floor, 4),
        "equivalente_pct_mes": round(
            100 * ((1 + disc_b_floor) ** (52 / WAIT_WEEKS / 12) - 1), 4),
        "sigma_btc_2sem_pct": round(100 * sigma_2wk, 2),
        "premium_spot_perdido_no_resgate_ao_par_pct": round(100 * premium, 3),
        "nota": "piso sem premio de risco, sem haircut, sem custo de "
                "liquidez; premium so entra se ele pagar preco spot"}
    print("B", res["descontador_B_btc"])

    # capacidade do descontador B: aberto de saida = alpha x 0,60
    sales_cycle = SHARE_HIGH * CYCLE_WEEKS
    open_per_alpha = sales_cycle * WAIT_WEEKS / CYCLE_WEEKS
    print("== capacidade B (estoque BTC do nanocosmo) ==")
    for alpha in (0.02, 0.05, 0.10, 0.25):
        aberto = alpha * open_per_alpha
        res["capacidade"][f"alfa{alpha}"] = {
            "recebivel_aberto_pct_estoque_total": round(100 * aberto, 3),
            "pct_do_estoque_BTC_total": round(100 * aberto / share["BTC"], 1)}
        print(alpha, res["capacidade"][f"alfa{alpha}"])
    for frac_commit in (0.25, 0.50, 1.0):
        res["capacidade"][f"alfa_max_comprometendo_{frac_commit}_do_BTC"] = \
            round(frac_commit * share["BTC"] / open_per_alpha, 4)
    print({k: v for k, v in res["capacidade"].items()
           if "alfa_max" in k})

    # cauda: breakeven do descontador A
    print("== breakeven cauda A: p x haircut <= desconto do lote ==")
    for haircut in (0.02, 0.05, 0.10, 0.20):
        p_max = disc_a / haircut
        res["cauda_breakeven"][f"haircut{haircut}"] = {
            "p_max_por_lote_pct": round(100 * p_max, 2),
            "p_max_por_ciclo_pct": round(
                100 * (1 - (1 - p_max) ** (CYCLE_WEEKS / N_WEEKS)), 2)}
        print(haircut, res["cauda_breakeven"][f"haircut{haircut}"])

    # crise declarada: BTC -20%, alpha dobra, premium some
    btc_crisis_share = share["BTC"] * 0.8 / (1 - 0.2 * share["BTC"])
    for alpha_calm in (0.05, 0.10):
        aberto = 2 * alpha_calm * open_per_alpha
        res["crise"][f"alfa_calmo{alpha_calm}_dobra"] = {
            "aberto_pct_estoque_total": round(100 * aberto, 3),
            "pct_do_estoque_BTC_em_crise": round(
                100 * aberto / btc_crisis_share, 1)}
    res["crise"]["share_BTC_pos_queda20_pct"] = round(100 * btc_crisis_share, 2)
    print("crise", res["crise"])

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
