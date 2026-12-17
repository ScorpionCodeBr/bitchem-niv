"""BitChem rodada 2026-12-14 17:43 -03: pacote com vesting separa tipos?

Proximo passo de 17:13: fingir v baixo captura o pacote, e penalidade de
saida (clawback/trava/taxa) pune o sincero, nao o mentiroso. A saida
sugerida foi pagar o pacote em tranches condicionadas a comportamento
observado futuro (vesting). Pergunta desta rodada: vesting separa, ou
repete o mesmo erro com outro nome -- quem finge v baixo valoriza a rede
e fica/gira, entao cumpre qualquer condicao de permanencia ou giro com
mais facilidade que o sincero marginal que o pacote existia para salvar?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13/16:43/17:13 (4 tipos, dois mundos v x giro, mesmo orcamento nominal
fixo, mesmo teto fisico, mesma retencao logistica, declaracoes v' na
grade 0,00..0,50 com melhor resposta iterada). So muda a entrega do
pacote nominal s_i alocado pelo hibrido de 16:43 sobre os v' declarados:
o comerciante so sente a fracao vestida s_ef = f_i x s_i no onus, e o
protocolo so paga a fracao vestida (nao-vestido volta ao pagador;
orcamento nominal nao e regrossado -- declarado, e o gasto esperado
realizado e reportado para nao esconder a economia).

Formas de vesting comparadas:
- SEM_VESTING (T=0): reproduz o equilibrio sem penalidade de 17:13.
- VESTING_PERMANENCIA T em {1,2,4,8} ciclos: tranche so veste se o
  comerciante ficar T ciclos; fracao esperada vestida f = r^T, onde r e
  a retencao verdadeira por ciclo -- ponto fixo, porque r depende de
  s_ef = s x r^T. Resolvido por iteracao por tipo.
- VESTING_GIRO g_req em {1,2,4}: tranche veste na proporcao do giro
  observado entregue, f = min(1, giro_i/g_req). Giro e caracteristica
  do tipo (observavel ex post no desenho; wash trading de giro segue
  pendente de 16:13 e so pioraria esta forma -- declarado).

Leitura a testar, nao premissa: vesting separa porque o mentiroso nao
quer esperar; ou anti-separa porque permanencia/giro sao exatamente o
que o mentiroso de v alto ja entrega de graca, e o sincero marginal --
retencao perto de 50% depois do pacote -- perde a maior parte da
tranche justamente por ser marginal.
"""
import json
from pathlib import Path
from auction_heterogeneity import TYPES, V_NEG, V_POS, evaluate, onus
from internal_discount import retention
from screening_v import GRID, alloc_threshold_then_marginal, surplus

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "vesting_package_2026-12-14.json")


def vest_fraction(kind, param, i, s_i, v_true):
    """Fracao vestida f e retencao verdadeira resultante, por tipo."""
    w, g, a = TYPES[i]
    if kind == "sem_vesting":
        f = 1.0
        return f, retention(onus(a) - s_i, v_true)
    if kind == "vesting_giro":
        f = min(1.0, g / param)
        return f, retention(onus(a) - f * s_i, v_true)
    if kind == "vesting_permanencia":
        r = retention(onus(a) - s_i, v_true)  # chute inicial: sem desconto
        for _ in range(200):
            f = r ** param
            r_new = retention(onus(a) - f * s_i, v_true)
            if abs(r_new - r) < 1e-12:
                r = r_new
                break
            r = r_new
        return r ** param, r
    raise ValueError(kind)


def outcome(declared, vs_true, kind, param):
    """Alocacao nominal sobre declarados; entrega vestida sobre verdadeiros."""
    s_list, spent_nominal = alloc_threshold_then_marginal(declared)
    fracs, s_eff, utils = [], [], []
    for i in range(len(TYPES)):
        f, _r = vest_fraction(kind, param, i, s_list[i], vs_true[i])
        fracs.append(f)
        s_eff.append(f * s_list[i])
        utils.append(surplus(vs_true[i], onus(TYPES[i][2]) - f * s_list[i]))
    rets, stock_w, giro_w = evaluate(s_eff, vs_true)
    spent_real = sum(TYPES[i][0] * s_eff[i] for i in range(len(TYPES)))
    return {"s_nominal_pct": [round(x, 4) for x in s_list],
            "fracao_vestida": [round(f, 4) for f in fracs],
            "s_efetivo_pct": [round(x, 4) for x in s_eff],
            "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
            "retencao_estoque_pct": round(100 * stock_w, 1),
            "retencao_giro_pct": round(100 * giro_w, 1),
            "utilidade_por_tipo_pct": [round(u, 4) for u in utils],
            "gasto_nominal_pct_estoque": round(spent_nominal, 4),
            "gasto_realizado_esperado_pct_estoque": round(spent_real, 4)}


def equilibrium(vs_true, kind, param):
    declared = list(vs_true)
    for sweep in range(30):
        changed = False
        for i in range(len(TYPES)):
            best_v = declared[i]
            best_u = outcome(declared, vs_true, kind, param)[
                "utilidade_por_tipo_pct"][i]
            for cand in GRID:
                trial = list(declared)
                trial[i] = cand
                u = outcome(trial, vs_true, kind, param)[
                    "utilidade_por_tipo_pct"][i]
                if u > best_u + 1e-9:
                    best_v, best_u = cand, u
            if best_v != declared[i]:
                declared[i] = best_v
                changed = True
        if not changed:
            break
    res = outcome(declared, vs_true, kind, param)
    res["v_declarado"] = declared
    res["varreduras"] = sweep + 1
    return res


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    formas = [("sem_vesting", 0),
              ("vesting_permanencia", 1), ("vesting_permanencia", 2),
              ("vesting_permanencia", 4), ("vesting_permanencia", 8),
              ("vesting_giro", 1.0), ("vesting_giro", 2.0),
              ("vesting_giro", 4.0)]
    res = {"nanocosmo_rounds": state["rounds"], "cenarios": {}}
    for nome, vs in (("v_positiva_com_giro", V_POS),
                     ("v_negativa_com_giro", V_NEG)):
        cen = {"v_verdadeiro": vs, "equilibrios": {}}
        # verdade forcada sem vesting: referencia de 16:43
        cen["verdade_forcada_sem_vesting"] = outcome(vs, vs, "sem_vesting", 0)
        print(nome, "verdade sem vesting giro",
              cen["verdade_forcada_sem_vesting"]["retencao_giro_pct"],
              "estoque",
              cen["verdade_forcada_sem_vesting"]["retencao_estoque_pct"])
        for kind, param in formas:
            rotulo = kind if param == 0 else f"{kind}_{param}"
            eq = equilibrium(vs, kind, param)
            cen["equilibrios"][rotulo] = eq
            print(nome, rotulo, "decl", eq["v_declarado"],
                  "giro", eq["retencao_giro_pct"],
                  "estoque", eq["retencao_estoque_pct"],
                  "ret_tipo", eq["retencao_por_tipo_pct"],
                  "vestido", eq["fracao_vestida"],
                  "gasto_real", eq["gasto_realizado_esperado_pct_estoque"])
        res["cenarios"][nome] = cen
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
