"""BitChem rodada 2026-12-14 22:13 -03: bases de arrecadacao comparadas.

Proximo passo de 21:43: a taxa sobre o giro (tau) nao financia o
orcamento quando a retencao responde, porque o custo tau*g_i rivaliza
com o v inteiro de quem gira. Pergunta: outra base financia, com a
mesma regua de elasticidade? Bases comparadas, mesmo alvo B (atual e
atual + piso c=20%), mesmos 4 mundos x v positivo/negativo:

- GIRO:    custo_i = tau * g_i        receita = tau * sum w_i g_i ret_i
- ESTOQUE: custo_i = h                receita = h   * sum w_i ret_i
- SAIDA:   custo_i = phi * alfa_i     receita = phi * sum w_i alfa_i ret_i
  (taxa sobre o montante que sai/antecipa no ciclo: paga quem usa a
  cobertura, quando usa -- premio sobre o sinistro. alfa fixo: a fuga
  para "esperar em vez de sair" nao esta modelada, fica declarada.)
- ENTRADA: taxa eps sobre o fluxo de entrada que repoe quem saiu.
  Base_i = (1 - ret_i) por unidade de estoque; o entrante amortiza
  eps pela permanencia esperada 1/(1-ret_i), logo custo por ciclo =
  eps * (1 - ret_i), com ret_i implicito (ponto fixo por tipo).
  Receita = eps * sum w_i (1 - ret_i). Atencao declarada: esta base
  CRESCE quando a retencao cai -- financiar pela entrada pode ser
  financiar pelo churn. O estoque e suposto mantido pela reposicao;
  se a taxa espanta o entrante, o estoque encolhe e a receita
  absoluta cai (nao modelado; o giro retido e o proxy do dano).

Em todas, custo_i abate v_i e ret_i = retention(onus_i - s_i,
v_i - custo_i), com s fixo na alocacao que B financia (como 21:13 e
21:43). Tetos "realistas" declarados como cenario, nao como fato:
giro tau <= 0,1%/giro; estoque h <= 0,1%/estoque/ciclo; saida
phi <= 1,19% (a regua de um mes de antecipacao: acima disso a taxa
supera o proprio desconto que o orcamento subsidia); entrada
eps <= 1% do montante que entra.
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS, onus
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from internal_discount import retention

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "tax_bases_2026-12-14.json")

# base -> (teto da varredura %, teto realista declarado %)
BASES = {"giro": (1.0, 0.10), "estoque": (0.5, 0.10),
         "saida": (10.0, 1.19), "entrada": (5.0, 1.0)}


def rets_of(base, s, true_alpha, vs, rate):
    rets = []
    for si, (w, g, _), a, v in zip(s, TYPES, true_alpha, vs, strict=True):
        net_onus = onus(a) - si
        if base == "giro":
            r = retention(net_onus, v - rate * g)
        elif base == "estoque":
            r = retention(net_onus, v - rate)
        elif base == "saida":
            r = retention(net_onus, v - rate * a)
        else:  # entrada: ret implicito, custo = eps*(1-ret)
            lo, hi = 0.0, 1.0
            for _ in range(80):
                mid = (lo + hi) / 2
                if retention(net_onus, v - rate * (1 - mid)) > mid:
                    lo = mid
                else:
                    hi = mid
            r = (lo + hi) / 2
        rets.append(r)
    return rets


def revenue(base, s, true_alpha, vs, rate):
    rets = rets_of(base, s, true_alpha, vs, rate)
    if base == "giro":
        vol = sum(w * g * r for (w, g, _), r in zip(TYPES, rets, strict=True))
    elif base == "estoque":
        vol = sum(w * r for (w, _, _), r in zip(TYPES, rets, strict=True))
    elif base == "saida":
        vol = sum(w * a * r for (w, _, _), a, r
                  in zip(TYPES, true_alpha, rets, strict=True))
    else:
        vol = sum(w * (1 - r) for (w, _, _), r in zip(TYPES, rets, strict=True))
    return rate * vol, rets


def metrics(base, s, true_alpha, vs, rate):
    rev, rets = revenue(base, s, true_alpha, vs, rate)
    giro_tot = sum(w * g for w, g, _ in TYPES)
    need = [TYPES[i][0] * true_alpha[i] for i in range(4)]
    return {
        "taxa_pct": round(rate, 4),
        "receita_pct_estoque": round(rev, 4),
        "giro_retido_pct": round(100 * sum(
            w * g * r for (w, g, _), r in zip(TYPES, rets, strict=True)) / giro_tot, 1),
        "ret_necessidade_pct": round(
            100 * sum(n_ * r for n_, r in zip(need, rets, strict=True)) / sum(need), 1),
        "pior_tipo_pct": round(100 * min(rets), 1),
        "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets]}


def roots(base, s, true_alpha, vs, budget, rate_max, n=2000):
    found, prev_t = [], 0.0
    prev_f = -budget
    for k in range(1, n + 1):
        t = rate_max * k / n
        f = revenue(base, s, true_alpha, vs, t)[0] - budget
        if (prev_f < 0 <= f) or (prev_f > 0 >= f):
            lo, hi, flo = prev_t, t, prev_f
            for _ in range(60):
                mid = (lo + hi) / 2
                fm = revenue(base, s, true_alpha, vs, mid)[0] - budget
                if (fm < 0) == (flo < 0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            found.append(round((lo + hi) / 2, 4))
        prev_t, prev_f = t, f
    return found


def analyse(base, s, true_alpha, vs, budget):
    rate_max, cap = BASES[base]
    grid = [rate_max * k / 2000 for k in range(2001)]
    t_best = max(grid, key=lambda t: revenue(base, s, true_alpha, vs, t)[0])
    r_max = revenue(base, s, true_alpha, vs, t_best)[0]
    rs = roots(base, s, true_alpha, vs, budget, rate_max)
    out = {"orcamento_pct_estoque": round(budget, 4),
           "receita_maxima_pct_estoque": round(r_max, 4),
           "taxa_receita_maxima_pct": round(t_best, 4),
           "raizes_pct": rs,
           "teto_realista_declarado_pct": cap,
           "sem_taxa": metrics(base, s, true_alpha, vs, 0.0)}
    if rs:
        out["ponto_fixo_menor"] = metrics(base, s, true_alpha, vs, rs[0])
        out["ponto_fixo_dentro_do_teto"] = rs[0] <= cap
    return out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "mundos": {}}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        _, floor20, _ = alloc_cov(signal, true_a, sig_a, 0.20)
        entry = {}
        for b_nome, budget in (("atual", BUDGET),
                               ("atual_mais_piso_c20", BUDGET + floor20)):
            s, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, budget)
            entry[b_nome] = {}
            for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
                entry[b_nome][v_nome] = {}
                for base in BASES:
                    a = analyse(base, s, true_a, vs, budget)
                    entry[b_nome][v_nome][base] = a
                    pf = a.get("ponto_fixo_menor", {})
                    print(nome, b_nome, v_nome, base,
                          "B", a["orcamento_pct_estoque"],
                          "Rmax", a["receita_maxima_pct_estoque"],
                          "raizes", a["raizes_pct"],
                          "giro_pf", pf.get("giro_retido_pct"),
                          "giro_sem", a["sem_taxa"]["giro_retido_pct"],
                          "pior_pf", pf.get("pior_tipo_pct"))
        res["mundos"][nome] = entry
    res["nota"] = (
        "Mesma regua de 21:43 para as 4 bases: custo abate v, retencao "
        "responde, receita = taxa x base(retencao). Entrada tem base "
        "(1-ret): cresce com o churn -- ponto fixo dela nao prova "
        "financiamento saudavel, prova o contrario se o giro retido "
        "desaba. Saida supoe alfa fixo (sem fuga para esperar).")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
