"""BitChem rodada 2026-12-15 16:43 -03: fianca por desequilibrio de caudas.

Proximo passo nomeado as 16:13: a direcao nao separou porque o
detector atual e quase so de uma cauda (cauda p calibrada a FA 2%
com trava de idade <=12, contra FA 4% sem trava na cauda m; no
regime parcial o focal alarma 18,35% das epocas so na m e 1,02% so
na p). A porta que restou: a assimetria e do detector, nao
necessariamente do mundo. Esta rodada usa um detector de MEDIDA
simetrico (cauda p recalibrada ao mesmo FA 4% da m, sem trava de
idade) so como instrumento para a estatistica dos pares; o alarme
que gera unidades de fianca e trunca a colheita segue o atual
(residuo-mediana K12, hs originais). Estatistica: desequilibrio
d = max(0, f_low - f_high) dos pares no detector simetrico, quando
o focal alarma no detector atual. Regras a dissuasao igual: base;
any_degrau [replica 15:43/16:13]; imb_lin10/imb_lin20/imb_degrau
sobre d; symlow_degrau sobre f_low simetrico como controle (isola
o efeito do desequilibrio contra so recalibrar a cauda de baixo).
Degrau: 1 se x<0,10; 3 se x<0,25; 10 se x>=0,25.
Mesmo painel pareado (M=21, 2.000 paineis, 480j = 10 epocas de
48j, sigma=2, mesmos cenarios e sementes). Mede primeiro a
estatistica crua por cenario (f_low, f_high, d quando o focal
alarma; caudas do focal no detector simetrico), depois regime
comum/parcial, fabricante no regime, conluio 25%/50% com custo
total do grupo e confisco do honesto.
Risco declarado antes de rodar (16:13): no conluio, a mediana
deslocada para baixo empurra o residuo dos honestos para cima,
gerando alarmes p dos honestos que podem simular equilibrio e
apagar d -- se isso dominar, d do conluio cai abaixo do regime e
a defesa sai do painel (custo de entrada, tamanho/rotacao, ancora
externa). Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import EPOCH, GAIN_SUM
from alarm_combined import residuals, calibrate_residual, M, HP, SG, A
from alarm_common_shock import telegraph, units
from scipy.special import ndtri

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alarm_imbalance_2026-12-15.json"
NPAN = 2000
EP = HP // EPOCH


def degrau(f):
    return np.where(f < 0.10, 1.0, np.where(f < 0.25, 3.0, 10.0))


RULES = {
    "base": lambda fa, d, fl: np.ones_like(fa),
    "any_degrau": lambda fa, d, fl: degrau(fa),
    "imb_lin10": lambda fa, d, fl: 1 + 10 * d,
    "imb_lin20": lambda fa, d, fl: 1 + 20 * d,
    "imb_degrau": lambda fa, d, fl: degrau(d),
    "symlow_degrau": lambda fa, d, fl: degrau(fl),
}
MAX_MULT = {"base": 1.0, "any_degrau": 10.0, "imb_lin10": 11.0,
            "imb_lin20": 21.0, "imb_degrau": 10.0,
            "symlow_degrau": 10.0}


def calibrate_symmetric(n=20000):
    """Mesma geracao de calibrate_residual (semente 101), mas as
    duas caudas ao mesmo FA 4% em 48j (quantil .96 dos dois lados).
    O h_m deve replicar o de calibrate_residual."""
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
                float(np.quantile(spmax, .96))), var


def panel_events_both(obs, manip_all, kk, hs, hs_sym):
    """Alarme atual (unidades/bruto) + alarme simetrico de medida."""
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
            fp |= sp > hs_sym[1]  # sem trava de idade
        alarm[:, :, e] = fired
        sym_m[:, :, e] = fm
        sym_p[:, :, e] = fp
    return alarm, sym_m, sym_p, gross * GAIN_SUM


def scenario(name, kk_res, hs_res, hs_sym):
    rng = np.random.default_rng(20261215)
    focal = {r: [] for r in RULES}
    grupo = {r: [] for r in RULES}
    honesto = {r: [] for r in RULES}
    gross_focal, gross_grupo, rate, rate_sym = [], [], [], []
    cond = {"f_any": [], "f_low_sym": [], "f_high_sym": [], "d": []}
    tails_sym = []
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
        for r, mult in RULES.items():
            w = u_units * mult(f_any, d, f_low)
            focal[r].append(w[:, 0].sum(axis=1))
            grupo[r].append(w[:, fab_ops].sum(axis=(1, 2))
                            if fab_ops else np.zeros(n))
            honesto[r].append(w[:, honest_ops].sum(axis=2).mean(axis=1))
        gross_focal.append(gross[:, 0])
        gross_grupo.append(gross[:, fab_ops].sum(axis=1)
                           if fab_ops else np.zeros(n))
        rate.append(alarm.mean(axis=(1, 2)))
        rate_sym.append((sym_m | sym_p).mean(axis=(1, 2)))
        fa = alarm[:, 0]
        for key, fr in (("f_any", f_any), ("f_low_sym", f_low),
                        ("f_high_sym", f_high), ("d", d)):
            cond[key].append(np.where(fa, fr[:, 0], np.nan))
        tails_sym.append(np.stack([
            (sym_m[:, 0] & ~sym_p[:, 0]).mean(axis=1),
            (sym_p[:, 0] & ~sym_m[:, 0]).mean(axis=1),
            (sym_m[:, 0] & sym_p[:, 0]).mean(axis=1)], axis=1))
    return {"focal": {r: np.concatenate(v) for r, v in focal.items()},
            "grupo": {r: np.concatenate(v) for r, v in grupo.items()},
            "honesto": {r: np.concatenate(v) for r, v in honesto.items()},
            "gross_focal": np.concatenate(gross_focal),
            "gross_grupo": np.concatenate(gross_grupo),
            "n_fab": len(fab_ops),
            "rate": float(np.concatenate(rate).mean()),
            "rate_sym": float(np.concatenate(rate_sym).mean()),
            "cond": {k: float(np.nanmean(np.concatenate(v, axis=0)))
                     for k, v in cond.items()},
            "tails_sym": np.concatenate(tails_sym).mean(axis=0)}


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
           "var_residuo_iid": round(var_res, 3),
           "k_residuo": round(kk_res, 4),
           "h_residuo_atual": [round(hs_res[0], 3), round(hs_res[1], 3)],
           "h_simetrico_medida": [round(hs_sym[0], 3),
                                  round(hs_sym[1], 3)],
           "lucro_bruto_fabricante_iid": round(
               float(fab["gross_focal"].mean()), 4),
           "taxa_alarme_epoca": {k: round(v["rate"], 4)
                                 for k, v in scen.items()},
           "taxa_alarme_simetrico_epoca": {
               k: round(v["rate_sym"], 4) for k, v in scen.items()},
           "frac_pares_quando_focal_alarma": {
               k: {kk: round(vv, 4) for kk, vv in v["cond"].items()}
               for k, v in scen.items()},
           "caudas_focal_simetrico_frac_epocas_m_p_ambas": {
               k: [round(float(x), 4) for x in v["tails_sym"]]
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