"""BitChem rodada 2026-12-14 15:43 -03: ponto fixo de alfa endogeno.

Proximo passo de 15:13. Pergunta: o hibrido desconto interno + subsidio
so na saida tratou alfa (fracao que precisa sair) como exogeno, mas
subsidiar 53-88% do preco da saida barateia sair. Se alfa responde ao
custo efetivo de saida, existe equilibrio com h <= TOL=0,20%/ciclo e
capacidade do descontador B <= 25-50% do estoque BTC? E a variante de
orcamento fixo leiloado por ciclo (cap duro, sem verificar necessidade)
fecha o ponto fixo onde o subsidio aberto nao fecha?

Modelo declarado (hipotese, nao evidencia; marco zero):
- Mesmas reguas de 14:43/15:13: saida a 1,19%/mes (BC), interno a
  3,8%/ano, v=0,20%/ciclo, retencao-alvo 80%, segmento SHARE_HIGH=30%,
  h pago sobre NIV+sNIV (alocacao emergente do nanocosmo de hoje).
- Demanda de saida: alfa = alfa0 * (p_efetivo/p0)^(-eps), p0 = desconto
  bruto sem subsidio, p_efetivo = p0*(1-f), f = fracao do desconto de
  saida paga pelo protocolo. eps e cenario declarado (0 a 1), nao
  medido: ninguem compra NIV hoje, logo nao ha elasticidade observavel.
  Alfa0 = necessidade exogena em tempo calmo (0,05 e 0,10).
- Regime ABERTO (15:13): protocolo paga s(alfa) integral para reter
  80%; f(alfa)=s/(alfa*bruto) cresce com alfa e tende a
  (bruto-liquido)/bruto ~ 97%: sair fica quase gratis na margem media,
  o que alimenta alfa. Ponto fixo por iteracao amortecida + varredura.
- Regime ORCAMENTO FIXO: orcamento por ciclo travado no custo calmo
  (alfa0, eps=0) -- cap duro independente do alfa realizado/declarado.
  Se alfa sobe, o subsidio por unidade de saida dilui (leilao raciona:
  servidos recebem, nao servidos pagam cheio; f medio cai), o preco
  efetivo volta a subir e alfa se autolimita. Retencao resultante e
  medida, nao assumida: orcamento fixo protege h por construcao, mas
  pode nao reter 80% se alfa responder forte.
- Capacidade B: recebivel aberto = alfa*0,60 do estoque total (14:43),
  comparado ao estoque BTC emergente de hoje. Tetos declarados de
  25% e 50% desse estoque.
"""
import json, math
from pathlib import Path
from batch_acceptance import SHARE_HIGH
from hybrid_alpha_subsidy import subsidy_hybrid
from internal_discount import burden_mixed, retention
from kappa_measured import RATES_MO
from spin_batch import TOL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alpha_fixed_point_2026-12-14.json"
STATE = BASE / "state" / "simulator_state" / "nanocosm_forward.json"
R = RATES_MO["bc_media_out26"]
V = 0.20


def f_open(alpha):
    """Fracao do desconto de saida subsidiada no regime aberto."""
    _, bruto, _, s = subsidy_hybrid(alpha, V)
    return s / (alpha * bruto), s, bruto


def solve_open(alpha0, eps):
    """Iteracao amortecida alfa <- alfa0*(1-f(alfa))^-eps, teto 1."""
    alpha = alpha0
    for _ in range(500):
        f, s, bruto = f_open(alpha)
        target = min(1.0, alpha0 * (1 - f) ** (-eps)) if eps else alpha0
        new = alpha + 0.3 * (target - alpha)
        if abs(new - alpha) < 1e-10:
            alpha = new
            break
        alpha = new
    f, s, bruto = f_open(alpha)
    resid = alpha - min(1.0, alpha0 * (1 - f) ** (-eps)) if eps else 0.0
    return alpha, f, s, resid


def solve_budget(alpha0, eps, budget_pct_total):
    """Orcamento fixo: s_real por comerciante retido e constante;
    f medio = orcamento / custo integral da saida realizada."""
    _, bruto, _ = burden_mixed(alpha0, R)
    s_real = budget_pct_total / (SHARE_HIGH * 0.80)
    alpha = alpha0
    for _ in range(500):
        f = min(1.0, s_real / (alpha * bruto))
        target = min(1.0, alpha0 * (1 - f) ** (-eps)) if eps else alpha0
        new = alpha + 0.3 * (target - alpha)
        if abs(new - alpha) < 1e-10:
            alpha = new
            break
        alpha = new
    f = min(1.0, s_real / (alpha * bruto))
    onus, _, _ = burden_mixed(alpha, R)
    ret = retention(onus - s_real, V)
    return alpha, f, s_real, ret


def main():
    state = json.loads(STATE.read_text())
    alive = [c for c in state["clients"] if not c["bankrupt"]]
    total = sum(c["wealth"] for c in alive)
    share = {a: sum(c["wealth"] * c["w"][a] for c in alive) / total
             for a in ("BTC", "NIV", "VOL", "sNIV", "bNIV")}
    payer = share["NIV"] + share["sNIV"]
    _, bruto, liquido = burden_mixed(0.0, R)
    res = {"nanocosmo": {"rounds": state["rounds"],
                         "share_pct": {k: round(100 * v, 1)
                                       for k, v in share.items()},
                         "payer_niv_sniv_pct": round(100 * payer, 1)},
           "reguas": {"bruto_pct": round(bruto, 4),
                      "liquido_pct": round(liquido, 4),
                      "f_limite_alfa_grande_pct":
                          round(100 * (bruto - liquido) / bruto, 1),
                      "alfa_max_capacidade_25pct_BTC":
                          round(0.25 * share["BTC"] / 0.60, 4),
                      "alfa_max_capacidade_50pct_BTC":
                          round(0.50 * share["BTC"] / 0.60, 4)},
           "aberto": {}, "orcamento_fixo": {}}
    print("nanocosmo", res["nanocosmo"], res["reguas"])

    for alpha0 in (0.05, 0.10):
        budget = SHARE_HIGH * 0.80 * subsidy_hybrid(alpha0, V)[3]
        for eps in (0.0, 0.1, 0.25, 0.5, 1.0):
            alpha, f, s, resid = solve_open(alpha0, eps)
            h = SHARE_HIGH * 0.80 * s / payer
            key = f"alfa0_{alpha0}_eps{eps}"
            res["aberto"][key] = {
                "alfa_equilibrio": round(alpha, 4),
                "f_subsidiado_pct": round(100 * f, 1),
                "h_pct_ciclo": round(h, 4),
                "h_sobre_tol_pct": round(100 * h / (100 * TOL), 1),
                "recebivel_aberto_pct_estoque_BTC":
                    round(100 * alpha * 0.60 / share["BTC"], 1),
                "residuo_ponto_fixo": round(resid, 6)}
            print("aberto", key, res["aberto"][key])

            alpha_b, f_b, s_real, ret = solve_budget(alpha0, eps, budget)
            h_b = budget / payer
            res["orcamento_fixo"][key] = {
                "orcamento_pct_total_ciclo": round(budget, 4),
                "alfa_equilibrio": round(alpha_b, 4),
                "f_medio_pct": round(100 * f_b, 1),
                "h_pct_ciclo": round(h_b, 4),
                "h_sobre_tol_pct": round(100 * h_b / (100 * TOL), 1),
                "retencao_resultante_pct": round(100 * ret, 1),
                "recebivel_aberto_pct_estoque_BTC":
                    round(100 * alpha_b * 0.60 / share["BTC"], 1)}
            print("orcfixo", key, res["orcamento_fixo"][key])

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
