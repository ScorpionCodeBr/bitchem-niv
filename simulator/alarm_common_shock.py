"""BitChem rodada 2026-12-15 14:13 -03: franquia por choque comum.

Contexto: a rodada das 13:43 (variavel externa via residuo menos
mediana dos pares) ainda estava computando quando esta comecou;
para nao duplicar, esta ataca a OUTRA alternativa nomeada as
13:13 -- admitir regime como estado legitimo e precificar a
fianca como seguro mutuo. Desenho testado: franquia por choque
comum. A fianca escalada_janela5 de 13:13 (multiplicador =
alarmes nas 4 epocas anteriores, teto 3) e reduzida quando uma
fracao alta dos PARES alarma na mesma epoca (assinatura de
regime comum, nao de fabricacao idiossincratica): multiplicador
(1 - waiver) se frac_pares >= q, ou proporcional (1 - frac).
Cada regra e calibrada a dissuasao igual sobre o fabricante com
pares iid (confisco esperado = lucro bruto, liquido zero);
compara-se o confisco do honesto iid, do regime comum rho=1,
do regime parcial rho=0,5, o liquido do fabricante DENTRO do
regime e sob conluio (fracao f dos pares tambem fabricantes,
escala fixada sem conluio), e o premio do fundo mutuo que
financiaria as franquias concedidas no cenario de regime
(quem paga a conta). M=21 operadores, 480j = 10 epocas de 48j,
sigma=2, K12 epoca, 3.000 paineis por cenario em blocos,
sorteios pareados entre regras. Hipotese declarada, nao
evidencia; marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import GAIN_SUM, EPOCH, calibrate, gen_honest

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alarm_common_shock_2026-12-15.json"
NPAN, M, HP, SG, A = 3000, 21, 480, 2.0, 1.5
EP = HP // EPOCH
RULES = ("base_escalada", "franquia50_q15", "franquia50_q25",
         "franquia50_q40", "franquia100_q15", "franquia100_q25",
         "franquia100_q40", "proporcional_frac")


def telegraph(rng, shape):
    flips = (rng.random(shape) < 1 / 12).cumsum(axis=-1) % 2
    s0 = rng.choice([-1.0, 1.0], size=shape[:-1] + (1,))
    return s0 * (1 - 2 * flips)


def extreme_min20(rng, shape):
    out = np.empty(shape, dtype=np.float32)
    flat = out.reshape(-1, HP)
    for i in range(0, len(flat), 2000):
        j = min(len(flat), i + 2000)
        d = rng.standard_normal((j - i, HP, 20), dtype=np.float32) * 2
        flat[i:j] = d.min(axis=2)
    return out


def panel_events(bias, manip, eps, hs):
    """Alarme por epoca (n,M,EP) e lucro bruto focal truncado."""
    obs = bias + SG * eps
    kk = 0.94 / (4.0 + SG * SG)
    half = 0.47
    n = bias.shape[0]
    alarm = np.zeros((n, M, EP), bool)
    gross = np.zeros(n)
    for e in range(EP):
        sm = np.zeros((n, M), np.float32); sp = np.zeros((n, M), np.float32); age = np.zeros((n, M), np.float32)
        fired = np.zeros((n, M), bool)
        for t in range(e * EPOCH, (e + 1) * EPOCH):
            o = obs[:, :, t]
            sm = np.maximum(0.0, sm - kk * (o + half))
            sp = np.maximum(0.0, sp + kk * (o - half))
            age = np.where(sp > 0, age + 1, 0)
            fire = (sm > hs["h_menos_48"]) | ((sp > hs["h_mais_48"]) & (age <= 12))
            new = fire & ~fired
            gross += np.where(fired[:, 0] | new[:, 0], 0.0, manip[:, t])
            fired |= fire
        alarm[:, :, e] = fired
    return alarm, gross * GAIN_SUM


def units(alarm):
    """Unidades escalada_janela5 por operador/epoca + frac pares."""
    a = alarm.astype(float)
    prior = np.zeros_like(a)
    for e in range(EP):
        prior[:, :, e] = a[:, :, max(0, e - 4):e].sum(axis=2)
    u = a * np.minimum(prior, 3)
    total = a.sum(axis=1, keepdims=True)
    frac_peers = (total - a) / (M - 1)
    return u, frac_peers


def rule_mult(rule, frac):
    if rule == "base_escalada":
        return np.ones_like(frac)
    if rule == "proporcional_frac":
        return 1.0 - frac
    w = 0.5 if rule.startswith("franquia50") else 1.0
    q = {"q15": 0.15, "q25": 0.25, "q40": 0.40}[rule[-3:]]
    return np.where(frac >= q, 1.0 - w, 1.0)


def scenario(name, hs):
    """Retorna unidades por regra (focal), bruto focal, e para o
    fundo: unidades base/franquia medias de TODOS os operadores."""
    rng = np.random.default_rng(20261215)
    focal = {r: [] for r in RULES}
    gross_all, base_all, waived = [], [], {r: [] for r in RULES}
    alarm_rate = []
    for start in range(0, NPAN, 1000):
        n = min(1000, NPAN - start)
        bias = (rng.standard_normal((n, M, HP), dtype=np.float32) * 2)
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
            mn = extreme_min20(rng, (n, len(fab_ops), HP))
            for j, op in enumerate(fab_ops):
                bias[:, op] = np.where(hit[:, j], mn[:, j], bias[:, op])
            manip = hit[:, 0].astype(np.float32)
        if name in ("regime_comum", "fab_regime"):
            mu = (A * telegraph(rng, (n, 1, HP))).astype(np.float32)
            bias = bias + mu
            if name == "fab_regime":
                # vies do fabricante = colheita + mu comum (como 13:43)
                pass  # mu ja somado a todos, inclusive ao focal
        elif name == "regime_parcial_rho05":
            rho = 0.5
            sc = telegraph(rng, (n, 1, HP))
            si = telegraph(rng, (n, M, HP))
            bias = bias + (A * (np.sqrt(rho) * sc
                                + np.sqrt(1 - rho) * si)).astype(np.float32)
        alarm, gross = panel_events(bias, manip, eps, hs)
        u, frac = units(alarm)
        alarm_rate.append(alarm.mean(axis=(1, 2)))
        gross_all.append(gross)
        base_all.append(u.sum(axis=2).mean(axis=1))
        for r in RULES:
            ur = u * rule_mult(r, frac)
            focal[r].append(ur[:, 0].sum(axis=1))
            waived[r].append((u - ur).sum(axis=2).mean(axis=1))
    return {"focal": {r: np.concatenate(v) for r, v in focal.items()},
            "gross": np.concatenate(gross_all),
            "base_all": np.concatenate(base_all),
            "waived": {r: np.concatenate(v) for r, v in waived.items()},
            "alarm_rate": float(np.concatenate(alarm_rate).mean())}


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    calib = gen_honest(np.random.default_rng(101), 0.0, 0.0)
    hs = calibrate(calib[0], calib[1], SG)
    scen = {name: scenario(name, hs) for name in
            ("iid", "regime_comum", "regime_parcial_rho05", "fab_iid",
             "fab_regime", "conluio25", "conluio50")}
    fab = scen["fab_iid"]
    gross_fab = float(fab["gross"].mean())
    res = {"nanocosmo_rounds": state["rounds"], "paineis": NPAN, "M": M,
           "horizonte_janelas": HP, "sigma": SG,
           "limiares": {k: round(v, 3) for k, v in hs.items()},
           "lucro_bruto_fabricante": round(gross_fab, 4),
           "taxa_alarme_epoca": {k: round(v["alarm_rate"], 4)
                                 for k, v in scen.items()},
           "regras": {}}
    for r in RULES:
        scale = gross_fab / float(fab["focal"][r].mean())
        row = {"escala_unidade": round(scale, 4)}
        for name in ("iid", "regime_comum", "regime_parcial_rho05"):
            row[f"confisco_{name}"] = round(
                scale * float(scen[name]["focal"][r].mean()), 4)
        for name in ("fab_regime", "conluio25", "conluio50"):
            conf = scale * float(scen[name]["focal"][r].mean())
            row[f"liquido_{name}"] = round(
                float(scen[name]["gross"].mean()) - conf, 4)
            row[f"bruto_{name}"] = round(float(scen[name]["gross"].mean()), 4)
        # premio do fundo mutuo: franquias concedidas por operador
        # no cenario de regime comum, na escala calibrada da regra
        row["premio_fundo_regime_por_operador_480j"] = round(
            scale * float(scen["regime_comum"]["waived"][r].mean()), 4)
        row["premio_fundo_iid_por_operador_480j"] = round(
            scale * float(scen["iid"]["waived"][r].mean()), 4)
        res["regras"][r] = row
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
