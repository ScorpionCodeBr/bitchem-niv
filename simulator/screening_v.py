"""BitChem rodada 2026-12-14 17:13 -03: custo de fingir v baixo.

Proximo passo de 16:43. O hibrido pacote-limiar + resto marginal e robusto
nos dois mundos, mas exige v declarado -- e declarar v baixo rende pacote
maior. Pergunta: quanto se ganha fingindo, para onde vai o equilibrio de
declaracoes, e que penalidade declarada (menu que separa tipos, espirito
Shiller/Hart) torna a verdade otima sem matar a retencao que o pacote
comprava?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13/16:43 (4 tipos, dois mundos v x giro, mesmo orcamento fixo, mesmo
teto fisico, mesma retencao logistica S=0,05 p.p./ciclo). So muda quem
escolhe v: cada tipo (bloco) declara v' numa grade 0,00..0,50 passo 0,05;
o protocolo aloca o hibrido de 16:43 acreditando nos v' declarados; a
retencao verdadeira usa v verdadeiro. Utilidade do comerciante = excedente
logit esperado de ficar, S*ln(1+exp((v-(onus-s))/S)) em %/ciclo, menos a
penalidade esperada do instrumento. Dinamica: melhor resposta iterada
(um tipo por vez, ate nenhum mudar; teto de 30 varreduras).

Instrumentos comparados (penalidade so no payoff, nao volta ao orcamento
nesta primeira passada -- declarado):
- SEM_PENALIDADE: v' e so declaracao.
- CLAWBACK phi: quem sai devolve phi x s recebido; custo esperado
  (1-retencao_verdadeira) x phi x s. phi em {0,5; 1; 2}. E a taxa de
  saida maior de quem declarou v baixo, proporcional ao pacote.
- TRAVA (prazo de resgate mais longo para v' baixo): custo
  alfa_i x k x max(0, 0,20 - v'), k em {1; 3; 10}: quem precisa sair
  (alfa alto) paga mais pela trava. 0,20 e o v de referencia calmo.
- TAXA_DECLARACAO: custo fixo t x max(0, 0,20 - v'), t em {0,1; 0,3; 1}
  (preco de declarar desapego, independente de alfa e de sair).

Leitura a testar, nao premissa: sem penalidade todos declaram 0 e o
pacote vira urgencia disfarcada; clawback separa porque quem fica de
verdade nao paga; trava pode punir justamente o tipo que o pacote queria
salvar no mundo negativo (alfa alto = v baixo verdadeiro).
"""
import json, math
from pathlib import Path
from auction_heterogeneity import TYPES, V_NEG, V_POS, evaluate, onus
from batch_acceptance import S_LOGIT
from internal_discount import retention
from package_bidding import alloc_threshold_package, giro_gain
from auction_heterogeneity import BUDGET, caps
from functools import lru_cache

@lru_cache(maxsize=None)
def alloc_hybrid_cached(declared_t):
    # mesmo hibrido de 16:43; resto marginal com passo 0,002 (10x) so para
    # viabilizar o jogo de declaracoes -- declarado, nao muda a regra
    vs=list(declared_t)
    s,spent=alloc_threshold_package(vs)
    s=list(s); step=0.002
    while spent < BUDGET-1e-12:
        best,best_gain=None,0.0
        for i,(w,g,a) in enumerate(TYPES):
            if s[i]>=caps()[i]-1e-12: continue
            ds=min(step,caps()[i]-s[i],(BUDGET-spent)/w)
            gain=giro_gain(i,s[i],s[i]+ds,vs)/(w*ds)
            if gain>best_gain: best,best_gain,best_ds=i,gain,ds
        if best is None: break
        s[best]+=best_ds; spent+=TYPES[best][0]*best_ds
    return tuple(s),spent

def alloc_threshold_then_marginal(declared):
    s,spent=alloc_hybrid_cached(tuple(declared))
    return list(s),spent

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "screening_v_2026-12-14.json"
S = 100 * S_LOGIT  # 0,05 p.p./ciclo
GRID = [round(0.05 * i, 2) for i in range(11)]
V_REF = 0.20


def surplus(v_true, burden):
    x = (v_true - burden) / S
    return S * (math.log1p(math.exp(-abs(x))) + max(x, 0.0))


def penalty(kind, param, i, v_decl, s_i, v_true):
    w, g, a = TYPES[i]
    if kind == "sem_penalidade":
        return 0.0
    if kind == "clawback":
        r = retention(onus(a) - s_i, v_true)
        return (1 - r) * param * s_i
    if kind == "trava":
        return a * param * max(0.0, V_REF - v_decl)
    if kind == "taxa_declaracao":
        return param * max(0.0, V_REF - v_decl)
    raise ValueError(kind)


def payoff(i, declared, vs_true, kind, param):
    s_list, spent = alloc_threshold_then_marginal(declared)
    u = surplus(vs_true[i], onus(TYPES[i][2]) - s_list[i])
    u -= penalty(kind, param, i, declared[i], s_list[i], vs_true[i])
    return u, s_list, spent


def equilibrium(vs_true, kind, param):
    declared = list(vs_true)
    for sweep in range(30):
        changed = False
        for i in range(len(TYPES)):
            best_v, best_u = declared[i], payoff(i, declared, vs_true, kind, param)[0]
            for cand in GRID:
                trial = list(declared); trial[i] = cand
                u = payoff(i, trial, vs_true, kind, param)[0]
                if u > best_u + 1e-9:
                    best_v, best_u = cand, u
            if best_v != declared[i]:
                declared[i] = best_v; changed = True
        if not changed:
            break
    s_list, spent = alloc_threshold_then_marginal(declared)
    rets, stock_w, giro_w = evaluate(s_list, vs_true)
    utils = [payoff(i, declared, vs_true, kind, param)[0] for i in range(4)]
    return {"v_declarado": declared,
            "s_por_tipo_pct": [round(x, 4) for x in s_list],
            "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
            "retencao_estoque_pct": round(100 * stock_w, 1),
            "retencao_giro_pct": round(100 * giro_w, 1),
            "utilidade_por_tipo_pct": [round(u, 4) for u in utils],
            "gasto_pct_estoque": round(spent, 4), "varreduras": sweep + 1}


def unilateral_gain(vs_true):
    """Ganho de um tipo fingindo sozinho (outros verdadeiros), sem penalidade."""
    out = []
    for i in range(4):
        u_true = payoff(i, list(vs_true), vs_true, "sem_penalidade", 0)[0]
        best = max((payoff(i, vs_true[:i] + [c] + vs_true[i+1:], vs_true,
                            "sem_penalidade", 0)[0], c) for c in GRID)
        out.append({"tipo": i, "v_verdadeiro": vs_true[i],
                    "melhor_v_declarado": best[1],
                    "ganho_fingir_pct_ciclo": round(best[0] - u_true, 4)})
    return out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    instrumentos = [("sem_penalidade", 0),
                    ("clawback", 0.5), ("clawback", 1.0), ("clawback", 2.0),
                    ("trava", 1.0), ("trava", 3.0), ("trava", 10.0),
                    ("taxa_declaracao", 0.1), ("taxa_declaracao", 0.3),
                    ("taxa_declaracao", 1.0)]
    res = {"nanocosmo_rounds": state["rounds"], "cenarios": {}}
    for nome, vs in (("v_positiva_com_giro", V_POS),
                     ("v_negativa_com_giro", V_NEG)):
        cen = {"v_verdadeiro": vs,
               "verdade_forcada": equilibrium.__wrapped__ if False else None,
               "ganho_unilateral_fingir": unilateral_gain(vs),
               "equilibrios": {}}
        # verdade forcada: alocacao hibrida sobre v verdadeiro (16:43)
        s_list, spent = alloc_threshold_then_marginal(vs)
        rets, stock_w, giro_w = evaluate(s_list, vs)
        cen["verdade_forcada"] = {
            "s_por_tipo_pct": [round(x, 4) for x in s_list],
            "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
            "retencao_estoque_pct": round(100 * stock_w, 1),
            "retencao_giro_pct": round(100 * giro_w, 1)}
        print(nome, "verdade", cen["verdade_forcada"])
        print(nome, "ganho unilateral", cen["ganho_unilateral_fingir"])
        for kind, param in instrumentos:
            rotulo = kind if param == 0 else f"{kind}_{param}"
            eq = equilibrium(vs, kind, param)
            cen["equilibrios"][rotulo] = eq
            print(nome, rotulo, "decl", eq["v_declarado"],
                  "giro", eq["retencao_giro_pct"],
                  "estoque", eq["retencao_estoque_pct"],
                  "ret_tipo", eq["retencao_por_tipo_pct"])
        res["cenarios"][nome] = cen
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
