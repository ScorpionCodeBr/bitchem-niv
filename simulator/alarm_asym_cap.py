"""BitChem rodada 2026-12-15 21:43 -03: teto condicionado a assimetria.

Proximo passo nomeado as 21:13: o teto escalar sobre a mediana dos
pares nao separa regime de captura (mediana em regime ~3,21x a base
fixa honesta vs ~2,28x sob captura p=0,125 com 11). Hipotese
declarada: base = min(mediana dos pares, 1,0 x base fixa honesta da
epoca) SOMENTE onde a assimetria dos pares (f_low - f_high, a mesma
do degrau_d, por operador-epoca) passa de um limiar; mediana pura
fora disso. Limiar principal: mediana honesta da assimetria;
sensibilidade declarada nos quantis honestos 0,75/0,9 na mesma
corrida (limiares medidos numa passada honesta previa, mesma
semente). Mesma grade/pareados de 20:13-21:13 (M=21, 2.000
paineis, 480j = 10 epocas de 48j, sigma=2, c=1,06, h=38,33),
escala a dissuasao igual recalculada no fab iid por forma.
Cenarios: honesto, regime parcial rho=0,5, conluio de 6 e 11
(controle e p=0,125) e alternado comprando simetria com 11
(q=0,10 e q=0,20, o decisivo); controles mediana pura e mistura
f=1,0 de 21:13 na mesma corrida. Criterio nomeado as 21:13:
p=0,125@11 <= 0 E regime parcial <= ~1,3 E honesto no conluio de 6
<= ~0,3 E alternado@11 <= 0 => teto condicionado vira a forma e o
ataque seguinte e a franquia calibrada sobre ele; se reprovar,
teto de participacao por grupo/operador entra como peca
estrutural. Cobranca negativa = reembolso, financiado pelo pool.
Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from alarm_imbalance import calibrate_symmetric, NPAN
from alarm_combined import calibrate_residual, M, HP, SG, A
from alarm_common_shock import telegraph
from alarm_adversary_d import residuals_fast, degrau_d
from alarm_energy import STRATEGIES
from alarm_energy_continuous import calibrate, panel_events
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_asym_cap_2026-12-15.json")
QUANTILES = (0.5, 0.75, 0.9)
RAW = ("integral", "integral_pares_mediana", "mistura_f100") + tuple(
    f"teto_cond_q{int(q * 100)}" for q in QUANTILES)
NAMES = ["fab_iid", "honesto", "regime_parcial_rho05",
         "controle_conluio25_g6", "controle_conluio25_g11",
         "intensidade_p125_g6", "intensidade_p125_g11",
         "alternado_q10_g11", "alternado_q20_g11"]


def run_scenario(args):
    name, kk, hs_sym, cal, base_ep, thresholds = args
    rng = np.random.default_rng(20261215)
    rng_adv = np.random.default_rng(777)
    if name == "fab_iid":
        fab_ops = [0]
        kind, par = "fab_iid", None
    elif name in ("honesto", "regime_parcial_rho05"):
        fab_ops = []
        kind, par = name, None
    else:
        strat, gtag = name.rsplit("_g", 1)
        fab_ops = list(range(int(gtag)))
        kind, par = STRATEGIES[strat]
    honest = [i for i in range(M) if i not in fab_ops] or list(range(M))
    acc = {f: {"grupo_ep": [], "honesto_ep": [], "focal_ep": [],
               "grupo_bruto": [], "focal_bruto": []} for f in RAW}
    cap = (None if base_ep is None
           else np.asarray(base_ep, dtype=float)[None, None, :])
    asym_samples = []
    bite = {f"teto_cond_q{int(q * 100)}": [] for q in QUANTILES}
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = rng.standard_normal((n, M, HP), dtype=np.float32) * 2
        eps = rng.standard_normal((n, M, HP), dtype=np.float32)
        manip_all = np.zeros((n, M, HP), dtype=np.float32)
        if fab_ops:
            hit_u = rng.random((n, len(fab_ops), HP))
            u = np.clip(rng.random((n, len(fab_ops), HP),
                                   dtype=np.float32), 1e-6, 1 - 1e-6)
            mn = (2 * ndtri(1 - (1 - u) ** (1 / 20))).astype(np.float32)
            high_u = rng_adv.random((n, len(fab_ops), HP))
            u2 = np.clip(rng_adv.random((n, len(fab_ops), HP),
                                        dtype=np.float32), 1e-6, 1 - 1e-6)
            mx = (-2 * ndtri(1 - (1 - u2) ** (1 / 20))).astype(np.float32)
            p_hit = par if kind == "intensidade" else 3 / 12
            hit = hit_u < p_hit
            high = np.zeros_like(hit)
            if kind == "alternado":
                high = high_u < par
                hit = hit & ~high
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
        obs = bias + SG * eps
        alarm, q, sym_m, sym_p, gross_bin, gross_full = panel_events(
            residuals_fast(obs), manip_all, kk, hs_sym,
            cal["c"], cal["h_binario"])
        am, ap = sym_m.astype(float), sym_p.astype(float)
        f_low = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
        f_high = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
        asym = f_low - f_high
        if thresholds is None:
            asym_samples.append(asym.ravel())
        dmult = degrau_d(np.maximum(0.0, asym))
        g = fab_ops if fab_ops else [0]
        w_int = q["integral"].astype(float) * dmult
        peer = np.empty_like(w_int)
        for i in range(M):
            others = np.delete(w_int, i, axis=1)
            peer[:, i, :] = np.quantile(others, 0.5, axis=1)
        charges = {"integral": w_int,
                   "integral_pares_mediana": w_int - peer}
        capped = peer if cap is None else np.minimum(peer, cap)
        charges["mistura_f100"] = w_int - capped
        for qi, quant in enumerate(QUANTILES):
            key = f"teto_cond_q{int(quant * 100)}"
            if thresholds is None:
                charges[key] = w_int - peer
            else:
                cond = asym > thresholds[qi]
                bite[key].append(float(cond.mean()))
                charges[key] = w_int - np.where(cond, capped, peer)
        for f in RAW:
            w = charges[f]
            acc[f]["grupo_ep"].append(w[:, g].mean(axis=1))
            acc[f]["honesto_ep"].append(w[:, honest].mean(axis=1))
            acc[f]["focal_ep"].append(w[:, 0])
            acc[f]["grupo_bruto"].append(gross_full[:, g].mean(axis=1))
            acc[f]["focal_bruto"].append(gross_full[:, 0])
    out = {}
    for f in RAW:
        out[f] = {}
        for k, v in acc[f].items():
            arr = np.concatenate(v, axis=0)
            out[f][k] = (arr.mean(axis=0).tolist() if arr.ndim == 2
                         else float(arr.mean()))
    extra = {}
    if asym_samples:
        all_asym = np.concatenate(asym_samples)
        extra["asym_quantis"] = [float(np.quantile(all_asym, qq))
                                 for qq in QUANTILES]
        extra["asym_media"] = float(all_asym.mean())
    if thresholds is not None:
        extra["fracao_epocas_com_teto"] = {
            k: float(np.mean(v)) for k, v in bite.items()}
    return name, out, extra


def form_units(scen, name, form):
    s = scen[name][form]
    return (sum(s["grupo_ep"]), sum(s["honesto_ep"]),
            sum(s["focal_ep"]), s["grupo_bruto"], s["focal_bruto"])


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk, hs, _ = calibrate_residual()
    _, hs_sym, _ = calibrate_symmetric()
    cal = calibrate(kk, hs)
    _, hon, extra = run_scenario(("honesto", kk, hs_sym, cal, None, None))
    base_ep = hon["integral"]["honesto_ep"]
    thresholds = extra["asym_quantis"]
    with Pool(4) as pool:
        results = pool.map(run_scenario,
                           [(nm, kk, hs_sym, cal, base_ep, thresholds)
                            for nm in NAMES])
    scen = {nm: out for nm, out, _ in results}
    extras = {nm: ex for nm, _, ex in results}
    forms = ["integral_pares_mediana", "mistura_f100"] + [
        f"teto_cond_q{int(q * 100)}" for q in QUANTILES]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN,
           "M": M, "horizonte_janelas": HP, "sigma": SG,
           "calibracao": cal,
           "base_fixa_honesta_epoca": [round(x, 4) for x in base_ep],
           "limiares_assimetria": [round(x, 4) for x in thresholds],
           "assimetria_honesta_media": round(extra["asym_media"], 4),
           "fracao_epocas_com_teto": {
               nm: {k: round(v, 4) for k, v in
                    extras[nm]["fracao_epocas_com_teto"].items()}
               for nm in NAMES},
           "formas": {}}
    for f in forms:
        _, _, fab_units, _, fab_gross = form_units(scen, "fab_iid", f)
        scale = fab_gross / fab_units
        _, hon_units, _, _, _ = form_units(scen, "honesto", f)
        _, _, regp_units, _, _ = form_units(
            scen, "regime_parcial_rho05", f)
        entry = {"escala_unidade": round(scale, 6),
                 "fab_iid_bruto": round(fab_gross, 4),
                 "fab_iid_unidades": round(fab_units, 4),
                 "confisco_honesto_fora_regime": round(
                     scale * hon_units, 4),
                 "confisco_regime_parcial": round(scale * regp_units, 4),
                 "cenarios": {}}
        for nm in NAMES[3:]:
            g_units, h_units, _, g_gross, _ = form_units(scen, nm, f)
            conf = scale * g_units
            entry["cenarios"][nm] = {
                "bruto_por_membro": round(g_gross, 4),
                "confisco_por_membro": round(conf, 4),
                "liquido_por_membro": round(g_gross - conf, 4),
                "confisco_honesto_por_operador": round(
                    scale * h_units, 4)}
        res["formas"][f] = entry
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
