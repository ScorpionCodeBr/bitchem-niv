"""BitChem rodada 2026-12-15 07:13 -03: alarme com vies ex post ruidoso/atrasado.

Proximo passo de 06:43: a comparacao ex post que alimenta o alarme
W6/z3 (e o aviso W12/z2) pode ser ela mesma ruidosa ou atrasada.
Observado_t = vies_t + N(0, sigma), sigma = 0/1/2/4 p.p., disponivel
com atraso d = 0/1/3/6 janelas. Bracos q = 0 (honesto), 3/12, 6/12
(manipulacao M=20 de witness_intermittent.py). Horizonte real: 48
janelas; alarme so pode disparar ate a janela real 48, usando o que
ja chegou (janela observada ate 48-d).

Dois limiares:
- ingenuo: z calculado como se sigma=0 (desvio 2 p.p.), o desenho de
  06:43 aplicado sem corrigir -- mede o falso alarme que o ruido cria;
- calibrado: z com desvio sqrt(4+sigma^2), o desenho corrigido --
  mede quanta deteccao o ruido custa mesmo fazendo tudo certo.

O atraso nao muda a estatistica, so desloca o disparo real em +d e
trunca o horizonte observavel em 48-d; derivado analiticamente do
primeiro disparo observado tau (disparo real = tau+d). Dano = janelas
manipuladas antes do disparo real x excesso de inviavel por janela
manipulada medido em 06:13 (1,7 p.p.). Mesmo epsilon padrao alimenta
todos os sigma (pareado). Camada de guarda nao repetida: aqui so o
alarme, que era o elo fraco declarado.
"""
import json, math, random, statistics
from pathlib import Path
from witness_intermittent import EXCESS_INFEAS, draw_bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_noisy_2026-12-15.json"
QS = {"honesto": 0.0, "q3_12": 3/12, "q6_12": 6/12}
SIGMAS = (0.0, 1.0, 2.0, 4.0)
DELAYS = (0, 1, 3, 6)
CFGS = {"W6_z3": (6, 3.0), "W12_z2": (12, 2.0)}
TRIALS, HORIZON = 12000, 48

def first_fire(obs, W, thr):
    """Primeira janela observada tau>=W cuja media movel < thr."""
    s = sum(obs[:W])
    if s / W < thr:
        return W
    for t in range(W, len(obs)):
        s += obs[t] - obs[t - W]
        if s / W < thr:
            return t + 1
    return None

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON, "excesso_inviavel_por_janela_manip": EXCESS_INFEAS,
           "bracos": {}}
    for arm, q in QS.items():
        rng = random.Random(41)
        # fires[sigma][cfg][modo] = lista de (tau, cum_manip) por tentativa
        fires = {sg: {c: {m: [] for m in ("ingenuo", "calibrado")} for c in CFGS}
                 for sg in SIGMAS}
        for _ in range(TRIALS):
            draws = [draw_bias_fast(rng, q) for _ in range(HORIZON)]
            biases = [b for b, _ in draws]
            cum_manip = [0]
            for _, man in draws:
                cum_manip.append(cum_manip[-1] + man)
            eps = [rng.gauss(0, 1.0) for _ in range(HORIZON)]
            for sg in SIGMAS:
                obs = [b + sg * e for b, e in zip(biases, eps, strict=True)]
                for cfg, (W, zc) in CFGS.items():
                    for modo, sd in (("ingenuo", 2.0),
                                     ("calibrado", math.sqrt(4.0 + sg * sg))):
                        tau = first_fire(obs, W, -zc * sd / math.sqrt(W))
                        fires[sg][cfg][modo].append(
                            (tau, cum_manip) if tau else (None, cum_manip))
        entry = {}
        for sg in SIGMAS:
            for cfg in CFGS:
                for modo in ("ingenuo", "calibrado"):
                    if sg == 0.0 and modo == "calibrado":
                        continue  # identico ao ingenuo
                    lst = fires[sg][cfg][modo]
                    for d in DELAYS:
                        fired = [(tau + d, cm[tau + d - 1]) for tau, cm in lst
                                 if tau is not None and tau + d <= HORIZON]
                        key = f"sigma{sg:g}_{cfg}_{modo}_atraso{d}"
                        entry[key] = {
                            "p_alarme_48j_reais": round(len(fired) / TRIALS, 3),
                            "mediana_janela_real_alarme": (
                                statistics.median(t for t, _ in fired) if fired else None),
                            "manip_antes_alarme_media": (
                                round(statistics.mean(m for _, m in fired), 2) if fired else None),
                            "excesso_inviavel_antes_alarme": (
                                round(statistics.mean(m for _, m in fired) * EXCESS_INFEAS, 4)
                                if fired else None),
                        }
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j_reais"] for k, v in entry.items()
                    if k.endswith("_atraso0")})
    res["nota"] = ("Observado = vies + N(0,sigma) p.p., atraso d janelas; "
                   "ingenuo mantem limiar de 06:43, calibrado corrige o desvio. "
                   "Dano usa excesso de 1,7 p.p./janela manipulada (06:13).")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
