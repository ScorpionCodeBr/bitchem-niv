"""BitChem rodada 2026-12-14 18:43 -03: pacote contra desconto verificavel pago a B.

Proximo passo de 18:13. Tres instrumentos de penalidade sobre a declaracao
de v (clawback/trava, vesting, subordinacao no resgate) puniram o sincero
marginal. Sobra a saida que nao pede declaracao: o protocolo reembolsa
parte do desconto de saida EFETIVAMENTE pago ao descontador B e auditavel
(s <= desconto verificado). Pergunta: o desconto verificado carrega a
informacao que o pacote precisa -- ou so mede alfa (necessidade de saida),
sem dizer a distancia ao limiar (v), e ainda vira preco manipulavel por
quem o recebe (B) ou por quem o paga (comerciante inflando alfa)?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13-18:13 (4 tipos, dois mundos v x giro, orcamento nominal fixo
0,0508%/estoque comerciante/ciclo, teto fisico alfa_i x bruto com
bruto=2,38% e liquido=0,079%/ciclo, retencao logistica S=0,05).
Desconto verificado do tipo i = alfa_i x bruto (= teto fisico).
Sem declaracao de v: a regra de reembolso so enxerga o desconto verificado.

Formas de reembolso, todas exaurindo o mesmo orcamento (taxa resolvida
para gastar o orcamento; sobra nao existe por construcao):
- PROPORCIONAL theta: s_i = theta x verificado_i.
- FRANQUIA d: s_i = theta x max(0, verificado_i - d), d em grade.
  Concentra nos alfa altos; d grande aproxima a urgencia de 16:13
  (preencher o maior alfa ate o teto), que tambem so usa alfa.
- TETO m: s_i = min(m, theta x verificado_i). Espalha para alfa baixo.
Benchmarks: verdade forcada hibrida (80,6/72,1), equilibrio sem
penalidade com declaracao estrategica (75,1/71,8), igual (80,8/51,8),
urgencia (75,1/72,1), sem subsidio (69,4/44,3).

Manipulacao, tres canais declarados:
1) Comerciante infla alfa realizado (desvia venda interna para saida via
   B): custo por unidade desviada = bruto - liquido; ganho = reembolso
   marginal da regra. Na proporcional, ganho = theta x bruto; limiar
   theta* = 1 - liquido/bruto. Na franquia/urgencia ha penhasco: cruzar
   d ou entrar na fila paga salto discreto.
2) B infla o desconto (sobe a regua acima de 1,19%/mes) e divide o
   reembolso extra com o comerciante (kickback): desconto verificado
   deixa de ser exogeno. Com teto de reembolso na regua BC
   (s <= theta x alfa x bruto_regua), inflar acima da regua nao rende.
3) B relacionado (Sybil/wash): desconto manufaturado a custo de taxa f
   por unidade; ganho theta x bruto por unidade de alfa manufaturado,
   limitado so pelo teto que a regra impoe a alfa verificado.
"""
import json
from pathlib import Path
from auction_heterogeneity import (BUDGET, BRUTO, LIQUIDO, TYPES, V_NEG,
                                   V_POS, caps, evaluate, onus)
from screening_v import alloc_threshold_then_marginal, surplus

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "verified_discount_2026-12-14.json")
VERIF = caps()  # desconto verificado por tipo = alfa_i x bruto


def solve_theta(base):
    """theta que exaure o orcamento sobre a base de reembolso dada."""
    denom = sum(w * b for (w, _, _), b in zip(TYPES, base, strict=True))
    return BUDGET / denom if denom > 0 else 0.0


def alloc_proportional():
    th = solve_theta(VERIF)
    return [th * v for v in VERIF], th


def alloc_franchise(d):
    base = [max(0.0, v - d) for v in VERIF]
    th = solve_theta(base)
    # theta>1 pagaria mais que o desconto acima da franquia: teto fisico
    s = [min(VERIF[i], th * base[i]) for i in range(4)]
    return s, th


def alloc_cap(m):
    # theta resolvido com teto: bisseccao no gasto
    lo, hi = 0.0, 10.0
    for _ in range(80):
        th = (lo + hi) / 2
        spent = sum(w * min(m, th * v)
                    for (w, _, _), v in zip(TYPES, VERIF, strict=True))
        if spent < BUDGET:
            lo = th
        else:
            hi = th
    th = (lo + hi) / 2
    return [min(m, th * v) for v in VERIF], th


def outcome(s_list, vs):
    rets, stock_w, giro_w = evaluate(s_list, vs)
    return {"s_por_tipo_pct": [round(x, 4) for x in s_list],
            "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
            "retencao_estoque_pct": round(100 * stock_w, 1),
            "retencao_giro_pct": round(100 * giro_w, 1),
            "gasto_pct_estoque": round(
                sum(w * x for (w, _, _), x in zip(TYPES, s_list, strict=True)), 4)}


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    regras = {}
    s, th = alloc_proportional()
    regras["proporcional"] = (s, {"theta": round(th, 4)})
    for d in (0.03, 0.06, 0.09, 0.12, 0.15, 0.18):
        s, th = alloc_franchise(d)
        regras[f"franquia_d{d}"] = (s, {"theta": round(th, 4)})
    for m in (0.03, 0.05, 0.08):
        s, th = alloc_cap(m)
        regras[f"teto_m{m}"] = (s, {"theta": round(th, 4)})

    res = {"nanocosmo_rounds": state["rounds"],
           "desconto_verificado_por_tipo_pct": [round(v, 4) for v in VERIF],
           "onus_por_tipo_pct": [round(onus(a), 4) for _, _, a in TYPES],
           "regras": {}, "manipulacao": {}}
    for nome, (s_list, extra) in regras.items():
        entry = dict(extra)
        giros = []
        for mundo, vs in (("v_positiva", V_POS), ("v_negativa", V_NEG)):
            entry[mundo] = outcome(s_list, vs)
            giros.append(entry[mundo]["retencao_giro_pct"])
        entry["giro_minimo_entre_mundos_pct"] = min(giros)
        res["regras"][nome] = entry
        print(nome, extra, "s", entry["v_positiva"]["s_por_tipo_pct"],
              "giro POS/NEG", giros,
              "ret POS", entry["v_positiva"]["retencao_por_tipo_pct"],
              "ret NEG", entry["v_negativa"]["retencao_por_tipo_pct"])

    # benchmarks no mesmo mundo
    bench = {}
    for mundo, vs in (("v_positiva", V_POS), ("v_negativa", V_NEG)):
        s_list, _ = alloc_threshold_then_marginal(vs)
        bench[mundo] = outcome(s_list, vs)
    res["benchmark_verdade_forcada_hibrida"] = bench
    print("verdade forcada giro",
          [bench[m]["retencao_giro_pct"] for m in bench])

    # --- manipulacao 1: inflar alfa realizado ---
    theta_prop = regras["proporcional"][1]["theta"]
    theta_star = 1 - LIQUIDO / BRUTO
    res["manipulacao"]["inflar_alfa"] = {
        "custo_desviar_unidade_pct": round(BRUTO - LIQUIDO, 4),
        "ganho_proporcional_por_unidade_pct": round(theta_prop * BRUTO, 4),
        "theta_limiar_inflacao": round(theta_star, 4),
        "theta_proporcional": theta_prop,
        "nota": "proporcional nao induz desvio (theta << theta*); "
                "franquia/urgencia pagam salto ao cruzar d/fila"}
    print("inflar alfa", res["manipulacao"]["inflar_alfa"])
    # salto da franquia: tipo logo abaixo de d desvia o bastante p/ cruzar
    for d in (0.09, 0.12, 0.15):
        s_list, th = alloc_franchise(d)
        res["manipulacao"][f"salto_franquia_d{d}"] = {
            "theta": round(th, 4),
            "s_por_tipo_pct": [round(x, 4) for x in s_list]}
    # utilidade de desviar: tipo 2 (alfa 0,08) na franquia d=0,12 recebe
    # theta*(0,1904-0,12); se alfa fosse 0,05 (verif 0,119<d) receberia 0
    # mas pagaria onus menor. Compara excedente nos dois mundos.
    d = 0.12
    s_list, th = alloc_franchise(d)
    for mundo, vs in (("v_positiva", V_POS), ("v_negativa", V_NEG)):
        i = 2
        u_real = surplus(vs[i], onus(TYPES[i][2]) - s_list[i])
        u_sem_desvio = surplus(vs[i], onus(0.05))  # alfa 0,05, s=0
        res["manipulacao"].setdefault("desvio_tipo2_d012", {})[mundo] = {
            "utilidade_alfa_real_pct": round(u_real, 4),
            "utilidade_se_alfa_fosse_005_sem_reembolso_pct":
                round(u_sem_desvio, 4)}
    print("desvio tipo2", res["manipulacao"]["desvio_tipo2_d012"])

    # --- manipulacao 2: B infla desconto + kickback ---
    # sem teto na regua: B dobra o desconto verificado do tipo 3; com
    # orcamento fixo e rateio proporcional, theta cai para todos.
    for rotulo, verif in (("sem_teto_regua_B_dobra_tipo3",
                           VERIF[:3] + [2 * VERIF[3]]),
                          ("com_teto_regua", VERIF)):
        th = BUDGET / sum(w * v for (w, _, _), v in zip(TYPES, verif, strict=True))
        s_list = [th * v for v in verif]
        # onus verdadeiro: tipo 3 paga desconto dobrado, reembolsado th;
        # kickback de metade do reembolso extra volta ao comerciante
        res["manipulacao"][rotulo] = {
            "theta_rateio": round(th, 4),
            "s_por_tipo_pct": [round(x, 4) for x in s_list]}
        print(rotulo, res["manipulacao"][rotulo])

    # --- manipulacao 3: B relacionado / wash ---
    res["manipulacao"]["wash_B_relacionado"] = {
        "ganho_por_unidade_alfa_manufaturado_pct":
            round(theta_prop * BRUTO, 4),
        "nota": "se custo de manufaturar (taxas/circularidade) < ganho, "
                "alfa verificado sobe ate o teto da regra; sem teto de "
                "alfa por giro/estoque, o rateio vira corrida"}
    print("wash", res["manipulacao"]["wash_B_relacionado"])

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
