"""BitChem rodada 2026-12-15 08:13 -03: CUSUM sob vies honesto com regime.

Proximo passo de 07:43: o CUSUM supoe vies honesto N(0,2) iid. Se o
operador honesto tem regime (media deriva em blocos), a memoria longa
acumula deriva honesta como manipulacao. Bracos honestos: iid (controle)
e regime +-a p.p. com troca geometrica p=1/12 por janela (bloco medio
12), a=0,5/1,0/1,5; mais q3/12 com regime a=1 (deteccao sob regime).
sigma=0/2 p.p.; 48 janelas; 20.000 sequencias pareadas por braco.

Detectores, todos calibrados sob iid honesto para falso alarme ~4%/48j
(h = quantil 96 do maximo, amostra de calibracao separada): CUSUM
delta0,94 (07:43), CUSUM com esquecimento S=max(0, lam*S+inc),
lam=0,95/0,90, CUSUM com reinicio de S a cada 12 janelas, e W6/z3
(media movel de 07:13, limiar pelo sigma).
"""
import json, math, random, statistics
from pathlib import Path
from witness_intermittent import EXCESS_INFEAS, draw_bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_regime_2026-12-15.json"
SIGMAS = (0.0, 2.0)
DELTAS = 0.94
DETECTORS = ("cusum", "cusum_lam095", "cusum_lam090", "cusum_restart12", "W6_z3")
TRIALS, HORIZON = 20000, 48

def cusum_fire(obs, sd2, h, lam=1.0, restart=None):
    s = 0.0
    for t, o in enumerate(obs, 1):
        if restart and t > 1 and (t - 1) % restart == 0:
            s = 0.0
        s = max(0.0, lam * s - (DELTAS / sd2) * (o + DELTAS / 2))
        if h is not None and s > h:
            return t
        if h is None:
            pass
    return None

def cusum_max(obs, sd2, lam=1.0, restart=None):
    s = mx = 0.0
    for t, o in enumerate(obs, 1):
        if restart and t > 1 and (t - 1) % restart == 0:
            s = 0.0
        s = max(0.0, lam * s - (DELTAS / sd2) * (o + DELTAS / 2))
        mx = max(mx, s)
    return mx

def ma_fire(obs, W, thr):
    s = sum(obs[:W])
    if s / W < thr:
        return W
    for t in range(W, len(obs)):
        s += obs[t] - obs[t - W]
        if s / W < thr:
            return t + 1
    return None

def gen(rng, q, regime_a, n):
    """(vies+regime, eps, cum_manip) por sequencia; regime troca p=1/12."""
    seqs = []
    for _ in range(n):
        mu = rng.choice((-regime_a, regime_a)) if regime_a else 0.0
        bias, cum, c = [], [0], 0
        for _ in range(HORIZON):
            if regime_a and rng.random() < 1/12:
                mu = -mu
            b, man = draw_bias_fast(rng, q)
            bias.append(b + mu)
            c += man
            cum.append(c)
        seqs.append((bias, [rng.gauss(0, 1.0) for _ in range(HORIZON)], cum))
    return seqs

def fire(det, obs, sd2, hs):
    if det == "cusum":
        return cusum_fire(obs, sd2, hs[det])
    if det == "cusum_lam095":
        return cusum_fire(obs, sd2, hs[det], lam=0.95)
    if det == "cusum_lam090":
        return cusum_fire(obs, sd2, hs[det], lam=0.90)
    if det == "cusum_restart12":
        return cusum_fire(obs, sd2, hs[det], restart=12)
    return ma_fire(obs, 6, -3.0 * math.sqrt(sd2) / math.sqrt(6))

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    calib = gen(random.Random(101), 0.0, 0.0, TRIALS)
    hs = {}
    for sg in SIGMAS:
        sd2 = 4.0 + sg * sg
        variants = {"cusum": {}, "cusum_lam095": {"lam": 0.95},
                    "cusum_lam090": {"lam": 0.90},
                    "cusum_restart12": {"restart": 12}}
        for name, kw in variants.items():
            maxs = sorted(cusum_max([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2, **kw)
                          for bias, eps, _ in calib)
            hs[(sg, name)] = maxs[int(0.96 * TRIALS)]
    arms = {"honesto_iid": (0.0, 0.0), "regime_a05": (0.0, 0.5),
            "regime_a10": (0.0, 1.0), "regime_a15": (0.0, 1.5),
            "q3_12_regime_a10": (3/12, 1.0), "q3_12_iid": (3/12, 0.0)}
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON, "delta_cusum": DELTAS,
           "h_calibrado_iid_fa4pct": {f"sigma{sg:g}_{n}": round(hs[(sg, n)], 3)
                                      for sg in SIGMAS for n in hs if n[0] == sg for n in [n[1]]},
           "bracos": {}}
    for arm, (q, a) in arms.items():
        seqs = gen(random.Random(303), q, a, TRIALS)
        entry = {}
        for sg in SIGMAS:
            sd2 = 4.0 + sg * sg
            hmap = {n: hs[(sg, n)] for n in DETECTORS if n != "W6_z3"}
            fires = {n: [] for n in DETECTORS}
            uncond = {n: [] for n in DETECTORS}
            for bias, eps, cum in seqs:
                obs = [b + sg * e for b, e in zip(bias, eps, strict=True)]
                for det in DETECTORS:
                    tau = fire(det, obs, sd2, hmap)
                    if tau:
                        fires[det].append((tau, cum[tau - 1]))
                    uncond[det].append(cum[tau - 1] if tau else cum[HORIZON])
            for det, lst in fires.items():
                entry[f"sigma{sg:g}_{det}"] = {
                    "p_alarme_48j": round(len(lst) / TRIALS, 3),
                    "mediana_janela_alarme": (statistics.median(t for t, _ in lst) if lst else None),
                    "excesso_inviavel_incondicional_48j": round(statistics.mean(uncond[det]) * EXCESS_INFEAS, 4),
                }
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j"] for k, v in entry.items()})
    res["nota"] = ("Regime honesto: media +-a p.p., troca geometrica p=1/12/janela. "
                   "Detectores calibrados sob iid (FA~4%/48j); esquecimento e "
                   "reinicio recalibrados sob iid antes do teste de regime.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
