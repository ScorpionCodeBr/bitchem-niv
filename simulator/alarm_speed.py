"""BitChem rodada 2026-12-15 10:13 -03: discriminador de velocidade de S+.

Marco em curso (proximo passo de 09:43): duas caudas com h+ sob prior
de regime a=1,0 pegam a fabricacao de credito, mas se o regime honesto
real for a>=1,5 nenhuma calibracao de h+ separa honesto forte de
fabricante por NIVEL de S+ -- a distincao restante e temporal:
fabricante cruza rapido (mediana 6-11 janelas), regime honesto devagar.
Detectores (todos com a cauda negativa S- > h- iid FA4%, salvo onde dito):
  cusum_iid        controle (so S-)
  twotail_reg10    referencia de 09:43: S+ > h+ calibrado sob regime
                   a=1,0, FA4% na cauda positiva
  speed_k6/k9/k12  S+ > h+ iid FA4% E idade da excursao atual de S+
                   (janelas desde o ultimo zero de S+) <= K
  slope6           S+_t - S+_{t-6} > teto calibrado iid FA4% (cauda
                   positiva; S+_0=0) -- inclinacao em vez de idade
  memcap_reg10     combinado pedido em 09:43: memoria com teto
                   (rho=0,98, kappa=1,0, P+ <= h-/2, h iid FA4%) OU
                   S+ > h+ reg10 -- o desconto de credito volta a ser
                   seguro quando fabricar dispara?
Bracos: honesto iid, regime a=0,5/1,0/1,5, q3/12 iid, credito12
max-de-20 + q3/12 (adversarial de 09:13/09:43) e o fabricante LENTO
tentando ficar sob o discriminador: credito12 com max-de-5, max-de-10
ou vies positivo fixo +1/+2 p.p., depois q3/12; custo simetrico
declarado (12 janelas de credito custam 12 ganhos de manipulacao).
sigma=0/2 p.p.; 48 janelas; 20.000 sequencias pareadas por braco
(sementes 101 calibracao iid, 202 calibracao regime a=1,0, 303 bracos,
404 adversarial/lentos -- mesmas de 08:13-09:43; nos lentos o mesmo
uniforme alimenta o max-de-m, pareamento declarado).
"""
import json, random, statistics
from pathlib import Path
from alarm_regime import gen, DELTAS, SIGMAS, TRIALS, HORIZON
from alarm_memory import gen_adversarial, CREDIT_WINDOWS
from alarm_twotail import traj, quant
from witness_intermittent import EXCESS_INFEAS, GAIN_SUM, draw_bias_fast
from witness_draw import bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_speed_2026-12-15.json"
DETECTORS = ("cusum_iid", "twotail_reg10", "speed_k6", "speed_k9",
             "speed_k12", "slope6", "memcap_reg10")
SLOW = {"credito_lento_max5": ("max", 5), "credito_lento_max10": ("max", 10),
        "credito_lento_vies1": ("fixo", 1.0), "credito_lento_vies2": ("fixo", 2.0)}

def gen_slow(rng, mode, val, n):
    """12 janelas de credito lento (max-de-m ou vies fixo) + 36 q3/12."""
    seqs = []
    for _ in range(n):
        bias, cum, c = [], [0], 0
        for t in range(HORIZON):
            if t < CREDIT_WINDOWS:
                bias.append(-bias_fast(rng, val) if mode == "max" else val)
                cum.append(c)
            else:
                b, man = draw_bias_fast(rng, 3/12)
                bias.append(b)
                c += man
                cum.append(c)
        seqs.append((bias, [rng.gauss(0, 1.0) for _ in range(HORIZON)], cum))
    return seqs

def ages(tr):
    """Idade da excursao atual de S+ por janela (0 se S+==0)."""
    out, age = [], 0
    for _, sp, _ in tr:
        age = age + 1 if sp > 0 else 0
        out.append(age)
    return out

def calibrate(calib_iid, calib_reg10, sg):
    sd2 = 4.0 + sg * sg
    mx_m, mx_p, mx_slope = [], [], []
    for bias, eps, _ in calib_iid:
        tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
        mx_m.append(max(x[0] for x in tr))
        mx_p.append(max(x[1] for x in tr))
        sp = [0.0] + [x[1] for x in tr]
        mx_slope.append(max(sp[t] - sp[max(0, t - 6)] for t in range(1, len(sp))))
    hs = {"h_menos_fa4": quant(mx_m, 0.96), "h_mais_iid_fa4": quant(mx_p, 0.96),
          "teto_inclinacao6_fa4": quant(mx_slope, 0.96)}
    vals = []
    for bias, eps, _ in calib_reg10:
        tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
        vals.append(max(x[1] for x in tr))
    hs["h_mais_reg10_fa4"] = quant(vals, 0.96)
    cap = hs["h_menos_fa4"] / 2
    vals = []
    for bias, eps, _ in calib_iid:
        tr = traj([b + sg * e for b, e in zip(bias, eps, strict=True)], sd2)
        vals.append(max(sm - min(p, cap) for sm, _, p in tr))
    hs["h_mem_cap"] = quant(vals, 0.96)
    hs["teto_credito"] = cap
    return hs

def fire(tr, det, hs):
    ag = ages(tr)
    sp_hist = [0.0] + [x[1] for x in tr]
    for t, (sm, sp, p) in enumerate(tr, 1):
        if det == "cusum_iid" and sm > hs["h_menos_fa4"]:
            return t
        if det == "twotail_reg10" and (sm > hs["h_menos_fa4"]
                                       or sp > hs["h_mais_reg10_fa4"]):
            return t
        if det.startswith("speed_k"):
            k = int(det.split("k")[1])
            if sm > hs["h_menos_fa4"] or (sp > hs["h_mais_iid_fa4"] and ag[t - 1] <= k):
                return t
        if det == "slope6" and (sm > hs["h_menos_fa4"]
                                or sp - sp_hist[max(0, t - 6)] > hs["teto_inclinacao6_fa4"]):
            return t
        if det == "memcap_reg10" and (sm - min(p, hs["teto_credito"]) > hs["h_mem_cap"]
                                      or sp > hs["h_mais_reg10_fa4"]):
            return t
    return None

def main():
    state = json.loads((BASE/"state"/"simulator_state"/"nanocosm_forward.json").read_text())
    calib_iid = gen(random.Random(101), 0.0, 0.0, TRIALS)
    calib_r10 = gen(random.Random(202), 0.0, 1.0, TRIALS)
    hs = {sg: calibrate(calib_iid, calib_r10, sg) for sg in SIGMAS}
    arms = {"honesto_iid": (0.0, 0.0), "regime_a05": (0.0, 0.5),
            "regime_a10": (0.0, 1.0), "regime_a15": (0.0, 1.5),
            "q3_12_iid": (3/12, 0.0)}
    seqs_by_arm = {arm: gen(random.Random(303), q, a, TRIALS)
                   for arm, (q, a) in arms.items()}
    seqs_by_arm["credito12_q3_12"] = gen_adversarial(random.Random(404), TRIALS)
    for arm, (mode, val) in SLOW.items():
        seqs_by_arm[arm] = gen_slow(random.Random(404), mode, val, TRIALS)
    credit_arms = {"credito12_q3_12"} | set(SLOW)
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
                    credit = CREDIT_WINDOWS if arm in credit_arms else 0
                    net[det].append((manip - credit) * GAIN_SUM)
            for det in DETECTORS:
                lst = fires[det]
                e = {"p_alarme_48j": round(len(lst) / TRIALS, 3),
                     "mediana_janela_alarme": (statistics.median(lst) if lst else None),
                     "excesso_inviavel_incondicional_48j": round(statistics.mean(uncond[det]) * EXCESS_INFEAS, 4),
                     "ganho_soma_liquido_medio": round(statistics.mean(net[det]), 4)}
                if arm in credit_arms:
                    e["p_alarme_na_fase_credito_12j"] = round(
                        sum(1 for t in lst if t <= CREDIT_WINDOWS) / TRIALS, 3)
                entry[f"sigma{sg:g}_{det}"] = e
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j"] for k, v in entry.items() if k.startswith("sigma2")})
    res["nota"] = ("Velocidade: S+>h+ iid FA4% com idade da excursao <=K "
                   "(K=6/9/12); slope6: S+_t-S+_{t-6}>teto iid FA4%; "
                   "memcap_reg10: memoria com teto P+<=h-/2 OU S+>h+ reg10. "
                   "Fabricante lento: 12j max-de-5/10 ou vies fixo +1/+2 "
                   "p.p. + 36j q3/12, custo simetrico.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
