"""BitChem rodada 2026-12-15 16:13 -03: fianca correlacionada direcional.

Proximo passo nomeado as 15:43: a fianca correlacionada sobre a
fracao de pares alarmando (qualquer cauda) fechou o conluio de 25%
so nas regras ingremes, quadruplicando o confisco do regime parcial,
porque a fracao de pares alarmando quando o focal alarma e MAIOR no
regime parcial (0,187) que no conluio (0,121-0,144). O que nao foi
testado e a DIRECAO: o conluio alarma todo para o mesmo lado (vies
para baixo, cauda sm do residuo), enquanto o regime parcial
simetrico deveria repartir os alarmes entre as duas caudas. Esta
rodada mede primeiro a estatistica separadora crua (fracao de pares
na mesma cauda / na cauda de baixo quando o focal alarma, por
cenario) e depois as regras direcionais.

Mesmo painel pareado de 14:43/15:13/15:43 (M=21, 2.000 paineis,
480j = 10 epocas de 48j, sigma=2, K12 epoca sobre residuo-mediana,
fianca escalada_janela5 sobre o alarme qualquer-cauda, mesmos
cenarios e sementes -- a base e o degrau qualquer-cauda devem
replicar 15:43). O alarme por epoca agora e decomposto por cauda:
m = sm > h_menos (residuo para baixo), p = sp > h_mais com
idade <= 12 (residuo para cima); um operador pode alarmar nas duas
na mesma epoca. Fracoes de pares (outros 20) por operador/epoca:
f_any (qualquer cauda), f_low (cauda m), f_same (cauda do focal;
se o focal alarma nas duas, o maior dos dois lados; se nao alarma,
0 -- multiplicador irrelevante, unidade zero). Regras, cada uma
calibrada a dissuasao igual sobre o fabricante com pares iid:
base; any_degrau [replica 15:43]; dir_lin10/dir_lin20/dir_degrau
sobre f_same; low_lin10/low_lin20/low_degrau sobre f_low (so a
cauda do ataque conta, mesmo se o focal alarmou na outra).
Degrau: 1 se f<0,10; 3 se f<0,25; 10 se f>=0,25.
Mede grupo conluiante inteiro, confisco do honesto dentro do
conluio e do regime parcial/comum. Risco declarado antes de rodar:
a mediana capturada a 50% pode apagar o alarme m dos fabricantes
(residuo some) e empurrar os honestos para a cauda p -- nesse caso
f_same do fabricante tambem satura e a direcao nao salva os 50%;
e no regime parcial o residuo-mediana pode correlacionar as caudas
de um jeito que f_same nao caia a metade de f_any.
Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import EPOCH, GAIN_SUM
from alarm_combined import residuals, calibrate_residual, M, HP, SG, A
from alarm_common_shock import telegraph, units
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alarm_directional_2026-12-15.json"
NPAN = 2000
EP = HP // EPOCH


def degrau(f):
    return np.where(f < 0.10, 1.0, np.where(f < 0.25, 3.0, 10.0))


RULES = {
    "base": lambda fa, fs, fl: np.ones_like(fa),
    "any_degrau": lambda fa, fs, fl: degrau(fa),
    "dir_lin10": lambda fa, fs, fl: 1 + 10 * fs,
    "dir_lin20": lambda fa, fs, fl: 1 + 20 * fs,
    "dir_degrau": lambda fa, fs, fl: degrau(fs),
    "low_lin10": lambda fa, fs, fl: 1 + 10 * fl,
    "low_lin20": lambda fa, fs, fl: 1 + 20 * fl,
    "low_degrau": lambda fa, fs, fl: degrau(fl),
}
MAX_MULT = {"base": 1.0, "any_degrau": 10.0, "dir_lin10": 11.0,
            "dir_lin20": 21.0, "dir_degrau": 10.0, "low_lin10": 11.0,
            "low_lin20": 21.0, "low_degrau": 10.0}


def panel_events_tails(obs, manip_all, kk, hs):
    """Alarme por epoca decomposto por cauda (n,M,EP) x2 e bruto."""
    n = obs.shape[0]
    alarm_m = np.zeros((n, M, EP), bool)
    alarm_p = np.zeros((n, M, EP), bool)
    gross = np.zeros((n, M))
    for e in range(EP):
        sm = np.zeros((n, M), np.float32)
        sp = np.zeros((n, M), np.float32)
        age = np.zeros((n, M), np.float32)
        fired_m = np.zeros((n, M), bool)
        fired_p = np.zeros((n, M), bool)
        for t in range(e * EPOCH, (e + 1) * EPOCH):
            o = obs[:, :, t]
            sm = np.maximum(0.0, sm - kk * (o + 0.47))
            sp = np.maximum(0.0, sp + kk * (o - 0.47))
            age = np.where(sp > 0, age + 1, 0)
            fire_m = sm > hs[0]
            fire_p = (sp > hs[1]) & (age <= 12)
            fired = fired_m | fired_p
            new = (fire_m | fire_p) & ~fired
            gross += np.where(fired | new, 0.0, manip_all[:, :, t])
            fired_m |= fire_m
            fired_p |= fire_p
        alarm_m[:, :, e] = fired_m
        alarm_p[:, :, e] = fired_p
    return alarm_m, alarm_p, gross * GAIN_SUM


def fractions(alarm_m, alarm_p):
    """f_any, f_same, f_low por operador/epoca (pares = outros 20)."""
    am, ap = alarm_m.astype(float), alarm_p.astype(float)
    a_any = ((alarm_m | alarm_p)).astype(float)
    peer_m = (am.sum(axis=1, keepdims=True) - am) / (M - 1)
    peer_p = (ap.sum(axis=1, keepdims=True) - ap) / (M - 1)
    f_any = (a_any.sum(axis=1, keepdims=True) - a_any) / (M - 1)
    f_same = np.where(alarm_m & ~alarm_p, peer_m,
                      np.where(alarm_p & ~alarm_m, peer_p,
                               np.where(alarm_m & alarm_p,
                                        np.maximum(peer_m, peer_p), 0.0)))
    return f_any, f_same, peer_m


def scenario(name, kk_res, hs_res):
    rng = np.random.default_rng(20261215)
    focal = {r: [] for r in RULES}
    grupo = {r: [] for r in RULES}
    honesto = {r: [] for r in RULES}
    gross_focal, gross_grupo, rate = [], [], []
    cond = {"f_any": [], "f_same": [], "f_low": []}
    tails = []  # focal: m-only, p-only, ambas (fracao das epocas)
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
        alarm_m, alarm_p, gross = panel_events_tails(
            residuals(obs), manip_all, kk_res, hs_res)
        alarm = alarm_m | alarm_p
        u_units, _ = units(alarm)
        f_any, f_same, f_low = fractions(alarm_m, alarm_p)
        for r, mult in RULES.items():
            w = u_units * mult(f_any, f_same, f_low)
            focal[r].append(w[:, 0].sum(axis=1))
            grupo[r].append(w[:, fab_ops].sum(axis=(1, 2))
                            if fab_ops else np.zeros(n))
            honesto[r].append(w[:, honest_ops].sum(axis=2).mean(axis=1))
        gross_focal.append(gross[:, 0])
        gross_grupo.append(gross[:, fab_ops].sum(axis=1)
                           if fab_ops else np.zeros(n))
        rate.append(alarm.mean(axis=(1, 2)))
        fa = alarm[:, 0]
        for key, fr in (("f_any", f_any), ("f_same", f_same),
                        ("f_low", f_low)):
            cond[key].append(np.where(fa, fr[:, 0], np.nan))
        tails.append(np.stack([
            (alarm_m[:, 0] & ~alarm_p[:, 0]).mean(axis=1),
            (alarm_p[:, 0] & ~alarm_m[:, 0]).mean(axis=1),
            (alarm_m[:, 0] & alarm_p[:, 0]).mean(axis=1)], axis=1))
    return {"focal": {r: np.concatenate(v) for r, v in focal.items()},
            "grupo": {r: np.concatenate(v) for r, v in grupo.items()},
            "honesto": {r: np.concatenate(v) for r, v in honesto.items()},
            "gross_focal": np.concatenate(gross_focal),
            "gross_grupo": np.concatenate(gross_grupo),
            "n_fab": len(fab_ops),
            "rate": float(np.concatenate(rate).mean()),
            "cond": {k: float(np.nanmean(np.concatenate(v, axis=0)))
                     for k, v in cond.items()},
            "tails_focal": np.concatenate(tails).mean(axis=0)}


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    kk_res, hs_res, var_res = calibrate_residual()
    scen = {}
    for name in ("iid", "regime_comum", "regime_parcial_rho05",
                 "fab_iid", "fab_regime", "conluio25", "conluio50"):
        scen[name] = scenario(name, kk_res, hs_res)
        print(name, flush=True)
    fab = scen["fab_iid"]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN, "M": M,
           "horizonte_janelas": HP, "sigma": SG,
           "var_residuo_iid": round(var_res, 3),
           "k_residuo": round(kk_res, 4),
           "h_residuo": [round(hs_res[0], 3), round(hs_res[1], 3)],
           "lucro_bruto_fabricante_iid": round(
               float(fab["gross_focal"].mean()), 4),
           "taxa_alarme_epoca": {k: round(v["rate"], 4)
                                 for k, v in scen.items()},
           "frac_pares_quando_focal_alarma": {
               k: {kk: round(vv, 4) for kk, vv in v["cond"].items()}
               for k, v in scen.items()},
           "caudas_focal_frac_epocas_m_p_ambas": {
               k: [round(float(x), 4) for x in v["tails_focal"]]
               for k, v in scen.items()},
           "regras": {}}
    for r in RULES:
        gross_fab = float(fab["gross_focal"].mean())
        scale = gross_fab / float(fab["focal"][r].mean())
        row = {"escala_unidade": round(scale, 4),
               "multiplicador_maximo": round(MAX_MULT[r], 2)}
        for name in ("iid", "regime_comum", "regime_parcial_rho05"):
            row[f"confisco_{name}"] = round(
                scale * float(scen[name]["focal"][r].mean()), 4)
        for name in ("fab_regime", "conluio25", "conluio50"):
            conf = scale * float(scen[name]["focal"][r].mean())
            row[f"liquido_focal_{name}"] = round(
                float(scen[name]["gross_focal"].mean()) - conf, 4)
            row[f"bruto_focal_{name}"] = round(
                float(scen[name]["gross_focal"].mean()), 4)
            if name.startswith("conluio"):
                g_conf = scale * float(scen[name]["grupo"][r].mean())
                g_gross = float(scen[name]["gross_grupo"].mean())
                row[f"grupo_{name}_n_membros"] = scen[name]["n_fab"]
                row[f"grupo_{name}_bruto_total"] = round(g_gross, 4)
                row[f"grupo_{name}_confisco_total"] = round(g_conf, 4)
                row[f"grupo_{name}_liquido_por_membro"] = round(
                    (g_gross - g_conf) / scen[name]["n_fab"], 4)
                row[f"confisco_honesto_por_operador_{name}"] = round(
                    scale * float(scen[name]["honesto"][r].mean()), 4)
        res["regras"][r] = row
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
