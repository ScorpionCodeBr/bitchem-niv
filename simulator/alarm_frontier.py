"""BitChem rodada 2026-12-15 10:43 -03: fronteira K da velocidade.

Marco em curso (proximo passo de 10:13): fechar a fronteira do
discriminador de velocidade de S+ e testar se algum desconto de
memoria sobrevive combinado com velocidade.
Detectores (cauda negativa S- > h- iid FA4% em todos):
  cusum_iid        controle
  speed_k9         referencia de 10:13 (S+>h+ iid FA4%, idade<=9)
  speed_k10/k11/k12  fronteira fina
  speed_k12_fa2    K=12 com h+ iid FA2% (restaurar o iid)
  cont_s005/s010/s020  continuo: S+ - s*idade > teto calibrado iid
                   FA4% (equivale a h+(idade)=teto+s*idade)
  memcap_speed_k9  memoria com teto (P+<=h-/2) OU velocidade K=9
Bracos: honesto iid, regime a=1,0/1,5, q3/12 iid, credito12
max-de-20 + q3/12, lento max-de-5, lento vies+1/+2, e fabricante
COM PAUSA: fabrica 6 janelas (max-de-20), pausa com vies honesto
ate S+ (calculado sobre o vies, sigma=0) zerar (max 12 janelas),
fabrica mais 6, depois q3/12 ate 48 -- a idade reseta, mas a pausa
consome horizonte; custo simetrico de 12 janelas de credito.
sigma=0/2 p.p.; 48 janelas; 20.000 sequencias pareadas por braco
(sementes 101/303/404, mesmas de 08:13-10:13).
"""
import json, random, statistics
from pathlib import Path
from alarm_regime import gen, DELTAS, SIGMAS, TRIALS, HORIZON
from alarm_memory import gen_adversarial, CREDIT_WINDOWS
from alarm_twotail import traj, quant
from alarm_speed import gen_slow, ages, SLOW
from witness_intermittent import EXCESS_INFEAS, GAIN_SUM, draw_bias_fast
from witness_draw import bias_fast

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_frontier_2026-12-15.json"
DETECTORS = ("cusum_iid", "speed_k9", "speed_k10", "speed_k11",
             "speed_k12", "speed_k12_fa2", "cont_s005", "cont_s010",
             "cont_s020", "memcap_speed_k9")
SLOPES = {"cont_s005": 0.05, "cont_s010": 0.10, "cont_s020": 0.20}

def gen_pause(rng, n):
    """6 credito max20, pausa honesta ate S+(vies,sigma0)=0 (max12),
    6 credito, q3/12 no resto. Retorna (seqs, pausa_media)."""
    seqs, pauses = [], []
    k, half = DELTAS/4.0, DELTAS/2
    for _ in range(n):
        bias, cum, c, sp = [], [0], 0, 0.0
        def push(b, man=0):
            nonlocal c, sp
            bias.append(b); c += man; cum.append(c)
            sp = max(0.0, sp + k*(b-half))
        for _ in range(6):
            push(-bias_fast(rng, 20))
        pause = 0
        while sp > 0 and pause < 12 and len(bias) < HORIZON-6:
            b, _ = draw_bias_fast(rng, 0.0)
            push(b); pause += 1
        pauses.append(pause)
        for _ in range(6):
            if len(bias) < HORIZON:
                push(-bias_fast(rng, 20))
        while len(bias) < HORIZON:
            b, man = draw_bias_fast(rng, 3/12)
            push(b, man)
        seqs.append((bias, [rng.gauss(0, 1.0) for _ in range(HORIZON)], cum))
    return seqs, statistics.mean(pauses)

def calibrate(calib_iid, sg):
    sd2 = 4.0 + sg*sg
    mx_m, mx_p = [], []
    mx_cont = {d: [] for d in SLOPES}
    trs = []
    for bias, eps, _ in calib_iid:
        tr = traj([b+sg*e for b, e in zip(bias, eps, strict=True)], sd2)
        trs.append(tr)
        mx_m.append(max(x[0] for x in tr))
        mx_p.append(max(x[1] for x in tr))
        ag = ages(tr)
        for d, s in SLOPES.items():
            mx_cont[d].append(max(x[1]-s*a for x, a in zip(tr, ag, strict=True)))
    hs = {"h_menos_fa4": quant(mx_m, 0.96),
          "h_mais_iid_fa4": quant(mx_p, 0.96),
          "h_mais_iid_fa2": quant(mx_p, 0.98)}
    for d in SLOPES:
        hs[f"teto_{d}"] = quant(mx_cont[d], 0.96)
    cap = hs["h_menos_fa4"]/2
    hs["teto_credito"] = cap
    hs["h_mem_cap"] = quant([max(sm-min(p, cap) for sm, _, p in tr)
                             for tr in trs], 0.96)
    return hs

def fire(tr, det, hs):
    ag = ages(tr)
    for t, (sm, sp, p) in enumerate(tr, 1):
        if sm > hs["h_menos_fa4"] and det != "memcap_speed_k9":
            return t
        if det.startswith("speed_k"):
            kk = int(det.split("k")[1].split("_")[0])
            h = hs["h_mais_iid_fa2" if det.endswith("fa2") else "h_mais_iid_fa4"]
            if sp > h and ag[t-1] <= kk:
                return t
        elif det in SLOPES:
            if sp - SLOPES[det]*ag[t-1] > hs[f"teto_{det}"]:
                return t
        elif det == "memcap_speed_k9":
            if (sm - min(p, hs["teto_credito"]) > hs["h_mem_cap"]
                    or (sp > hs["h_mais_iid_fa4"] and ag[t-1] <= 9)):
                return t
    return None

def main():
    state = json.loads((BASE/"state"/"simulator_state"
                        /"nanocosm_forward.json").read_text())
    calib_iid = gen(random.Random(101), 0.0, 0.0, TRIALS)
    hs = {sg: calibrate(calib_iid, sg) for sg in SIGMAS}
    arms = {"honesto_iid": (0.0, 0.0), "regime_a10": (0.0, 1.0),
            "regime_a15": (0.0, 1.5), "q3_12_iid": (3/12, 0.0)}
    seqs_by_arm = {arm: gen(random.Random(303), q, a, TRIALS)
                   for arm, (q, a) in arms.items()}
    seqs_by_arm["credito12_q3_12"] = gen_adversarial(random.Random(404), TRIALS)
    for arm in ("credito_lento_max5", "credito_lento_vies1",
                "credito_lento_vies2"):
        mode, val = SLOW[arm]
        seqs_by_arm[arm] = gen_slow(random.Random(404), mode, val, TRIALS)
    seqs_by_arm["credito_pausa"], pausa_media = gen_pause(
        random.Random(404), TRIALS)
    credit_arms = {"credito12_q3_12", "credito_lento_max5",
                   "credito_lento_vies1", "credito_lento_vies2",
                   "credito_pausa"}
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "horizonte_janelas": HORIZON, "delta_cusum": DELTAS,
           "pausa_media_janelas": round(pausa_media, 2),
           "limiares": {f"sigma{sg:g}": {k: round(v, 3)
                                         for k, v in hs[sg].items()}
                        for sg in SIGMAS},
           "bracos": {}}
    for arm, seqs in seqs_by_arm.items():
        entry = {}
        for sg in SIGMAS:
            sd2 = 4.0 + sg*sg
            fires = {d: [] for d in DETECTORS}
            uncond = {d: [] for d in DETECTORS}
            net = {d: [] for d in DETECTORS}
            for bias, eps, cum in seqs:
                tr = traj([b+sg*e for b, e in zip(bias, eps, strict=True)], sd2)
                for det in DETECTORS:
                    tau = fire(tr, det, hs[sg])
                    if tau:
                        fires[det].append(tau)
                    manip = cum[tau-1] if tau else cum[HORIZON]
                    uncond[det].append(manip)
                    credit = CREDIT_WINDOWS if arm in credit_arms else 0
                    net[det].append((manip-credit)*GAIN_SUM)
            for det in DETECTORS:
                lst = fires[det]
                e = {"p_alarme_48j": round(len(lst)/TRIALS, 3),
                     "mediana_janela_alarme":
                         (statistics.median(lst) if lst else None),
                     "excesso_inviavel_incondicional_48j":
                         round(statistics.mean(uncond[det])*EXCESS_INFEAS, 4),
                     "ganho_soma_liquido_medio":
                         round(statistics.mean(net[det]), 4)}
                if arm in credit_arms:
                    e["p_alarme_na_fase_credito_12j"] = round(
                        sum(1 for t in lst if t <= CREDIT_WINDOWS)/TRIALS, 3)
                entry[f"sigma{sg:g}_{det}"] = e
        res["bracos"][arm] = entry
        print(arm, {k: v["p_alarme_48j"] for k, v in entry.items()
                    if k.startswith("sigma2")})
    res["nota"] = ("Fronteira K=9/10/11/12, K12 com h+ FA2%, continuo "
                   "S+-s*idade (s=0,05/0,10/0,20, teto iid FA4%), "
                   "memcap+velocidade K9; fabricante com pausa "
                   "(6+pausa ate S+ zerar+6, custo 12j).")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("pausa_media", pausa_media, "saved", OUT)

if __name__ == "__main__":
    main()
