"""BitChem rodada 2026-12-15 08:43 -03: CUSUM bilateral assimetrico x
calibracao sob prior de regime.

Proximo passo de 08:13: regime honesto simetrico +-a quebra a
calibracao iid de todos os alarmes (falso alarme 32,4% em a=1,0,
sigma0). Duas saidas testadas lado a lado:
 (iii) CUSUM bilateral assimetrico: S- acumula evidencia de media
       negativa (manipulacao, unilateral), S+ de media positiva
       (regime positivo); dispara quando S- - kappa*S+ > h,
       kappa=0,5/1,0, h calibrado sob iid honesto (FA ~4%/48j).
 (i)   CUSUM puro unilateral com h calibrado sob regime honesto
       a=1,0 (FA ~4%/48j nesse prior), amostra de calibracao separada.
Controle: CUSUM puro calibrado iid (08:13). Bracos: honesto iid,
regime a=0,5/1,0/1,5, q3/12 iid, q3/12 com regime a=1,0.
sigma=0/2 p.p.; 48 janelas; 20.000 sequencias pareadas por braco
(mesmas sementes de 08:13: calibracao 101, bracos 303; calibracao
sob regime semente 202).
"""
import json, random, statistics
from pathlib import Path
from alarm_regime import gen, DELTAS, SIGMAS, TRIALS, HORIZON
from witness_intermittent import EXCESS_INFEAS

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_bilateral_2026-12-15.json"
DETECTORS = ("cusum_iid", "bilateral_k05", "bilateral_k10", "cusum_regimecal")

def scores(obs, sd2):
    """(max S-, max S--0,5 S+, max S--S+) ao longo da sequencia e
    trajetorias para disparo; devolve lista de (s-, s-) por janela."""
    sm = sp = 0.0
    traj = []
    k = DELTAS / sd2
    for o in obs:
        sm = max(0.0, sm - k * (o + DELTAS / 2))
        sp = max(0.0, sp + k * (o - DELTAS / 2))
        traj.append((sm, sp))
    return traj

def max_score(traj, det):
    if det in ("cusum_iid", "cusum_regimecal"):
        return max(sm for sm, _ in traj)
    kappa = 0.5 if det == "bilateral_k05" else 1.0
    return max(sm - kappa * sp for sm, sp in traj)

def fire(traj, det, h):
    kappa = {"bilateral_k05": 0.5, "bilateral_k10": 1.0}.get(det, 0.0)
    for t, (sm, sp) in enumerate(traj, 1):
        if sm - kappa * sp > h:
            return t
    return None

def calibrate(seqs, sg, dets):
    sd2 = 4.0 + sg * sg
    vals = {d: [] for d in dets}
    for bias, eps, _ in seqs:
        traj = scores([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
        for d in dets:
            vals[d].append(max_score(traj, d))
    return {d: sorted(v)[int(0.96 * len(v))] for d, v in vals.items()}

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    calib_iid = gen(random.Random(101), 0.0, 0.0, TRIALS)
    calib_reg = gen(random.Random(202), 0.0, 1.0, TRIALS)
    hs = {}
    for sg in SIGMAS:
        for det, h in calibrate(calib_iid, sg, DETECTORS[:3]).items():
            hs[(sg, det)] = h
        hs[(sg, "cusum_regimecal")] = calibrate(calib_reg, sg, ("cusum_regimecal",))["cusum_regimecal"]
    arms = {"honesto_iid": (0.0, 0.0), "regime_a05": (0.0, 0.5),
            "regime_a10": (0.0, 1.0), "regime_a15": (0.0, 1.5),
            "q3_12_iid": (3/12, 0.0), "q3_12_regime_a10": (3/12, 1.0)}
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON, "delta_cusum": DELTAS,
           "h_calibrado_fa4pct": {f"sigma{sg:g}_{det}": round(hs[(sg, det)], 3)
                                  for sg in SIGMAS for det in DETECTORS},
           "bracos": {}}
    for arm, (q, a) in arms.items():
        seqs = gen(random.Random(303), q, a, TRIALS)
        entry = {}
        for sg in SIGMAS:
            sd2 = 4.0 + sg * sg
            fires = {n: [] for n in DETECTORS}
            uncond = {n: [] for n in DETECTORS}
            for bias, eps, cum in seqs:
                traj = scores([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
                for det in DETECTORS:
                    tau = fire(traj, det, hs[(sg, det)])
                    if tau:
                        fires[det].append(tau)
                    uncond[det].append(cum[tau - 1] if tau else cum[HORIZON])
            for det in DETECTORS:
                lst = fires[det]
                entry[f"sigma{sg:g}_{det}"] = {
                    "p_alarme_48j": round(len(lst) / TRIALS, 3),
                    "mediana_janela_alarme": (statistics.median(lst) if lst else None),
                    "excesso_inviavel_incondicional_48j": round(statistics.mean(uncond[det]) * EXCESS_INFEAS, 4),
                }
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j"] for k, v in entry.items()})
    res["nota"] = ("Bilateral: S- e S+ CUSUM espelhados delta0,94; dispara "
                   "S--kappa*S+>h, h calibrado iid FA~4%/48j. Regimecal: "
                   "CUSUM puro com h calibrado sob regime honesto a=1,0 "
                   "(amostra separada, semente 202). Regime: media +-a, "
                   "troca geometrica p=1/12/janela.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
