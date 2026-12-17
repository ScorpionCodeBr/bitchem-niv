"""BitChem rodada 2026-12-14 15:13 -03: hibrido desconto interno +
subsidio direcionado so a fracao de saida alfa.

Proximo passo de 14:43. Pergunta: desconto interno (parte 1-alfa, o
poupador RECEBE) + subsidio so sobre a parte alfa que precisa sair
do sistema retem 80% do comerciante (v=0,20%/ciclo) cabendo em
h <= TOL=0,20%/ciclo do poupador -- e quem verifica alfa sem criar
incentivo a inflar a saida declarada?

Modelo declarado (hipotese, nao evidencia; marco zero):
- Onus misto de 14:43: alfa*bruto + (1-alfa)*liquido, bruto a regua
  BC 1,19%/mes, liquido a regua do poupador 3,8%/ano. Retencao
  logistica S=0,05 p.p./ciclo. Subsidio s (% estoque comerciante/
  ciclo) para retencao 80%: s = onus - v + S*ln(4), mas o subsidio
  DIRECIONADO tem teto fisico: nao pode exceder o componente de
  saida alfa*bruto (subsidiar 100% do desconto de saida). Se
  s > alfa*bruto, nem saida gratis retem: sobra o onus interno.
- Custo: segmento alto giro SHARE_HIGH=30%, retido 80%, pago via h
  sobre NIV+sNIV (alocacao emergente do nanocosmo forward de hoje).
  Comparacao com 14:13 (subsidio sobre o onus inteiro, sem desconto
  interno): s_antigo da formula de acceptance_subsidy.
- Verificacao de alfa: subsidio pago por alfa DECLARADO e linear
  crescente em alfa (inclinacao bruto-liquido); mede-se o ganho de
  declarar alfa maior que o real. Subsidio pago so sobre fluxo de
  saida VERIFICADO (BTC sai, recebivel liquida) ainda admite saida
  ficticia com cumplice: o desconto pago ao descontador B vira
  transferencia interna do par, e o ganho liquido e o subsidio
  menos custos de ida-e-volta. Mede-se esse ganho por ciclo.
- Crise declarada: alfa dobra e BTC -20% (capacidade do descontador
  B de 14:43); compara-se o que aperta primeiro, h ou capacidade.
"""
import json, math
from pathlib import Path
from acceptance_subsidy import burden_alpha
from batch_acceptance import SHARE_HIGH, S_LOGIT
from internal_discount import burden_mixed, retention
from kappa_measured import RATES_MO
from spin_batch import TOL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "hybrid_alpha_subsidy_2026-12-14.json"
STATE = BASE / "state" / "simulator_state" / "nanocosm_forward.json"
R = RATES_MO["bc_media_out26"]


def subsidy_hybrid(alpha, v):
    onus, bruto, liquido = burden_mixed(alpha, R)
    s = max(0.0, onus - v + 100 * S_LOGIT * math.log(4))
    return onus, bruto, liquido, s


def main():
    state = json.loads(STATE.read_text())
    alive = [c for c in state["clients"] if not c["bankrupt"]]
    total = sum(c["wealth"] for c in alive)
    share = {a: sum(c["wealth"] * c["w"][a] for c in alive) / total
             for a in ("BTC", "NIV", "VOL", "sNIV", "bNIV")}
    payer = share["NIV"] + share["sNIV"]
    res = {"nanocosmo": {"rounds": state["rounds"],
                         "premium_pct": round(100 * state["premium"], 3),
                         "share_pct": {k: round(100 * v, 1)
                                       for k, v in share.items()},
                         "payer_niv_sniv_pct": round(100 * payer, 1)},
           "hibrido": {}, "alfa_max_h": {}, "verificacao": {}, "crise": {}}
    print("nanocosmo", res["nanocosmo"])

    print("== hibrido: subsidio so na saida, retencao-alvo 80% ==")
    for v in (0.0, 0.20):
        for alpha in (0.0, 0.02, 0.05, 0.10, 0.25, 0.50):
            onus, bruto, liquido, s = subsidy_hybrid(alpha, v)
            exit_comp = alpha * bruto
            feasible = s <= exit_comp + 1e-12
            # retencao maxima se subsidiar 100% da saida
            ret_max = retention(onus - exit_comp, v)
            cost = SHARE_HIGH * 0.80 * s
            h = cost / payer
            s_old = max(0.0, burden_alpha(4, alpha, R) - v
                        + 100 * S_LOGIT * math.log(4))
            key = f"v{v}_alfa{alpha}"
            res["hibrido"][key] = {
                "onus_misto_pct_ciclo": round(onus, 4),
                "subsidio_pct_estoque_comerciante_ciclo": round(s, 4),
                "componente_saida_pct": round(exit_comp, 4),
                "fracao_do_desconto_saida_subsidiada_pct":
                    round(100 * s / exit_comp, 1) if exit_comp else None,
                "viavel_so_na_saida": feasible,
                "retencao_max_saida_gratis_pct": round(100 * ret_max, 1),
                "custo_pct_total_ciclo": round(cost, 4),
                "h_pct_ciclo": round(h, 4),
                "h_sobre_tol_pct": round(100 * h / (100 * TOL), 1),
                "subsidio_1413_sem_desconto_interno_pct": round(s_old, 4),
                "razao_antigo_sobre_hibrido":
                    round(s_old / s, 2) if s else None}
            print(key, res["hibrido"][key])

    # alfa maximo para h <= TOL e h <= TOL/2 (v=0,20): s linear em alfa
    _, bruto, liquido = burden_mixed(0.0, R)
    for frac in (1.0, 0.5):
        s_max = frac * 100 * TOL * payer / (SHARE_HIGH * 0.80)
        # s(alfa) = liquido + alfa*(bruto-liquido) - v + S*ln4
        alfa_max = (s_max + 0.20 - 100 * S_LOGIT * math.log(4)
                    - liquido) / (bruto - liquido)
        res["alfa_max_h"][f"h_max_{frac}tol"] = {
            "s_max_pct_comerciante": round(s_max, 4),
            "alfa_max": round(alfa_max, 4)}
        print("alfa_max", frac, res["alfa_max_h"][f"h_max_{frac}tol"])

    # verificacao: ganho de inflar alfa declarado (v=0,20)
    print("== ganho de declarar alfa maior que o real ==")
    for real, declared in ((0.02, 0.05), (0.05, 0.10), (0.05, 0.25),
                           (0.10, 0.25)):
        s_real = subsidy_hybrid(real, 0.20)[3]
        s_decl = subsidy_hybrid(declared, 0.20)[3]
        res["verificacao"][f"real{real}_decl{declared}"] = {
            "ganho_pct_estoque_comerciante_ciclo": round(s_decl - s_real, 4),
            "custo_extra_pct_total_ciclo":
                round(SHARE_HIGH * 0.80 * (s_decl - s_real), 4)}
        print(real, declared, res["verificacao"][f"real{real}_decl{declared}"])
    # inclinacao: cada +1 p.p. de alfa declarado
    res["verificacao"]["inclinacao_por_pp_alfa_pct_comerciante"] = \
        round(0.01 * (bruto - liquido), 4)

    # crise declarada: alfa dobra, BTC -20%; h vs capacidade B
    print("== crise: alfa dobra, BTC -20% ==")
    btc_crisis = share["BTC"] * 0.8 / (1 - 0.2 * share["BTC"])
    payer_crisis = payer / (1 - 0.2 * share["BTC"])
    for alpha_calm in (0.05, 0.10, 0.15):
        alpha = 2 * alpha_calm
        _, _, _, s = subsidy_hybrid(alpha, 0.20)
        cost = SHARE_HIGH * 0.80 * s
        h = cost / payer_crisis
        open_exit = alpha * 0.60  # aberto = alfa x 0,60 (14:43)
        res["crise"][f"alfa_calmo{alpha_calm}"] = {
            "alfa_crise": alpha,
            "h_pct_ciclo": round(h, 4),
            "h_sobre_tol_pct": round(100 * h / (100 * TOL), 1),
            "recebivel_aberto_pct_total": round(100 * open_exit, 2),
            "pct_do_estoque_BTC_em_crise":
                round(100 * open_exit / btc_crisis, 1)}
        print(alpha_calm, res["crise"][f"alfa_calmo{alpha_calm}"])

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
