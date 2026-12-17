"""BitChem rodada 2026-12-15 12:43 -03: vies otimizado sob h+ e punicao minima.

Item (c) de 11:13, com o horizonte longo de 12:13: fabricante que
conhece o limiar h+ FA2% (nao so o K=12) e otimiza o credito para
segurar S+ logo abaixo dele, colheita q3/12 ate 144j; rapido6 e
colheita sem credito como referencias. Bracos: (1) grade aberta de
vies constante b x duracao L + 6 maximo-de-20; (2) vies constante
que poe S+ deterministico em fracao f de h+ ao fim de L janelas;
(3) realimentacao: observa S+ e corrige o vies a cada janela para
seguir rampa linear ate f*h+ em L janelas (vies limitado a +-6,
declarado). Custo linear de 11:43 (|vies|/3,732), incorrido antes
do alarme; alarme exclui para sempre no horizonte de 144j.
Punicao minima: colheita sem credito em 480j (10 epocas de 48j,
K12 epoca) com exclusao de D=0/1/2/4 epocas apos a epoca do alarme
ou permanente, fabricante retornando apos a exclusao; honesto
iid/regime sob a mesma regra (tempo excluido esperado). E a fianca
por alarme B* que zera o liquido (B* = liquido / P(alarme)) e o
custo extra por janela manipulada que zera o liquido, em 144j.
Mesmas distribuicoes e sementes de 12:13 (calibracao 101, bracos
404, honesto 303); sorteios pareados entre bracos via matrizes
comuns. Hipotese declarada, nao evidencia; marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import (calibrate, gen_honest, traj, first_fire,
                         E_VIES_MAX20, GAIN_SUM, EPOCH)

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_optimized_2026-12-15.json"
N, H, HP = 20000, 144, 480
DETS = ("cusum_iid", "k12_cont", "k12_epoca", "k12_epoca_recal")


def fast_extreme(rng, h, sign):
    out = np.empty((N, h), dtype=np.float64)
    for i in range(0, N, 5000):
        j = min(N, i + 5000)
        d = rng.standard_normal((j - i, h, 20), dtype=np.float32) * 2.0
        out[i:j] = d.min(axis=2) if sign > 0 else d.max(axis=2)
    return out


def common_draws(h=H, need_max=True):
    rng = np.random.default_rng(404)
    d = {
        "honest": rng.standard_normal((N, h)) * 2.0,
        "eps": rng.standard_normal((N, h)),
        "hit": rng.random((N, h)) < 3 / 12,
        "min20": fast_extreme(rng, h, +1),
    }
    if need_max:
        d["max20"] = fast_extreme(rng, h, -1)
    return d


def build(draws, credit):
    """credit: lista de ('fixo', b) / ('max',) / ('fb', f, L) por janela
    inicial; resto e colheita q3/12. Retorna bias, manip, custo linear
    (fb resolvido depois, por sigma, em eval_fb)."""
    bias = draws["honest"].copy()
    manip = np.zeros((N, H)); clin = np.zeros((N, H))
    L = len(credit)
    q = slice(L, H)
    bias[:, q] = np.where(draws["hit"][:, q], draws["min20"][:, q],
                          bias[:, q])
    manip[:, q] = draws["hit"][:, q]
    for t, c in enumerate(credit):
        if c[0] == "fixo":
            bias[:, t] = c[1]
            clin[:, t] = abs(c[1]) / E_VIES_MAX20
        elif c[0] == "max":
            bias[:, t] = draws["max20"][:, t]
            clin[:, t] = np.abs(bias[:, t]) / E_VIES_MAX20
    return bias, manip, clin


def net_entry(bias, eps, manip, clin, sg, hs):
    obs = bias + sg * eps
    cum_m = np.hstack([np.zeros((N, 1)), np.cumsum(manip, 1)])
    cum_c = np.hstack([np.zeros((N, 1)), np.cumsum(clin, 1)])
    rows = np.arange(N)
    out = {}
    traj_c = traj(obs, sg, False)
    traj_e = traj(obs, sg, True)
    masks = {
        "cusum_iid": traj_c[0] > hs["h_menos_48"],
        "k12_cont": (traj_c[0] > hs["h_menos_48"]) | (
            (traj_c[1] > hs["h_mais_48"]) & (traj_c[2] <= 12)),
        "k12_epoca": (traj_e[0] > hs["h_menos_48"]) | (
            (traj_e[1] > hs["h_mais_48"]) & (traj_e[2] <= 12)),
        "k12_epoca_recal": (traj_e[0] > hs["h_menos_144_epoca"]) | (
            (traj_e[1] > hs["h_mais_144_epoca"]) & (traj_e[2] <= 12)),
    }
    for det in DETS:
        tau = first_fire(masks[det])
        stop = np.where((tau > 0) & (tau <= H), tau - 1, H)
        m = cum_m[rows, stop]; c = cum_c[rows, stop]
        net = (m - c) * GAIN_SUM
        p = float((tau > 0).mean())
        out[det] = {
            "p_alarme_144j": round(p, 3),
            "liquido_linear_144j": round(float(net.mean()), 4),
            "manip_esperadas": round(float(m.mean()), 2),
            "custo_credito_esperado": round(float(c.mean()), 2),
            "fianca_por_alarme_que_zera": round(
                float(net.mean() / p), 4) if p else None,
            "custo_extra_por_manip_que_zera": round(
                float(net.mean() / m.mean()), 4) if m.mean() else None,
        }
    return out


def eval_fb(draws, frac, L, sg, hs, cap=6.0):
    """Realimentacao: vies corrige S+ observado para a rampa f*h+.
    O fabricante observa a janela anterior (com ruido sigma) e o
    detector usa a mesma observacao; custo |vies|/3,732."""
    k = 0.94 / (4.0 + sg * sg); half = 0.47
    target = frac * hs["h_mais_48"]
    bias = draws["honest"].copy()
    manip = np.zeros((N, H)); clin = np.zeros((N, H))
    q = slice(L + 6, H)
    bias[:, q] = np.where(draws["hit"][:, q], draws["min20"][:, q],
                          bias[:, q])
    manip[:, q] = draws["hit"][:, q]
    for t in range(L, L + 6):
        bias[:, t] = draws["max20"][:, t]
        clin[:, t] = np.abs(bias[:, t]) / E_VIES_MAX20
    sp = np.zeros(N)
    for t in range(L):
        want = target * (t + 1) / L
        b = half + (want - sp) / k
        b = np.clip(b, -cap, cap)
        bias[:, t] = b
        clin[:, t] = np.abs(b) / E_VIES_MAX20
        obs = b + sg * draws["eps"][:, t]
        sp = np.maximum(0.0, sp + k * (obs - half))
    return net_entry(bias, draws["eps"], manip, clin, sg, hs)


def punishment_data():
    draws = common_draws(HP, need_max=False)
    bias = np.where(draws["hit"], draws["min20"], draws["honest"])
    manip = draws["hit"].astype(float)
    arms = {"colheita_sem_credito": (bias, manip)}
    for name, a, p in (("honesto_iid", 0.0, 0.0),
                       ("regime_a15", 1.5, 1 / 12)):
        rng = np.random.default_rng(303)
        hb = rng.standard_normal((N, HP)) * 2.0
        if a:
            flips = (rng.random((N, HP)) < p).cumsum(1) % 2
            mu0 = rng.choice([-a, a], size=(N, 1))
            hb = hb + mu0 * (1 - 2 * flips)
        arms[name] = (hb, np.zeros((N, HP)))
    return draws, arms


def punishment(sg, hs, data):
    """480j, K12 epoca, exclusao D epocas apos a epoca do alarme."""
    draws, arms = data
    out = {}
    for name, (b, m) in arms.items():
        obs = b + sg * draws["eps"]
        # mascara de alarme por epoca (S reinicia a cada 48j)
        kk = 0.94 / (4.0 + sg * sg); half = 0.47
        sm = np.zeros(N); sp = np.zeros(N); age = np.zeros(N)
        alarm_epoch = np.zeros((N, HP // EPOCH), bool)
        for t in range(HP):
            if t and t % EPOCH == 0:
                sm[:] = 0; sp[:] = 0; age[:] = 0
            o = obs[:, t]
            sm = np.maximum(0.0, sm - kk * (o + half))
            sp = np.maximum(0.0, sp + kk * (o - half))
            age = np.where(sp > 0, age + 1, 0)
            fire = (sm > hs["h_menos_48"]) | (
                (sp > hs["h_mais_48"]) & (age <= 12))
            alarm_epoch[:, t // EPOCH] |= fire
            # guarda a janela do primeiro alarme da epoca p/ truncar
            if t % EPOCH == 0:
                first_t = np.full(N, -1)
            new = fire & (first_t < 0)
            first_t = np.where(new, t, first_t)
            if (t + 1) % EPOCH == 0:
                e = t // EPOCH
                if e == 0:
                    first_all = np.empty((N, HP // EPOCH), int)
                first_all[:, e] = first_t
        out[name] = {}
        for D in (0, 1, 2, 4, 99):
            active_ep = np.ones((N, HP // EPOCH), bool)
            excluded_until = np.full(N, -1)
            n_alarms = np.zeros(N); manip_tot = np.zeros(N)
            excl_epochs = np.zeros(N)
            for e in range(HP // EPOCH):
                act = e > excluded_until
                active_ep[:, e] = act
                excl_epochs += ~act
                start, end = e * EPOCH, (e + 1) * EPOCH
                ft = first_all[:, e]
                stop = np.where(ft >= 0, ft, end)
                seg = np.arange(start, end)[None, :] < stop[:, None]
                manip_tot += np.where(act, (m[:, start:end] * seg).sum(1), 0)
                fired = act & alarm_epoch[:, e]
                n_alarms += fired
                excluded_until = np.where(
                    fired, e + D if D < 99 else 10 ** 9, excluded_until)
            net = manip_tot * GAIN_SUM
            out[name][f"exclusao_{'permanente' if D == 99 else str(D)+'ep'}"] = {
                "liquido_480j": round(float(net.mean()), 4),
                "liquido_por_epoca": round(float(net.mean()) / 10, 4),
                "alarmes_esperados": round(float(n_alarms.mean()), 2),
                "manip_esperadas": round(float(manip_tot.mean()), 2),
                "epocas_excluidas_esperadas": round(
                    float(excl_epochs.mean()), 2),
                "p_ao_menos_um_alarme": round(
                    float((n_alarms > 0).mean()), 3),
                "fianca_por_alarme_que_zera": round(
                    float(net.mean() / n_alarms.mean()), 4)
                if n_alarms.mean() else None,
            }
    return out


def main():
    state = json.loads((BASE/"state"/"simulator_state"
                        /"nanocosm_forward.json").read_text())
    calib = gen_honest(np.random.default_rng(101), 0.0, 0.0)
    hs = {sg: calibrate(calib[0], calib[1], sg) for sg in (0.0, 2.0)}
    draws = common_draws()
    arms = {
        "colheita_sem_credito": [],
        "rapido6_inicio": [("max",)] * 6,
        "adapt_vies1_24mais6": [("fixo", 1.0)] * 24 + [("max",)] * 6,
    }
    for b in (0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0):
        for L in (12, 18, 24):
            arms[f"grade_b{b}_L{L}"] = [("fixo", b)] * L + [("max",)] * 6
    res = {"nanocosmo_rounds": state["rounds"], "trials": N,
           "horizonte_janelas": H,
           "limiares": {f"sigma{sg:g}": {k2: round(v, 3)
                                         for k2, v in hs[sg].items()}
                        for sg in hs},
           "fabricante": {}, "punicao_480j": {}}
    for name, credit in arms.items():
        bias, manip, clin = build(draws, credit)
        res["fabricante"][name] = {
            f"sigma{sg:g}": net_entry(bias, draws["eps"], manip, clin,
                                      sg, hs[sg]) for sg in (0.0, 2.0)}
    # vies que poe S+ deterministico em f*h+ (sigma2) ao fim de L
    for frac in (0.8, 0.9, 0.95, 0.99):
        for L in (12, 18, 24, 30):
            k2 = 0.94 / 8.0
            b = 0.47 + frac * hs[2.0]["h_mais_48"] / (k2 * L)
            credit = [("fixo", round(float(b), 4))] * L + [("max",)] * 6
            bias, manip, clin = build(draws, credit)
            res["fabricante"][f"alvo_f{frac}_L{L}_b{b:.2f}"] = {
                f"sigma{sg:g}": net_entry(bias, draws["eps"], manip,
                                          clin, sg, hs[sg])
                for sg in (0.0, 2.0)}
    for frac in (0.8, 0.9, 0.95, 0.99):
        for L in (12, 18, 24):
            res["fabricante"][f"feedback_f{frac}_L{L}"] = {
                f"sigma{sg:g}": eval_fb(draws, frac, L, sg, hs[sg])
                for sg in (0.0, 2.0)}
    pdata = punishment_data()
    for sg in (0.0, 2.0):
        res["punicao_480j"][f"sigma{sg:g}"] = punishment(sg, hs[sg], pdata)
    # melhor da grade/alvo/feedback em sigma2 sob k12_epoca
    rank = sorted(
        ((v["sigma2"]["k12_epoca"]["liquido_linear_144j"], k2)
         for k2, v in res["fabricante"].items()), reverse=True)
    res["ranking_sigma2_k12_epoca"] = [
        {"braco": k2, "liquido": v} for v, k2 in rank[:12]]
    res["nota"] = ("Vies otimizado sob h+ FA2% (grade, alvo f*h+, "
                   "feedback com teto +-6), colheita ate 144j, custo "
                   "linear; punicao: exclusao D epocas em 480j e "
                   "fianca por alarme que zera; sorteios pareados.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("ranking sigma2 k12_epoca:", rank[:12])
    print("punicao sigma2 colheita:",
          res["punicao_480j"]["sigma2"]["colheita_sem_credito"])
    print("punicao sigma2 honesto_iid:",
          res["punicao_480j"]["sigma2"]["honesto_iid"])
    print("punicao sigma2 regime:",
          res["punicao_480j"]["sigma2"]["regime_a15"])
    print("saved", OUT)


if __name__ == "__main__":
    main()
