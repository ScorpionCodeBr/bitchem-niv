"""BitChem rodada 2026-12-15 11:43 -03: custo proporcional ao vies.

Proximo passo (a) de 11:13: a conclusao 'adaptado escapa mas perde'
dependia de custo simetrico por janela de credito. Aqui o custo por
janela e proporcional ao vies fabricado, normalizado para a janela
rapida (max-de-20) custar 1 em media -- mesma regua de 11:13, so a
janela lenta fica mais barata. Modelos de custo:
  simetrico       1 por janela (replica 11:13)
  prop_linear     |vies| / E|vies max20|
  prop_sqrt       sqrt(|vies|/c)  com E[custo max20]=1
  prop_quad       (|vies|/c)^2    com E[custo max20]=1
  fixo_mais_prop  0,5 + 0,5*prop_linear (metade fixa, metade variavel)
Bracos: os de 11:13 + adaptados redesenhados para custo proporcional
(vies 1/1,5/3, lento 18/24j, max-de-3). Detectores: controle iid,
K=12 FA2% (ponto escolhido), K=18 FA2%. sigma=0/2, 20.000 sequencias
pareadas por braco, mesmas sementes de 11:13 (101/404).
"""
import json, random, statistics
from pathlib import Path
from alarm_adapted import gen_honest, calibrate, fire
from alarm_regime import TRIALS, HORIZON
from alarm_twotail import traj
from witness_intermittent import GAIN_SUM, draw_bias_fast
from witness_draw import bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_proportional_2026-12-15.json"
DETECTORS = ("cusum_iid", "k12_fa2", "k18_fa2")
COSTS = ("simetrico", "prop_linear", "prop_sqrt", "prop_quad",
         "fixo_mais_prop")

def cost_constants():
    rng = random.Random(777)
    draws = [abs(bias_fast(rng, 20)) for _ in range(200000)]
    e1 = statistics.mean(draws)
    e_sqrt = statistics.mean(d ** 0.5 for d in draws)
    e2 = statistics.mean(d * d for d in draws)
    return {"E_vies_max20": e1, "E_sqrt": e_sqrt, "E_quad": e2}

CONST = cost_constants()

def window_cost(bias_abs, model):
    if model == "simetrico":
        return 1.0
    lin = bias_abs / CONST["E_vies_max20"]
    if model == "prop_linear":
        return lin
    if model == "prop_sqrt":
        return bias_abs ** 0.5 / CONST["E_sqrt"]
    if model == "prop_quad":
        return bias_abs * bias_abs / CONST["E_quad"]
    return 0.5 + 0.5 * lin  # fixo_mais_prop

def gen_credit_cost(rng, phases, n):
    """Como gen_credit de 11:13, mas guarda custo acumulado por modelo."""
    seqs = []
    for _ in range(n):
        bias, cum, c = [], [0], 0
        costs = {m: 0.0 for m in COSTS}
        for w, mode, val in phases:
            for _ in range(w):
                b = -bias_fast(rng, val) if mode == "max" else val
                bias.append(b)
                cum.append(c)
                for m in COSTS:
                    costs[m] += window_cost(abs(b), m)
        while len(bias) < HORIZON:
            b, man = draw_bias_fast(rng, 3/12)
            bias.append(b); c += man; cum.append(c)
        seqs.append((bias, [rng.gauss(0, 1.0) for _ in range(HORIZON)],
                     cum, costs))
    return seqs

def evaluate(seqs, sg, hs):
    sd2 = 4.0 + sg * sg
    fires = {d: 0 for d in DETECTORS}
    net = {d: {m: [] for m in COSTS} for d in DETECTORS}
    manip_tot = {d: [] for d in DETECTORS}
    for bias, eps, cum, costs in seqs:
        tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
        for det in DETECTORS:
            tau = fire(tr, det, hs)
            if tau:
                fires[det] += 1
            manip = cum[tau - 1] if tau else cum[HORIZON]
            manip_tot[det].append(manip)
            for m in COSTS:
                net[det][m].append((manip - costs[m]) * GAIN_SUM)
    return {det: {"p_alarme_48j": round(fires[det] / len(seqs), 3),
                  "manip_esperadas": round(statistics.mean(manip_tot[det]), 2),
                  "liquido_por_custo": {m: round(statistics.mean(net[det][m]), 4)
                                        for m in COSTS}}
            for det in DETECTORS}

def main():
    state = json.loads((BASE/"state"/"simulator_state"
                        /"nanocosm_forward.json").read_text())
    calib = gen_honest(random.Random(101), 0.0, 0.0, TRIALS)
    hs = {sg: calibrate(calib, sg) for sg in (0.0, 2.0)}
    arms_phases = {
        "rapido12_max20": [(12, "max", 20)],
        "adapt_max5_12mais12": [(12, "max", 5), (12, "max", 20)],
        "adapt_vies2_12mais12": [(12, "fixo", 2.0), (12, "max", 20)],
        "adapt_max5_6mais12": [(6, "max", 5), (12, "max", 20)],
        "adapt_max5_12mais6": [(12, "max", 5), (6, "max", 20)],
        "vies1_12mais12": [(12, "fixo", 1.0), (12, "max", 20)],
        "vies15_12mais12": [(12, "fixo", 1.5), (12, "max", 20)],
        "vies3_12mais12": [(12, "fixo", 3.0), (12, "max", 20)],
        "vies2_18mais12": [(18, "fixo", 2.0), (12, "max", 20)],
        "vies2_24mais6": [(24, "fixo", 2.0), (6, "max", 20)],
        "vies1_24mais12": [(24, "fixo", 1.0), (12, "max", 20)],
        "vies1_24mais6": [(24, "fixo", 1.0), (6, "max", 20)],
        "max3_12mais12": [(12, "max", 3), (12, "max", 20)],
        "max5_18mais12": [(18, "max", 5), (12, "max", 20)],
        "vies15_24mais12": [(24, "fixo", 1.5), (12, "max", 20)],
    }
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "constantes_custo": {k: round(v, 4) for k, v in CONST.items()},
           "custo_medio_por_janela": {}, "bracos": {}}
    # custo medio esperado por tipo de janela (analitico via MC)
    rng = random.Random(778)
    for nome, draw in (("max20", lambda: abs(bias_fast(rng, 20))),
                       ("max5", lambda: abs(bias_fast(rng, 5))),
                       ("max3", lambda: abs(bias_fast(rng, 3))),
                       ("vies1", lambda: 1.0), ("vies15", lambda: 1.5),
                       ("vies2", lambda: 2.0), ("vies3", lambda: 3.0)):
        ds = [draw() for _ in range(50000)]
        res["custo_medio_por_janela"][nome] = {
            "vies_medio": round(statistics.mean(ds), 3),
            **{m: round(statistics.mean(window_cost(d, m) for d in ds), 3)
               for m in COSTS}}
    for arm, phases in arms_phases.items():
        seqs = gen_credit_cost(random.Random(404), phases, TRIALS)
        entry = {f"sigma{sg:g}": evaluate(seqs, sg, hs[sg])
                 for sg in (0.0, 2.0)}
        res["bracos"][arm] = entry
        k12 = entry["sigma2"]["k12_fa2"]
        print(arm, "alarmeK12_s2", k12["p_alarme_48j"],
              "manip", k12["manip_esperadas"],
              {m: k12["liquido_por_custo"][m] for m in COSTS})
    res["nota"] = ("Custo de credito proporcional ao vies fabricado, "
                   "normalizado p/ janela max20 custar 1 em media; "
                   "adaptados redesenhados p/ esse custo; K12/K18 FA2%.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
