"""BitChem rodada 2026-12-15 15:43 -03: fianca correlacionada.

Proximo passo nomeado as 15:13: a familia "estatistica do centro
dos pares" esgotou (mediana/franquia/quantis altos sao deslocaveis
por quem controla uma fracao dos pares, e a direcao do ataque nao
separa conluio de regime parcial). Resta o custo de entrada do
conluio: fianca correlacionada sobre o residuo-mediana (melhor
centro para regime), em que alarmar junto com muitos pares
multiplica o confisco de cada um -- o inverso da franquia de
14:13, em que fracao alta aliviava. Fabricar em grupo custaria ao
grupo mais que a soma dos custos individuais.

Mesmo painel pareado de 14:43/15:13 (M=21, 480j = 10 epocas de
48j, sigma=2, K12 epoca sobre residuo-mediana, fianca
escalada_janela5, mesmos cenarios e sementes), 2.000 paineis.
Regras = multiplicador m(f) sobre as unidades, f = fracao dos
outros 20 pares alarmando na mesma epoca:
(a) base m=1 [replica residuo de 14:43];
(b) linear 1+2f; (c) 1+5f; (d) 1+10f;
(e) quadratica 1+20f^2;
(f) exponencial exp(8f);
(g) degrau: 1 se f<0,10; 3 se f<0,25; 10 se f>=0,25.
Cada regra calibrada a dissuasao igual sobre o fabricante com
pares iid (escala da unidade tal que confisco esperado = lucro
bruto, liquido zero). Alem do focal, mede o GRUPO conluiante
inteiro (bruto e confisco somados de todos os fabricantes, liquido
por membro) e o confisco do par honesto dentro do conluio (quem
paga a conta). Risco declarado antes de rodar: no regime parcial
rho=0,5 a taxa de alarme residual (19,8% as 15:13) e MAIOR que no
conluio (14-16%), entao multiplicar por f pode punir o regime mais
que o ataque; e a 50% o confisco-base do focal quase some (mediana
capturada), e multiplicador sobre base ~zero nao fecha buraco.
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
OUT = BASE / "state" / "simulator_state" / "alarm_correlated_2026-12-15.json"
NPAN = 2000
EP = HP // EPOCH
RULES = {
    "base": lambda f: np.ones_like(f),
    "lin2": lambda f: 1 + 2 * f,
    "lin5": lambda f: 1 + 5 * f,
    "lin10": lambda f: 1 + 10 * f,
    "quad20": lambda f: 1 + 20 * f * f,
    "exp8": lambda f: np.exp(8 * f),
    "degrau": lambda f: np.where(f < 0.10, 1.0,
                                 np.where(f < 0.25, 3.0, 10.0)),
}
MAX_MULT = {"base": 1.0, "lin2": 3.0, "lin5": 6.0, "lin10": 11.0,
            "quad20": 21.0, "exp8": float(np.exp(8)), "degrau": 10.0}


def panel_events_all(obs, manip_all, kk, hs):
    """Alarme por epoca (n,M,EP) e lucro bruto truncado POR operador."""
    n = obs.shape[0]
    alarm = np.zeros((n, M, EP), bool)
    gross = np.zeros((n, M))
    for e in range(EP):
        sm = np.zeros((n, M), np.float32)
        sp = np.zeros((n, M), np.float32)
        age = np.zeros((n, M), np.float32)
        fired = np.zeros((n, M), bool)
        for t in range(e * EPOCH, (e + 1) * EPOCH):
            o = obs[:, :, t]
            sm = np.maximum(0.0, sm - kk * (o + 0.47))
            sp = np.maximum(0.0, sp + kk * (o - 0.47))
            age = np.where(sp > 0, age + 1, 0)
            fire = (sm > hs[0]) | ((sp > hs[1]) & (age <= 12))
            new = fire & ~fired
            gross += np.where(fired | new, 0.0, manip_all[:, :, t])
            fired |= fire
        alarm[:, :, e] = fired
    return alarm, gross * GAIN_SUM


def scenario(name, kk_res, hs_res):
    rng = np.random.default_rng(20261215)
    focal = {r: [] for r in RULES}       # unidades*mult do focal
    grupo = {r: [] for r in RULES}       # soma fabricantes
    honesto = {r: [] for r in RULES}     # media por par honesto
    gross_focal, gross_grupo, rate, frac_cond = [], [], [], []
    fab_ops = []
    if name in ("fab_iid", "fab_regime", "conluio25", "conluio50"):
        fab_ops = [0]
        if name.startswith("conluio"):
            f = 0.25 if name == "conluio25" else 0.5
            fab_ops += list(range(1, 1 + round(f * (M - 1))))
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
        alarm, gross = panel_events_all(residuals(obs), manip_all,
                                        kk_res, hs_res)
        u_units, frac = units(alarm)
        for r, mult in RULES.items():
            w = u_units * mult(frac)
            focal[r].append(w[:, 0].sum(axis=1))
            grupo[r].append(w[:, fab_ops].sum(axis=(1, 2))
                            if fab_ops else np.zeros(n))
            honesto[r].append(w[:, honest_ops].sum(axis=2).mean(axis=1))
        gross_focal.append(gross[:, 0])
        gross_grupo.append(gross[:, fab_ops].sum(axis=1)
                           if fab_ops else np.zeros(n))
        rate.append(alarm.mean(axis=(1, 2)))
        fa = alarm[:, 0]                       # epocas focal alarmando
        frac_cond.append(np.where(fa, frac[:, 0], np.nan))
    return {"focal": {r: np.concatenate(v) for r, v in focal.items()},
            "grupo": {r: np.concatenate(v) for r, v in grupo.items()},
            "honesto": {r: np.concatenate(v) for r, v in honesto.items()},
            "gross_focal": np.concatenate(gross_focal),
            "gross_grupo": np.concatenate(gross_grupo),
            "n_fab": len(fab_ops),
            "rate": float(np.concatenate(rate).mean()),
            "frac_pares_quando_focal_alarma": float(
                np.nanmean(np.concatenate(frac_cond, axis=0)))}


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
           "frac_pares_alarmando_quando_focal_alarma": {
               k: round(v["frac_pares_quando_focal_alarma"], 4)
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
