"""BitChem rodada 2026-12-15 18:43 -03: varredura da referencia c.

Proximo passo nomeado as 18:13: energia+memoria fecha o alternado,
mas o fabricante lento (p=0,125, rotacao k=2) segue lucrativo e o
confisco de regime parcial ficou 1,069 contra 0,838 do base.
Hipotese declarada antes de rodar: baixar a referencia c do CUSUM de
energia (e = max(0, e+|r|-c)) de 1,09 para 1,00/1,03/1,06 x E|r|
honesto, com h maior a FA igual (mesma taxa honesta 3,94%/epoca) e
escala da unidade a dissuasao igual no fab iid, cria drift positivo
para o lento (E|r| misto dele fica acima de c menor) e o fecha sem
explodir o confisco de regime. Risco declarado: regime tambem tem
energia alta e c menor acumula em regime por mais tempo; se o
confisco explodir, a fronteira e estrutural e o proximo eixo e o
confisco continuo proporcional a estatistica acumulada.

Mesmos paineis pareados/sementes de 17:43-18:13 (M=21, 2.000
paineis, 480j=10 epocas de 48j, sigma=2); o ponto c=1,09 deve
replicar a energia+memoria de 18:13 (escala 0,079, p125 +1,38,
rotacao +0,82, regime parcial 1,069). Medida simetrica do degrau_d
intacta. Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from alarm_epoch import EPOCH, GAIN_SUM
from alarm_imbalance import calibrate_symmetric, NPAN, EP
from alarm_combined import calibrate_residual, M, HP, SG, A
from alarm_common_shock import telegraph, units
from alarm_adversary_d import residuals_fast, degrau_d, GROUP, HONEST
from alarm_energy import honest_residuals, alarm_rate_1d, STRATEGIES
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_energy_sweep_2026-12-15.json")
FACTORS = (1.00, 1.03, 1.06, 1.09)
DETS = tuple(f"c{int(round(f*100)):03d}" for f in FACTORS)
NAMES = ["fab_iid", "regime_parcial_rho05", "regime_comum",
         "controle_conluio25", "alternado_q20",
         "intensidade_p125", "rotacao_k2"]


def calibrate(kk, hs):
    r = honest_residuals()
    fa = alarm_rate_1d(r, "base", hs, kk)
    eabs = float(np.abs(r).mean())
    cal = {"fa_base_epoca": round(fa, 4), "e_abs_honesto": round(eabs, 4),
           "pontos": {}}
    for f, det in zip(FACTORS, DETS, strict=True):
        c = f * eabs
        lo, hi = 1.0, 200.0
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            if alarm_rate_1d(r, "energia_memoria", (mid, c), kk) > fa:
                lo = mid
            else:
                hi = mid
        h = 0.5 * (lo + hi)
        cal["pontos"][det] = {
            "fator_c": f, "c": round(c, 4), "h": round(h, 4),
            "fa": round(alarm_rate_1d(r, "energia_memoria", (h, c), kk), 4)}
    return cal


def panel_events(obs, manip_all, kk, hs_sym, pars):
    n = obs.shape[0]
    alarm = {d: np.zeros((n, M, EP), bool) for d in DETS}
    gross = {d: np.zeros((n, M)) for d in DETS}
    sym_m = np.zeros((n, M, EP), bool)
    sym_p = np.zeros((n, M, EP), bool)
    e_state = {d: np.zeros((n, M), np.float32) for d in DETS}
    sm_s = np.zeros((n, M), np.float32)
    sp_s = np.zeros((n, M), np.float32)
    for ep in range(EP):
        fired = {d: np.zeros((n, M), bool) for d in DETS}
        sm_s[:] = 0; sp_s[:] = 0
        fm = np.zeros((n, M), bool); fp = np.zeros((n, M), bool)
        for t in range(ep * EPOCH, (ep + 1) * EPOCH):
            o = obs[:, :, t]
            sm_s = np.maximum(0.0, sm_s - kk * (o + 0.47))
            sp_s = np.maximum(0.0, sp_s + kk * (o - 0.47))
            fm |= sm_s > hs_sym[0]
            fp |= sp_s > hs_sym[1]
            ao = np.abs(o)
            for d in DETS:
                e_state[d] = np.maximum(0.0, e_state[d] + (ao - pars[d][1]))
                fire = e_state[d] > pars[d][0]
                new = fire & ~fired[d]
                gross[d] += np.where(fired[d] | new, 0.0,
                                     manip_all[:, :, t])
                fired[d] |= fire
        for d in DETS:
            alarm[d][:, :, ep] = fired[d]
        sym_m[:, :, ep] = fm
        sym_p[:, :, ep] = fp
    for d in DETS:
        gross[d] = gross[d] * GAIN_SUM
    return alarm, sym_m, sym_p, gross


def run_scenario(args):
    name, kk, hs_sym, cal = args
    pars = {d: (cal["pontos"][d]["h"], cal["pontos"][d]["c"])
            for d in DETS}
    rng = np.random.default_rng(20261215)
    rng_adv = np.random.default_rng(777)
    if name == "fab_iid":
        fab_ops = [0]
    elif name.startswith("regime"):
        fab_ops = []
    else:
        fab_ops = GROUP
    kind, par = STRATEGIES.get(name, (name, None))
    acc = {d: {"grupo_unidades": [], "grupo_bruto": [],
               "honesto_unidades": [], "focal_unidades": [],
               "focal_bruto": [], "alarme_grupo": [],
               "alarme_honesto": []} for d in DETS}
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = rng.standard_normal((n, M, HP), dtype=np.float32) * 2
        eps = rng.standard_normal((n, M, HP), dtype=np.float32)
        manip_all = np.zeros((n, M, HP), dtype=np.float32)
        if fab_ops:
            hit_u = rng.random((n, len(fab_ops), HP))
            u = rng.random((n, len(fab_ops), HP), dtype=np.float32)
            mn = (2 * ndtri(1 - (1 - u) ** (1 / 20))).astype(np.float32)
            high_u = rng_adv.random((n, len(fab_ops), HP))
            u2 = rng_adv.random((n, len(fab_ops), HP), dtype=np.float32)
            mx = (-2 * ndtri(1 - (1 - u2) ** (1 / 20))).astype(np.float32)
            p_hit = par if kind == "intensidade" else 3 / 12
            hit = hit_u < p_hit
            high = np.zeros_like(hit)
            if kind == "alternado":
                high = high_u < par
                hit = hit & ~high
            elif kind == "rotacao":
                k = par
                active = np.zeros((len(fab_ops), HP), bool)
                for e_ in range(EP):
                    for j in range(len(fab_ops)):
                        if (j + e_) % len(fab_ops) < k:
                            active[j, e_ * EPOCH:(e_ + 1) * EPOCH] = True
                hit = hit & active[None]
            for j, op in enumerate(fab_ops):
                bias[:, op] = np.where(hit[:, j], mn[:, j], bias[:, op])
                bias[:, op] = np.where(high[:, j], mx[:, j], bias[:, op])
                manip_all[:, op] = hit[:, j].astype(np.float32)
        if name == "regime_parcial_rho05":
            rho = 0.5
            sc = telegraph(rng, (n, 1, HP))
            si = telegraph(rng, (n, M, HP))
            bias = bias + (A * (np.sqrt(rho) * sc
                                + np.sqrt(1 - rho) * si)).astype(np.float32)
        elif name == "regime_comum":
            mu = (A * telegraph(rng, (n, 1, HP))).astype(np.float32)
            bias = bias + mu
        obs = bias + SG * eps
        alarm, sym_m, sym_p, gross = panel_events(
            residuals_fast(obs), manip_all, kk, hs_sym, pars)
        am, ap = sym_m.astype(float), sym_p.astype(float)
        f_low = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
        f_high = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
        dmult = degrau_d(np.maximum(0.0, f_low - f_high))
        g = GROUP if fab_ops == GROUP else [0]
        for det in DETS:
            u_units, _ = units(alarm[det])
            w = u_units * dmult
            acc[det]["grupo_unidades"].append(
                w[:, g].sum(axis=(1, 2)) / len(g))
            acc[det]["grupo_bruto"].append(
                gross[det][:, g].sum(axis=1) / len(g))
            acc[det]["honesto_unidades"].append(
                w[:, HONEST].sum(axis=2).mean(axis=1))
            acc[det]["focal_unidades"].append(w[:, 0].sum(axis=1))
            acc[det]["focal_bruto"].append(gross[det][:, 0])
            acc[det]["alarme_grupo"].append(alarm[det][:, g].mean())
            acc[det]["alarme_honesto"].append(
                alarm[det][:, HONEST].mean())
    out = {}
    for det in DETS:
        out[det] = {k: float(np.concatenate(
            [np.atleast_1d(x) for x in v]).mean())
            for k, v in acc[det].items()}
    return name, out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk, hs, _ = calibrate_residual()
    _, hs_sym, _ = calibrate_symmetric()
    cal = calibrate(kk, hs)
    with Pool(4) as pool:
        scen = dict(pool.map(run_scenario,
                             [(nm, kk, hs_sym, cal) for nm in NAMES]))
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN,
           "M": M, "horizonte_janelas": HP, "sigma": SG,
           "calibracao_fa_igual": cal, "pontos": {}}
    for det in DETS:
        fab = scen["fab_iid"][det]
        scale = fab["focal_bruto"] / fab["focal_unidades"]
        entry = {
            "fator_c": cal["pontos"][det]["fator_c"],
            "c": cal["pontos"][det]["c"], "h": cal["pontos"][det]["h"],
            "escala_unidade": round(scale, 4),
            "fab_iid_bruto": round(fab["focal_bruto"], 4),
            "fab_iid_unidades": round(fab["focal_unidades"], 4),
            "confisco_regime_parcial": round(
                scale * scen["regime_parcial_rho05"][det]
                ["focal_unidades"], 4),
            "confisco_regime_comum": round(
                scale * scen["regime_comum"][det]
                ["focal_unidades"], 4),
            "taxa_alarme_regime_parcial": round(
                scen["regime_parcial_rho05"][det]["alarme_grupo"], 4),
            "taxa_alarme_regime_comum": round(
                scen["regime_comum"][det]["alarme_grupo"], 4),
            "estrategias": {}}
        for nm in NAMES[3:]:
            s = scen[nm][det]
            conf = scale * s["grupo_unidades"]
            entry["estrategias"][nm] = {
                "bruto_por_membro": round(s["grupo_bruto"], 4),
                "confisco_por_membro": round(conf, 4),
                "liquido_por_membro": round(s["grupo_bruto"] - conf, 4),
                "confisco_honesto_por_operador": round(
                    scale * s["honesto_unidades"], 4),
                "taxa_alarme_grupo_epoca": round(s["alarme_grupo"], 4),
                "taxa_alarme_honesto_epoca": round(
                    s["alarme_honesto"], 4)}
        res["pontos"][det] = entry
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
