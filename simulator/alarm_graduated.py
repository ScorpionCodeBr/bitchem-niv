"""BitChem rodada 2026-12-15 13:13 -03: fianca graduada.

Proximo passo nomeado em 12:43: confiscar so a partir do 2o alarme
numa janela rolante de epocas, ou proporcional ao excesso de S-
sobre h- no alarme, medindo fabricante (colheita sem credito),
honesto iid e regime a=1,5 em 480j sigma2 -- alguma graduacao
separa fabricante de regime, ou os dois tem a mesma assinatura?

Desenho declarado: 10 epocas de 48j, K12 epoca, sem exclusao
(fianca substitui exclusao; readmissao imediata na epoca seguinte,
alarme trunca a colheita da epoca). Mesmas distribuicoes/sementes
de 12:43 (punishment_data: calibracao 101, bracos 404, honesto
303; 20.000 sequencias pareadas). Cada familia de regra e
CALIBRADA para confiscar, em esperanca, exatamente o lucro bruto
do fabricante (liquido zero) -- comparacao a dissuasao igual; o
que se compara e quanto a mesma regra cobra do honesto iid e do
regime. Excesso = quanto a estatistica que disparou passou do
limiar na janela do primeiro disparo da epoca (sem usar dados
pos-alarme). Tambem registra a cauda do disparo (S- ou S+ rapido)
como variavel de separacao candidata. Hipotese declarada, nao
evidencia; marco zero intacto.
"""
import json
from pathlib import Path
import numpy as np
from alarm_epoch import calibrate, gen_honest, EPOCH, GAIN_SUM
from alarm_optimized import punishment_data, N, HP

BASE = Path(__file__).resolve().parents[1]
OUT = BASE/"state"/"simulator_state"/"alarm_graduated_2026-12-15.json"
EP = HP // EPOCH


def epoch_events(bias, manip, eps, sg, hs):
    """Por epoca: alarme, excesso no 1o disparo, cauda, manipulacoes
    truncadas no disparo."""
    obs = bias + sg * eps
    kk = 0.94 / (4.0 + sg * sg); half = 0.47
    alarm = np.zeros((N, EP), bool)
    excess = np.zeros((N, EP)); tail_minus = np.zeros((N, EP), bool)
    manip_tot = np.zeros(N)
    for e in range(EP):
        sm = np.zeros(N); sp = np.zeros(N); age = np.zeros(N)
        fired = np.zeros(N, bool)
        for t in range(e * EPOCH, (e + 1) * EPOCH):
            o = obs[:, t]
            sm = np.maximum(0.0, sm - kk * (o + half))
            sp = np.maximum(0.0, sp + kk * (o - half))
            age = np.where(sp > 0, age + 1, 0)
            fire_m = sm > hs["h_menos_48"]
            fire_p = (sp > hs["h_mais_48"]) & (age <= 12)
            new = (fire_m | fire_p) & ~fired
            if new.any():
                exc = np.where(fire_m, sm - hs["h_menos_48"],
                               sp - hs["h_mais_48"])
                excess[new, e] = exc[new]
                tail_minus[new, e] = fire_m[new]
            manip_tot += np.where(fired | new, 0.0, manip[:, t])  # janela do disparo nao conta, como em 12:43
            fired |= fire_m | fire_p
        alarm[:, e] = fired
    return {"alarm": alarm, "excess": excess,
            "tail_minus": tail_minus, "gross": manip_tot * GAIN_SUM,
            "manip": manip_tot}


def prior_count(alarm, w):
    """Alarmes nas w epocas anteriores (w=None: todas)."""
    out = np.zeros_like(alarm, dtype=float)
    for e in range(EP):
        lo = 0 if w is None else max(0, e - w)
        out[:, e] = alarm[:, lo:e].sum(1)
    return out


def rule_units(ev):
    """Unidades de confisco por epoca (escala calibrada depois)."""
    a, x, tm = ev["alarm"].astype(float), ev["excess"], ev["tail_minus"]
    p_ever = prior_count(ev["alarm"], None)
    p2 = prior_count(ev["alarm"], 2)
    p4 = prior_count(ev["alarm"], 4)
    theta = 0.10  # excesso mediano aprox.; grade abaixo cobre
    return {
        "plana": a,
        "livre_primeiro_sempre": a * (p_ever >= 1),
        "livre_primeiro_janela3": a * (p2 >= 1),
        "livre_primeiro_janela5": a * (p4 >= 1),
        "escalada_janela5": a * np.minimum(p4, 3),
        "so_cauda_menos": a * tm,
        "proporcional_excesso": a * x,
        "raiz_excesso": a * np.sqrt(x),
        "excesso_acima_010": a * np.maximum(0.0, x - theta),
        "limiar_excesso_010": a * (x > theta),
        "limiar_excesso_025": a * (x > 0.25),
        "livre_primeiro_mais_excesso": a * (p_ever >= 1) * x,
        "teto2x_proporcional": None,  # tratado a parte (nao linear)
    }


def main():
    state = json.loads((BASE/"state"/"simulator_state"
                        /"nanocosm_forward.json").read_text())
    calib = gen_honest(np.random.default_rng(101), 0.0, 0.0)
    hs = {sg: calibrate(calib[0], calib[1], sg) for sg in (0.0, 2.0)}
    draws, arms = punishment_data()
    res = {"nanocosmo_rounds": state["rounds"], "trials": N,
           "horizonte_janelas": HP, "epocas": EP,
           "limiares": {f"sigma{sg:g}": {k: round(v, 3)
                                         for k, v in hs[sg].items()}
                        for sg in hs},
           "assinatura": {}, "regras_calibradas": {}}
    for sg in (2.0, 0.0):
        ev = {name: epoch_events(b, m, draws["eps"], sg, hs[sg])
              for name, (b, m) in arms.items()}
        fab = ev["colheita_sem_credito"]
        gross = float(fab["gross"].mean())
        res["assinatura"][f"sigma{sg:g}"] = {}
        for name, e in ev.items():
            al = e["alarm"]
            res["assinatura"][f"sigma{sg:g}"][name] = {
                "lucro_bruto_480j": round(float(e["gross"].mean()), 4),
                "alarmes_esperados": round(float(al.sum(1).mean()), 3),
                "p_ao_menos_um": round(float((al.sum(1) > 0).mean()), 3),
                "p_dois_ou_mais": round(float((al.sum(1) >= 2).mean()), 3),
                "excesso_medio_no_alarme": round(float(
                    e["excess"][al].mean()), 4) if al.any() else None,
                "excesso_mediano_no_alarme": round(float(
                    np.median(e["excess"][al])), 4) if al.any() else None,
                "fracao_alarmes_cauda_menos": round(float(
                    e["tail_minus"][al].mean()), 3) if al.any() else None,
            }
        units = {name: rule_units(e) for name, e in ev.items()}
        rules = {}
        for rule in units["colheita_sem_credito"]:
            if rule == "teto2x_proporcional":
                continue
            fu = units["colheita_sem_credito"][rule].sum(1)
            scale = gross / fu.mean() if fu.mean() > 0 else None
            entry = {"escala_que_zera_fabricante": round(float(scale), 4)
                     if scale else None}
            for name, e in ev.items():
                conf = scale * units[name][rule].sum(1)
                entry[name] = {
                    "confisco_esperado": round(float(conf.mean()), 4),
                    "p_algum_confisco": round(float((conf > 0).mean()), 3),
                    "liquido_480j": round(float(
                        e["gross"].mean() - conf.mean()), 4),
                }
            rules[rule] = entry
        # teto 2x a fianca plana, proporcional ao excesso: calibra c
        # por bisseccao (confisco fabricante = lucro bruto)
        flat_b = gross / fab["alarm"].sum(1).mean()
        cap = 2 * flat_b
        fx = fab["excess"] * fab["alarm"]
        lo, hi = 0.0, 1e6
        for _ in range(80):
            mid = (lo + hi) / 2
            if np.minimum(cap, mid * fx).sum(1).mean() < gross:
                lo = mid
            else:
                hi = mid
        c = (lo + hi) / 2
        entry = {"escala_que_zera_fabricante": round(float(c), 4),
                 "teto_por_alarme": round(float(cap), 4),
                 "fianca_plana_referencia": round(float(flat_b), 4)}
        for name, e in ev.items():
            conf = np.minimum(cap, c * e["excess"] * e["alarm"]).sum(1)
            entry[name] = {
                "confisco_esperado": round(float(conf.mean()), 4),
                "p_algum_confisco": round(float((conf > 0).mean()), 3),
                "liquido_480j": round(float(
                    e["gross"].mean() - conf.mean()), 4),
            }
        rules["teto2x_proporcional"] = entry
        res["regras_calibradas"][f"sigma{sg:g}"] = rules
        print(f"sigma{sg:g} bruto_fab={gross:.4f} "
              f"alarmes_fab={fab['alarm'].sum(1).mean():.2f}")
        for rule, entry in rules.items():
            print(f"  {rule:32s} escala={entry['escala_que_zera_fabricante']}"
                  f" iid={entry['honesto_iid']['confisco_esperado']:.3f}"
                  f" regime={entry['regime_a15']['confisco_esperado']:.3f}")
    OUT.write_text(json.dumps(res, indent=1))
    print("saved", OUT)


if __name__ == "__main__":
    main()
