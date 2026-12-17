"""BitChem rodada 2026-12-15 13:43 -03: variavel externa (pares).

Proximo passo nomeado em 13:13: nenhuma funcao da assinatura de
alarmes separa fabricante de regime; testar a variavel de fora --
M operadores simultaneos, regime comum a todos contra fabricante
idiossincratico, alarme K12 epoca sobre o residuo obs_i menos o
centro dos pares na mesma janela. Pergunta: subtrair o comum
devolve ao regime a assinatura do iid sem devolver lucro ao
fabricante?

Desenho declarado: sigma=2, 480j = 10 epocas de 48j, fianca
escalada_janela5 de 13:13 (multiplicador = alarmes nas 4 epocas
anteriores, teto 3), calibrada a dissuasao igual (confisco
esperado do fabricante = lucro bruto dele, liquido zero); compara
confisco do honesto iid e do regime. Limiares h-/h+ recalibrados
por (M, estimador) no residuo iid (FA 4%/2% em 48j, como antes);
k = 0,94/Var(residuo iid) empirica, half = 0,47. Pares observados
com o mesmo ruido sigma=2. Bracos: fabricante com pares iid;
fabricante dentro do regime (pares em regime comum, vies dele
= colheita + mu); honesto iid; regime comum rho=1; regime parcial
rho=0,75/0,5/0,25 (mu_i = a*(sqrt(rho)*s_comum + sqrt(1-rho)*s_i),
s telegrafo +-1 com flip 1/12, variancia preservada). Estimadores
do comum (M=21): mediana, media, media aparada 25%. Conluio
(M=21): fracao f dos pares tambem fabricantes sincronizados,
escala da fianca fixada sem conluio. M em 5/11/21/51 (mediana).
8.000 paineis em blocos de 1.000, sorteios pareados entre cenarios
(mesmo bloco alimenta todos). Hipotese declarada, nao evidencia;
marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import GAIN_SUM, EPOCH, calibrate, gen_honest
from alarm_graduated import prior_count

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_peers_2026-12-15.json"
N, HP, SG, A, MMAX = 8000, 480, 2.0, 1.5, 51
EP = HP // EPOCH


def telegraph(rng, shape):
    flips = (rng.random(shape) < 1/12).cumsum(axis=-1) % 2
    s0 = rng.choice([-1.0, 1.0], size=shape[:-1] + (1,))
    return s0 * (1 - 2 * flips)


def gen_panels(seed, n, h):
    rng = np.random.default_rng(seed)
    d = {"f_bias": rng.standard_normal((n, h)) * 2.0,
         "f_eps": rng.standard_normal((n, h)),
         "hit": rng.random((n, h)) < 3/12,
         "p_bias": rng.standard_normal((n, MMAX, h), dtype=np.float32) * 2,
         "p_eps": rng.standard_normal((n, MMAX, h), dtype=np.float32),
         "p_hit": rng.random((n, MMAX, h)) < 3/12,
         "s_common": telegraph(rng, (n, h)),
         "s_focal": telegraph(rng, (n, h)),
         "s_peers": telegraph(rng, (n, MMAX, h)).astype(np.float32)}
    mn = np.empty((n, h))
    for i in range(0, n, 500):
        j = min(n, i + 500)
        mn[i:j] = (rng.standard_normal((j-i, h, 20), dtype=np.float32)
                   * 2).min(axis=2)
    d["f_min20"] = mn
    # min20 dos pares so p/ conluio: no maximo round(0,4*21)=8 pares
    pmn = np.empty((n, 9, h), dtype=np.float32)
    for i in range(0, 9, 3):
        j = min(9, i + 3)
        pmn[:, i:j] = (rng.standard_normal((n, j-i, h, 20),
                       dtype=np.float32) * 2).min(axis=3)
    d["p_min20"] = pmn
    return d


def center(peer_obs, est):
    if est == "mediana":
        return np.median(peer_obs, axis=1)
    if est == "media":
        return peer_obs.mean(axis=1)
    s = np.sort(peer_obs, axis=1)
    k = peer_obs.shape[1] // 4
    return s[:, k:peer_obs.shape[1]-k].mean(axis=1)


def calibrate_all(combos):
    """combos: lista (m, est). Paineis leves iid, 20.000 x 48j."""
    resids = {c: [] for c in combos}
    for c in range(10):
        rng = np.random.default_rng(101 + c)
        f_obs = rng.standard_normal((2000, EPOCH)) * 2 \
            + SG * rng.standard_normal((2000, EPOCH))
        p_obs = rng.standard_normal((2000, MMAX, EPOCH),
                                    dtype=np.float32) * 2 \
            + SG * rng.standard_normal((2000, MMAX, EPOCH),
                                       dtype=np.float32)
        for m, est in combos:
            resids[(m, est)].append(f_obs - center(p_obs[:, :m], est))
    out = {}
    for combo, parts in resids.items():
        r = np.concatenate(parts)
        var = float(r.var()); kk = 0.94 / var
        sm = np.zeros(len(r)); sp = np.zeros(len(r))
        smax = np.zeros(len(r)); spmax = np.zeros(len(r))
        for t in range(EPOCH):
            sm = np.maximum(0.0, sm - kk * (r[:, t] + 0.47))
            sp = np.maximum(0.0, sp + kk * (r[:, t] - 0.47))
            smax = np.maximum(smax, sm); spmax = np.maximum(spmax, sp)
        out[combo] = (kk, (float(np.quantile(smax, .96)),
                           float(np.quantile(spmax, .98))), var)
    return out


def epoch_events_obs(obs, manip, kk, hs):
    n = obs.shape[0]
    alarm = np.zeros((n, EP), bool)
    manip_tot = np.zeros(n)
    for e in range(EP):
        sm = np.zeros(n); sp = np.zeros(n); age = np.zeros(n)
        fired = np.zeros(n, bool)
        for t in range(e*EPOCH, (e+1)*EPOCH):
            o = obs[:, t]
            sm = np.maximum(0.0, sm - kk * (o + 0.47))
            sp = np.maximum(0.0, sp + kk * (o - 0.47))
            age = np.where(sp > 0, age + 1, 0)
            fire = (sm > hs[0]) | ((sp > hs[1]) & (age <= 12))
            manip_tot += np.where(fired | fire, 0.0, manip[:, t])
            fired |= fire
        alarm[:, e] = fired
    return alarm, manip_tot * GAIN_SUM


class Acc:
    def __init__(self):
        self.n = 0; self.gross = 0.0; self.units = 0.0
        self.alarms = 0.0; self.pos = 0

    def add(self, alarm, gross):
        units = (alarm * np.minimum(prior_count(alarm, 4), 3)).sum(1)
        self.n += len(gross); self.gross += float(gross.sum())
        self.units += float(units.sum())
        self.alarms += float(alarm.sum())
        self.pos += int((units > 0).sum())


def summarize(accs, scale):
    out = {}
    for name, a in accs.items():
        conf = scale * a.units / a.n
        out[name] = {
            "lucro_bruto_480j": round(a.gross / a.n, 4),
            "alarmes_esperados": round(a.alarms / a.n, 3),
            "confisco_esperado": round(float(conf), 4),
            "p_algum_confisco": round(a.pos / a.n, 3),
            "liquido_480j": round(a.gross / a.n - conf, 4)}
    return out


def main():
    state = json.loads((BASE/"state"/"simulator_state"
                        /"nanocosm_forward.json").read_text())
    combos = [(m, "mediana") for m in (5, 11, 21, 51)] \
        + [(21, "media"), (21, "aparada25")]
    cal = calibrate_all(combos)
    calib = gen_honest(np.random.default_rng(101), 0.0, 0.0)
    hs0 = calibrate(calib[0], calib[1], SG)
    kk0 = 0.94 / (4.0 + SG*SG)

    # cenarios: chave -> (kk, hs, bracos) ; braco = (tipo, m, est,
    # rho, conluio) tipo em puro_*/fab/fab_reg/iid/reg
    scen = {"sem_pares": (kk0, (hs0["h_menos_48"], hs0["h_mais_48"]),
            {a: (f"puro_{a}", 0, "-", 1.0, 0.0)
             for a in ("fabricante", "iid", "regime")})}
    for m in (5, 11, 21, 51):
        kk, hs, _ = cal[(m, "mediana")]
        scen[f"M{m}"] = (kk, hs, {
            "fabricante": ("fab", m, "mediana", 1.0, 0.0),
            "fabricante_regime": ("fab_reg", m, "mediana", 1.0, 0.0),
            "iid": ("iid", m, "mediana", 1.0, 0.0),
            "regime": ("reg", m, "mediana", 1.0, 0.0)})
    for est in ("media", "aparada25"):
        kk, hs, _ = cal[(21, est)]
        scen[f"est_{est}"] = (kk, hs, {
            a: (t, 21, est, 1.0, 0.0) for a, t in
            (("fabricante", "fab"), ("iid", "iid"), ("regime", "reg"))})
    kk, hs, _ = cal[(21, "mediana")]
    scen["rho"] = (kk, hs, {
        "fabricante": ("fab", 21, "mediana", 1.0, 0.0),
        **{f"regime_rho{rho:g}": ("reg", 21, "mediana", rho, 0.0)
           for rho in (0.75, 0.5, 0.25)}})
    for est in ("mediana", "media"):
        kk_e, hs_e, _ = cal[(21, est)]
        scen[f"conluio_{est}"] = (kk_e, hs_e, {
            f"f{f:g}": ("fab", 21, est, 1.0, f)
            for f in (0.0, 0.1, 0.25, 0.4)})
    accs = {k: {a: Acc() for a in arms}
            for k, (_, _, arms) in scen.items()}

    for c in range(8):
        d = gen_panels(404 + c, 1000, HP)
        mu = A * d["s_common"]
        fab_obs = np.where(d["hit"], d["f_min20"], d["f_bias"]) \
            + SG * d["f_eps"]
        iid_obs = d["f_bias"] + SG * d["f_eps"]
        manip = d["hit"].astype(float)
        zero = np.zeros_like(iid_obs)
        centers = {}

        def get_center(m, est, kind, rho=1.0, f=0.0):
            key = (m, est, kind, rho, f)
            if key not in centers:
                pb = d["p_bias"][:, :m].astype(np.float64)
                if f:
                    k = int(round(f * m))
                    pb[:, :k] = np.where(d["p_hit"][:, :k],
                                         d["p_min20"][:, :k], pb[:, :k])
                if kind == "reg":
                    pb = pb + A * (np.sqrt(rho) * d["s_common"][:, None, :]
                                   + np.sqrt(1-rho) * d["s_peers"][:, :m])
                centers[key] = center(
                    pb + SG * d["p_eps"][:, :m], est)
            return centers[key]

        for key, (kk_s, hs_s, arms) in scen.items():
            for name, (tipo, m, est, rho, f) in arms.items():
                if tipo == "puro_fabricante":
                    obs, mn = fab_obs, manip
                elif tipo == "puro_iid":
                    obs, mn = iid_obs, zero
                elif tipo == "puro_regime":
                    obs, mn = iid_obs + mu, zero
                elif tipo == "fab":
                    obs = fab_obs - get_center(m, est, "iid", 1.0, f)
                    mn = manip
                elif tipo == "fab_reg":
                    obs = fab_obs + mu - get_center(m, est, "reg")
                    mn = manip
                elif tipo == "iid":
                    obs, mn = iid_obs - get_center(m, est, "iid"), zero
                else:  # reg
                    focal = iid_obs + A * (
                        np.sqrt(rho) * d["s_common"]
                        + np.sqrt(1-rho) * d["s_focal"])
                    obs = focal - get_center(m, est, "reg", rho)
                    mn = zero
                alarm, gross = epoch_events_obs(obs, mn, kk_s, hs_s)
                accs[key][name].add(alarm, gross)
        print("bloco", c, flush=True)

    def scale_of(key, arm="fabricante"):
        a = accs[key][arm]
        return (a.gross / a.n) / (a.units / a.n)

    res = {"nanocosmo_rounds": state["rounds"], "paineis": N,
           "horizonte_janelas": HP, "sigma": SG,
           "sem_pares_referencia": {
               "escala_escalada": round(float(scale_of("sem_pares")), 4),
               **summarize(accs["sem_pares"], scale_of("sem_pares"))},
           "por_M_mediana": {}, "estimadores_M21": {},
           "rho_parcial_M21": {}, "conluio_M21": {}}
    for m in (5, 11, 21, 51):
        kk_m, hs_m, var_m = cal[(m, "mediana")]
        res["por_M_mediana"][f"M{m}"] = {
            "var_residuo_iid": round(var_m, 3), "k": round(kk_m, 4),
            "h_menos": round(hs_m[0], 3), "h_mais": round(hs_m[1], 3),
            "escala_escalada": round(float(scale_of(f"M{m}")), 4),
            **summarize(accs[f"M{m}"], scale_of(f"M{m}"))}
    for est in ("media", "aparada25"):
        res["estimadores_M21"][est] = {
            "var_residuo_iid": round(cal[(21, est)][2], 3),
            "escala_escalada": round(float(scale_of(f"est_{est}")), 4),
            **summarize(accs[f"est_{est}"], scale_of(f"est_{est}"))}
    res["rho_parcial_M21"] = {
        "escala_escalada": round(float(scale_of("rho")), 4),
        **summarize(accs["rho"], scale_of("rho"))}
    for est in ("mediana", "media"):
        res["conluio_M21"][est] = summarize(
            accs[f"conluio_{est}"], scale_of(f"conluio_{est}", "f0"))
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    print("saved", OUT)


if __name__ == "__main__":
    main()
