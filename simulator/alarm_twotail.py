"""BitChem rodada 2026-12-15 09:43 -03: alarme bilateral de duas caudas.

Marco em curso (proximo passo de 09:13): vies positivo extremo
(maximo de 20, media ~+3,7 p.p.) e ele mesmo evidencia de
manipulacao -- nenhum honesto o produz, e o regime honesto a<=1,5
constroi S+ devagar. Em vez de descontar credito (memoria, 09:13),
disparar tambem na cauda positiva:
  twotail_iid:    S- > h- OU S+ > h+, h-/h+ calibrados iid, cada
                  cauda FA ~4%/48j (combinado ~8%: custo declarado)
  twotail_split:  cada cauda FA ~2%/48j iid (combinado ~4%)
  twotail_reg10 / reg15: h- iid FA4%, h+ calibrado sob regime
                  honesto a=1,0/1,5 FA4% na cauda positiva
  mem_cap:        memoria de 09:13 (rho=0,98, kappa=1,0) com teto
                  P+ <= h_cusum/2, h recalibrado iid FA4% -- fecha a
                  pergunta do credito bancavel com teto.
Controle: cusum_iid. Bracos: honesto iid, regime a=0,5/1,0/1,5,
q3/12 iid, credito12+q3/12 (adversarial de 09:13, custo simetrico).
sigma=0/2 p.p.; 48 janelas; 20.000 sequencias pareadas por braco
(sementes 101 calibracao iid, 202/707 calibracao regime, 303 bracos,
404 adversarial -- mesmas de 08:13/08:43/09:13).
"""
import json, random, statistics
from pathlib import Path
from alarm_regime import gen, DELTAS, SIGMAS, TRIALS, HORIZON
from alarm_memory import gen_adversarial, CREDIT_WINDOWS
from witness_intermittent import EXCESS_INFEAS, GAIN_SUM

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_twotail_2026-12-15.json"
DETECTORS = ("cusum_iid", "twotail_iid", "twotail_split",
             "twotail_reg10", "twotail_reg15", "mem_cap")

def traj(obs, sd2):
    """[(S-, S+, P+ rho=0,98)] por janela."""
    sm = sp = p = 0.0
    k, half = DELTAS / sd2, DELTAS / 2
    out = []
    for o in obs:
        sm = max(0.0, sm - k * (o + half))
        sp = max(0.0, sp + k * (o - half))
        p = max(sp, 0.98 * p)
        out.append((sm, sp, p))
    return out

def quant(vals, q):
    return sorted(vals)[int(q * len(vals))]

def calibrate(calib_iid, calib_reg10, calib_reg15, sg):
    sd2 = 4.0 + sg * sg
    mx_m, mx_p = [], []
    for bias, eps, _ in calib_iid:
        tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
        mx_m.append(max(x[0] for x in tr))
        mx_p.append(max(x[1] for x in tr))
    hs = {"h_menos_fa4": quant(mx_m, 0.96), "h_menos_fa2": quant(mx_m, 0.98),
          "h_mais_iid_fa4": quant(mx_p, 0.96), "h_mais_iid_fa2": quant(mx_p, 0.98)}
    for name, calib in (("h_mais_reg10_fa4", calib_reg10),
                        ("h_mais_reg15_fa4", calib_reg15)):
        vals = []
        for bias, eps, _ in calib:
            tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
            vals.append(max(x[1] for x in tr))
        hs[name] = quant(vals, 0.96)
    cap = hs["h_menos_fa4"] / 2
    vals = []
    for bias, eps, _ in calib_iid:
        tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
        vals.append(max(sm - min(p, cap) for sm, _, p in tr))
    hs["h_mem_cap"] = quant(vals, 0.96)
    hs["teto_credito"] = cap
    return hs

def fire(tr, det, hs):
    for t, (sm, sp, p) in enumerate(tr, 1):
        if det == "cusum_iid" and sm > hs["h_menos_fa4"]:
            return t
        if det == "twotail_iid" and (sm > hs["h_menos_fa4"] or sp > hs["h_mais_iid_fa4"]):
            return t
        if det == "twotail_split" and (sm > hs["h_menos_fa2"] or sp > hs["h_mais_iid_fa2"]):
            return t
        if det == "twotail_reg10" and (sm > hs["h_menos_fa4"] or sp > hs["h_mais_reg10_fa4"]):
            return t
        if det == "twotail_reg15" and (sm > hs["h_menos_fa4"] or sp > hs["h_mais_reg15_fa4"]):
            return t
        if det == "mem_cap" and sm - min(p, hs["teto_credito"]) > hs["h_mem_cap"]:
            return t
    return None

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    calib_iid = gen(random.Random(101), 0.0, 0.0, TRIALS)
    calib_r10 = gen(random.Random(202), 0.0, 1.0, TRIALS)
    calib_r15 = gen(random.Random(707), 0.0, 1.5, TRIALS)
    hs = {sg: calibrate(calib_iid, calib_r10, calib_r15, sg) for sg in SIGMAS}
    arms = {"honesto_iid": (0.0, 0.0), "regime_a05": (0.0, 0.5),
            "regime_a10": (0.0, 1.0), "regime_a15": (0.0, 1.5),
            "q3_12_iid": (3/12, 0.0)}
    seqs_by_arm = {arm: gen(random.Random(303), q, a, TRIALS)
                   for arm, (q, a) in arms.items()}
    seqs_by_arm["credito12_q3_12"] = gen_adversarial(random.Random(404), TRIALS)
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON, "delta_cusum": DELTAS,
           "limiares": {f"sigma{sg:g}": {k: round(v, 3) for k, v in hs[sg].items()}
                        for sg in SIGMAS},
           "bracos": {}}
    for arm, seqs in seqs_by_arm.items():
        entry = {}
        for sg in SIGMAS:
            sd2 = 4.0 + sg * sg
            fires = {d: [] for d in DETECTORS}
            uncond = {d: [] for d in DETECTORS}
            net = {d: [] for d in DETECTORS}
            for bias, eps, cum in seqs:
                tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
                for det in DETECTORS:
                    tau = fire(tr, det, hs[sg])
                    if tau:
                        fires[det].append(tau)
                    manip = cum[tau - 1] if tau else cum[HORIZON]
                    uncond[det].append(manip)
                    credit = CREDIT_WINDOWS if arm == "credito12_q3_12" else 0
                    net[det].append((manip - credit) * GAIN_SUM)
            for det in DETECTORS:
                lst = fires[det]
                e = {"p_alarme_48j": round(len(lst) / TRIALS, 3),
                     "mediana_janela_alarme": (statistics.median(lst) if lst else None),
                     "excesso_inviavel_incondicional_48j": round(statistics.mean(uncond[det]) * EXCESS_INFEAS, 4),
                     "ganho_soma_liquido_medio": round(statistics.mean(net[det]), 4)}
                if arm == "credito12_q3_12":
                    e["p_alarme_na_fase_credito_12j"] = round(
                        sum(1 for t in lst if t <= CREDIT_WINDOWS) / TRIALS, 3)
                entry[f"sigma{sg:g}_{det}"] = e
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j"] for k, v in entry.items() if k.startswith("sigma2")})
    res["nota"] = ("Duas caudas: S->h- OU S+>h+; iid cada cauda FA4% "
                   "(combinado ~8%) ou FA2%+FA2% (split, ~4%); h+ sob "
                   "regime a=1,0/1,5 FA4%. mem_cap: rho=0,98 kappa=1,0 "
                   "P+<=h_cusum/2, h iid FA4%. Adversarial 12j credito "
                   "max-de-20 + 36j q3/12, custo simetrico.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
