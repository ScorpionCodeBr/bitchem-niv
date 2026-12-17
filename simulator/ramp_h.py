"""BitChem rodada 2026-12-14 11:43 -03: rampa lenta de h + velocidade de saida.

Proximo passo de 11:13. Achado anterior: teto anti-ionizacao exige conhecer
a tolerancia do poupador antes de operar, e sondar operando destroi o
estoque antes de aprender (saida ate 50%/ciclo, reentrada 5%/ciclo --
assimetria declarada). Perguntas desta rodada:
 1) Rampa lenta: limitar |delta h| por ciclo (0,01/0,02/0,05 p.p.), com h
    nascendo em 0 na genese e subindo ate o teto declarado, sondando com
    dano pequeno por ciclo -- salva o teto declarado errado para cima
    (declarado 0,30%, verdadeiro 0,10%-0,25%, q=1%)? Sozinha ou com
    adaptativo (bisect) que aprende durante a subida?
 2) Erro para baixo (declarado 0,20%, verdadeiro 0,30%): rampa + adapt_up
    sobe sondando devagar sem ionizar?
 3) Sensibilidade a velocidade de saida e_max (0,05-0,5): se a saida real
    for lenta, o adaptativo sem rampa volta a ser viavel? E a rampa?
Modelo identico a tolerance_sweep (mix 70/30, reserva-alvo 3%, perda 20%,
choque 7,5 p.p. no ciclo 6, 60 ciclos), com dois parametros novos:
 ramp  = limite de |delta h| por ciclo (None = sem limite, h nasce em
         min(teto, custo) como antes)
 e_max = fracao maxima de saida por ciclo quando h >> tolerancia.
Com rampa, h comeca em 0: a reserva sangra o custo inteiro nos primeiros
ciclos -- esse e o preco declarado da sondagem lenta, nao um detalhe.
"""
import json, math
from pathlib import Path
from exit_spiral import cost_per_cycle, H_MAX, LOSS, TARGET
from tolerance_sweep import verdict

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "ramp_h_2026-12-14.json"


def simulate(q, tol_true, cap0, controller="cap_fixo", ramp=None, e_max=0.5,
             share_high0=0.30, shock_cycle=6, shock_delta_t=0.075,
             cycles=60, k=0.2, alfa_ff=0.3, clip_inc=0.001, scale=0.0005,
             reentry=0.05, cap_max=None, reserve0=None):
    low, high = 1 - share_high0, share_high0
    reserve = TARGET if reserve0 is None else reserve0
    cost_inf = cost_per_cycle(share_high0, q)
    cap = cap0
    cap_max = cap_max if cap_max is not None else cap0
    safe, unsafe = 0.0, None
    h = 0.0 if ramp is not None else min(cap, cost_inf)
    traj = []
    for n in range(cycles):
        stock = low + high
        x = high / stock if stock else 1.0
        cost = cost_per_cycle(x, q)
        shock = shock_delta_t * LOSS if n == shock_cycle else 0.0
        reserve_before = reserve
        reserve += h - cost - shock
        traj.append({"ciclo": n, "h_pct": round(100 * h, 4),
                     "teto_pct": round(100 * cap, 4),
                     "custo_real_pct": round(100 * cost, 4),
                     "reserva_pct": round(100 * reserve, 3),
                     "estoque": round(stock, 4),
                     "frac_alto_giro_pct": round(100 * x, 2)})
        if reserve < 0:
            traj[-1]["evento"] = "reserva_ruina"
            break
        cost_obs = h - (reserve - reserve_before)
        cost_obs_clip = min(cost_obs, cost_inf + clip_inc)
        cost_inf = max(0.0, (1 - alfa_ff) * cost_inf + alfa_ff * cost_obs_clip)
        h_next = min(H_MAX, max(0.0, cost_inf + k * (TARGET - reserve)))
        h_applied = min(h_next, cap)
        if ramp is not None:
            h_applied = min(h + ramp, max(h - ramp, h_applied))
        exit_low = 0.0
        for name in ("low", "high"):
            tol = tol_true if name == "low" else H_MAX
            cur = low if name == "low" else high
            init = (1 - share_high0) if name == "low" else share_high0
            exit_frac = 0.0 if h_applied <= tol else e_max * (1 - math.exp(-(h_applied - tol) / scale))
            if name == "low":
                exit_low = exit_frac
            cur *= (1 - exit_frac)
            if h_applied < tol:
                cur += reentry * max(0.0, init - cur)
            if name == "low":
                low = cur
            else:
                high = cur
        if controller == "adapt_10pct" and exit_low > 0.001:
            cap *= 0.90
        elif controller in ("adapt_bisect", "adapt_up"):
            if exit_low > 0.001:
                unsafe = h_applied
                cap = (safe + unsafe) / 2
            else:
                safe = max(safe, h_applied)
                if controller == "adapt_up" and reserve < TARGET and cap < cap_max:
                    cap = min(cap_max, cap * 1.10)
                elif unsafe is not None:
                    cap = (safe + unsafe) / 2
        h = min(h_next, cap)
        if ramp is not None:
            h = min(h_applied + ramp, max(h_applied - ramp, h))
            h = max(0.0, h)
    return traj


def main():
    res = {"rampa_erro_cima": {}, "rampa_erro_baixo": {}, "sensibilidade_e_max": {}}
    # 1) erro para cima: declarado 0,30%, q=1%, rampas x controladores
    for tol_true in (0.001, 0.0015, 0.002, 0.0025):
        for ramp in (None, 0.0001, 0.0002, 0.0005):
            for ctrl in ("cap_fixo", "adapt_bisect"):
                traj = simulate(0.01, tol_true=tol_true, cap0=0.003,
                                controller=ctrl, ramp=ramp)
                rname = "sem_rampa" if ramp is None else f"rampa{100*ramp:.2f}pp"
                name = f"verdadeiro{100*tol_true:.2f}_{rname}_{ctrl}"
                res["rampa_erro_cima"][name] = {"veredito": verdict(traj), "trajetoria": traj}
                print(name, "->", verdict(traj))
    # 2) erro para baixo: declarado 0,20%, verdadeiro 0,30%
    for ramp in (None, 0.0001, 0.0002, 0.0005):
        for ctrl, cap_max in (("cap_fixo", None), ("adapt_up", 0.0035)):
            traj = simulate(0.01, tol_true=0.003, cap0=0.002,
                            controller=ctrl, ramp=ramp, cap_max=cap_max)
            rname = "sem_rampa" if ramp is None else f"rampa{100*ramp:.2f}pp"
            name = f"{rname}_{ctrl}"
            res["rampa_erro_baixo"][name] = {"veredito": verdict(traj), "trajetoria": traj}
            print("erro_baixo", name, "->", verdict(traj))
    # 3) sensibilidade e_max: erro para cima (verdadeiro 0,20%) e para baixo
    for e_max in (0.05, 0.1, 0.2, 0.5):
        for ramp in (None, 0.0002):
            traj = simulate(0.01, tol_true=0.002, cap0=0.003,
                            controller="adapt_bisect", ramp=ramp, e_max=e_max)
            rname = "sem_rampa" if ramp is None else "rampa0.02pp"
            name = f"cima_verdadeiro0.20_emax{e_max}_{rname}_bisect"
            res["sensibilidade_e_max"][name] = {"veredito": verdict(traj), "trajetoria": traj}
            print(name, "->", verdict(traj))
        traj = simulate(0.01, tol_true=0.003, cap0=0.002,
                        controller="adapt_up", cap_max=0.0035, e_max=e_max)
        name = f"baixo_emax{e_max}_sem_rampa_adapt_up"
        res["sensibilidade_e_max"][name] = {"veredito": verdict(traj), "trajetoria": traj}
        print(name, "->", verdict(traj))
    OUT.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
