"""BitChem rodada 2026-12-14 16:43 -03: lance em pacote x lance marginal.

Proximo passo de 16:13. O leilao marginal e cego para quem precisa de
pacote, nao de migalha: a primeira unidade de subsidio rende ~zero para
quem esta longe do limiar (retencao logistica achatada na cauda), entao
o greedy nunca comeca a salva-lo, mesmo quando o pacote inteiro ate o
limiar renderia muito por unidade.

Pergunta: trocar a unidade de lance de fatia marginal para BLOCO
(pacote) conserta a cegueira sem perder o ganho do leilao -- e a que
preco em estoque retido e em quem fica de fora?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13, sem mudar nada alem da regra de alocacao. Mesmo orcamento fixo
(0,0508% do estoque do comerciante/ciclo; h = 9,8% da tolerancia),
mesmos 4 tipos, mesmos dois mundos de correlacao v x giro (POSITIVA e
NEGATIVA), mesmo teto fisico alfa_i x bruto, mesma retencao logistica.

Regras novas comparadas as de 16:13 (igual, marginal, urgencia):
- PACOTE-LIMIAR: bloco = subsidio necessario para trazer o onus ate v
  (s* = onus_i - v_i, limitado ao teto fisico; quem ja esta abaixo de v
  tem bloco zero e nao recebe nada). Greedy por ganho medio de giro
  retido por custo do bloco INTEIRO, tudo-ou-nada: se o bloco nao cabe
  no orcamento restante, pula para o proximo; sobra final nao gasta
  (declarado: sobra volta ao pagador, h efetivo cai).
- PACOTE-METADE / PACOTE-QUARTO: blocos fixos de 1/2 ou 1/4 do teto
  fisico de cada tipo, greedy por ganho medio do bloco, repetindo ate
  o orcamento acabar ou nenhum bloco caber. Interpolam entre marginal
  (bloco -> 0) e pacote inteiro.
- PACOTE-LIMIAR+RESTO: pacote-limiar e, com a sobra, marginal -- o
  desenho hibrido que um protocolo real tentaria.

Leitura esperada a testar, nao premissa: bloco grande enxerga a cauda
mas e grosseiro (compra retencao que ja viria, ou estoura o limiar);
bloco pequeno volta a ser marginal. Se existir tamanho de bloco que
domina nos dois mundos, a escolha da regra deixa de ser aposta no sinal
da correlacao v x giro.
"""
import json
from pathlib import Path
from auction_heterogeneity import (BUDGET, TYPES, V_NEG, V_POS, alloc_equal,
                                   alloc_greedy_giro, alloc_urgency, caps,
                                   evaluate, onus)
from internal_discount import retention

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "package_bidding_2026-12-14.json"
GIRO_TOT = sum(w * g for w, g, _ in TYPES)


def giro_gain(i, s_from, s_to, vs):
    w, g, a = TYPES[i]
    return (w * g / GIRO_TOT) * (retention(onus(a) - s_to, vs[i])
                                 - retention(onus(a) - s_from, vs[i]))


def alloc_blocks(vs, block_sizes, budget=BUDGET):
    """Greedy tudo-ou-nada: cada bloco vai a quem tem maior ganho medio
    de giro retido por custo. block_sizes[i] = tamanho do bloco do tipo i
    (repetivel ate o teto). Sobra que nao compra bloco nenhum nao gasta."""
    s = [0.0] * len(TYPES)
    spent = 0.0
    while True:
        best, best_ratio = None, 0.0
        for i, (w, g, a) in enumerate(TYPES):
            room = caps()[i] - s[i]
            blk = min(block_sizes[i], room)
            if blk <= 1e-12 or spent + w * blk > budget + 1e-12:
                continue
            ratio = giro_gain(i, s[i], s[i] + blk, vs) / (w * blk)
            if ratio > best_ratio:
                best, best_ratio, best_blk = i, ratio, blk
        if best is None:
            break
        s[best] += best_blk
        spent += TYPES[best][0] * best_blk
    return s, spent


def alloc_threshold_package(vs, budget=BUDGET):
    """Bloco unico por tipo: ate o limiar (onus -> v), tudo-ou-nada,
    uma vez so (nao repetivel alem do limiar)."""
    s = [0.0] * len(TYPES)
    spent = 0.0
    pkgs = []
    for i, (w, g, a) in enumerate(TYPES):
        need = max(0.0, min(onus(a) - vs[i], caps()[i]))
        if need > 1e-12:
            pkgs.append((giro_gain(i, 0.0, need, vs) / (w * need), i, need))
    for ratio, i, need in sorted(pkgs, reverse=True):
        if spent + TYPES[i][0] * need <= budget + 1e-12:
            s[i] = need
            spent += TYPES[i][0] * need
    return s, spent


def alloc_threshold_then_marginal(vs, budget=BUDGET):
    s, spent = alloc_threshold_package(vs, budget)
    # sobra via marginal a partir do ponto alcancado
    step = 0.0002
    while spent < budget - 1e-12:
        best, best_gain = None, 0.0
        for i, (w, g, a) in enumerate(TYPES):
            if s[i] >= caps()[i] - 1e-12:
                continue
            ds = min(step, caps()[i] - s[i], (budget - spent) / w)
            gain = giro_gain(i, s[i], s[i] + ds, vs) / (w * ds)
            if gain > best_gain:
                best, best_gain, best_ds = i, gain, ds
        if best is None:
            break
        s[best] += best_ds
        spent += TYPES[best][0] * best_ds
    return s, spent


def report(nome, s_list, spent, vs):
    rets, stock_w, giro_w = evaluate(s_list, vs)
    out = {"s_por_tipo_pct": [round(x, 4) for x in s_list],
           "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
           "retencao_estoque_pct": round(100 * stock_w, 1),
           "retencao_giro_pct": round(100 * giro_w, 1),
           "gasto_pct_estoque": round(spent, 4),
           "sobra_nao_gasta_pct": round(BUDGET - spent, 4)}
    print(nome, out)
    return out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_por_estoque_comerciante_pct": round(BUDGET, 4),
           "cenarios": {}}
    for nome, vs in (("v_positiva_com_giro", V_POS),
                     ("v_negativa_com_giro", V_NEG)):
        cen = {"v_por_tipo": vs,
               "pacote_limiar_necessario_pct": [
                   round(max(0.0, min(onus(a) - v, caps()[i])), 4)
                   for i, ((w, g, a), v) in enumerate(zip(TYPES, vs, strict=True))],
               "custo_pacote_limiar_pct_estoque": [
                   round(w * max(0.0, min(onus(a) - v, caps()[i])), 4)
                   for i, ((w, g, a), v) in enumerate(zip(TYPES, vs, strict=True))]}
        regras = {}
        s = alloc_equal(); regras["igual_1613"] = (s, sum(w * x for (w, _, _), x in zip(TYPES, s, strict=True)))
        s = alloc_greedy_giro(vs); regras["marginal_1613"] = (s, sum(w * x for (w, _, _), x in zip(TYPES, s, strict=True)))
        s = alloc_urgency(); regras["urgencia_1613"] = (s, sum(w * x for (w, _, _), x in zip(TYPES, s, strict=True)))
        regras["pacote_limiar"] = alloc_threshold_package(vs)
        regras["pacote_limiar_mais_resto_marginal"] = alloc_threshold_then_marginal(vs)
        for frac, rotulo in ((0.5, "bloco_metade_teto"), (0.25, "bloco_quarto_teto"),
                             (1.0, "bloco_teto_inteiro")):
            regras[rotulo] = alloc_blocks(vs, [frac * c for c in caps()])
        for regra, (s_list, spent) in regras.items():
            cen[regra] = report(f"{nome} {regra}", s_list, spent, vs)
        res["cenarios"][nome] = cen
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
