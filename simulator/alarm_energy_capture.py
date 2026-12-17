"""BitChem rodada 2026-12-15 20:43 -03: captura da mediana.

Proximo passo nomeado as 20:13: a base de pares (integral menos
mediana contemporanea dos outros 20) passou no criterio com
conluio de 6 em 21 (regime parcial 1,153; p=0,125 -0,12; honesto
no conluio 0,206), mas a mediana so e honesta enquanto o conluio
for minoria. Hipotese declarada: com 11 fabricantes em 21 a
mediana dos outros 20 passa a ser fabricante e a dissuasao
desaba / o honesto paga. Mesma grade/pareados de 20:13 (M=21,
2.000 paineis, 480j = 10 epocas de 48j, sigma=2, c=1,06,
h=38,33), forma integral - mediana dos pares, estrategias
controle e p=0,125, conluio de 6 (replica), 8, 10 e 11; escala a
dissuasao igual recalculada no fab iid (deve replicar 0,007399).
Controles na mesma corrida: binario c=1,06 e integral com
reembolso de base fixa por epoca, para separar captura da base
de simples maioria fabricante. Criterio nomeado as 20:13: se com
11 o liquido do p=0,125 ficar positivo ou o honesto passar de
~1, a mediana pura nao sobrevive a maioria fabricante e o ataque
seguinte e a mistura mediana contemporanea com teto de base fixa
(base = min(mediana dos pares, base fixa honesta x fator)); se
segurar, a franquia calibrada sobre a mediana (zerar os 0,444 do
honesto em tempo calmo) vira o ataque seguinte. Cobranca
negativa = reembolso, financiado pelo pool. Hipotese declarada,
nao evidencia; marco zero intacto.
"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from alarm_epoch import EPOCH
from alarm_imbalance import calibrate_symmetric, NPAN, EP
from alarm_combined import calibrate_residual, M, HP, SG
from alarm_common_shock import units
from alarm_adversary_d import residuals_fast, degrau_d
from alarm_energy import STRATEGIES
from alarm_energy_continuous import calibrate, panel_events
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_energy_capture_2026-12-15.json")
RAW = ("binario_c106", "integral", "integral_pares_mediana")
SIZES = (6, 8, 10, 11)
STRATS = ("controle_conluio25", "intensidade_p125")
NAMES = (["fab_iid", "honesto"]
         + [f"{s}_g{g}" for g in SIZES for s in STRATS])


def run_scenario(args):
    name, kk, hs_sym, cal = args
    rng = np.random.default_rng(20261215)
    rng_adv = np.random.default_rng(777)
    if name == "fab_iid":
        fab_ops = [0]
        kind, par = "fab_iid", None
    elif name == "honesto":
        fab_ops = []
        kind, par = "honesto", None
    else:
        strat, gtag = name.rsplit("_g", 1)
        fab_ops = list(range(int(gtag)))
        kind, par = STRATEGIES[strat]
    honest = [i for i in range(M) if i not in fab_ops] or list(range(M))
    acc = {f: {"grupo_ep": [], "honesto_ep": [], "focal_ep": [],
               "grupo_bruto": [], "focal_bruto": []} for f in RAW}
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
            for j, op in enumerate(fab_ops):
                bias[:, op] = np.where(hit[:, j], mn[:, j], bias[:, op])
                bias[:, op] = np.where(high[:, j], mx[:, j], bias[:, op])
                manip_all[:, op] = hit[:, j].astype(np.float32)
        obs = bias + SG * eps
        alarm, q, sym_m, sym_p, gross_bin, gross_full = panel_events(
            residuals_fast(obs), manip_all, kk, hs_sym,
            cal["c"], cal["h_binario"])
        am, ap = sym_m.astype(float), sym_p.astype(float)
        f_low = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
        f_high = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
        dmult = degrau_d(np.maximum(0.0, f_low - f_high))
        g = fab_ops if fab_ops else [0]
        u_bin, _ = units(alarm)
        w_int = q["integral"].astype(float) * dmult
        base = np.empty_like(w_int)
        for i in range(M):
            others = np.delete(w_int, i, axis=1)
            base[:, i, :] = np.quantile(others, 0.5, axis=1)
        charges = {"binario_c106": u_bin.astype(float) * dmult,
                   "integral": w_int,
                   "integral_pares_mediana": w_int - base}
        for f in RAW:
            w = charges[f]
            gross = gross_bin if f == "binario_c106" else gross_full
            acc[f]["grupo_ep"].append(w[:, g].mean(axis=1))
            acc[f]["honesto_ep"].append(w[:, honest].mean(axis=1))
            acc[f]["focal_ep"].append(w[:, 0])
            acc[f]["grupo_bruto"].append(gross[:, g].mean(axis=1))
            acc[f]["focal_bruto"].append(gross[:, 0])
    out = {}
    for f in RAW:
        out[f] = {}
        for k, v in acc[f].items():
            arr = np.concatenate(v, axis=0)
            out[f][k] = (arr.mean(axis=0).tolist() if arr.ndim == 2
                         else float(arr.mean()))
    return name, out


def form_units(scen, name, form, bases):
    if form in RAW:
        s = scen[name][form]
        return (sum(s["grupo_ep"]), sum(s["honesto_ep"]),
                sum(s["focal_ep"]), s["grupo_bruto"], s["focal_bruto"])
    s = scen[name]["integral"]  # integral_reemb_epoca
    tot_b = sum(bases["integral_epoca"])
    return (sum(s["grupo_ep"]) - tot_b, sum(s["honesto_ep"]) - tot_b,
            sum(s["focal_ep"]) - tot_b, s["grupo_bruto"],
            s["focal_bruto"])


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk, hs, _ = calibrate_residual()
    _, hs_sym, _ = calibrate_symmetric()
    cal = calibrate(kk, hs)
    with Pool(4) as pool:
        scen = dict(pool.map(run_scenario,
                             [(nm, kk, hs_sym, cal) for nm in NAMES]))
    bases = {"integral_epoca": scen["honesto"]["integral"]["honesto_ep"]}
    forms = ["binario_c106", "integral_reemb_epoca",
             "integral_pares_mediana"]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN,
           "M": M, "horizonte_janelas": HP, "sigma": SG,
           "calibracao": cal, "tamanhos_conluio": list(SIZES),
           "formas": {}}
    for f in forms:
        _, _, fab_units, _, fab_gross = form_units(
            scen, "fab_iid", f, bases)
        scale = fab_gross / fab_units
        _, hon_units, _, _, _ = form_units(scen, "honesto", f, bases)
        entry = {"escala_unidade": round(scale, 6),
                 "fab_iid_bruto": round(fab_gross, 4),
                 "fab_iid_unidades": round(fab_units, 4),
                 "confisco_honesto_fora_regime": round(
                     scale * hon_units, 4),
                 "por_tamanho": {}}
        for g in SIZES:
            entry["por_tamanho"][str(g)] = {}
            for strat in STRATS:
                g_units, h_units, _, g_gross, _ = form_units(
                    scen, f"{strat}_g{g}", f, bases)
                conf = scale * g_units
                entry["por_tamanho"][str(g)][strat] = {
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
