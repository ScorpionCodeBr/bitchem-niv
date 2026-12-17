"""BitChem rodada 2026-12-15 19:13 -03: confisco continuo.

Proximo passo nomeado as 18:43: a varredura de c mostrou fronteira
estrutural do limiar binario (baixar c ajuda o lento mas nao fecha e
o regime paga 2,1x). Hipotese declarada antes de rodar: trocar o
degrau binario (alarme -> unidades escalada_janela5) por cobranca
continua proporcional a estatistica acumulada de energia+memoria
(e = max(0, e+|r|-c), c=1,06 x E|r| honesto, o joelho de 18:43),
sem limiar binario, fecha o lento (quem colhe devagar acumula e
sub-limiar e paga proporcional desde o inicio) sem passar do
confisco de regime da fronteira binaria (~1,07-1,30 parcial).
Risco declarado: honesto tambem tem e>0 parte do tempo; cobranca
continua vira imposto sobre todo mundo e o regime, com energia
alta sustentada, pode pagar mais que no degrau.

Formas de cobranca por epoca (q substitui as unidades binarias;
multiplicador degrau_d intacto; bruto SEM truncamento por alarme,
porque nao ha alarme que exclua -- o fabricante colhe a epoca
inteira e a cobranca tem de compensar):
  integral:     q = media de e_t na epoca
  final:        q = e no fim da epoca
  excedente_h2: q = media de max(0, e_t - h/2), h = limiar binario
                de 18:43 em c=1,06 (38,33)
  excedente_h:  q = media de max(0, e_t - h)
Controle: binario c=1,06 replicado no mesmo codigo (deve reproduzir
18:43: escala 0,077, p125 +0,99, rotacao +0,67, regime parcial
1,296). Escala de cada forma a dissuasao igual no fab iid (liquido
zero). Mesmos paineis pareados/sementes (M=21, 2.000 paineis,
480j=10 epocas de 48j, sigma=2). Hipotese declarada, nao
evidencia; marco zero intacto.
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
       / "alarm_energy_continuous_2026-12-15.json")
FORMS = ("binario_c106", "integral", "final",
         "excedente_h2", "excedente_h")
NAMES = ["fab_iid", "regime_parcial_rho05", "regime_comum",
         "controle_conluio25", "alternado_q20",
         "intensidade_p125", "rotacao_k2"]


def calibrate(kk, hs):
    r = honest_residuals()
    fa = alarm_rate_1d(r, "base", hs, kk)
    eabs = float(np.abs(r).mean())
    c = 1.06 * eabs
    lo, hi = 1.0, 200.0
    for _ in range(20):
        mid = 0.5 * (lo + hi)
        if alarm_rate_1d(r, "energia_memoria", (mid, c), kk) > fa:
            lo = mid
        else:
            hi = mid
    h = 0.5 * (lo + hi)
    return {"fa_base_epoca": round(fa, 4),
            "e_abs_honesto": round(eabs, 4), "c": round(c, 4),
            "h_binario": round(h, 4)}


def panel_events(obs, manip_all, kk, hs_sym, c, h):
    n = obs.shape[0]
    alarm = np.zeros((n, M, EP), bool)
    q = {f: np.zeros((n, M, EP), np.float32) for f in FORMS[1:]}
    gross_bin = np.zeros((n, M))
    sym_m = np.zeros((n, M, EP), bool)
    sym_p = np.zeros((n, M, EP), bool)
    e_state = np.zeros((n, M), np.float32)
    sm_s = np.zeros((n, M), np.float32)
    sp_s = np.zeros((n, M), np.float32)
    for ep in range(EP):
        fired = np.zeros((n, M), bool)
        sm_s[:] = 0; sp_s[:] = 0
        fm = np.zeros((n, M), bool); fp = np.zeros((n, M), bool)
        acc_int = np.zeros((n, M), np.float32)
        acc_h2 = np.zeros((n, M), np.float32)
        acc_h = np.zeros((n, M), np.float32)
        for t in range(ep * EPOCH, (ep + 1) * EPOCH):
            o = obs[:, :, t]
            sm_s = np.maximum(0.0, sm_s - kk * (o + 0.47))
            sp_s = np.maximum(0.0, sp_s + kk * (o - 0.47))
            fm |= sm_s > hs_sym[0]
            fp |= sp_s > hs_sym[1]
            e_state = np.maximum(0.0, e_state + (np.abs(o) - c))
            fire = e_state > h
            new = fire & ~fired
            gross_bin += np.where(fired | new, 0.0, manip_all[:, :, t])
            fired |= fire
            acc_int += e_state
            acc_h2 += np.maximum(0.0, e_state - h / 2)
            acc_h += np.maximum(0.0, e_state - h)
        alarm[:, :, ep] = fired
        q["integral"][:, :, ep] = acc_int / EPOCH
        q["final"][:, :, ep] = e_state
        q["excedente_h2"][:, :, ep] = acc_h2 / EPOCH
        q["excedente_h"][:, :, ep] = acc_h / EPOCH
        sym_m[:, :, ep] = fm
        sym_p[:, :, ep] = fp
    gross_full = manip_all.sum(axis=2) * GAIN_SUM
    return alarm, q, sym_m, sym_p, gross_bin * GAIN_SUM, gross_full


def run_scenario(args):
    name, kk, hs_sym, cal = args
    rng = np.random.default_rng(20261215)
    rng_adv = np.random.default_rng(777)
    if name == "fab_iid":
        fab_ops = [0]
    elif name.startswith("regime"):
        fab_ops = []
    else:
        fab_ops = GROUP
    kind, par = STRATEGIES.get(name, (name, None))
    acc = {f: {"grupo_unidades": [], "grupo_bruto": [],
               "honesto_unidades": [], "focal_unidades": [],
               "focal_bruto": []} for f in FORMS}
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = rng.standard_normal((n, M, HP), dtype=np.float32) * 2
        eps = rng.standard_normal((n, M, HP), dtype=np.float32)
        manip_all = np.zeros((n, M, HP), dtype=np.float32)
        if fab_ops:
            hit_u = rng.random((n, len(fab_ops), HP))
            # guarda numerica: u=0 (ou cast p/ 1.0) da ndtri(0/1)=+-inf;
            # binario era imune, continuo nao. Clip nao
            # muda painel algum alem desses sorteios raros (replica
            # binaria abaixo confere).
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
        charges = {"binario_c106": u_bin}
        charges.update(q)
        for f in FORMS:
            w = charges[f].astype(float) * dmult
            gross = gross_bin if f == "binario_c106" else gross_full
            acc[f]["grupo_unidades"].append(
                w[:, g].sum(axis=(1, 2)) / len(g))
            acc[f]["grupo_bruto"].append(
                gross[:, g].sum(axis=1) / len(g))
            acc[f]["honesto_unidades"].append(
                w[:, HONEST].sum(axis=2).mean(axis=1))
            acc[f]["focal_unidades"].append(w[:, 0].sum(axis=1))
            acc[f]["focal_bruto"].append(gross[:, 0])
    out = {}
    for f in FORMS:
        out[f] = {k: float(np.concatenate(
            [np.atleast_1d(x) for x in v]).mean())
            for k, v in acc[f].items()}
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
           "calibracao": cal, "formas": {}}
    for f in FORMS:
        fab = scen["fab_iid"][f]
        scale = fab["focal_bruto"] / fab["focal_unidades"]
        entry = {
            "escala_unidade": round(scale, 6),
            "fab_iid_bruto": round(fab["focal_bruto"], 4),
            "fab_iid_unidades": round(fab["focal_unidades"], 4),
            "confisco_regime_parcial": round(
                scale * scen["regime_parcial_rho05"][f]
                ["focal_unidades"], 4),
            "confisco_regime_comum": round(
                scale * scen["regime_comum"][f]["focal_unidades"], 4),
            "estrategias": {}}
        for nm in NAMES[3:]:
            s = scen[nm][f]
            conf = scale * s["grupo_unidades"]
            entry["estrategias"][nm] = {
                "bruto_por_membro": round(s["grupo_bruto"], 4),
                "confisco_por_membro": round(conf, 4),
                "liquido_por_membro": round(s["grupo_bruto"] - conf, 4),
                "confisco_honesto_por_operador": round(
                    scale * s["honesto_unidades"], 4)}
        res["formas"][f] = entry
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
