"""BitChem rodada 2026-12-15 05:43 -03: rotacao da testemunha.

Proximo passo de 05:13: coorte-testemunha sorteada que troca a cada
janela (ninguem fica fora para sempre; vies de selecao vira ruido de
media zero) contra testemunha fixa voluntaria. Bracos (vies_pp no
estrato marginal, k por tipo, fracao fora): ideal sem fora; fixa
voluntaria f10 vies-4; fixa sorteada f10 vies0; rotativa f10/f5/f2
com k2 e f5 com k5, vies sorteado N(0,2) por repeticao (hipotese
declarada: composicao da janela sorteada); did_agg; ex_post.

Camada de atrito declarada (cenario, nao fato): W=12 janelas; quem
fica fora perde L pp de retencao-equivalente por janela fora
(L=0,5/1/2); sai do sistema ao acumular >6 pp. Fixa: a mesma coorte
acumula W*L e sai na janela do limiar, encolhendo a base futura em
f. Rotativa: exclusoes por pessoa ~ Binomial(W,f); fracao que sai =
cauda binomial, entrando gradualmente. Ganho de 12 janelas =
g*(1-f)*soma dos fatores de base. Criterio pre-registrado (05:13):
rotacao mantem o ganho do ideal com fracao fora <=5% em qualquer
janela -- aqui testado tambem em f=2% e com o atrito de 12 janelas.
"""
import json, math, random, statistics
from pathlib import Path
from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS
from bilateral_probe import choose_arm
from canary_hetero import apply_guard, drift_vec
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from dual_guard import step_data2
from level_guard import HONEST, K_OBS, REPS, probe_order
from peak_fine import COARSE, P
from tax_bases import metrics

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"witness_rotation_2026-12-15.json"
W = 12
# nome -> (vies: fixo ou ("N",sd), k_tipo, fracao_fora, rotativa?)
ARMS = {"ideal": (0.0, 5, 0.0, False),
        "fixa_vol_f10": (-4.0, 5, 0.10, False),
        "fixa_sort_f10": (0.0, 5, 0.10, False),
        "rot_f10_k2": (("N", 2.0), 2, 0.10, True),
        "rot_f5_k5": (("N", 2.0), 5, 0.05, True),
        "rot_f5_k2": (("N", 2.0), 2, 0.05, True),
        "rot_f2_k2": (("N", 2.0), 2, 0.02, True),
        "did_agg": None, "ex_post": None}
SCEN = ("sem_deriva", "marginal-16")

def factor_12(f, rotativa, L):
    """Fator total de 12 janelas sobre o ganho por janela g (ja sem o
    (1-f) aplicado fora? nao: inclui (1-f) e o encolhimento da base)."""
    if f == 0:
        return float(W)
    limiar = 6.0 / L  # janelas fora ate sair (acumular >6)
    if rotativa:
        # P(Binomial(W,f) > limiar)
        e = sum(math.comb(W, j) * f**j * (1-f)**(W-j)
                for j in range(W+1) if j > limiar)
        return sum((1-f) * (1 - e * w / W) for w in range(1, W+1))
    sai_na = math.floor(limiar) + 1  # janela em que acumula >6
    return sum((1-f) * (1 - (f if w >= sai_na else 0.0))
               for w in range(1, W+1))

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "orcamento_pct": round(BUDGET, 4),
           "grade_B": COARSE, "k_obs": K_OBS, "reps": REPS, "janelas": W,
           "fator_12": {a: {f"L{L}": round(factor_12(spec[2], spec[3], L), 3)
                            for L in (0.5, 1.0, 2.0)}
                        for a, spec in ARMS.items() if spec},
           "mundos": {}}
    totals = {sc: {a: [] for a in ARMS} for sc in SCEN}
    infeas = {sc: {a: [] for a in ARMS} for sc in SCEN}
    for nome, (true_a, sig_a) in WORLDS.items():
        s0, _, _ = alloc_cov(composite(sig_a), true_a, sig_a, 0.20, 0.0)
        entry = {"alfa_verdadeiro": true_a, "alfa_sinal": sig_a}
        for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
            ref0 = metrics("giro", s0, true_a, vs, 0.0)
            marg = min(range(4), key=lambda i: vs[i])
            entry[v_nome] = {"ref_B0": ref0, "bases": {}}
            for base in HONEST:
                cache, arm_cache, bentry = {}, {}, {}
                for sc in SCEN:
                    dv = drift_vec(sc, vs)
                    d_agg_true = sum(TYPES[i][0]*dv[i] for i in range(4))
                    rng = random.Random(hash((nome, v_nome, base, P, "testemunha-rotacao")) & 0xFFFFFFFF)
                    per = {a: {"g": [], "inv": 0} for a in ARMS}
                    for _ in range(REPS):
                        def obs(x, k=K_OBS):
                            return statistics.mean(x + rng.gauss(0, 1.0) for _ in range(k))
                        base_ret = obs(ref0["ret_necessidade_pct"])
                        base_tipo = [obs(x) for x in ref0["retencao_por_tipo_pct"]]
                        ordem = probe_order(P, true_a, vs, rng)
                        arms = [ordem, list(reversed(ordem))]
                        order = arms[choose_arm(arm_cache, base, true_a, vs, arms, ref0, rng)]
                        raw = []
                        for b in COARSE:
                            d = dict(step_data2(cache, base, true_a, vs, order, b, ref0))
                            if not d["sem_raiz"]:
                                d["obs"] = obs(d["ret_true"] + d_agg_true)
                                d["obs_tipo"] = [obs(d["ret_tipo_true"][i] + dv[i]) for i in range(4)]
                                d["obs_controle"] = obs(ref0["ret_necessidade_pct"] + d_agg_true)
                            raw.append(d)
                        for arm, spec in ARMS.items():
                            steps = []
                            vies = 0.0
                            if spec is not None:
                                vies = (rng.gauss(0, spec[0][1])
                                        if isinstance(spec[0], tuple) else spec[0])
                            for d in raw:
                                dd = dict(d)
                                if not dd["sem_raiz"]:
                                    if spec is None:
                                        dd["obs_controle_tipo"] = [obs(ref0["retencao_por_tipo_pct"][i] + dv[i]) for i in range(4)]
                                    else:
                                        dd["obs_controle_tipo"] = [
                                            obs(ref0["retencao_por_tipo_pct"][i] + dv[i]
                                                + (vies if i == marg else 0.0), spec[1])
                                            for i in range(4)]
                                steps.append(dd)
                            rule = {"did_agg": "dupla_did8_agg",
                                    "ex_post": "ex_post_bilateral"}.get(arm, "dupla_did8_tipo")
                            g, bp, feas = apply_guard(steps, base_ret, base_tipo, order[0], rule)
                            if spec is not None:
                                g *= (1.0 - spec[2])
                            per[arm]["g"].append(g)
                            if bp > 0 and not feas:
                                per[arm]["inv"] += 1
                    sentry = {}
                    for arm in ARMS:
                        gs = per[arm]["g"]
                        totals[sc][arm].append(statistics.mean(gs))
                        infeas[sc][arm].append(per[arm]["inv"]/REPS)
                        sentry[arm] = {"ganho_medio_pp": round(statistics.mean(gs), 2),
                                       "frac_inviavel": round(per[arm]["inv"]/REPS, 2)}
                    bentry[sc] = sentry
                    print(nome, v_nome, base, sc, {a: sentry[a]["ganho_medio_pp"] for a in ARMS})
                entry[v_nome]["bases"][base] = bentry
        res["mundos"][nome] = entry
    res["resumo_24"] = {sc: {a: {"soma": round(sum(totals[sc][a]), 1),
        "frac_inviavel_media": round(statistics.mean(infeas[sc][a]), 3),
        **({"soma_12j_L1": round(sum(totals[sc][a]) / (1 - ARMS[a][2])
             * factor_12(ARMS[a][2], ARMS[a][3], 1.0), 1)} if ARMS[a] else {})}
        for a in ARMS} for sc in SCEN}
    res["nota"] = ("Vies rotativo N(0,2) declarado; fracao fora escala o ganho; "
                   "atrito de 12 janelas e cenario declarado; sorteio novo.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24"], indent=2))
    print(json.dumps(res["fator_12"], indent=2)); print("saved", OUT)

if __name__ == "__main__":
    main()
