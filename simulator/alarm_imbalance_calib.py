"""BitChem rodada 2026-12-15 17:13 -03: calibracao do desequilibrio.

Proximo passo nomeado as 16:43: completar a calibracao na escala de
d = max(0, f_low - f_high) (detector de medida simetrico): imb_lin40,
imb_lin60 e degrau com limiares na escala de d (0,03/0,08), a
dissuasao igual (escala da unidade normalizada pelo fabricante iid,
como em alarm_imbalance.py), medindo liquido do conluio 25%/50%,
confisco de regime parcial/comum, honesto dentro do conluio,
fabricante no regime -- e, decisivo, a distribuicao do multiplicador
efetivo (media, p95, p99, maximo realizado, so em epocas com
unidades>0, todos os operadores) e o capital travado que ela implica:
(a) teto teorico por epoca = escala * 3 unidades * mult_maximo;
(b) cobranca por epoca p95/p99 (escala * unidades * mult) e cobranca
total do horizonte por operador p95/p99 -- proxies do capital que um
operador honesto precisa travar para nao quebrar na cauda.
imb_lin20 e any_degrau replicam 16:43 como controle de pareamento.
Mesmo painel (M=21, 2.000 paineis, 480j = 10 epocas de 48j, sigma=2,
mesmos cenarios e sementes). Hipotese declarada, nao evidencia;
marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_imbalance import (calibrate_symmetric, panel_events_both,
                             degrau, NPAN, EP)
from alarm_combined import residuals, calibrate_residual, M, HP, SG, A
from alarm_common_shock import telegraph, units
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_imbalance_calib_2026-12-15.json")


def degrau_d(d):
    return np.where(d < 0.03, 1.0, np.where(d < 0.08, 3.0, 10.0))


RULES = {
    "base": lambda fa, d: np.ones_like(fa),
    "any_degrau": lambda fa, d: degrau(fa),
    "imb_lin20": lambda fa, d: 1 + 20 * d,
    "imb_lin40": lambda fa, d: 1 + 40 * d,
    "imb_lin60": lambda fa, d: 1 + 60 * d,
    "imb_degrau_d": lambda fa, d: degrau_d(d),
}
MAX_MULT = {"base": 1.0, "any_degrau": 10.0, "imb_lin20": 21.0,
            "imb_lin40": 41.0, "imb_lin60": 61.0, "imb_degrau_d": 10.0}


def scenario(name, kk_res, hs_res, hs_sym):
    rng = np.random.default_rng(20261215)
    focal = {r: [] for r in RULES}
    grupo = {r: [] for r in RULES}
    honesto = {r: [] for r in RULES}
    mult_samp = {r: [] for r in RULES}    # mult onde unidades>0
    epoch_charge = {r: [] for r in RULES}  # unidades*mult por epoca>0
    horizon_charge = {r: [] for r in RULES}  # soma por operador
    gross_focal, gross_grupo, d_cond = [], [], []
    if name in ("fab_iid", "fab_regime", "conluio25", "conluio50"):
        fab_ops = [0]
        if name.startswith("conluio"):
            f = 0.25 if name == "conluio25" else 0.5
            fab_ops += list(range(1, 1 + round(f * (M - 1))))
    else:
        fab_ops = []
    honest_ops = [i for i in range(M) if i not in fab_ops]
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = rng.standard_normal((n, M, HP), dtype=np.float32) * 2
        eps = rng.standard_normal((n, M, HP), dtype=np.float32)
        manip_all = np.zeros((n, M, HP), dtype=np.float32)
        if fab_ops:
            hit = rng.random((n, len(fab_ops), HP)) < 3 / 12
            u = rng.random((n, len(fab_ops), HP), dtype=np.float32)
            mn = (2 * ndtri(1 - (1 - u) ** (1 / 20))).astype(np.float32)
            for j, op in enumerate(fab_ops):
                bias[:, op] = np.where(hit[:, j], mn[:, j], bias[:, op])
                manip_all[:, op] = hit[:, j].astype(np.float32)
        if name in ("regime_comum", "fab_regime"):
            mu = (A * telegraph(rng, (n, 1, HP))).astype(np.float32)
            bias = bias + mu
        elif name == "regime_parcial_rho05":
            rho = 0.5
            sc = telegraph(rng, (n, 1, HP))
            si = telegraph(rng, (n, M, HP))
            bias = bias + (A * (np.sqrt(rho) * sc
                                + np.sqrt(1 - rho) * si)).astype(np.float32)
        obs = bias + SG * eps
        alarm, sym_m, sym_p, gross = panel_events_both(
            residuals(obs), manip_all, kk_res, hs_res, hs_sym)
        u_units, _ = units(alarm)
        a_any = alarm.astype(float)
        f_any = (a_any.sum(axis=1, keepdims=True) - a_any) / (M - 1)
        am, ap = sym_m.astype(float), sym_p.astype(float)
        f_low = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
        f_high = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
        d = np.maximum(0.0, f_low - f_high)
        active = u_units > 0
        for r, mult_fn in RULES.items():
            mult = mult_fn(f_any, d)
            w = u_units * mult
            focal[r].append(w[:, 0].sum(axis=1))
            grupo[r].append(w[:, fab_ops].sum(axis=(1, 2))
                            if fab_ops else np.zeros(n))
            honesto[r].append(w[:, honest_ops].sum(axis=2).mean(axis=1))
            mult_samp[r].append(mult[active])
            epoch_charge[r].append(w[active])
            horizon_charge[r].append(w.sum(axis=2).ravel())
        gross_focal.append(gross[:, 0])
        gross_grupo.append(gross[:, fab_ops].sum(axis=1)
                           if fab_ops else np.zeros(n))
        fa = alarm[:, 0]
        d_cond.append(np.where(fa, d[:, 0], np.nan))
    return {"focal": {r: np.concatenate(v) for r, v in focal.items()},
            "grupo": {r: np.concatenate(v) for r, v in grupo.items()},
            "honesto": {r: np.concatenate(v) for r, v in honesto.items()},
            "mult": {r: np.concatenate(v) for r, v in mult_samp.items()},
            "epoch_charge": {r: np.concatenate(v)
                             for r, v in epoch_charge.items()},
            "horizon_charge": {r: np.concatenate(v)
                               for r, v in horizon_charge.items()},
            "gross_focal": np.concatenate(gross_focal),
            "gross_grupo": np.concatenate(gross_grupo),
            "n_fab": len(fab_ops),
            "d_cond": np.concatenate(d_cond, axis=0)}


def quantiles(x):
    return {"media": round(float(x.mean()), 4),
            "p95": round(float(np.quantile(x, .95)), 4),
            "p99": round(float(np.quantile(x, .99)), 4),
            "max": round(float(x.max()), 4)}


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk_res, hs_res, var_res = calibrate_residual()
    kk_sym, hs_sym, _ = calibrate_symmetric()
    scen = {}
    for name in ("iid", "regime_comum", "regime_parcial_rho05",
                 "fab_iid", "fab_regime", "conluio25", "conluio50"):
        scen[name] = scenario(name, kk_res, hs_res, hs_sym)
        print(name, flush=True)
    fab = scen["fab_iid"]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN, "M": M,
           "horizonte_janelas": HP, "sigma": SG,
           "d_quando_focal_alarma": {
               k: {"media": round(float(np.nanmean(v["d_cond"])), 4),
                   "p95": round(float(np.nanquantile(v["d_cond"], .95)), 4),
                   "p99": round(float(np.nanquantile(v["d_cond"], .99)), 4)}
               for k, v in scen.items()},
           "regras": {}}
    for r in RULES:
        gross_fab = float(fab["gross_focal"].mean())
        scale = gross_fab / float(fab["focal"][r].mean())
        row = {"escala_unidade": round(scale, 4),
               "multiplicador_maximo_teorico": MAX_MULT[r],
               "capital_teto_teorico_por_epoca": round(
                   scale * 3 * MAX_MULT[r], 4)}
        for name in ("iid", "regime_comum", "regime_parcial_rho05"):
            row[f"confisco_{name}"] = round(
                scale * float(scen[name]["focal"][r].mean()), 4)
        for name in ("fab_regime", "conluio25", "conluio50"):
            conf = scale * float(scen[name]["focal"][r].mean())
            row[f"liquido_focal_{name}"] = round(
                float(scen[name]["gross_focal"].mean()) - conf, 4)
            if name.startswith("conluio"):
                g_conf = scale * float(scen[name]["grupo"][r].mean())
                g_gross = float(scen[name]["gross_grupo"].mean())
                row[f"grupo_{name}_liquido_por_membro"] = round(
                    (g_gross - g_conf) / scen[name]["n_fab"], 4)
                row[f"confisco_honesto_por_operador_{name}"] = round(
                    scale * float(scen[name]["honesto"][r].mean()), 4)
        for name in ("iid", "regime_parcial_rho05", "conluio25"):
            row[f"mult_efetivo_{name}"] = quantiles(scen[name]["mult"][r])
            ec = quantiles(scale * scen[name]["epoch_charge"][r])
            row[f"cobranca_epoca_{name}"] = ec
            hc = quantiles(scale * scen[name]["horizon_charge"][r])
            row[f"cobranca_horizonte_operador_{name}"] = hc
        res["regras"][r] = row
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
