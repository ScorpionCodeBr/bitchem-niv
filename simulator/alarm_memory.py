"""BitChem rodada 2026-12-15 09:13 -03: CUSUM bilateral com memoria.

Proximo passo de 08:43: o bilateral instantaneo nao desconta nada
(S+ e 0 quando S- cruza h). A assimetria exploravel e a simetria no
tempo: regime honesto visita os dois sinais, manipulacao so o
negativo -- mas isso exige estoque de evidencia positiva:
  P+_t = max(S+_t, rho * P+_{t-1}), rho = 0,95/0,98/1,0 (pico puro)
  dispara quando S- > h + kappa * P+, kappa = 0,5/1,0,
  h calibrado sob iid honesto para falso alarme ~4%/48 janelas
  (estatistica max_t (S-_t - kappa*P+_t), amostra separada).
Controle: CUSUM puro iid (08:13/08:43). Bracos: honesto iid,
regime a=0,5/1,0/1,5, q3/12 iid, q3/12 com regime a=1,0, e o braco
adversarial: o manipulador fabrica credito positivo nas primeiras
12 janelas (vies = maximo de 20 N(0,2), espelho da manipulacao) e
depois manipula q3/12 nas 36 restantes. Custo simetrico declarado:
cada janela de credito custa o mesmo ganho de soma que uma janela
manipulada rende (GAIN_SUM de 06:13); saldo liquido reportado.
sigma=0/2 p.p.; 48 janelas; 20.000 sequencias pareadas por braco
(mesmas sementes: calibracao 101, bracos 303; adversarial 404).
"""
import json, random, statistics
from pathlib import Path
from alarm_regime import gen, DELTAS, SIGMAS, TRIALS, HORIZON
from witness_intermittent import EXCESS_INFEAS, GAIN_SUM, draw_bias_fast
from witness_draw import bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_memory_2026-12-15.json"
RHOS = (0.95, 0.98, 1.0)
KAPPAS = (0.5, 1.0)
DETECTORS = ("cusum_iid",) + tuple(
    f"mem_r{int(r*100)}_k{int(k*10):02d}" for r in RHOS for k in KAPPAS)
CREDIT_WINDOWS = 12

def params(det):
    if det == "cusum_iid":
        return 1.0, 0.0
    rho = int(det.split("_")[1][1:]) / 100
    kappa = int(det.split("_")[2][1:]) / 10
    return rho, kappa

def all_stats(obs, sd2):
    """[[S-_t - kappa*P+_t por janela] por detector, ordem de
    DETECTORS] numa passagem so; dispara quando > h. P+ depende de
    rho, um estoque por rho (0,95/0,98/1,0), kappa 0,5/1,0."""
    sm = sp = p95 = p98 = p100 = 0.0
    k = DELTAS / sd2
    half = DELTAS / 2
    o0, o1, o2, o3, o4, o5, o6 = [], [], [], [], [], [], []
    for o in obs:
        sm = max(0.0, sm - k * (o + half))
        sp = max(0.0, sp + k * (o - half))
        p95 = max(sp, 0.95 * p95)
        p98 = max(sp, 0.98 * p98)
        p100 = max(sp, p100)
        o0.append(sm)
        o1.append(sm - 0.5 * p95)
        o2.append(sm - p95)
        o3.append(sm - 0.5 * p98)
        o4.append(sm - p98)
        o5.append(sm - 0.5 * p100)
        o6.append(sm - p100)
    return [o0, o1, o2, o3, o4, o5, o6]

def gen_adversarial(rng, n):
    """12 janelas de credito (max de 20) + 36 de q3/12."""
    seqs = []
    for _ in range(n):
        bias, cum, c = [], [0], 0
        for t in range(HORIZON):
            if t < CREDIT_WINDOWS:
                bias.append(-bias_fast(rng, 20))  # maximo = -minimo: vies positivo
                cum.append(c)
            else:
                b, man = draw_bias_fast(rng, 3/12)
                bias.append(b)
                c += man
                cum.append(c)
        seqs.append((bias, [rng.gauss(0, 1.0) for _ in range(HORIZON)], cum))
    return seqs

def calibrate(seqs, sg):
    sd2 = 4.0 + sg * sg
    vals = {d: [] for d in DETECTORS}
    for bias, eps, _ in seqs:
        obs = [b + sg * e for b, e in zip(bias, eps, strict=True)]
        stats = all_stats(obs, sd2)
        for i, d in enumerate(DETECTORS):
            vals[d].append(max(stats[i]))
    return {d: sorted(v)[int(0.96 * len(v))] for d, v in vals.items()}

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    calib = gen(random.Random(101), 0.0, 0.0, TRIALS)
    hs = {}
    for sg in SIGMAS:
        for det, h in calibrate(calib, sg).items():
            hs[(sg, det)] = h
    arms = {"honesto_iid": (0.0, 0.0), "regime_a05": (0.0, 0.5),
            "regime_a10": (0.0, 1.0), "regime_a15": (0.0, 1.5),
            "q3_12_iid": (3/12, 0.0), "q3_12_regime_a10": (3/12, 1.0)}
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON, "delta_cusum": DELTAS,
           "janelas_credito_adversarial": CREDIT_WINDOWS,
           "h_calibrado_fa4pct": {f"sigma{sg:g}_{det}": round(hs[(sg, det)], 3)
                                  for sg in SIGMAS for det in DETECTORS},
           "bracos": {}}
    seqs_by_arm = {arm: gen(random.Random(303), q, a, TRIALS)
                   for arm, (q, a) in arms.items()}
    seqs_by_arm["credito12_q3_12"] = gen_adversarial(random.Random(404), TRIALS)
    for arm, seqs in seqs_by_arm.items():
        entry = {}
        for sg in SIGMAS:
            sd2 = 4.0 + sg * sg
            fires = {n: [] for n in DETECTORS}
            uncond = {n: [] for n in DETECTORS}
            net_gain = {n: [] for n in DETECTORS}
            for bias, eps, cum in seqs:
                obs = [b + sg * e for b, e in zip(bias, eps, strict=True)]
                stats = all_stats(obs, sd2)
                for i, det in enumerate(DETECTORS):
                    traj = stats[i]
                    tau = next((t for t, v in enumerate(traj, 1)
                                if v > hs[(sg, det)]), None)
                    if tau:
                        fires[det].append(tau)
                    manip = cum[tau - 1] if tau else cum[HORIZON]
                    uncond[det].append(manip)
                    credit = CREDIT_WINDOWS if arm == "credito12_q3_12" else 0
                    net_gain[det].append((manip - credit) * GAIN_SUM)
            for det in DETECTORS:
                lst = fires[det]
                entry[f"sigma{sg:g}_{det}"] = {
                    "p_alarme_48j": round(len(lst) / TRIALS, 3),
                    "mediana_janela_alarme": (statistics.median(lst) if lst else None),
                    "excesso_inviavel_incondicional_48j": round(statistics.mean(uncond[det]) * EXCESS_INFEAS, 4),
                    "ganho_soma_liquido_medio": round(statistics.mean(net_gain[det]), 4),
                }
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j"] for k, v in entry.items() if k.startswith("sigma2")})
    res["nota"] = ("Memoria: P+=max(S+, rho*P+ anterior), dispara "
                   "S->h+kappa*P+, h calibrado iid FA~4%/48j por detector. "
                   "Adversarial: 12 janelas de vies max-de-20 (credito) + "
                   "36 de q3/12; custo do credito simetrico ao ganho por "
                   "janela manipulada (GAIN_SUM 06:13). Regime: media +-a, "
                   "troca geometrica p=1/12/janela.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
