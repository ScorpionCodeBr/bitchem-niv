"""BitChem rodada 2026-12-14 14:13 -03: subsidio de aceitacao.

Proximo passo de 13:43. Achado anterior: com kappa medido (antecipacao
de recebiveis, 1,19%/mes media BC), a janela N=4 nao retem o comerciante
(retencao 3-9% com v=0,20%/ciclo) e o comparador brasileiro e o pagamento instantâneo
(instantaneo, ~gratis), nao o cartao. Pergunta: quanto subsidio por
ciclo, pago ao segmento de alto giro, compra retencao de 80% em N=4 --
e esse subsidio cabe no bolo que o detentor de BTC ja paga (premium do
nanocosmo) sem estourar a tolerancia h do poupador?

Modelo declarado (hipotese, nao evidencia; marco zero):
- Subsidio s (% do estoque do comerciante/ciclo de 30 dias) reduz o
  onus efetivo: retencao logistica de 13:13/13:43, dispersao 0,05 p.p.
  s para retencao-alvo R: s = onus - v + S*ln(R/(1-R)).
- Onus com alfa (13:43): alfa = fracao das saidas que precisa sair do
  sistema e paga o preco bruto de antecipacao; 1-alfa so espera o
  liquido do netting. Reguas: media/mediana/minima do BC de 13:43.
- Custo total: segmento alto giro = SHARE_HIGH (30% do estoque, 13:13),
  retido a 80%. Duas variantes: subsidio condicional a ficar (paga so
  o retido) e incondicional (paga o segmento inteiro).
- Quem paga: detentor via h sobre o estoque NIV+sNIV. Base pagadora =
  alocacao emergente do nanocosmo forward de hoje (estado real da
  rodada), nao parametro inventado. Teto: TOL = 0,20%/ciclo (12:13).
- Bolo do premium: premium x estoque NIV+sNIV e valor de ESTOQUE, uma
  vez so -- e so e caixa do protocolo se a emissao capturar o premium.
  Premium de estoque na mao de detentor antigo nao paga subsidio.
  Mede-se quantos ciclos o bolo capturado cobriria, e o h recorrente
  equivalente. Correcao adversarial: o mesmo bolo nao pode financiar
  ao mesmo tempo o deficit da cauda rho=0,5 (13:13) e o subsidio.
- Endogeneidade: subsidio por unidade de estoque atrai alto giro
  (inclusive giro fabricado/wash). Varre-se SHARE_HIGH 0,30->0,50 e o
  custo da cauda correspondente; sem teto/condicionalidade, o segmento
  subsidiado cresce ate comer o bolo.
"""
import json, math
from pathlib import Path
from batch_acceptance import SHARE_HIGH, S_LOGIT
from exit_spiral import cost_per_cycle
from kappa_measured import RATES_MO, wait_burden_pct
from spin_batch import q_eff, TOL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "acceptance_subsidy_2026-12-14.json"
STATE = BASE / "state" / "simulator_state" / "nanocosm_forward.json"


def burden_alpha(n_weeks, alpha, rate_mo):
    bruto = 100 * (n_weeks / 2) * rate_mo
    liquido = wait_burden_pct(n_weeks, rate_mo)
    return alpha * bruto + (1 - alpha) * liquido


def subsidy_needed(n_weeks, alpha, value_pct, rate_mo, target=0.80):
    """s em % do estoque do comerciante/ciclo para retencao-alvo."""
    onus = burden_alpha(n_weeks, alpha, rate_mo)
    return max(0.0, onus - value_pct + 100 * S_LOGIT * math.log(target / (1 - target)))


def main():
    state = json.loads(STATE.read_text())
    alive = [c for c in state["clients"] if not c["bankrupt"]]
    total = sum(c["wealth"] for c in alive)
    share = {a: sum(c["wealth"] * c["w"][a] for c in alive) / total
             for a in ("BTC", "NIV", "VOL", "sNIV", "bNIV")}
    payer_share = share["NIV"] + share["sNIV"]
    premium = state["premium"]
    premium_pool_pct = 100 * premium * payer_share  # % riqueza total, uma vez
    res = {"nanocosmo": {"rounds": state["rounds"], "premium_pct": round(100 * premium, 3),
                         "share_niv_sniv_pct": round(100 * payer_share, 1),
                         "premium_pool_pct_riqueza_uma_vez": round(premium_pool_pct, 3),
                         "tol_pct_ciclo": round(100 * TOL, 3)},
           "subsidio_N4": {}, "alfa_max": {}, "endogeneidade": {}}
    print("nanocosmo", res["nanocosmo"])

    print("== subsidio para retencao 80% em N=4 (regua media BC) ==")
    r = RATES_MO["bc_media_out26"]
    for v in (0.0, 0.10, 0.20):
        for alpha in (0.0, 0.02, 0.05, 0.10, 0.25, 0.50, 1.0):
            s = subsidy_needed(4, alpha, v, r)
            cost_cond = SHARE_HIGH * 0.80 * s          # % estoque total/ciclo
            cost_uncond = SHARE_HIGH * s
            h_cond = cost_cond / payer_share           # % estoque pagador/ciclo
            key = f"v{v}_alfa{alpha}"
            res["subsidio_N4"][key] = {
                "onus_pct_ciclo": round(burden_alpha(4, alpha, r), 4),
                "subsidio_pct_estoque_comerciante_ciclo": round(s, 4),
                "subsidio_pct_vendas_ciclo": round(s / (52 / 12), 4),
                "custo_condicional_pct_total_ciclo": round(cost_cond, 4),
                "custo_incondicional_pct_total_ciclo": round(cost_uncond, 4),
                "h_necessario_pct_ciclo": round(h_cond, 4),
                "h_sobre_tol_pct": round(100 * h_cond / (100 * TOL), 1),
                "ciclos_cobertos_bolo_premium": round(premium_pool_pct / cost_cond, 1)
                if cost_cond else None}
            print(key, res["subsidio_N4"][key])

    print("== reguas alternativas, v=0,20, alfa=0,05 ==")
    for name in ("bc_min_nov26", "bc_media_out26", "bc_mediana_nov26", "maquininha_alta"):
        s = subsidy_needed(4, 0.05, 0.20, RATES_MO[name])
        cost = SHARE_HIGH * 0.80 * s
        res["subsidio_N4"][f"regua_{name}"] = {
            "subsidio_pct_comerciante": round(s, 4),
            "custo_pct_total_ciclo": round(cost, 4),
            "h_pct_ciclo": round(cost / payer_share, 4)}
        print(name, res["subsidio_N4"][f"regua_{name}"])

    print("== alfa maximo para o subsidio caber em h <= TOL (e TOL/2) ==")
    for v in (0.0, 0.20):
        for frac_tol in (1.0, 0.5):
            # custo_cond <= frac_tol*TOL*payer_share  =>  s <= teto
            s_max = frac_tol * 100 * TOL * payer_share / (SHARE_HIGH * 0.80)
            bruto = 100 * 2 * r
            liquido = wait_burden_pct(4, r)
            onus_max = s_max + v - 100 * S_LOGIT * math.log(4)
            alfa_max = (onus_max - liquido) / (bruto - liquido)
            key = f"v{v}_h_max_{frac_tol}tol"
            res["alfa_max"][key] = {"s_max_pct_comerciante": round(s_max, 4),
                                    "alfa_max": round(alfa_max, 4)}
            print(key, res["alfa_max"][key])

    print("== dupla contagem: subsidio + deficit da cauda rho=0,5 (N=4) ==")
    deficit = 100 * cost_per_cycle(SHARE_HIGH, q_eff(4, 0.5)) - 100 * TOL
    res["deficit_cauda_rho05_N4_pp_ciclo"] = round(deficit, 4)
    print("deficit cauda pp/ciclo", round(deficit, 4),
          "h da cauda sozinha %/ciclo", round(max(deficit, 0) / payer_share, 4))

    print("== endogeneidade: subsidio atrai alto giro (alfa=0,05, v=0,20) ==")
    s = subsidy_needed(4, 0.05, 0.20, r)
    for share_high in (0.30, 0.40, 0.50, 0.70):
        cost = share_high * 0.80 * s
        calm = 100 * cost_per_cycle(share_high, q_eff(4, 0.0))
        crisis = 100 * cost_per_cycle(share_high, q_eff(4, 0.5))
        res["endogeneidade"][f"share_high_{share_high}"] = {
            "custo_subsidio_pct_total_ciclo": round(cost, 4),
            "h_subsidio_pct_ciclo": round(cost / payer_share, 4),
            "custo_regime_calmo_pp": round(calm, 4),
            "custo_regime_rho05_pp": round(crisis, 4)}
        print(share_high, res["endogeneidade"][f"share_high_{share_high}"])

    OUT.write_text(json.dumps(res, indent=1))
    print("salvo", OUT.name)


if __name__ == "__main__":
    main()
