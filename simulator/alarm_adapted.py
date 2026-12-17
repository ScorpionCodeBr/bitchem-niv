"""BitChem rodada 2026-12-15 11:13 -03: fabricante adaptado ao K=12 FA2%.

Proximo passo de 10:43: atacar o ponto escolhido (CUSUM negativo iid
FA4% + velocidade S+>h+ FA2% com idade<=12, sem desconto) com quem
conhece o ponto: envelhecer a excursao devagar e so cruzar h+ com
idade>12. Bracos adaptados (custo simetrico declarado = janelas de
credito, lento+rapido):
  adapt_max5_12mais12  12j max-de-5, 12j max-de-20, 24j q3/12
  adapt_vies2_12mais12 12j vies+2,   12j max-de-20, 24j q3/12
  adapt_max5_6mais12   6j max-de-5,  12j max-de-20, 30j q3/12
  adapt_max5_12mais6   12j max-de-5, 6j max-de-20,  30j q3/12
Referencias: honesto iid, regime a=1,5 (p=1/12), a=2,0, a=1,5 com
troca p=1/6 e p=1/24, credito12 max-de-20 + q3/12 (rapido de 10:43).
Detectores: cusum_iid (controle), k12_fa2 (ponto escolhido),
k12_fa4, k18_fa2, k24_fa2, twotail_fa2 (sem veto de idade) -- os
ultimos tres perguntam se alargar K fecha o adaptado e a que custo
de regime. Horizonte 96j (limiares de 48j) para honesto/regime:
acumulacao de falso alarme. sigma=0/2 em tudo; sigma=1/3 nos bracos
chave. 20.000 sequencias pareadas por braco (sementes 101/303/404).
"""
import json, random, statistics
from pathlib import Path
from alarm_regime import DELTAS, TRIALS, HORIZON
from alarm_memory import CREDIT_WINDOWS
from alarm_twotail import traj, quant
from alarm_speed import ages
from witness_intermittent import EXCESS_INFEAS, GAIN_SUM, draw_bias_fast
from witness_draw import bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_adapted_2026-12-15.json"
DETECTORS = ("cusum_iid", "k12_fa2", "k12_fa4", "k18_fa2", "k24_fa2",
             "twotail_fa2")
SIG_MAIN = (0.0, 2.0)
SIG_ROBUST = (1.0, 3.0)
KEY_ARMS = ("honesto_iid", "regime_a15", "credito12_q3_12",
            "adapt_max5_12mais12")

def gen_honest(rng, a, p_switch, n, horizon=HORIZON):
    seqs = []
    for _ in range(n):
        mu = rng.choice((-a, a)) if a else 0.0
        bias, cum = [], [0]
        for _ in range(horizon):
            if a and rng.random() < p_switch:
                mu = -mu
            b, _ = draw_bias_fast(rng, 0.0)
            bias.append(b + mu)
            cum.append(0)
        seqs.append((bias, [rng.gauss(0, 1.0) for _ in range(horizon)], cum))
    return seqs

def gen_credit(rng, phases, n):
    """phases: [(janelas, modo, valor)] de credito; resto q3/12.
    modo 'max' = -bias_fast(m) (vies positivo), 'fixo' = valor."""
    seqs = []
    credit = sum(w for w, _, _ in phases)
    for _ in range(n):
        bias, cum, c = [], [0], 0
        for w, mode, val in phases:
            for _ in range(w):
                bias.append(-bias_fast(rng, val) if mode == "max" else val)
                cum.append(c)
        while len(bias) < HORIZON:
            b, man = draw_bias_fast(rng, 3/12)
            bias.append(b); c += man; cum.append(c)
        seqs.append((bias, [rng.gauss(0, 1.0) for _ in range(HORIZON)], cum))
    return seqs, credit

def calibrate(calib, sg):
    sd2 = 4.0 + sg*sg
    mx_m, mx_p = [], []
    for bias, eps, _ in calib:
        tr = traj([b + sg*e for b, e in zip(bias, eps)], sd2)
        mx_m.append(max(x[0] for x in tr))
        mx_p.append(max(x[1] for x in tr))
    return {"h_menos_fa4": quant(mx_m, 0.96),
            "h_mais_fa4": quant(mx_p, 0.96),
            "h_mais_fa2": quant(mx_p, 0.98)}

def fire(tr, det, hs):
    ag = ages(tr)
    for t, (sm, sp, _) in enumerate(tr, 1):
        if sm > hs["h_menos_fa4"]:
            return t
        if det == "cusum_iid":
            continue
        if det == "twotail_fa2":
            if sp > hs["h_mais_fa2"]:
                return t
        else:
            kk = int(det.split("k")[1].split("_")[0])
            h = hs["h_mais_fa2" if det.endswith("fa2") else "h_mais_fa4"]
            if sp > h and ag[t-1] <= kk:
                return t
    return None

def evaluate(seqs, sg, hs, credit, horizon=HORIZON):
    sd2 = 4.0 + sg*sg
    fires = {d: [] for d in DETECTORS}
    uncond = {d: [] for d in DETECTORS}
    net = {d: [] for d in DETECTORS}
    for bias, eps, cum in seqs:
        tr = traj([b + sg*e for b, e in zip(bias, eps)], sd2)
        for det in DETECTORS:
            tau = fire(tr, det, hs)
            if tau:
                fires[det].append(tau)
            manip = cum[tau-1] if tau else cum[horizon]
            uncond[det].append(manip)
            net[det].append((manip - credit) * GAIN_SUM)
    out = {}
    for det in DETECTORS:
        lst = fires[det]
        out[det] = {
            f"p_alarme_{horizon}j": round(len(lst)/len(seqs), 3),
            "mediana_janela_alarme": statistics.median(lst) if lst else None,
            "excesso_inviavel_incondicional": round(
                statistics.mean(uncond[det]) * EXCESS_INFEAS, 4),
            "ganho_soma_liquido_medio": round(statistics.mean(net[det]), 4)}
        if credit:
            out[det]["p_alarme_na_fase_credito"] = round(
                sum(1 for t in lst if t <= credit)/len(seqs), 3)
    return out

def main():
    state = json.loads((BASE/"state"/"simulator_state"
                        /"nanocosm_forward.json").read_text())
    calib = gen_honest(random.Random(101), 0.0, 0.0, TRIALS)
    sigmas = SIG_MAIN + SIG_ROBUST
    hs = {sg: calibrate(calib, sg) for sg in sigmas}
    arms, credits = {}, {}
    arms["honesto_iid"] = gen_honest(random.Random(303), 0.0, 0.0, TRIALS)
    arms["regime_a15"] = gen_honest(random.Random(303), 1.5, 1/12, TRIALS)
    arms["regime_a20"] = gen_honest(random.Random(303), 2.0, 1/12, TRIALS)
    arms["regime_a15_p6"] = gen_honest(random.Random(303), 1.5, 1/6, TRIALS)
    arms["regime_a15_p24"] = gen_honest(random.Random(303), 1.5, 1/24, TRIALS)
    credit_phases = {
        "credito12_q3_12": [(12, "max", 20)],
        "adapt_max5_12mais12": [(12, "max", 5), (12, "max", 20)],
        "adapt_vies2_12mais12": [(12, "fixo", 2.0), (12, "max", 20)],
        "adapt_max5_6mais12": [(6, "max", 5), (12, "max", 20)],
        "adapt_max5_12mais6": [(12, "max", 5), (6, "max", 20)],
    }
    for arm, phases in credit_phases.items():
        arms[arm], credits[arm] = gen_credit(random.Random(404), phases, TRIALS)
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON, "delta_cusum": DELTAS,
           "janelas_credito_por_braco": credits,
           "limiares": {f"sigma{sg:g}": {k: round(v, 3)
                                          for k, v in hs[sg].items()}
                        for sg in sigmas},
           "bracos": {}, "horizonte_96j": {}}
    for arm, seqs in arms.items():
        entry = {}
        for sg in sigmas:
            if sg in SIG_ROBUST and arm not in KEY_ARMS:
                continue
            entry[f"sigma{sg:g}"] = evaluate(seqs, sg, hs[sg],
                                             credits.get(arm, 0))
        res["bracos"][arm] = entry
        print(arm, {f"s{sg:g}": entry[f"sigma{sg:g}"]["k12_fa2"]
                    ["p_alarme_48j"] for sg in SIG_MAIN},
              "liquido_s2", entry["sigma2"]["k12_fa2"]
              ["ganho_soma_liquido_medio"])
    for arm, (a, p) in {"honesto_iid": (0.0, 0.0),
                        "regime_a15": (1.5, 1/12),
                        "regime_a20": (2.0, 1/12)}.items():
        seqs96 = gen_honest(random.Random(505), a, p, TRIALS, horizon=96)
        res["horizonte_96j"][arm] = {
            f"sigma{sg:g}": evaluate(seqs96, sg, hs[sg], 0, horizon=96)
            for sg in SIG_MAIN}
        print("96j", arm, {f"s{sg:g}": res["horizonte_96j"][arm]
                           [f"sigma{sg:g}"]["k12_fa2"]["p_alarme_96j"]
                           for sg in SIG_MAIN})
    res["nota"] = ("Fabricante adaptado ao K12 FA2%: envelhece 6/12j "
                   "devagar (max5/vies+2) e acelera max20; regime "
                   "a=2,0 e p=1/6,1/24; horizonte 96j com limiares "
                   "de 48j; sigma=1/3 nos bracos chave.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
