"""BitChem rodada 2026-12-15 15:13 -03: centro assimetrico dos pares.

Proximo passo nomeado as 14:43: o residuo contra a mediana apaga o
regime comum (confisco 0,018) mas o conluio o captura inteiro
(liquido +2,89 a 25%, +5,03 a 50%), porque os conluiantes puxam a
mediana para baixo. A fabricacao e vies para BAIXO; um centro
estimado da metade superior dos pares deveria ser imune a conluio
para baixo ate fracoes grandes, ao preco de variancia maior.
Esta rodada testa, no mesmo painel pareado de 14:43 (M=21, 480j,
sigma=2, K12 epoca, fianca escalada_janela5, dissuasao igual sobre
o fabricante com pares iid, mesmos cenarios e sementes):
(a) mediana dos outros 20 [replica 14:43];
(b) q75 dos pares (15o menor de 20) menos offset iid conhecido;
(c) q90 dos pares (18o menor de 20) menos offset;
(d) media aparada so por baixo: media dos 10 maiores pares menos
    offset.
Offset = E[centro] sob iid (obs ~ N(0, 4+sigma^2)), medido na
calibracao; limiares de cada residuo recalibrados no residuo iid
(FA 4%/2% em 48j), k=0,94/Var(residuo iid). 1.000 paineis (reduzido: execucao com 2.000 estourou timeout de 260s sob contencao de CPU, declarado; calibracao 8.000).
Pergunta: a direcao do ataque fecha o buraco do conluio sem
devolver o regime (comum e parcial) nem o fabricante no regime?
Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import EPOCH
from alarm_combined import panel_events, residuals, M, HP, SG, A, NPAN
from alarm_common_shock import telegraph, units
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alarm_asymmetric_2026-12-15.json"
CENTERS = ("mediana", "q75", "q90", "aparada_baixo")
NPAN = 1000


def centers(obs):
    """Centro dos outros M-1 pares p/ cada operador, exato via
    ordenacao: srt (n,M,HP) e rank de cada operador."""
    srt = np.sort(obs, axis=1)
    rank = np.argsort(np.argsort(obs, axis=1), axis=1)
    out = {}
    out["mediana"] = obs - residuals(obs)  # centro implicito de 14:43
    # q75: 15o menor dos 20 pares (indice 14 na lista dos pares)
    out["q75"] = np.where(rank <= 14, srt[:, 15:16], srt[:, 14:15])
    # q90: 18o menor dos 20 pares (indice 17)
    out["q90"] = np.where(rank <= 17, srt[:, 18:19], srt[:, 17:18])
    # aparada so por baixo: media dos 10 maiores pares.
    # Topo-11 do painel menos o focal se ele estiver no topo-11,
    # dividido por 10; se focal fora do topo-11, topo-10 direto.
    top11 = srt[:, 10:, :].sum(axis=1, keepdims=True)   # indices 10..20
    top10 = srt[:, 11:, :].sum(axis=1, keepdims=True)   # indices 11..20
    out["aparada_baixo"] = np.where(rank >= 10,
                                    (top11 - obs) / 10.0, top10 / 10.0)
    return out


def calibrate(n=8000):
    """Offset, var, k e limiares de cada residuo iid (20 pares)."""
    rng = np.random.default_rng(101)
    sd = np.sqrt(4.0 + SG * SG)
    f = (rng.standard_normal((n, EPOCH), dtype=np.float32) * sd)
    p = (rng.standard_normal((n, M - 1, EPOCH), dtype=np.float32) * sd)
    srt = np.sort(p, axis=1)
    cen = {"mediana": np.median(p, axis=1),
           "q75": srt[:, 14], "q90": srt[:, 17],
           "aparada_baixo": srt[:, 10:].mean(axis=1)}
    cal = {}
    for name in CENTERS:
        offset = float(cen[name].mean())
        r = (f - (cen[name] - offset)).astype(np.float64)
        var = float(r.var()); kk = 0.94 / var
        sm = np.zeros(n); sp = np.zeros(n)
        smax = np.zeros(n); spmax = np.zeros(n)
        for t in range(EPOCH):
            sm = np.maximum(0.0, sm - kk * (r[:, t] + 0.47))
            sp = np.maximum(0.0, sp + kk * (r[:, t] - 0.47))
            smax = np.maximum(smax, sm); spmax = np.maximum(spmax, sp)
        cal[name] = {"offset": offset, "var": var, "k": kk,
                     "h": (float(np.quantile(smax, .96)),
                           float(np.quantile(spmax, .98)))}
    return cal


def scenario(name, cal):
    rng = np.random.default_rng(20261215)
    focal = {c: [] for c in CENTERS}
    gross = {c: [] for c in CENTERS}
    rate = {c: [] for c in CENTERS}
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
        cen = centers(obs)
        for c in CENTERS:
            resid = obs - (cen[c] - cal[c]["offset"])
            alarm, gr = panel_events(resid, manip, cal[c]["k"], cal[c]["h"])
            u_units, _ = units(alarm)
            focal[c].append(u_units[:, 0].sum(axis=1))
            gross[c].append(gr)
            rate[c].append(alarm.mean(axis=(1, 2)))
    return {"focal": {c: np.concatenate(v) for c, v in focal.items()},
            "gross": {c: np.concatenate(v) for c, v in gross.items()},
            "rate": {c: float(np.concatenate(v).mean())
                     for c, v in rate.items()}}


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    cal = calibrate()
    scen = {}
    for name in ("iid", "regime_comum", "regime_parcial_rho05",
                 "fab_iid", "fab_regime", "conluio25", "conluio50"):
        scen[name] = scenario(name, cal)
        print(name, flush=True)
    fab = scen["fab_iid"]
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN, "M": M,
           "horizonte_janelas": HP, "sigma": SG,
           "calibracao": {c: {"offset": round(cal[c]["offset"], 3),
                              "var_residuo": round(cal[c]["var"], 3),
                              "k": round(cal[c]["k"], 4),
                              "h": [round(x, 3) for x in cal[c]["h"]]}
                          for c in CENTERS},
           "lucro_bruto_fabricante_iid": {
               c: round(float(fab["gross"][c].mean()), 4) for c in CENTERS},
           "taxa_alarme_epoca": {k: {c: round(v["rate"][c], 4)
                                     for c in CENTERS}
                                 for k, v in scen.items()},
           "centros": {}}
    for c in CENTERS:
        gross_fab = float(fab["gross"][c].mean())
        scale = gross_fab / float(fab["focal"][c].mean())
        row = {"escala_unidade": round(scale, 4)}
        for name in ("iid", "regime_comum", "regime_parcial_rho05"):
            row[f"confisco_{name}"] = round(
                scale * float(scen[name]["focal"][c].mean()), 4)
        for name in ("fab_regime", "conluio25", "conluio50"):
            conf = scale * float(scen[name]["focal"][c].mean())
            row[f"liquido_{name}"] = round(
                float(scen[name]["gross"][c].mean()) - conf, 4)
            row[f"bruto_{name}"] = round(
                float(scen[name]["gross"][c].mean()), 4)
        res["centros"][c] = row
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
