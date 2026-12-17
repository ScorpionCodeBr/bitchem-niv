"""BitChem rodada 2026-12-15 18:13 -03: detector de energia + memoria.

Proximo passo nomeado as 17:43: o adversario informado escapa do
degrau_d alternando sinal (a janela alta zera o CUSUM da cauda de
baixo) ou colhendo devagar (o CUSUM zera na virada da epoca).
Hipotese desta rodada, declarada antes de rodar: trocar/complementar
o detector por (a) CUSUM de energia e = max(0, e + (|r|-c)), sem
cancelamento por sinal oposto -- camuflar aumenta a estatistica em
vez de zera-la; (b) memoria entre epocas -- o estado do detector
(sm/sp ou e) nao zera na virada da epoca, so o registro de alarme
da epoca reinicia. Quatro detectores sobre os MESMOS paineis
pareados: base (replica 17:43), base_memoria, energia,
energia_memoria. A medida simetrica que alimenta o degrau_d
(f_low/f_high/d) fica intacta; so o detector de alarme muda.

Calibracao a FA igual: c = 1,09 * E|r| honesto (ponto medio
aproximado entre E|r| honesto e o do fabricante misto p=0,25,
declarado a priori; o ganho multiplicativo de e e irrelevante,
h escala junto). h_energia = quantil do maximo por epoca para a
mesma taxa de alarme/epoca honesta do detector base; h_memoria e
o fator lambda sobre (h_m,h_p) buscados por bisseccao para a mesma
taxa media por epoca ao longo de 480j honestas (a memoria literal,
sem reset apos alarme, pode realarmar na epoca seguinte se o
estado seguir acima do limiar -- e isso entra na calibracao).
Escala da unidade por detector: dissuasao igual sobre o fabricante
iid rapido (liquido zero), como em 17:13/17:43. Grade: controle
conluio 25%, alternado q=0,05/0,10/0,20, intensidade p=0,125,
rotacao k=2; referencia de confisco: regime parcial rho=0,5 e
regime comum. Mesmo painel M=21, 2.000 paineis, 480j=10 epocas de
48j, sigma=2, mesmas sementes/desenhos de 17:43 (controle base
deve replicar liquido -1,0278/membro). Risco declarado: regime
tambem tem energia alta; se o confisco de regime explodir, a
energia troca dissuasao por confisco de inocente. Hipotese
declarada, nao evidencia; marco zero intacto.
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
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_energy_2026-12-15.json")
DETECTORS = ("base", "base_memoria", "energia", "energia_memoria")
STRATEGIES = {
    "controle_conluio25": ("controle", None),
    "alternado_q05": ("alternado", 0.05),
    "alternado_q10": ("alternado", 0.10),
    "alternado_q20": ("alternado", 0.20),
    "intensidade_p125": ("intensidade", 0.125),
    "rotacao_k2": ("rotacao", 2),
}
CAL = None  # preenchido em main / herdado pelos workers


def honest_residuals(n=4000, seed=101):
    """Residuo honesto focal (f - mediana de 20 pares), 480j."""
    rng = np.random.default_rng(seed)
    out = np.empty((n, HP), np.float32)
    for s in range(0, n, 1000):
        m = min(1000, n - s)
        f = rng.standard_normal((m, HP), dtype=np.float32) * 2 \
            + SG * rng.standard_normal((m, HP), dtype=np.float32)
        p = rng.standard_normal((m, M - 1, HP), dtype=np.float32) * 2 \
            + SG * rng.standard_normal((m, M - 1, HP), dtype=np.float32)
        out[s:s + m] = f - np.median(p, axis=1)
    return out


def alarm_rate_1d(r, detector, par, kk):
    """Taxa de alarme/epoca de um detector sobre trajetorias 1d."""
    n = r.shape[0]
    sm = np.zeros(n); sp = np.zeros(n); age = np.zeros(n)
    e = np.zeros(n); hits = 0
    for ep in range(EP):
        if detector in ("base", "energia"):
            sm[:] = 0; sp[:] = 0; age[:] = 0; e[:] = 0
        fired = np.zeros(n, bool)
        for t in range(ep * EPOCH, (ep + 1) * EPOCH):
            o = r[:, t].astype(np.float64)
            if detector.startswith("base"):
                sm = np.maximum(0.0, sm - kk * (o + 0.47))
                sp = np.maximum(0.0, sp + kk * (o - 0.47))
                age = np.where(sp > 0, age + 1, 0)
                fire = (sm > par[0]) | ((sp > par[1]) & (age <= 12))
            else:
                e = np.maximum(0.0, e + (np.abs(o) - par[1]))
                fire = e > par[0]
            fired |= fire
        hits += int(fired.sum())
    return hits / (n * EP)


def calibrate_energy(kk, hs_res):
    r = honest_residuals()
    fa_base = alarm_rate_1d(r, "base", hs_res, kk)
    c = 1.09 * float(np.abs(r).mean())
    # h_energia: quantil do maximo de e por epoca (reset por epoca)
    emax = []
    for ep in range(EP):
        e = np.zeros(r.shape[0]); mx = np.zeros(r.shape[0])
        for t in range(ep * EPOCH, (ep + 1) * EPOCH):
            e = np.maximum(0.0, e + (np.abs(r[:, t]) - c))
            mx = np.maximum(mx, e)
        emax.append(mx)
    h_e = float(np.quantile(np.concatenate(emax), 1 - fa_base))

    def bisect(fn, lo, hi, iters=18):
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            if fn(mid) > fa_base:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    h_e_mem = bisect(
        lambda h: alarm_rate_1d(r, "energia_memoria", (h, c), kk),
        h_e, h_e * 4)
    lam = bisect(
        lambda L: alarm_rate_1d(
            r, "base_memoria", (L * hs_res[0], L * hs_res[1]), kk),
        0.5, 3.0)
    return {"fa_base_epoca": round(fa_base, 4),
            "c_energia": round(c, 4),
            "e_abs_honesto": round(float(np.abs(r).mean()), 4),
            "h_energia": round(h_e, 4),
            "h_energia_memoria": round(h_e_mem, 4),
            "lambda_base_memoria": round(lam, 4),
            "fa_energia": round(alarm_rate_1d(
                r, "energia", (h_e, c), kk), 4),
            "fa_energia_memoria": round(alarm_rate_1d(
                r, "energia_memoria", (h_e_mem, c), kk), 4),
            "fa_base_memoria": round(alarm_rate_1d(
                r, "base_memoria",
                (lam * hs_res[0], lam * hs_res[1]), kk), 4)}


def panel_events(obs, manip_all, kk, hs, hs_sym, cal):
    """Alarme/bruto dos 4 detectores + medida simetrica (degrau_d)."""
    n = obs.shape[0]
    alarm = {d: np.zeros((n, M, EP), bool) for d in DETECTORS}
    gross = {d: np.zeros((n, M)) for d in DETECTORS}
    sym_m = np.zeros((n, M, EP), bool)
    sym_p = np.zeros((n, M, EP), bool)
    lam = cal["lambda_base_memoria"]
    pars = {"base": hs, "base_memoria": (lam * hs[0], lam * hs[1]),
            "energia": (cal["h_energia"], cal["c_energia"]),
            "energia_memoria": (cal["h_energia_memoria"],
                                cal["c_energia"])}
    state = {}
    for d in DETECTORS:
        state[d] = [np.zeros((n, M), np.float32) for _ in range(3)]
    sm_s = np.zeros((n, M), np.float32)
    sp_s = np.zeros((n, M), np.float32)
    for ep in range(EP):
        fired = {d: np.zeros((n, M), bool) for d in DETECTORS}
        for d in ("base", "energia"):
            state[d] = [np.zeros((n, M), np.float32) for _ in range(3)]
        sm_s[:] = 0; sp_s[:] = 0
        fm = np.zeros((n, M), bool); fp = np.zeros((n, M), bool)
        for t in range(ep * EPOCH, (ep + 1) * EPOCH):
            o = obs[:, :, t]
            sm_s = np.maximum(0.0, sm_s - kk * (o + 0.47))
            sp_s = np.maximum(0.0, sp_s + kk * (o - 0.47))
            fm |= sm_s > hs_sym[0]
            fp |= sp_s > hs_sym[1]
            for d in DETECTORS:
                sm, sp, age = state[d]
                if d.startswith("base"):
                    sm = np.maximum(0.0, sm - kk * (o + 0.47))
                    sp = np.maximum(0.0, sp + kk * (o - 0.47))
                    age = np.where(sp > 0, age + 1, 0)
                    fire = (sm > pars[d][0]) | \
                        ((sp > pars[d][1]) & (age <= 12))
                    state[d] = [sm, sp, age]
                else:
                    e = np.maximum(0.0, sm + (np.abs(o) - pars[d][1]))
                    fire = e > pars[d][0]
                    state[d] = [e, sp, age]
                new = fire & ~fired[d]
                gross[d] += np.where(fired[d] | new, 0.0,
                                     manip_all[:, :, t])
                fired[d] |= fire
        for d in DETECTORS:
            alarm[d][:, :, ep] = fired[d]
        sym_m[:, :, ep] = fm
        sym_p[:, :, ep] = fp
    for d in DETECTORS:
        gross[d] = gross[d] * GAIN_SUM
    return alarm, sym_m, sym_p, gross


def run_scenario(args):
    name, kk, hs, hs_sym, cal = args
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
               "alarme_honesto": []} for d in DETECTORS}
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
            residuals_fast(obs), manip_all, kk, hs, hs_sym, cal)
        am, ap = sym_m.astype(float), sym_p.astype(float)
        f_low = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
        f_high = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
        dmult = degrau_d(np.maximum(0.0, f_low - f_high))
        g = GROUP if fab_ops == GROUP else [0]
        for det in DETECTORS:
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
    for det in DETECTORS:
        out[det] = {k: float(np.concatenate(
            [np.atleast_1d(x) for x in v]).mean())
            for k, v in acc[det].items()}
    return name, out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk, hs, _ = calibrate_residual()
    _, hs_sym, _ = calibrate_symmetric()
    cal = calibrate_energy(kk, hs)
    names = ["fab_iid", "regime_parcial_rho05", "regime_comum"] \
        + list(STRATEGIES)
    with Pool(4) as pool:
        scen = dict(pool.map(run_scenario,
                             [(nm, kk, hs, hs_sym, cal)
                              for nm in names]))
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN,
           "M": M, "horizonte_janelas": HP, "sigma": SG,
           "calibracao_fa_igual": cal, "detectores": {}}
    for det in DETECTORS:
        fab = scen["fab_iid"][det]
        scale = fab["focal_bruto"] / fab["focal_unidades"]
        entry = {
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
        for nm in STRATEGIES:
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
        res["detectores"][det] = entry
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
