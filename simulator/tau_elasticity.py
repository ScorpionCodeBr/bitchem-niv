"""BitChem rodada 2026-12-14 21:43 -03: elasticidade da taxa tau.

Proximo passo de 21:13. O orcamento endogeno parecia financiavel por
tau ~0,09%/giro, mas tau foi calculado sobre o volume retido SEM
elasticidade: taxar o giro reduz v de quem gira. Pergunta: existe
ponto fixo tau = B / volume(tau), com retencao respondendo a taxa,
para B = orcamento atual e B = atual + piso c=20% integral, nos
quatro mundos x v positivo/negativo? E tau fica <= 0,1% (faixa
realista de taxa de troca)? Onde o ponto fixo some, e a espiral
taxa sobe -> giro cai -> tau sobe.

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo
de 16:13-21:13, sinal composto janela 60d, teto 40%, piso c=20%
sobre onus estimado. Custo da taxa para o tipo i: tau x g_i
(%/estoque/ciclo; g_i giros por ciclo), logo v liquido =
v_i - tau*g_i e retencao = retention(onus_i - s_i, v_i - tau*g_i).
Receita R(tau) = tau x sum_i w_i g_i retencao_i(tau). Ponto fixo:
R(tau) = B. Como R(0)=0, R sobe e depois cai (retencao desaba),
pode haver 0, 1 (tangente) ou 2 raizes; a menor e a estavel
(dR/dtau < ... iteracao tau=B/volume converge se |d log volume /
d log tau| < 1), a maior e o limiar da espiral. Varredura tau em
[0, 1%]/giro, bissecao nas raizes, receita maxima e tau dela.
Alocacao s fixa na que o orcamento B financia (como em 21:13): a
taxa nao realoca, so corroi v -- se mesmo assim nao fecha, realocar
nao salva a receita, so muda quem sai.
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS, onus
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from internal_discount import retention

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "tau_elasticity_2026-12-14.json")
TAU_MAX = 1.0  # % por giro, varredura


def volume(s, true_alpha, vs, tau):
    return sum(w * g * retention(onus(a) - si, v - tau * g)
               for si, (w, g, _), a, v in zip(s, TYPES, true_alpha, vs, strict=True))


def revenue(s, true_alpha, vs, tau):
    return tau * volume(s, true_alpha, vs, tau)


def roots(s, true_alpha, vs, budget, n=4000):
    """Raizes de R(tau)=budget em (0, TAU_MAX] por varredura+bissecao."""
    found, prev_t, prev_f = [], 0.0, -budget
    for k in range(1, n + 1):
        t = TAU_MAX * k / n
        f = revenue(s, true_alpha, vs, t) - budget
        if prev_f < 0 <= f or prev_f > 0 >= f:
            lo, hi, flo = prev_t, t, prev_f
            for _ in range(60):
                mid = (lo + hi) / 2
                fm = revenue(s, true_alpha, vs, mid) - budget
                if (fm < 0) == (flo < 0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            found.append(round((lo + hi) / 2, 4))
        prev_t, prev_f = t, f
    return found


def metrics_tau(s, true_alpha, vs, tau):
    rets = [retention(onus(a) - si, v - tau * g)
            for si, (w, g, _), a, v in zip(s, TYPES, true_alpha, vs, strict=True)]
    giro_tot = sum(w * g for w, g, _ in TYPES)
    need = [TYPES[i][0] * true_alpha[i] for i in range(4)]
    return {
        "tau_pct_por_giro": round(tau, 4),
        "receita_pct_estoque": round(revenue(s, true_alpha, vs, tau), 4),
        "volume_retido": round(volume(s, true_alpha, vs, tau), 4),
        "giro_retido_pct": round(100 * sum(
            w * g * r for (w, g, _), r in zip(TYPES, rets, strict=True)) / giro_tot, 1),
        "ret_necessidade_pct": round(
            100 * sum(n_ * r for n_, r in zip(need, rets, strict=True)) / sum(need), 1),
        "pior_tipo_pct": round(100 * min(rets), 1),
        "retencao_por_tipo_pct": [round(100 * r, 1) for r in rets],
        "custo_taxa_por_tipo_pct_estoque": [
            round(tau * g, 4) for _, g, _ in TYPES]}


def analyse(s, true_alpha, vs, budget):
    # receita maxima por varredura fina + refinamento local
    grid = [TAU_MAX * k / 4000 for k in range(4001)]
    t_best = max(grid, key=lambda t: revenue(s, true_alpha, vs, t))
    r_max = revenue(s, true_alpha, vs, t_best)
    rs = roots(s, true_alpha, vs, budget)
    out = {"orcamento_pct_estoque": round(budget, 4),
           "receita_maxima_pct_estoque": round(r_max, 4),
           "tau_receita_maxima_pct": round(t_best, 4),
           "raizes_tau_pct": rs,
           "sem_taxa": metrics_tau(s, true_alpha, vs, 0.0)}
    if rs:
        out["ponto_fixo_menor"] = metrics_tau(s, true_alpha, vs, rs[0])
        # elasticidade no ponto fixo: d log volume / d log tau
        t, dt = rs[0], 1e-4
        elast = (t / volume(s, true_alpha, vs, t)) * (
            volume(s, true_alpha, vs, t + dt)
            - volume(s, true_alpha, vs, t - dt)) / (2 * dt)
        out["elasticidade_volume_no_ponto_fixo"] = round(elast, 3)
    out["tau_010"] = metrics_tau(s, true_alpha, vs, 0.10)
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
                a = analyse(s, true_a, vs, budget)
                entry[b_nome][v_nome] = a
                pf = a.get("ponto_fixo_menor", {})
                print(nome, b_nome, v_nome,
                      "B", a["orcamento_pct_estoque"],
                      "Rmax", a["receita_maxima_pct_estoque"],
                      "@tau", a["tau_receita_maxima_pct"],
                      "raizes", a["raizes_tau_pct"],
                      "giro_pf", pf.get("giro_retido_pct"),
                      "giro_sem_taxa", a["sem_taxa"]["giro_retido_pct"],
                      "elast", a.get("elasticidade_volume_no_ponto_fixo"))
        res["mundos"][nome] = entry
    res["nota"] = (
        "tau em % por giro; custo ao tipo i = tau*g_i %/estoque/ciclo "
        "abatido de v_i. Raiz menor = ponto fixo estavel; raiz maior "
        "= limiar da espiral (acima dela receita cai quando tau sobe). "
        "Se receita maxima < orcamento, nao existe tau que financie: "
        "o financiamento endogeno e contabil, nao real, naquele mundo.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
