"""BitChem rodada 2026-12-14 16:13 -03: leilao com heterogeneidade + captura por B.

Proximo passo de 15:43. O orcamento fixo leiloado fechou o ponto fixo de
alfa endogeno, mas o comerciante era homogeneo. Perguntas desta rodada:
1) Com v (valor da rede), giro e alfa (necessidade de saida) distribuidos,
   alocar o orcamento fixo por prioridade (maior retencao marginal por
   unidade de subsidio) melhora a retencao ponderada por giro em relacao
   ao rateio igual -- ou abandona justamente o comerciante de alto giro?
2) Canal de captura: B sabe que o protocolo paga parte do desconto de
   saida e sobe a regua bruta acima de 1,19%/mes, embolsando fracao
   kappa do subsidio sem baratear a saida de ninguem. Quanto da retencao
   sobra, e quanto o orcamento teria de crescer para compensar?

Modelo declarado (hipotese, nao evidencia; marco zero):
- Orcamento fixo de 15:43: custo calmo alfa0=0,05, v=0,20, retencao-alvo
  80%; aqui normalizado por estoque do segmento comerciante
  (0,80 x s_calmo por unidade de estoque). h nao muda entre desenhos:
  o orcamento e o mesmo, so a alocacao muda.
- 4 tipos de comerciante (participacao no estoque, giro relativo,
  alfa): (0,4; 0,5; 0,03), (0,3; 1; 0,05), (0,2; 2; 0,08),
  (0,1; 4; 0,12). Dois cenarios declarados de correlacao v x giro:
  POSITIVA (quem gira mais valoriza mais a rede: v=0,05/0,20/0,35/0,50)
  e NEGATIVA (alto giro, margem fina, v baixo: v invertido). Nenhum dos
  dois e observavel hoje; sao os dois mundos possiveis.
- Retencao logistica de rodadas anteriores (S=0,05 p.p./ciclo) sobre o
  onus misto de 14:43 (saida a 1,19%/mes, interno a 3,8%/ano) menos o
  subsidio recebido. Subsidio por tipo tem teto fisico alfa_i x bruto
  (nao se subsidia mais que o desconto de saida, 15:13).
- Regras de alocacao comparadas, mesmo orcamento:
  IGUAL: mesmo s por unidade de estoque (rateio de 15:43);
  PRIORIDADE-GIRO: leilao/greedy que entrega cada unidade ao tipo com
    maior ganho marginal de retencao ponderada por giro (o desenho que
    maximiza giro retido; lance = valor marginal declarado);
  PRIORIDADE-URGENCIA: maior alfa primeiro, ate o teto de cada um.
- Captura por B: regua bruta sobe de modo que B embolsa kappa do
  subsidio (kappa em {0; 0,25; 0,5; 0,75; 1} como cenario); o onus
  liquido do comerciante so cai (1-kappa) x s. h e orcamento intactos:
  a captura nao aparece no custo do protocolo, aparece na retencao que
  nao vem. Compensar exige orcamento /(1-kappa).
"""
import json
from pathlib import Path
from batch_acceptance import SHARE_HIGH
from hybrid_alpha_subsidy import subsidy_hybrid
from internal_discount import burden_mixed, retention
from kappa_measured import RATES_MO
from spin_batch import TOL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "auction_heterogeneity_2026-12-14.json"
STATE = BASE / "state" / "simulator_state" / "nanocosm_forward.json"
R = RATES_MO["bc_media_out26"]
_, BRUTO, LIQUIDO = burden_mixed(0.0, R)

# tipos: (participacao no estoque, giro relativo, alfa)
TYPES = [(0.4, 0.5, 0.03), (0.3, 1.0, 0.05), (0.2, 2.0, 0.08), (0.1, 4.0, 0.12)]
V_POS = [0.05, 0.20, 0.35, 0.50]
V_NEG = [0.50, 0.35, 0.20, 0.05]
# orcamento por unidade de estoque do segmento (15:43: 0,80 x s_calmo)
BUDGET = 0.80 * subsidy_hybrid(0.05, 0.20)[3]


def onus(alpha):
    return burden_mixed(alpha, R)[0]


def caps():
    return [a * BRUTO for _, _, a in TYPES]


def evaluate(s_list, vs):
    """Retencao ponderada por estoque e por giro; retencao por tipo."""
    rets = [retention(onus(a) - s, v)
            for s, (_, _, a), v in zip(s_list, TYPES, vs, strict=True)]
    stock_w = sum(w * r for (w, _, _), r in zip(TYPES, rets, strict=True))
    giro_tot = sum(w * g for w, g, _ in TYPES)
    giro_w = sum(w * g * r for (w, g, _), r in zip(TYPES, rets, strict=True)) / giro_tot
    return rets, stock_w, giro_w


def alloc_equal(budget=BUDGET):
    # mesmo s por estoque, respeitando teto; sobra de quem saturou redistribui
    s = [0.0] * len(TYPES)
    remaining = budget
    active = list(range(len(TYPES)))
    while remaining > 1e-12 and active:
        share_stock = sum(TYPES[i][0] for i in active)
        per = remaining / share_stock
        nxt = []
        for i in active:
            room = caps()[i] - s[i]
            add = min(per, room)
            s[i] += add
            remaining -= TYPES[i][0] * add
            if caps()[i] - s[i] > 1e-12:
                nxt.append(i)
        if len(nxt) == len(active):
            break
        active = nxt
    return s


def alloc_greedy_giro(vs, budget=BUDGET, step=0.0002):
    """Cada fatia vai ao maior ganho marginal de giro retido por custo."""
    s = [0.0] * len(TYPES)
    spent = 0.0
    giro_tot = sum(w * g for w, g, _ in TYPES)
    while spent < budget - 1e-12:
        best, best_gain = None, 0.0
        for i, (w, g, a) in enumerate(TYPES):
            if s[i] >= caps()[i] - 1e-12:
                continue
            ds = min(step, caps()[i] - s[i], (budget - spent) / w)
            gain = (w * g / giro_tot) * (
                retention(onus(a) - s[i] - ds, vs[i])
                - retention(onus(a) - s[i], vs[i])) / (w * ds)
            if gain > best_gain:
                best, best_gain, best_ds = i, gain, ds
        if best is None:
            break
        s[best] += best_ds
        spent += TYPES[best][0] * best_ds
    return s


def alloc_urgency(budget=BUDGET):
    order = sorted(range(len(TYPES)), key=lambda i: -TYPES[i][2])
    s = [0.0] * len(TYPES)
    remaining = budget
    for i in order:
        add = min(caps()[i], remaining / TYPES[i][0])
        s[i] = add
        remaining -= TYPES[i][0] * add
        if remaining <= 1e-12:
            break
    return s


def main():
    state = json.loads(STATE.read_text())
    alive = [c for c in state["clients"] if not c["bankrupt"]]
    total = sum(c["wealth"] for c in alive)
    share = {a: sum(c["wealth"] * c["w"][a] for c in alive) / total
             for a in ("BTC", "NIV", "VOL", "sNIV", "bNIV")}
    payer = share["NIV"] + share["sNIV"]
    h = SHARE_HIGH * BUDGET / payer
    res = {"nanocosmo": {"rounds": state["rounds"],
                         "share_pct": {k: round(100 * v, 1)
                                       for k, v in share.items()}},
           "orcamento_por_estoque_comerciante_pct": round(BUDGET, 4),
           "h_pct_ciclo": round(h, 4),
           "h_sobre_tol_pct": round(100 * h / (100 * TOL), 1),
           "bruto_pct": round(BRUTO, 4), "liquido_pct": round(LIQUIDO, 4),
           "tipos": [{"estoque_pct": 100 * w, "giro_rel": g, "alfa": a,
                      "onus_pct": round(onus(a), 4),
                      "teto_subsidio_pct": round(a * BRUTO, 4)}
                     for w, g, a in TYPES],
           "cenarios": {}, "captura_B": {}}
    print("orcamento/estoque", round(BUDGET, 4), "h/tol%",
          res["h_sobre_tol_pct"])

    for nome, vs in (("v_positiva_com_giro", V_POS),
                     ("v_negativa_com_giro", V_NEG)):
        cen = {"v_por_tipo": vs}
        regras = {"sem_subsidio": [0.0] * 4,
                  "igual": alloc_equal(),
                  "prioridade_giro": alloc_greedy_giro(vs),
                  "prioridade_urgencia": alloc_urgency()}
        for regra, s_list in regras.items():
            rets, stock_w, giro_w = evaluate(s_list, vs)
            cen[regra] = {
                "s_por_tipo_pct": [round(s, 4) for s in s_list],
                "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
                "retencao_estoque_pct": round(100 * stock_w, 1),
                "retencao_giro_pct": round(100 * giro_w, 1),
                "gasto_pct_estoque": round(
                    sum(w * s for (w, _, _), s in zip(TYPES, s_list, strict=True)), 4)}
            print(nome, regra, cen[regra])
        res["cenarios"][nome] = cen

    # captura por B sobre a melhor alocacao de cada cenario
    for nome, vs in (("v_positiva_com_giro", V_POS),
                     ("v_negativa_com_giro", V_NEG)):
        s_list = alloc_greedy_giro(vs)
        cap = {}
        for kappa in (0.0, 0.25, 0.5, 0.75, 1.0):
            eff = [(1 - kappa) * s for s in s_list]
            rets, stock_w, giro_w = evaluate(eff, vs)
            cap[f"kappa{kappa}"] = {
                "retencao_estoque_pct": round(100 * stock_w, 1),
                "retencao_giro_pct": round(100 * giro_w, 1),
                "renda_B_pct_estoque_comerciante_ciclo":
                    round(kappa * BUDGET, 4),
                "multiplicador_orcamento_p_compensar":
                    round(1 / (1 - kappa), 2) if kappa < 1 else None}
            print("captura", nome, kappa, cap[f"kappa{kappa}"])
        res["captura_B"][nome] = cap

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
