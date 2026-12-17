"""BitChem rodada 2026-12-14 18:13 -03: prioridade de resgate em estresse separa?

Proximo passo de 17:43. Vesting anti-separou: permanencia/giro sao o que o
mentiroso (v alto fingindo baixo) ja entrega de graca. Criterio de sinal
declarado antes da conta: o instrumento precisa custar caro para quem
valoriza a rede funcionando e barato para quem ja espera sair. Candidato:
quem declarou v baixo para capturar o pacote fica SUBORDINADO na fila de
resgate em estresse (ultimo a receber, haircut/atraso se o pool nao cobre
todos). Em tese o mentiroso, que fica (retencao ~98-100%), esta quase
certamente exposto quando o estresse chega; o sincero marginal, que sai
cedo, escapa de parte da exposicao. Pergunta: o sinal basta, ou a
subordinacao so e mais uma penalidade de saida com nome novo?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13/16:43/17:13/17:43 (4 tipos, dois mundos v x giro, mesmo orcamento
nominal fixo, mesmo teto fisico, mesma retencao logistica, declaracoes
v' na grade 0,00..0,50 com melhor resposta iterada, utilidade = excedente
logit de ficar menos penalidade esperada do instrumento).

Penalidade esperada por ciclo, duas incidencias comparadas:
- SUBORDINACAO_ESTOQUE D: custo = r_verdadeira x D x max(0, 0,20 - v').
  r = probabilidade de ainda ser detentor quando o estresse chega
  (exposicao); D = perda esperada em estresse por unidade de
  subordinacao declarada (prob. de estresse x haircut, cenario, nao
  preco inventado: varrido em grade). Incide sobre o estoque: nao
  precisa querer sair para perder, basta estar na fila errada.
- SUBORDINACAO_LIQUIDEZ D: custo = r x alfa_i x D x max(0, 0,20 - v').
  So perde quem precisa resgatar no estresse (alfa = necessidade de
  saida). E a versao "fila" pura: quem nao resgata, nao sente.

D varrido em {0,5; 1; 2; 4; 8} (%/ciclo por unidade de subordinacao;
ganho de fingir unilateral de 17:13 era 0,05-0,28 %/ciclo, entao a grade
cobre de fraco a brutal). Penalidade so no payoff nesta passada (nao
volta ao orcamento nem reduz a retencao diretamente -- declarado; se
separar aqui, a proxima rodada endogeniza o efeito na retencao e quem
recebe o haircut dos subordinados).

Leitura a testar, nao premissa: a forma estoque separa porque a
exposicao r e maxima no mentiroso e menor no sincero marginal; a forma
liquidez anti-separa no mundo negativo porque alfa alto e justamente o
sincero de v baixo e alto giro.
"""
import json
from pathlib import Path
from auction_heterogeneity import TYPES, V_NEG, V_POS, evaluate, onus
from internal_discount import retention
from screening_v import GRID, V_REF, alloc_threshold_then_marginal, surplus

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "redemption_priority_2026-12-14.json")


def penalty(kind, d, i, v_decl, s_i, v_true):
    _w, _g, a = TYPES[i]
    sub = max(0.0, V_REF - v_decl)
    if d == 0.0:
        return 0.0
    r = retention(onus(a) - s_i, v_true)  # exposicao: ainda detentor
    if kind == "subordinacao_estoque":
        return r * d * sub
    if kind == "subordinacao_liquidez":
        return r * a * d * sub
    if kind == "escada_continua":
        # sem porto seguro: senioridade continua em v', topo da grade e senior
        return r * d * max(0.0, 0.5 - v_decl)
    if kind == "subordinacao_pacote":
        # subordinacao proporcional ao pacote efetivamente tomado
        return r * d * s_i
    raise ValueError(kind)


def payoff(i, declared, vs_true, kind, d):
    s_list, _spent = alloc_threshold_then_marginal(declared)
    u = surplus(vs_true[i], onus(TYPES[i][2]) - s_list[i])
    u -= penalty(kind, d, i, declared[i], s_list[i], vs_true[i])
    return u


def outcome(declared, vs_true, kind, d):
    s_list, spent = alloc_threshold_then_marginal(declared)
    rets, stock_w, giro_w = evaluate(s_list, vs_true)
    pens = [penalty(kind, d, i, declared[i], s_list[i], vs_true[i])
            for i in range(len(TYPES))]
    return {"v_declarado": list(declared),
            "s_por_tipo_pct": [round(x, 4) for x in s_list],
            "penalidade_esperada_pct_ciclo": [round(p, 4) for p in pens],
            "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
            "retencao_estoque_pct": round(100 * stock_w, 1),
            "retencao_giro_pct": round(100 * giro_w, 1),
            "utilidade_por_tipo_pct": [
                round(payoff(i, declared, vs_true, kind, d), 4)
                for i in range(len(TYPES))],
            "gasto_pct_estoque": round(spent, 4)}


def equilibrium(vs_true, kind, d):
    declared = list(vs_true)
    for sweep in range(30):
        changed = False
        for i in range(len(TYPES)):
            best_v = declared[i]
            best_u = payoff(i, declared, vs_true, kind, d)
            for cand in GRID:
                trial = list(declared)
                trial[i] = cand
                u = payoff(i, trial, vs_true, kind, d)
                if u > best_u + 1e-9:
                    best_v, best_u = cand, u
            if best_v != declared[i]:
                declared[i] = best_v
                changed = True
        if not changed:
            break
    res = outcome(declared, vs_true, kind, d)
    res["varreduras"] = sweep + 1
    return res


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    formas = [("subordinacao_estoque", d) for d in (0.5, 1.0, 2.0, 4.0, 8.0)]
    formas += [("subordinacao_liquidez", d)
               for d in (0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0)]
    formas += [("escada_continua", d) for d in (0.25, 0.5, 1.0, 2.0)]
    formas += [("subordinacao_pacote", d)
               for d in (0.25, 0.5, 1.0, 2.0, 4.0)]
    res = {"nanocosmo_rounds": state["rounds"], "cenarios": {}}
    for nome, vs in (("v_positiva_com_giro", V_POS),
                     ("v_negativa_com_giro", V_NEG)):
        cen = {"v_verdadeiro": vs, "equilibrios": {}}
        cen["verdade_forcada_sem_penalidade"] = outcome(
            vs, vs, "subordinacao_estoque", 0.0)
        cen["sem_penalidade"] = equilibrium(vs, "subordinacao_estoque", 0.0)
        print(nome, "verdade giro",
              cen["verdade_forcada_sem_penalidade"]["retencao_giro_pct"],
              "sem penalidade decl",
              cen["sem_penalidade"]["v_declarado"],
              "giro", cen["sem_penalidade"]["retencao_giro_pct"])
        for kind, d in formas:
            rotulo = f"{kind}_D{d}"
            eq = equilibrium(vs, kind, d)
            cen["equilibrios"][rotulo] = eq
            print(nome, rotulo, "decl", eq["v_declarado"],
                  "giro", eq["retencao_giro_pct"],
                  "estoque", eq["retencao_estoque_pct"],
                  "ret_tipo", eq["retencao_por_tipo_pct"],
                  "pen", eq["penalidade_esperada_pct_ciclo"])
        res["cenarios"][nome] = cen
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
