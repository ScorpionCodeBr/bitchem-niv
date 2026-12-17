"""BitChem rodada 2026-12-15 05:13 -03: vies de selecao da testemunha.

Proximo passo de 04:43: a testemunha por tipo so sobrevive se nao
virar refugio auto-selecionado. Se entrar na testemunha e voluntario,
o estrato marginal dela enche de quem fugiu da taxa: a retencao
observada da testemunha marginal cai mais que o clima (vies negativo
declarado, em p.p.) e a correcao DiD passa do ponto -- a guarda fica
cega ao dano real da taxa e pode pousar inviavel. Testa tambem o
sinal oposto (+4: refugio confortavel, testemunha cai menos), k por
tipo reduzido (2 em vez de 5) e o custo de manter fracao da coorte
fora do tratamento (ganho escala por 1-fracao, hipotese declarada).

Mesma regua de 04:43, cenario duro marginal-16 e controle sem_deriva.
Bracos: did_tipo ideal (vies 0, k5, fracao 0), vies -2/-4/-8, vies +4,
vies -4 com k2, vies -4 com fracao 10%/20% fora, did_agg, ex post.
Criterio pre-registrado: did_tipo mantem soma perto do ideal sem
frac_inviavel subir; se o vies -4 ja quebra, a testemunha exige
sorteio forcado (nao voluntario) -- custo institucional declarado.
"""
import json, random, statistics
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
OUT = BASE/"state"/"simulator_state"/"witness_selection_2026-12-15.json"
# nome -> (vies_pp, k_tipo, fracao_fora)
ARMS = {"did_tipo_ideal": (0.0, 5, 0.0), "vies-2": (-2.0, 5, 0.0),
        "vies-4": (-4.0, 5, 0.0), "vies-8": (-8.0, 5, 0.0),
        "vies+4": (4.0, 5, 0.0), "vies-4_k2": (-4.0, 2, 0.0),
        "vies-4_fora10": (-4.0, 5, 0.10), "vies-4_fora20": (-4.0, 5, 0.20),
        "did_agg": None, "ex_post": None}
SCEN = ("sem_deriva", "marginal-16")

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "orcamento_pct": round(BUDGET, 4),
           "grade_B": COARSE, "k_obs": K_OBS, "reps": REPS, "mundos": {}}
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
                    rng = random.Random(hash((nome, v_nome, base, P, "testemunha-selecao")) & 0xFFFFFFFF)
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
                            for d in raw:
                                dd = dict(d)
                                if not dd["sem_raiz"]:
                                    if spec is None:
                                        dd["obs_controle_tipo"] = [obs(ref0["retencao_por_tipo_pct"][i] + dv[i]) for i in range(4)]
                                    else:
                                        vies, k, _ = spec
                                        dd["obs_controle_tipo"] = [
                                            obs(ref0["retencao_por_tipo_pct"][i] + dv[i]
                                                + (vies if i == marg else 0.0), k)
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
        "frac_inviavel_media": round(statistics.mean(infeas[sc][a]), 3)} for a in ARMS}
        for sc in SCEN}
    res["nota"] = "Vies de selecao so na testemunha marginal; fracao fora escala o ganho; sorteio novo."
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24"], indent=2)); print("saved", OUT)

if __name__ == "__main__":
    main()
