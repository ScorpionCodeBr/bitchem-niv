"""BitChem rodada 2026-12-15 17:43 -03: adversario informado x degrau_d.

Proximo passo nomeado as 17:13: o conluio de 25% que conhece a regra
imb_degrau_d (mult 1 se d<0,03; 3 se d<0,08; 10 se d>=0,08, com
d=max(0,f_low-f_high) no detector simetrico de medida) tenta escapar:
(a) fabricando alarmes na cauda de cima para equilibrar f_high --
sacrificio dedicado (s dos 6 membros so fabricam alto, sem colher)
ou alternancia (todos colhem, mas com prob. q por janela fabricam
alto em vez de colher); (b) escalonando a colheita -- intensidade
menor (prob. de colheita por janela reduzida) ou rotacao (so k dos
6 ativos por epoca, rodando). Magnitude da fabricacao alta limitada
ao espelho simetrico da colheita (max20, mesma distribuicao de
|bias| do min20): o adversario nao ganha forca nova, so direcao.
Custo integral no grupo: liquido por membro original (6), incluindo
sacrificios que pagam fianca sem colher e janelas de colheita
perdidas. Escala da unidade calibrada no fabricante iid sob a mesma
regra (dissuasao igual, como em 17:13); controle replica 17:13
(mesmas sementes/desenhos no rng principal; sorteios extras do
adversario em rng separado). Mesmo painel M=21, 2.000 paineis,
480j=10 epocas de 48j, sigma=2. Grade do adversario declarada
antes; o melhor da grade e teto otimista (vies de selecao sobre
sementes pareadas), nao estrategia provada fora da grade.
Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from alarm_epoch import EPOCH, GAIN_SUM
from alarm_imbalance import calibrate_symmetric, NPAN, EP
from alarm_combined import calibrate_residual, M, HP, SG, A
from alarm_common_shock import telegraph, units
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "alarm_adversary_d_2026-12-15.json")
GROUP = list(range(6))          # focal + 5 = conluio "25%" de 17:13
HONEST = list(range(6, M))

# nome -> (tipo, parametro)
STRATEGIES = {
    "controle_conluio25": ("controle", None),
    "sacrificio_s1_q15": ("sacrificio", (1, 0.15)),
    "sacrificio_s1_q30": ("sacrificio", (1, 0.30)),
    "sacrificio_s1_q100": ("sacrificio", (1, 1.0)),
    "sacrificio_s2_q15": ("sacrificio", (2, 0.15)),
    "sacrificio_s2_q30": ("sacrificio", (2, 0.30)),
    "sacrificio_s2_q100": ("sacrificio", (2, 1.0)),
    "sacrificio_s3_q30": ("sacrificio", (3, 0.30)),
    "alternado_q05": ("alternado", 0.05),
    "alternado_q10": ("alternado", 0.10),
    "alternado_q20": ("alternado", 0.20),
    "intensidade_p125": ("intensidade", 0.125),
    "intensidade_p083": ("intensidade", 1 / 12),
    "intensidade_p0625": ("intensidade", 0.0625),
    "rotacao_k3": ("rotacao", 3),
    "rotacao_k2": ("rotacao", 2),
    "rotacao_k1": ("rotacao", 1),
}


def residuals_fast(obs):
    """obs_i - mediana dos outros 20 (identico a alarm_combined.
    residuals; particao em vez de sort+argsort, empates despreziveis)."""
    part = np.partition(obs, [9, 10, 11], axis=1)
    s9, s10, s11 = part[:, 9:10], part[:, 10:11], part[:, 11:12]
    med = np.where(obs < s10, 0.5 * (s10 + s11),
                   np.where(obs == s10, 0.5 * (s9 + s11),
                            0.5 * (s9 + s10)))
    return obs - med


def panel_events(obs, manip_all, kk, hs, hs_sym):
    n = obs.shape[0]
    alarm = np.zeros((n, M, EP), bool)
    sym_m = np.zeros((n, M, EP), bool)
    sym_p = np.zeros((n, M, EP), bool)
    gross = np.zeros((n, M))
    for e in range(EP):
        sm = np.zeros((n, M), np.float32)
        sp = np.zeros((n, M), np.float32)
        age = np.zeros((n, M), np.float32)
        fired = np.zeros((n, M), bool)
        fm = np.zeros((n, M), bool)
        fp = np.zeros((n, M), bool)
        for t in range(e * EPOCH, (e + 1) * EPOCH):
            o = obs[:, :, t]
            sm = np.maximum(0.0, sm - kk * (o + 0.47))
            sp = np.maximum(0.0, sp + kk * (o - 0.47))
            age = np.where(sp > 0, age + 1, 0)
            fire = (sm > hs[0]) | ((sp > hs[1]) & (age <= 12))
            new = fire & ~fired
            gross += np.where(fired | new, 0.0, manip_all[:, :, t])
            fired |= fire
            fm |= sm > hs_sym[0]
            fp |= sp > hs_sym[1]
        alarm[:, :, e] = fired
        sym_m[:, :, e] = fm
        sym_p[:, :, e] = fp
    return alarm, sym_m, sym_p, gross * GAIN_SUM


def degrau_d(d):
    return np.where(d < 0.03, 1.0, np.where(d < 0.08, 3.0, 10.0))


def run_scenario(args):
    name, kk_res, hs_res, hs_sym = args
    rng = np.random.default_rng(20261215)
    rng_adv = np.random.default_rng(777)   # sorteios so do adversario
    if name == "fab_iid":
        fab_ops = [0]
    elif name == "regime_parcial_rho05":
        fab_ops = []
    else:
        fab_ops = GROUP
    kind, par = STRATEGIES.get(name, (name, None))
    acc = {k: [] for k in ("grupo_unidades", "grupo_bruto",
                           "honesto_unidades", "focal_unidades",
                           "focal_bruto", "mult_grupo", "d_grupo",
                           "flow_grupo", "fhigh_grupo")}
    rates = {"alarme_grupo": [], "alarme_honesto": [],
             "sym_m_grupo": [], "sym_p_grupo": []}
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = rng.standard_normal((n, M, HP), dtype=np.float32) * 2
        eps = rng.standard_normal((n, M, HP), dtype=np.float32)
        manip_all = np.zeros((n, M, HP), dtype=np.float32)
        if fab_ops:
            hit_u = rng.random((n, len(fab_ops), HP))
            u = rng.random((n, len(fab_ops), HP), dtype=np.float32)
            mn = (2 * ndtri(1 - (1 - u) ** (1 / 20))).astype(np.float32)
            # extras do adversario (rng separado: controle replica 17:13)
            high_u = rng_adv.random((n, len(fab_ops), HP))
            u2 = rng_adv.random((n, len(fab_ops), HP), dtype=np.float32)
            mx = (-2 * ndtri(1 - (1 - u2) ** (1 / 20))).astype(np.float32)
            p_hit = par if kind == "intensidade" else 3 / 12
            hit = hit_u < p_hit
            high = np.zeros_like(hit)
            if kind == "sacrificio":
                s, q = par
                high[:, len(fab_ops) - s:] = \
                    high_u[:, len(fab_ops) - s:] < q
                hit[:, len(fab_ops) - s:] = False
            elif kind == "alternado":
                high = high_u < par
                hit = hit & ~high
            elif kind == "rotacao":
                k = par
                active = np.zeros((len(fab_ops), HP), bool)
                for e in range(EP):
                    for j in range(len(fab_ops)):
                        if (j + e) % len(fab_ops) < k:
                            active[j, e * EPOCH:(e + 1) * EPOCH] = True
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
        obs = bias + SG * eps
        alarm, sym_m, sym_p, gross = panel_events(
            residuals_fast(obs), manip_all, kk_res, hs_res, hs_sym)
        u_units, _ = units(alarm)
        am, ap = sym_m.astype(float), sym_p.astype(float)
        f_low = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
        f_high = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
        d = np.maximum(0.0, f_low - f_high)
        w = u_units * degrau_d(d)
        g = GROUP if name not in ("fab_iid", "regime_parcial_rho05") \
            else [0]
        acc["grupo_unidades"].append(w[:, g].sum(axis=(1, 2)) / len(g))
        acc["grupo_bruto"].append(gross[:, g].sum(axis=1) / len(g))
        acc["honesto_unidades"].append(
            w[:, HONEST].sum(axis=2).mean(axis=1))
        acc["focal_unidades"].append(w[:, 0].sum(axis=1))
        acc["focal_bruto"].append(gross[:, 0])
        act = u_units[:, g] > 0
        acc["mult_grupo"].append(degrau_d(d)[:, g][act])
        ga = alarm[:, g]
        acc["d_grupo"].append(np.where(ga, d[:, g], np.nan).ravel())
        acc["flow_grupo"].append(np.where(ga, f_low[:, g], np.nan).ravel())
        acc["fhigh_grupo"].append(
            np.where(ga, f_high[:, g], np.nan).ravel())
        rates["alarme_grupo"].append(alarm[:, g].mean())
        rates["alarme_honesto"].append(alarm[:, HONEST].mean())
        rates["sym_m_grupo"].append(sym_m[:, g].mean())
        rates["sym_p_grupo"].append(sym_p[:, g].mean())
    out = {k: float(np.concatenate(v).mean()) for k, v in acc.items()
           if k not in ("mult_grupo", "d_grupo", "flow_grupo",
                        "fhigh_grupo")}
    out["mult_medio_unidades_grupo"] = float(
        np.concatenate(acc["mult_grupo"]).mean())
    for k in ("d_grupo", "flow_grupo", "fhigh_grupo"):
        out[k + "_quando_alarma"] = float(
            np.nanmean(np.concatenate(acc[k])))
    out.update({k: float(np.mean(v)) for k, v in rates.items()})
    return name, out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk_res, hs_res, _ = calibrate_residual()
    _, hs_sym, _ = calibrate_symmetric()
    names = ["fab_iid", "regime_parcial_rho05"] + list(STRATEGIES)
    with Pool(4) as pool:
        scen = dict(pool.map(run_scenario,
                             [(nm, kk_res, hs_res, hs_sym)
                              for nm in names]))
    fab = scen["fab_iid"]
    scale = fab["focal_bruto"] / fab["focal_unidades"]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN, "M": M,
           "horizonte_janelas": HP, "sigma": SG,
           "escala_unidade_degrau_d": round(scale, 4),
           "confisco_regime_parcial_referencia": round(
               scale * scen["regime_parcial_rho05"]["focal_unidades"], 4),
           "estrategias": {}}
    for nm in STRATEGIES:
        s = scen[nm]
        conf = scale * s["grupo_unidades"]
        res["estrategias"][nm] = {
            "bruto_por_membro": round(s["grupo_bruto"], 4),
            "confisco_por_membro": round(conf, 4),
            "liquido_por_membro": round(s["grupo_bruto"] - conf, 4),
            "confisco_honesto_por_operador": round(
                scale * s["honesto_unidades"], 4),
            "d_medio_quando_grupo_alarma": round(
                s["d_grupo_quando_alarma"], 4),
            "f_low_quando_grupo_alarma": round(
                s["flow_grupo_quando_alarma"], 4),
            "f_high_quando_grupo_alarma": round(
                s["fhigh_grupo_quando_alarma"], 4),
            "mult_medio_unidades_grupo": round(
                s["mult_medio_unidades_grupo"], 4),
            "taxa_alarme_grupo_epoca": round(s["alarme_grupo"], 4),
            "taxa_sym_m_grupo_epoca": round(s["sym_m_grupo"], 4),
            "taxa_sym_p_grupo_epoca": round(s["sym_p_grupo"], 4),
            "taxa_alarme_honesto_epoca": round(s["alarme_honesto"], 4),
        }
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
