"""BitChem rodada 2026-12-15 14:43 -03: residuo + franquia combinados.

Proximo passo nomeado as 14:13: a rodada das 13:43 (residuo menos
mediana dos pares, alarm_peers.py) nao salvou resultado (sem json
nem arquivo de rodada ate 14:43 -03 -- rodada interrompida), e a
franquia por choque comum (14:13) deixou o buraco do conluio.
Esta rodada executa a combinacao nomeada num desenho so, enxuto
(M=21 operadores no total, 2.000 paineis (primeira execucao com
3.000 estourou timeout de 280s sob contencao de CPU -- declarado;
min20 amostrado pela CDF inversa, mesma distribuicao, e calibracao
do residuo enxuta), em vez dos 8.000 x M ate 51 de 13:43): alarme K12 epoca
sobre (a) obs bruto [base], (b) bruto + franquia 50%/q40 sobre a
fracao de pares alarmando [fronteira de 14:13], (c) residuo
idiossincratico obs_i - mediana dos outros 20 operadores na mesma
janela [variavel externa de 13:43], (d) residuo + franquia
50%/q40 sobre a fracao BRUTA de pares alarmando, (e) residuo +
franquia 50%/q40 sobre a fracao RESIDUAL de pares alarmando.
Fianca escalada_janela5 em todas; cada regra calibrada a
dissuasao igual sobre o fabricante com pares iid (confisco
esperado = lucro bruto da regra, liquido zero; o bruto difere
entre bruto e residuo porque o alarme trunca a colheita).
Limiares do residuo recalibrados no residuo iid (FA 4%/2% em 48j,
alarm_peers.calibrate_all com 20 pares, mediana). Cenarios e
sorteios identicos aos de 14:13 (mesma semente por cenario):
iid, regime comum rho=1, regime parcial rho=0,5, fabricante iid,
fabricante dentro do regime, conluio 25%/50% dos pares.
Pergunta: o residuo fecha o buraco do conluio que a franquia
abre, e a franquia acrescenta algo sobre o residuo sozinho?
Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import GAIN_SUM, EPOCH, calibrate, gen_honest
from alarm_common_shock import telegraph, units
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alarm_combined_2026-12-15.json"
NPAN, M, HP, SG, A = 2000, 21, 480, 2.0, 1.5
EP = HP // EPOCH
RULES = ("base_bruto", "franquia_bruto", "residuo",
         "residuo_franquia_fracbruta", "residuo_franquia_fracresiduo")


def panel_events(obs, manip, kk, hs):
    """Alarme por epoca (n,M,EP) e lucro bruto focal truncado."""
    n = obs.shape[0]
    alarm = np.zeros((n, M, EP), bool)
    gross = np.zeros(n)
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
            gross += np.where(fired[:, 0] | new[:, 0], 0.0, manip[:, t])
            fired |= fire
        alarm[:, :, e] = fired
    return alarm, gross * GAIN_SUM


def residuals(obs):
    """obs_i - mediana dos outros M-1 operadores, mesma janela."""
    srt = np.sort(obs, axis=1)
    rank = np.argsort(np.argsort(obs, axis=1), axis=1)
    lo = np.where(rank <= 9, srt[:, 10:11], srt[:, 9:10])
    hi = np.where(rank <= 9, srt[:, 11:12],
                  np.where(rank == 10, srt[:, 11:12], srt[:, 10:11]))
    return obs - 0.5 * (lo + hi)


def calibrate_residual(n=20000):
    """Limiares do residuo iid (FA 4%/2% em 48j), versao enxuta
    de alarm_peers.calibrate_all: 20 pares, mediana."""
    rng = np.random.default_rng(101)
    f = rng.standard_normal((n, EPOCH), dtype=np.float32) * 2 \
        + SG * rng.standard_normal((n, EPOCH), dtype=np.float32)
    p = rng.standard_normal((n, M - 1, EPOCH), dtype=np.float32) * 2 \
        + SG * rng.standard_normal((n, M - 1, EPOCH), dtype=np.float32)
    r = (f - np.median(p, axis=1)).astype(np.float64)
    var = float(r.var()); kk = 0.94 / var
    sm = np.zeros(n); sp = np.zeros(n)
    smax = np.zeros(n); spmax = np.zeros(n)
    for t in range(EPOCH):
        sm = np.maximum(0.0, sm - kk * (r[:, t] + 0.47))
        sp = np.maximum(0.0, sp + kk * (r[:, t] - 0.47))
        smax = np.maximum(smax, sm); spmax = np.maximum(spmax, sp)
    return kk, (float(np.quantile(smax, .96)),
                float(np.quantile(spmax, .98))), var


def scenario(name, hs_raw, kk_res, hs_res):
    rng = np.random.default_rng(20261215)
    focal = {r: [] for r in RULES}
    gross = {"bruto": [], "residuo": []}
    waived = {r: [] for r in RULES}
    rate = {"bruto": [], "residuo": []}
    kk_raw = 0.94 / (4.0 + SG * SG)
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = rng.standard_normal((n, M, HP), dtype=np.float32) * 2
        eps = rng.standard_normal((n, M, HP), dtype=np.float32)
        manip = np.zeros((n, HP), dtype=np.float32)
        fab_ops = []
        if name in ("fab_iid", "fab_regime", "conluio25", "conluio50"):
            fab_ops = [0]
            if name.startswith("conluio"):
                f = 0.25 if name == "conluio25" else 0.5
                fab_ops += list(range(1, 1 + round(f * (M - 1))))
        if fab_ops:
            hit = rng.random((n, len(fab_ops), HP)) < 3 / 12
            u = rng.random((n, len(fab_ops), HP), dtype=np.float32)
            mn = (2 * ndtri(1 - (1 - u) ** (1 / 20))).astype(np.float32)
            for j, op in enumerate(fab_ops):
                bias[:, op] = np.where(hit[:, j], mn[:, j], bias[:, op])
            manip = hit[:, 0].astype(np.float32)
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
        alarm_raw, gross_raw = panel_events(obs, manip, kk_raw, hs_raw)
        alarm_res, gross_res = panel_events(residuals(obs), manip,
                                            kk_res, hs_res)
        u_raw, frac_raw = units(alarm_raw)
        u_res, frac_res = units(alarm_res)
        mult_q40 = lambda frac: np.where(frac >= 0.40, 0.5, 1.0)
        rule_units = {
            "base_bruto": u_raw,
            "franquia_bruto": u_raw * mult_q40(frac_raw),
            "residuo": u_res,
            "residuo_franquia_fracbruta": u_res * mult_q40(frac_raw),
            "residuo_franquia_fracresiduo": u_res * mult_q40(frac_res),
        }
        base_of = {"base_bruto": u_raw, "franquia_bruto": u_raw,
                   "residuo": u_res,
                   "residuo_franquia_fracbruta": u_res,
                   "residuo_franquia_fracresiduo": u_res}
        for r in RULES:
            focal[r].append(rule_units[r][:, 0].sum(axis=1))
            waived[r].append((base_of[r] - rule_units[r])
                             .sum(axis=2).mean(axis=1))
        gross["bruto"].append(gross_raw)
        gross["residuo"].append(gross_res)
        rate["bruto"].append(alarm_raw.mean(axis=(1, 2)))
        rate["residuo"].append(alarm_res.mean(axis=(1, 2)))
    return {"focal": {r: np.concatenate(v) for r, v in focal.items()},
            "gross": {k: np.concatenate(v) for k, v in gross.items()},
            "waived": {r: np.concatenate(v) for r, v in waived.items()},
            "rate": {k: float(np.concatenate(v).mean())
                     for k, v in rate.items()}}


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    calib = gen_honest(np.random.default_rng(101), 0.0, 0.0)
    hs0 = calibrate(calib[0], calib[1], SG)
    hs_raw = (hs0["h_menos_48"], hs0["h_mais_48"])
    kk_res, hs_res, var_res = calibrate_residual()
    scen = {name: scenario(name, hs_raw, kk_res, hs_res) for name in
            ("iid", "regime_comum", "regime_parcial_rho05", "fab_iid",
             "fab_regime", "conluio25", "conluio50")}
    fab = scen["fab_iid"]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN, "M": M,
           "horizonte_janelas": HP, "sigma": SG,
           "var_residuo_iid": round(var_res, 3),
           "k_residuo": round(kk_res, 4),
           "h_residuo": [round(hs_res[0], 3), round(hs_res[1], 3)],
           "lucro_bruto_fabricante_iid": {
               k: round(float(fab["gross"][k].mean()), 4) for k in fab["gross"]},
           "taxa_alarme_epoca": {k: {kk: round(vv, 4) for kk, vv in v["rate"].items()}
                                 for k, v in scen.items()},
           "regras": {}}
    for r in RULES:
        kind = "bruto" if r in ("base_bruto", "franquia_bruto") else "residuo"
        gross_fab = float(fab["gross"][kind].mean())
        scale = gross_fab / float(fab["focal"][r].mean())
        row = {"escala_unidade": round(scale, 4)}
        for name in ("iid", "regime_comum", "regime_parcial_rho05"):
            row[f"confisco_{name}"] = round(
                scale * float(scen[name]["focal"][r].mean()), 4)
        for name in ("fab_regime", "conluio25", "conluio50"):
            conf = scale * float(scen[name]["focal"][r].mean())
            row[f"liquido_{name}"] = round(
                float(scen[name]["gross"][kind].mean()) - conf, 4)
            row[f"bruto_{name}"] = round(
                float(scen[name]["gross"][kind].mean()), 4)
        row["premio_fundo_regime_por_operador_480j"] = round(
            scale * float(scen["regime_comum"]["waived"][r].mean()), 4)
        row["premio_fundo_iid_por_operador_480j"] = round(
            scale * float(scen["iid"]["waived"][r].mean()), 4)
        res["regras"][r] = row
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
