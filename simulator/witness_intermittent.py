"""BitChem rodada 2026-12-15 06:43 -03: manipulacao intermitente do sorteio.

Proximo passo de 06:13: o operador manipula so em fracao q das janelas
(M=20 sementes) -- existe q pequeno que compra soma sem disparar o
alarme de vies medio? Bracos na guarda (mesma maquinaria pareada de
witness_draw.py, cenario sem_deriva; marginal-16 deu numeros identicos
por algebra do DiD):
- hash: vies N(0,2) sempre;
- q1_12, q3_12, q6_12, q12_12: com prob. q o vies e o minimo de 20
  N(0,2), senao N(0,2);
- adaptativo_extremo: operador so usa a semente manipulada quando o
  minimo de 20 e < -4 (janelas em que "importa"); senao, sorteio comum.
  Manipula em ~26% das janelas, mas sempre com vies extremo.
Camada de alarme (Monte Carlo so do vies, sequencias de 48 janelas):
media movel de W=6/12/24 janelas, dispara se z<-2 (e variante z<-3,
para controlar falso alarme de olhadas repetidas). Mede prob. de
alarme ate 12/24/48, tempo mediano ate disparar, janelas manipuladas
antes do alarme e o excesso esperado de janelas inviaveis antes do
alarme, usando a taxa por janela manipulada medida em 06:13
(inviavel 10,2% M20 contra 8,5% hash: excesso de 1,7 p.p. por janela
manipulada; soma +1,4 em 24 celulas = +0,058 p.p. por celula-janela).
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
from witness_draw import bias, bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"witness_intermittent_2026-12-15.json"
F, K, M = 0.02, 2, 20
ARMS = {"hash": 0.0, "q1_12": 1/12, "q3_12": 3/12, "q6_12": 6/12,
        "q12_12": 1.0, "adaptativo_extremo": None}
EXCESS_INFEAS = 0.102 - 0.085   # por janela manipulada (06:13, pareado)
GAIN_SUM = (19.9 - 18.5) / 24   # p.p. por celula-janela manipulada (06:13)

def draw_bias(rng, q):
    """(vies, manipulou?) para um braco."""
    if q is None:  # adaptativo: so usa o minimo se ele for extremo
        m = bias(rng, M)
        return (m, True) if m < -4.0 else (rng.gauss(0, 2.0), False)
    if rng.random() < q:
        return bias(rng, M), True
    return rng.gauss(0, 2.0), False

def draw_bias_fast(rng, q):
    if q is None:
        m = bias_fast(rng, M)
        return (m, True) if m < -4.0 else (rng.gauss(0, 2.0), False)
    if rng.random() < q:
        return bias_fast(rng, M), True
    return rng.gauss(0, 2.0), False

def alarm_stats(q, trials=8000, horizon=48, seed=23):
    """Alarme de media movel z<-2 e z<-3, W=6/12/24, sobre 48 janelas.
    Uma sequencia por tentativa alimenta as 6 configuracoes."""
    rng = random.Random(seed)
    cfgs = [(W, zc, -zc * 2.0 / math.sqrt(W))
            for W in (6, 12, 24) for zc in (2.0, 3.0)]
    fire = {f"W{W}_z{int(zc)}": [] for W, zc, _ in cfgs}
    manip_b = {k: [] for k in fire}
    for _ in range(trials):
        draws = [draw_bias_fast(rng, q) for _ in range(horizon)]
        biases = [b for b, _ in draws]
        cum_manip = [0]
        for _, man in draws:
            cum_manip.append(cum_manip[-1] + man)
        prefix = [0.0]
        for b in biases:
            prefix.append(prefix[-1] + b)
        for W, zc, thr in cfgs:
            key = f"W{W}_z{int(zc)}"
            for t in range(W, horizon + 1):
                if (prefix[t] - prefix[t - W]) / W < thr:
                    fire[key].append(t)
                    manip_b[key].append(cum_manip[t - 1])
                    break
    out = {}
    for key, fire_at in fire.items():
        mb = manip_b[key]
        out[key] = {
            "p_alarme_48j": round(len(fire_at) / trials, 3),
            "p_alarme_12j": round(sum(t <= 12 for t in fire_at) / trials, 3),
            "p_alarme_24j": round(sum(t <= 24 for t in fire_at) / trials, 3),
            "mediana_janela_alarme": (statistics.median(fire_at)
                                      if fire_at else None),
            "manip_antes_alarme_media": (round(statistics.mean(mb), 2)
                                         if mb else None),
            "excesso_inviavel_antes_alarme": (
                round(statistics.mean(mb) * EXCESS_INFEAS, 4) if mb else None),
        }
    return out

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    rng_b = random.Random(7)
    res = {"nanocosmo_rounds": state["rounds"], "orcamento_pct": round(BUDGET, 4),
           "grade_B": COARSE, "k_obs": K_OBS, "reps": REPS, "f": F, "k_tipo": K,
           "M": M, "excesso_inviavel_por_janela_manip": EXCESS_INFEAS,
           "ganho_soma_pp_por_celula_janela_manip": round(GAIN_SUM, 4),
           "vies_e_taxa_manip": {}, "alarme": {}, "mundos": {}}
    for arm, q in ARMS.items():
        draws = [draw_bias_fast(rng_b, q) for _ in range(20000)]
        res["vies_e_taxa_manip"][arm] = {
            "vies_medio": round(statistics.mean(b for b, _ in draws), 2),
            "taxa_manipulacao": round(statistics.mean(m for _, m in draws), 3)}
        res["alarme"][arm] = alarm_stats(q)
    totals = {a: [] for a in ARMS}
    infeas = {a: [] for a in ARMS}
    for nome, (true_a, sig_a) in WORLDS.items():
        s0, _, _ = alloc_cov(composite(sig_a), true_a, sig_a, 0.20, 0.0)
        entry = {"alfa_verdadeiro": true_a, "alfa_sinal": sig_a}
        for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
            ref0 = metrics("giro", s0, true_a, vs, 0.0)
            marg = min(range(4), key=lambda i: vs[i])
            entry[v_nome] = {"ref_B0": ref0, "bases": {}}
            for base in HONEST:
                cache, arm_cache = {}, {}
                dv = drift_vec("sem_deriva", vs)
                d_agg_true = sum(TYPES[i][0]*dv[i] for i in range(4))
                rng = random.Random(hash((nome, v_nome, base, P, "testemunha-intermitente")) & 0xFFFFFFFF)
                per = {a: {"g": [], "inv": 0} for a in ARMS}
                for _ in range(REPS):
                    def obs(x, k=K_OBS):
                        return statistics.mean(x + rng.gauss(0, 1.0) for _ in range(k))
                    base_ret = obs(ref0["ret_necessidade_pct"])
                    base_tipo = [obs(x) for x in ref0["retencao_por_tipo_pct"]]
                    ordem = probe_order(P, true_a, vs, rng)
                    arms2 = [ordem, list(reversed(ordem))]
                    order = arms2[choose_arm(arm_cache, base, true_a, vs, arms2, ref0, rng)]
                    raw = []
                    for b in COARSE:
                        d = dict(step_data2(cache, base, true_a, vs, order, b, ref0))
                        if not d["sem_raiz"]:
                            d["obs"] = obs(d["ret_true"] + d_agg_true)
                            d["obs_tipo"] = [obs(d["ret_tipo_true"][i] + dv[i]) for i in range(4)]
                            d["obs_controle"] = obs(ref0["ret_necessidade_pct"] + d_agg_true)
                        raw.append(d)
                    for arm, q in ARMS.items():
                        vies, _ = draw_bias(rng, q)
                        steps = []
                        for d in raw:
                            dd = dict(d)
                            if not dd["sem_raiz"]:
                                dd["obs_controle_tipo"] = [
                                    obs(ref0["retencao_por_tipo_pct"][i] + dv[i]
                                        + (vies if i == marg else 0.0), K)
                                    for i in range(4)]
                            steps.append(dd)
                        g, bp, feas = apply_guard(steps, base_ret, base_tipo,
                                                  order[0], "dupla_did8_tipo")
                        g *= (1.0 - F)
                        per[arm]["g"].append(g)
                        if bp > 0 and not feas:
                            per[arm]["inv"] += 1
                sentry = {}
                for arm in ARMS:
                    gs = per[arm]["g"]
                    totals[arm].append(statistics.mean(gs))
                    infeas[arm].append(per[arm]["inv"]/REPS)
                    sentry[arm] = {"ganho_medio_pp": round(statistics.mean(gs), 2),
                                   "frac_inviavel": round(per[arm]["inv"]/REPS, 2)}
                entry[v_nome]["bases"][base] = sentry
                print(nome, v_nome, base, {a: sentry[a]["ganho_medio_pp"] for a in ARMS})
        res["mundos"][nome] = entry
    res["resumo_24"] = {a: {"soma": round(sum(totals[a]), 1),
        "frac_inviavel_media": round(statistics.mean(infeas[a]), 3)}
        for a in ARMS}
    res["nota"] = ("q = fracao de janelas manipuladas com M=20; adaptativo so "
                   "usa o minimo quando < -4. Alarme sobre o vies ex post; "
                   "excesso inviavel usa a taxa pareada de 06:13.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps({k: res[k] for k in ("vies_e_taxa_manip", "resumo_24")}, indent=2))
    for arm in ARMS:
        print(arm, {k: (v["p_alarme_48j"], v["mediana_janela_alarme"],
                        v["manip_antes_alarme_media"])
                    for k, v in res["alarme"][arm].items()})
    print("saved", OUT)

if __name__ == "__main__":
    main()
