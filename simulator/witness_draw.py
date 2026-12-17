"""BitChem rodada 2026-12-15 06:13 -03: sorteio verificavel da rotacao.

Proximo passo de 05:43: quem sorteia a testemunha rotativa (f=2%, k=2)
sem virar o oraculo que o desenho queria evitar? Bracos, todos com o
mesmo f/k e vies da janela sorteado N(0,2) p.p. no estrato marginal
(hipotese declarada de 05:43):
- hash_publico: uma semente so, qualquer um confere (vies ~ N(0,2));
- operador_honesto: estatisticamente identico ao hash -- a diferenca
  e institucional (nao conferivel), nao numerica; incluido para deixar
  isso explicito no mesmo sorteio pareado;
- manip_M: operador escolhe, entre M sementes candidatas, a que da o
  vies mais negativo no estrato marginal (protege o marginal, como o
  refugio voluntario de vies -4); M=2 (reter 1 bloco), 5, 20, 100, 1000.
- voluntaria_f2: vies fixo -4 com f=2% (referencia do pior desenho).
Pergunta: quanta manipulacao (M) o desenho tolera antes de voltar ao
vies -4, em soma e inviavel? Camada de auditoria declarada: vies medio
de 12 janelas sob cada braco (z contra N(0,2/sqrt(12))) -- manipular
deixa rastro estatistico mesmo sem conferir semente nenhuma.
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
OUT = BASE/"state"/"simulator_state"/"witness_draw_2026-12-15.json"
F, K = 0.02, 2
# nome -> M sementes candidatas (None = vies fixo -4; 0 = ideal sem fora)
ARMS = {"ideal": 0, "hash_publico": 1, "operador_honesto": 1,
        "manip_M2": 2, "manip_M5": 5, "manip_M20": 20,
        "manip_M100": 100, "manip_M1000": 1000, "voluntaria_f2": None}
SCEN = ("sem_deriva", "marginal-16")

def bias(rng, m):
    if m is None:
        return -4.0
    return min(rng.gauss(0, 2.0) for _ in range(m))

_ND = statistics.NormalDist()
def bias_fast(rng, m):
    """Mesma distribuicao do minimo de M N(0,2), por CDF inversa."""
    if m is None:
        return -4.0
    u = min(max(rng.random(), 1e-12), 1 - 1e-12)
    return 2.0 * _ND.inv_cdf(1.0 - (1.0 - u) ** (1.0 / m))

def audit(m, trials=20000, seed=11):
    """Vies medio de 12 janelas: media, sd e fracao com z<-2 (detecao)."""
    rng = random.Random(seed)
    means = [statistics.mean(bias_fast(rng, m) for _ in range(12))
             for _ in range(trials)]
    sd0 = 2.0 / math.sqrt(12)
    return {"vies_medio_12j": round(statistics.mean(means), 2),
            "frac_z_menor_-2": round(sum(x < -2 * sd0 for x in means) / trials, 3)}

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    rng_b = random.Random(7)
    res = {"nanocosmo_rounds": state["rounds"], "orcamento_pct": round(BUDGET, 4),
           "grade_B": COARSE, "k_obs": K_OBS, "reps": REPS, "f": F, "k_tipo": K,
           "vies_esperado": {a: (None if m == 0 else
               round(statistics.mean(bias_fast(rng_b, m) for _ in range(20000)), 2))
               for a, m in ARMS.items()},
           "auditoria_12j": {a: audit(m) for a, m in ARMS.items() if m},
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
                    rng = random.Random(hash((nome, v_nome, base, P, "testemunha-sorteio")) & 0xFFFFFFFF)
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
                        for arm, m in ARMS.items():
                            vies = 0.0 if m == 0 else bias(rng, m)
                            steps = []
                            for d in raw:
                                dd = dict(d)
                                if not dd["sem_raiz"]:
                                    dd["obs_controle_tipo"] = [
                                        obs(ref0["retencao_por_tipo_pct"][i] + dv[i]
                                            + (vies if i == marg else 0.0),
                                            5 if m == 0 else K)
                                        for i in range(4)]
                                steps.append(dd)
                            g, bp, feas = apply_guard(steps, base_ret, base_tipo,
                                                      order[0], "dupla_did8_tipo")
                            if m != 0:
                                g *= (1.0 - F)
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
        "frac_inviavel_media": round(statistics.mean(infeas[sc][a]), 3)}
        for a in ARMS} for sc in SCEN}
    res["nota"] = ("Manipulacao = minimo de M vieses N(0,2); hash e operador "
                   "honesto sao o mesmo braco numerico; sorteio novo, pareado.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps({k: res[k] for k in ("vies_esperado", "auditoria_12j", "resumo_24")}, indent=2))
    print("saved", OUT)

if __name__ == "__main__":
    main()
