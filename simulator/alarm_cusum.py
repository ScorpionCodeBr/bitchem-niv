"""BitChem rodada 2026-12-15 07:43 -03: alarme sequencial CUSUM.

Proximo passo de 07:13: trocar a media movel (W fixo) por CUSUM, que
acumula evidencia na velocidade que o sigma permite. Observado =
vies + N(0,sigma), sigma=0/1/2/4 p.p.; bracos q=0, 3/12, 6/12
(manipulacao M=20, witness_intermittent.py); 48 janelas.

CUSUM unilateral para deslocamento de media 0 -> -delta, supondo
observado ~ N(mu, 4+sigma^2): incremento LLR = -(delta/sd2)*(obs +
delta/2), S = max(0, S+inc), dispara S>h. delta de desenho:
0,94 (media esperada de q3/12: E[min de 20 N(0,2)] ~= -3,74, vezes
1/4), 1,87 (q6/12) e 1,40 (meio, sem saber q). h calibrado em
20.000 sequencias honestas separadas para falso alarme ~4% em 48
janelas (quantil 96 do maximo de S); avaliacao em outras 20.000
sequencias pareadas por braco (mesmo vies/epsilon alimenta sigma e
detectores). Comparadores calibrados de 07:13: W6/z3 e W12/z2, mais
W12/z3 como media movel com falso alarme mais perto de 4%.
Dano: excesso de 1,7 p.p. de janela inviavel por janela manipulada
(06:13).
"""
import json, math, random, statistics
from pathlib import Path
from witness_intermittent import EXCESS_INFEAS, draw_bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_cusum_2026-12-15.json"
QS = {"honesto": 0.0, "q3_12": 3/12, "q6_12": 6/12}
SIGMAS = (0.0, 1.0, 2.0, 4.0)
DELTAS = {"cusum_d094": 0.94, "cusum_d140": 1.40, "cusum_d187": 1.87}
MAS = {"W6_z3": (6, 3.0), "W12_z2": (12, 2.0), "W12_z3": (12, 3.0)}
TRIALS, HORIZON = 20000, 48

def cusum_max_and_fire(obs, delta, sd2, h=None):
    s = mx = 0.0
    for t, o in enumerate(obs, 1):
        s = max(0.0, s - (delta / sd2) * (o + delta / 2))
        mx = max(mx, s)
        if h is not None and s > h:
            return mx, t
    return mx, None

def ma_fire(obs, W, thr):
    s = sum(obs[:W])
    if s / W < thr:
        return W
    for t in range(W, len(obs)):
        s += obs[t] - obs[t - W]
        if s / W < thr:
            return t + 1
    return None

def gen(rng, q, n):
    seqs = []
    for _ in range(n):
        draws = [draw_bias_fast(rng, q) for _ in range(HORIZON)]
        cum = [0]
        for _, man in draws:
            cum.append(cum[-1] + man)
        seqs.append(([b for b, _ in draws],
                     [rng.gauss(0, 1.0) for _ in range(HORIZON)], cum))
    return seqs

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    # Calibracao de h por (sigma, delta) em sequencias honestas proprias.
    calib = gen(random.Random(101), 0.0, TRIALS)
    hs = {}
    for sg in SIGMAS:
        sd2 = 4.0 + sg * sg
        for name, delta in DELTAS.items():
            maxs = sorted(cusum_max_and_fire(
                [b + sg * e for b, e in zip(bias, eps, strict=True)], delta, sd2)[0]
                for bias, eps, _ in calib)
            hs[(sg, name)] = maxs[int(0.96 * TRIALS)]
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON,
           "excesso_inviavel_por_janela_manip": EXCESS_INFEAS,
           "h_calibrado_fa4pct": {f"sigma{sg:g}_{n}": round(hs[(sg, n)], 3)
                                  for sg in SIGMAS for n in DELTAS},
           "bracos": {}}
    for arm, q in QS.items():
        seqs = gen(random.Random(202), q, TRIALS)
        entry = {}
        for sg in SIGMAS:
            sd2, sd = 4.0 + sg * sg, math.sqrt(4.0 + sg * sg)
            fires = {n: [] for n in list(DELTAS) + list(MAS)}
            uncond = {n: [] for n in list(DELTAS) + list(MAS)}
            for bias, eps, cum in seqs:
                obs = [b + sg * e for b, e in zip(bias, eps, strict=True)]
                for name, delta in DELTAS.items():
                    _, tau = cusum_max_and_fire(obs, delta, sd2, hs[(sg, name)])
                    if tau:
                        fires[name].append((tau, cum[tau - 1]))
                    uncond[name].append(cum[tau - 1] if tau else cum[HORIZON])
                for name, (W, zc) in MAS.items():
                    tau = ma_fire(obs, W, -zc * sd / math.sqrt(W))
                    if tau:
                        fires[name].append((tau, cum[tau - 1]))
                    uncond[name].append(cum[tau - 1] if tau else cum[HORIZON])
            for name, lst in fires.items():
                entry[f"sigma{sg:g}_{name}"] = {
                    "p_alarme_48j": round(len(lst) / TRIALS, 3),
                    "mediana_janela_alarme": (
                        statistics.median(t for t, _ in lst) if lst else None),
                    "manip_antes_alarme_media": (
                        round(statistics.mean(m for _, m in lst), 2) if lst else None),
                    "excesso_inviavel_antes_alarme": (
                        round(statistics.mean(m for _, m in lst) * EXCESS_INFEAS, 4)
                        if lst else None),
                    "excesso_inviavel_incondicional_48j": round(
                        statistics.mean(uncond[name]) * EXCESS_INFEAS, 4),
                }
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j"] for k, v in entry.items()})
    res["nota"] = ("CUSUM LLR com delta de desenho 0,94/1,40/1,87 p.p.; h "
                   "calibrado p/ falso alarme ~4%/48j em amostra separada. "
                   "Medias moveis calibradas pelo sigma (07:13).")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
