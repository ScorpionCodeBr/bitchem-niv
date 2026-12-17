"""BitChem rodada 2026-12-15 20:13 -03: base contemporanea de pares.

Proximo passo nomeado as 19:43: integral com reembolso de base
fixa zerou honesto e regime comum e fechou o lento (p=0,125
-0,73), mas regime parcial reprova (4,167, 3,2x o binario) e
honesto no conluio paga 0,865 -- a base fixa nao se move com o
ambiente. Hipotese declarada: cobrar por epoca w_i menos a
mediana (variante: quantil 0,75) de w dos outros 20 operadores
no mesmo painel/epoca, w = q_integral * degrau_d, escala a
dissuasao igual no fab iid, mesma grade/pareados de 17:43-19:43,
contra reembolso de base fixa e binario c=1,06. Criterio nomeado
as 19:43: regime parcial perto de ~1,3 com p=0,125 <= 0 e
honesto no conluio ~0,1-0,2 => base de pares vira a forma de
cobranca e a pergunta seguinte e captura da mediana (conluio de
11 em 21); se o lento reabrir, a mediana absorve o sinal do
fabricante junto com o regime. Cobranca negativa = reembolso,
financiado pelo pool. Hipotese declarada, nao evidencia; marco
zero intacto.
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
from alarm_energy import STRATEGIES
from alarm_energy_continuous import calibrate, panel_events
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_energy_peers_2026-12-15.json")
RAW = ("binario_c106", "integral", "excedente_h2",
       "integral_pares_mediana", "integral_pares_q75")
NAMES = ["fab_iid", "honesto", "regime_parcial_rho05",
         "regime_comum", "controle_conluio25", "alternado_q20",
         "intensidade_p125", "rotacao_k2"]


def run_scenario(args):
    name, kk, hs_sym, cal = args
    rng = np.random.default_rng(20261215)
    rng_adv = np.random.default_rng(777)
    if name == "fab_iid":
        fab_ops = [0]
    elif name.startswith("regime") or name == "honesto":
        fab_ops = []
    else:
        fab_ops = GROUP
    kind, par = STRATEGIES.get(name, (name, None))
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
        alarm, q, sym_m, sym_p, gross_bin, gross_full = panel_events(
            residuals_fast(obs), manip_all, kk, hs_sym,
            cal["c"], cal["h_binario"])
        am, ap = sym_m.astype(float), sym_p.astype(float)
        f_low = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
        f_high = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
        dmult = degrau_d(np.maximum(0.0, f_low - f_high))
        g = GROUP if fab_ops == GROUP else [0]
        u_bin, _ = units(alarm)
        w_int = q["integral"].astype(float) * dmult
        peer = {}
        for nm_, qq in (("integral_pares_mediana", 0.5),
                        ("integral_pares_q75", 0.75)):
            base = np.empty_like(w_int)
            for i in range(M):
                others = np.delete(w_int, i, axis=1)
                base[:, i, :] = np.quantile(others, qq, axis=1)
            peer[nm_] = w_int - base
        charges = {"binario_c106": u_bin,
                   "integral": q["integral"],
                   "excedente_h2": q["excedente_h2"]}
        for f in RAW:
            w = peer[f] if f in peer else charges[f].astype(float) * dmult
            gross = gross_bin if f == "binario_c106" else gross_full
            acc[f]["grupo_ep"].append(w[:, g].mean(axis=1))
            acc[f]["honesto_ep"].append(w[:, HONEST].mean(axis=1))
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
    """Unidades totais (10 epocas) por papel, ja com reembolso."""
    if form in RAW:
        s = scen[name][form]
        return (sum(s["grupo_ep"]), sum(s["honesto_ep"]),
                sum(s["focal_ep"]), s["grupo_bruto"], s["focal_bruto"])
    raw = "integral" if form.startswith("integral") else "excedente_h2"
    s = scen[name][raw]
    b = bases[raw + ("_epoca" if form.endswith("epoca") else "_escalar")]
    if isinstance(b, list):
        tot_b = sum(b)
    else:
        tot_b = b * EP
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
    bases = {}
    for raw in ("integral", "excedente_h2"):
        b_ep = scen["honesto"][raw]["honesto_ep"]
        bases[raw + "_epoca"] = b_ep
        bases[raw + "_escalar"] = float(np.mean(b_ep))
    forms = ["binario_c106", "integral", "integral_reemb_epoca",
             "integral_pares_mediana", "integral_pares_q75"]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN,
           "M": M, "horizonte_janelas": HP, "sigma": SG,
           "calibracao": cal,
           "base_honesta": {
               k: ([round(x, 4) for x in v] if isinstance(v, list)
                   else round(v, 4)) for k, v in bases.items()},
           "formas": {}}
    for f in forms:
        _, _, fab_units, _, fab_gross = form_units(
            scen, "fab_iid", f, bases)
        scale = fab_gross / fab_units
        _, hon_units, _, _, _ = form_units(scen, "honesto", f, bases)
        _, _, regp_units, _, _ = form_units(
            scen, "regime_parcial_rho05", f, bases)
        _, _, regc_units, _, _ = form_units(
            scen, "regime_comum", f, bases)
        entry = {
            "escala_unidade": round(scale, 6),
            "fab_iid_bruto": round(fab_gross, 4),
            "fab_iid_unidades": round(fab_units, 4),
            "confisco_honesto_fora_regime": round(scale * hon_units, 4),
            "confisco_regime_parcial": round(scale * regp_units, 4),
            "confisco_regime_comum": round(scale * regc_units, 4),
            "estrategias": {}}
        for nm in NAMES[4:]:
            g_units, h_units, _, g_gross, _ = form_units(
                scen, nm, f, bases)
            conf = scale * g_units
            entry["estrategias"][nm] = {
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
