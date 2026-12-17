"""BitChem rodada 2026-12-15 12:13 -03: epocas de 48j com reinicio.

Proximo passo (b) de 11:13, apos 11:43 fechar o custo proporcional:
epocas de 48 janelas com reinicio de S+/S- e limiares recalibrados,
horizonte 96/144j, fabricante sincronizado ao reinicio (credito no
fim da epoca, colheita na seguinte) e honesto em regime a=1,5.
Perguntas: (1) falso alarme acumulado do honesto iid/regime com
reinicio vs continuo, com limiares de 48j e com limiares
recalibrados para o FA total do horizonte; (2) o reinicio devolve
lucro ao adaptado vies+1 24+6 sincronizado (custo linear de 11:43,
e simetrico como sensibilidade)?
Detectores: controle iid (so S-), K12 continuo, K12 com reinicio
48j (mesmos limiares), K12 reinicio recalibrado p/ FA total em
144j (h- 4%, h+ 2% no horizonte inteiro), K12 continuo
recalibrado p/ FA total em 144j (controle de FA igual).
Semantica do alarme: exclui para sempre (regra de 11:13/11:43);
variante declarada 'readmissao': alarme exclui so ate o fim da
epoca e o fabricante retoma no calendario na epoca seguinte.
Custo de credito: incorrido nas janelas anteriores ao alarme
(diferenca declarada vs custo total adiantado de 11:43, relevante
so em ciclos repetidos). sigma=0/2; 20.000 sequencias pareadas
por braco. Implementacao vetorizada (numpy) apos a versao em
lacios ser interrompida sem salvar: mesmas distribuicoes das
rodadas anteriores (honesto N(0,2); manipulacao = minimo de 20
N(0,2) com q=3/12; credito max-m = maximo de m N(0,2)), sementes
PCG 101/303/404 -- sorteios nao identicos aos do random de
11:13/11:43, pareamento mantido entre detectores e sigma.
"""
import json
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_epoch_2026-12-15.json"
EPOCH, HMAX, TRIALS, DELTAS = 48, 144, 20000, 0.94
GAIN_SUM = (19.9 - 18.5) / 24
E_VIES_MAX20 = 3.732  # alarm_proportional_2026-12-15.json
DETECTORS = ("cusum_iid", "k12_cont", "k12_epoca", "k12_epoca_recal",
             "k12_cont_recal")

def extreme(rng, n, cols, m, sign):
    """sign*extremo de m N(0,2): min (sign=+1) ou max (sign=-1)."""
    out = np.empty((n, cols))
    for i in range(0, n, 2000):
        j = min(n, i + 2000)
        d = rng.standard_normal((j - i, cols, m)) * 2.0
        out[i:j] = d.min(axis=2) if sign > 0 else d.max(axis=2)
    return out

def gen_honest(rng, a, p_switch, n=TRIALS):
    bias = rng.standard_normal((n, HMAX)) * 2.0
    if a:
        flips = (rng.random((n, HMAX)) < p_switch).cumsum(axis=1) % 2
        mu0 = rng.choice([-a, a], size=(n, 1))
        bias = bias + mu0 * (1 - 2 * flips)
    return bias, rng.standard_normal((n, HMAX))

def traj(obs, sg, restart):
    """Matrizes S-, S+, idade_S+ (n x 144)."""
    sd2 = 4.0 + sg * sg
    k, half = DELTAS / sd2, DELTAS / 2
    n = obs.shape[0]
    sm = np.zeros(n); sp = np.zeros(n); age = np.zeros(n)
    SM = np.empty_like(obs); SP = np.empty_like(obs)
    AGE = np.empty_like(obs)
    for t in range(HMAX):
        if restart and t and t % EPOCH == 0:
            sm[:] = 0; sp[:] = 0; age[:] = 0
        o = obs[:, t]
        sm = np.maximum(0.0, sm - k * (o + half))
        sp = np.maximum(0.0, sp + k * (o - half))
        age = np.where(sp > 0, age + 1, 0)
        SM[:, t] = sm; SP[:, t] = sp; AGE[:, t] = age
    return SM, SP, AGE

def calibrate(bias, eps, sg):
    obs = bias + sg * eps
    hs = {}
    for restart, sfx in ((False, "cont"), (True, "epoca")):
        SM, SP, AGE = traj(obs, sg, restart)
        # h+ calibrado sobre o maximo de S+ sem restricao de idade,
        # como em 11:13/11:43 (o veto K12 entra so no disparo)
        spk = SP
        if not restart:
            hs["h_menos_48"] = float(np.quantile(SM[:, :48].max(1), .96))
            hs["h_mais_48"] = float(np.quantile(spk[:, :48].max(1), .98))
        hs[f"h_menos_144_{sfx}"] = float(np.quantile(SM.max(1), .96))
        hs[f"h_mais_144_{sfx}"] = float(np.quantile(spk.max(1), .98))
    return hs

def fire_mask(obs, sg, det, hs):
    restart = det in ("k12_epoca", "k12_epoca_recal")
    SM, SP, AGE = traj(obs, sg, restart)
    if det in ("cusum_iid", "k12_cont", "k12_epoca"):
        hm, hp = hs["h_menos_48"], hs["h_mais_48"]
    elif det == "k12_epoca_recal":
        hm, hp = hs["h_menos_144_epoca"], hs["h_mais_144_epoca"]
    else:
        hm, hp = hs["h_menos_144_cont"], hs["h_mais_144_cont"]
    mask = SM > hm
    if det != "cusum_iid":
        mask |= (SP > hp) & (AGE <= 12)
    return mask

def first_fire(mask):
    """Janela 1-based do primeiro alarme, 0 se nenhum."""
    hit = mask.any(axis=1)
    return np.where(hit, mask.argmax(axis=1) + 1, 0)

def eval_honest(bias, eps, sg, hs):
    obs = bias + sg * eps
    out = {}
    for det in DETECTORS:
        tau = first_fire(fire_mask(obs, sg, det, hs))
        out[det] = {f"p_alarme_{h}j": round(float(
            ((tau > 0) & (tau <= h)).mean()), 3) for h in (48, 96, 144)}
    return out

def schedule(arm):
    s = [("idle", 0)] * HMAX
    def put(start, items):
        for i, it in enumerate(items):
            s[start - 1 + i] = it
    credit_v1 = [("fixo", 1.0)] * 24 + [("max", 20)] * 6
    if arm == "adapt_vies1_24mais6_original":
        put(1, credit_v1); put(31, [("q", 0)] * 114)
    elif arm == "sinc_vies1_24mais6":
        put(19, credit_v1); put(49, [("q", 0)] * 48)
        put(115, credit_v1)
    elif arm == "sinc_rapido6":
        put(43, [("max", 20)] * 6); put(49, [("q", 0)] * 48)
    elif arm == "sinc_rapido12_dividido":
        put(43, [("max", 20)] * 12); put(55, [("q", 0)] * 42)
    elif arm == "sinc_vies2_12mais6":
        put(31, [("fixo", 2.0)] * 12 + [("max", 20)] * 6)
        put(49, [("q", 0)] * 48)
    elif arm == "adapt_repetido_epoca":
        for e in range(3):
            put(e * 48 + 1, credit_v1)
            put(e * 48 + 31, [("q", 0)] * 18)
    elif arm == "colheita_sem_credito":
        put(1, [("q", 0)] * HMAX)
    else:
        raise ValueError(arm)
    return s

ARMS = ("adapt_vies1_24mais6_original", "sinc_vies1_24mais6",
        "sinc_rapido6", "sinc_rapido12_dividido", "sinc_vies2_12mais6",
        "adapt_repetido_epoca", "colheita_sem_credito")

def gen_arm(rng, arm, n=TRIALS):
    sched = schedule(arm)
    bias = rng.standard_normal((n, HMAX)) * 2.0
    manip = np.zeros((n, HMAX)); clin = np.zeros((n, HMAX))
    csim = np.zeros((n, HMAX))
    qcols = [t for t, (m, _) in enumerate(sched) if m == "q"]
    if qcols:
        hit = rng.random((n, len(qcols))) < 3 / 12
        bias[:, qcols] = np.where(
            hit, extreme(rng, n, len(qcols), 20, +1), bias[:, qcols])
        manip[:, qcols] = hit
    for mode, val in {x for x in sched if x[0] in ("fixo", "max")}:
        cols = [t for t, x in enumerate(sched) if x == (mode, val)]
        bias[:, cols] = (val if mode == "fixo"
                         else extreme(rng, n, len(cols), val, -1))
        clin[:, cols] = np.abs(bias[:, cols]) / E_VIES_MAX20
        csim[:, cols] = 1.0
    return bias, rng.standard_normal((n, HMAX)), manip, clin, csim

def eval_arm(data, sg, hs):
    bias, eps, manip, clin, csim = data
    obs = bias + sg * eps
    cum = {k: np.hstack([np.zeros((len(bias), 1)),
                         np.cumsum(v, axis=1)])
           for k, v in (("m", manip), ("c", clin), ("cs", csim))}
    rows = np.arange(len(bias))
    out = {}
    for det in DETECTORS + ("k12_epoca_readmissao",):
        base = "k12_epoca" if det == "k12_epoca_readmissao" else det
        mask = fire_mask(obs, sg, base, hs)
        tau = first_fire(mask)
        entry = {"p_alarme_96j": round(float(
                     ((tau > 0) & (tau <= 96)).mean()), 3),
                 "p_alarme_144j": round(float((tau > 0).mean()), 3)}
        for horizon in (96, 144):
            if det == "k12_epoca_readmissao":
                active = np.ones((len(bias), horizon), bool)
                for e in range(horizon // EPOCH):
                    seg = mask[:, e*EPOCH:(e+1)*EPOCH]
                    active[:, e*EPOCH:(e+1)*EPOCH] = (
                        np.cumsum(seg, axis=1) == 0)
                m = (manip[:, :horizon] * active).sum(1)
                c = (clin[:, :horizon] * active).sum(1)
                cs = (csim[:, :horizon] * active).sum(1)
            else:
                stop = np.where((tau > 0) & (tau <= horizon),
                                tau - 1, horizon)
                m = cum["m"][rows, stop]; c = cum["c"][rows, stop]
                cs = cum["cs"][rows, stop]
            entry[f"liquido_linear_{horizon}j"] = round(
                float(((m - c) * GAIN_SUM).mean()), 4)
            if horizon == 96:
                entry["liquido_simetrico_96j"] = round(
                    float(((m - cs) * GAIN_SUM).mean()), 4)
            else:
                entry["manip_esperadas_144j"] = round(float(m.mean()), 2)
        out[det] = entry
    return out

def main():
    state = json.loads((BASE/"state"/"simulator_state"
                        /"nanocosm_forward.json").read_text())
    calib = gen_honest(np.random.default_rng(101), 0.0, 0.0)
    hs = {sg: calibrate(calib[0], calib[1], sg) for sg in (0.0, 2.0)}
    res = {"nanocosmo_rounds": state["rounds"], "trials": TRIALS,
           "epoca_janelas": EPOCH, "horizonte_janelas": HMAX,
           "limiares": {f"sigma{sg:g}": {k: round(v, 3)
                                         for k, v in hs[sg].items()}
                        for sg in hs},
           "honesto": {}, "fabricante": {}}
    for arm, (a, p) in {"honesto_iid": (0.0, 0.0),
                        "regime_a15": (1.5, 1/12)}.items():
        data = gen_honest(np.random.default_rng(303), a, p)
        res["honesto"][arm] = {f"sigma{sg:g}": eval_honest(
            data[0], data[1], sg, hs[sg]) for sg in (0.0, 2.0)}
        print(arm, res["honesto"][arm]["sigma2"], flush=True)
    for arm in ARMS:
        data = gen_arm(np.random.default_rng(404), arm)
        res["fabricante"][arm] = {f"sigma{sg:g}": eval_arm(
            data, sg, hs[sg]) for sg in (0.0, 2.0)}
        e = res["fabricante"][arm]["sigma2"]
        print(arm, {d: (e[d]["p_alarme_96j"],
                        e[d]["liquido_linear_96j"],
                        e[d]["liquido_linear_144j"]) for d in e},
              flush=True)
    res["nota"] = ("Epocas 48j reinicio S+/S-; limiares 48j vs "
                   "recalibrados FA total 144j (h-4% h+2% K12); "
                   "fabricante sincronizado credito fim de epoca; "
                   "custo linear incorrido pre-alarme; readmissao = "
                   "alarme exclui so ate fim da epoca; numpy PCG, "
                   "mesmas distribuicoes, sorteios novos.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)

if __name__ == "__main__":
    main()
