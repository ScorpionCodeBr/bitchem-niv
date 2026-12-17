"""BitChem rodada 2026-12-14 11:13 -03: sensibilidade a tolerancia + teto adaptativo.

Proximo passo de 10:43. Achado anterior: quem salva o choque grande e o
teto de h na tolerancia do baixo giro (anti-ionizacao), sob a condicao
custo_do_mix < tolerancia. Mas a tolerancia real do poupador ninguem mede
(0,30%/ciclo = 3,6%/ano e hipotese declarada). Perguntas desta rodada:
 1) Mapa tolerancia (0,10%-0,50%/ciclo) x q sob controlador com teto
    oraculo (teto = tolerancia verdadeira): onde a condicao vale?
 2) Teto declarado ERRADO para cima (declarado 0,30%, verdadeiro menor):
    o que acontece, e um teto adaptativo que estima a tolerancia pela
    saida observada quando h encosta nela salva?
 3) Teto declarado errado para baixo (conservador demais): quanto custa?
    Adaptativo que sobe o teto quando nao ha saida recupera?
Adaptativos testados (so observam a fracao de saida do baixo giro no
ciclo, nao a tolerancia):
  adapt_10pct : se houve saida, teto *= 0,90
  adapt_bisect: mantem [seguro, inseguro]; saida -> inseguro=h_atual,
                teto=(seguro+inseguro)/2; sem saida -> seguro=max(seguro,h)
  adapt_up    : bisect + se sem saida e reserva<alvo, teto sobe 10%/ciclo
                ate o teto declarado maximo (para o erro para baixo)
Modelo de custo/saida identico a exit_spiral/feedforward (mix 70/30,
reserva-alvo 3%, perda 20%, choque 7,5 p.p. no ciclo 6, 60 ciclos).
Vies declarado herdado: prior do custo inferido = custo inicial exato.
"""
import json, math
from pathlib import Path
from exit_spiral import cost_per_cycle, H_MAX, LOSS, TARGET

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "tolerance_sweep_2026-12-14.json"


def simulate(q, tol_true, cap0, controller="cap_fixo", share_high0=0.30,
             shock_cycle=6, shock_delta_t=0.075, cycles=60, k=0.2,
             alfa_ff=0.3, clip_inc=0.001, e_max=0.5, scale=0.0005,
             reentry=0.05, cap_max=None):
    low, high = 1 - share_high0, share_high0
    reserve = TARGET
    cost_inf = cost_per_cycle(share_high0, q)
    cap = cap0
    cap_max = cap_max if cap_max is not None else cap0
    safe, unsafe = 0.0, None
    h = min(cap, cost_inf)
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
        # saida/reentrada com a tolerancia VERDADEIRA; h aplicado = min(h_next, cap)
        h_applied = min(h_next, cap)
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
        # adaptacao do teto a partir da saida observada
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
    return traj


def verdict(traj):
    last = traj[-1]
    stock_min = min(t["estoque"] for t in traj)
    res_min = min(t["reserva_pct"] for t in traj)
    if last.get("evento") == "reserva_ruina":
        return (f"RUINA ciclo {last['ciclo']}, estoque_min {stock_min}, "
                f"alto_giro {last['frac_alto_giro_pct']}%, teto_final {last['teto_pct']}%")
    return (f"estavel: estoque {last['estoque']} (min {stock_min}), alto giro "
            f"{last['frac_alto_giro_pct']}%, reserva {last['reserva_pct']}% "
            f"(min {res_min}%), teto_final {last['teto_pct']}%, h {last['h_pct']}%")


def main():
    res = {"mapa_oraculo": {}, "erro_teto": {}, "aritmetica": {}}
    # 1) mapa tolerancia x q, teto oraculo (= tolerancia verdadeira)
    for tol in (0.001, 0.0015, 0.002, 0.0025, 0.003, 0.004, 0.005):
        for q in (0.001, 0.005, 0.01, 0.015, 0.02):
            traj = simulate(q, tol_true=tol, cap0=tol)
            name = f"tol{100*tol:.2f}_q{100*q:.1f}"
            res["mapa_oraculo"][name] = {
                "custo_mix_pct": round(100 * cost_per_cycle(0.30, q), 4),
                "condicao_custo_menor_tol": cost_per_cycle(0.30, q) < tol,
                "veredito": verdict(traj)}
            print(name, "custo_mix", res["mapa_oraculo"][name]["custo_mix_pct"],
                  "->", verdict(traj))
    # 2) teto declarado 0,30% errado para cima (tol verdadeira menor), q=1%
    for tol_true in (0.001, 0.0015, 0.002, 0.0025):
        for ctrl in ("cap_fixo", "adapt_10pct", "adapt_bisect"):
            traj = simulate(0.01, tol_true=tol_true, cap0=0.003, controller=ctrl)
            name = f"declarado0.30_verdadeiro{100*tol_true:.2f}_{ctrl}"
            res["erro_teto"][name] = {"veredito": verdict(traj), "trajetoria": traj}
            print(name, "->", verdict(traj))
    # 3) teto declarado errado para baixo: declarado 0,20%, verdadeiro 0,30%
    for ctrl, cap_max in (("cap_fixo", None), ("adapt_up", 0.0035)):
        traj = simulate(0.01, tol_true=0.003, cap0=0.002, controller=ctrl, cap_max=cap_max)
        name = f"declarado0.20_verdadeiro0.30_{ctrl}"
        res["erro_teto"][name] = {"veredito": verdict(traj), "trajetoria": traj}
        print(name, "->", verdict(traj))
    # custo do mix por q (fronteira analitica: tol > custo_mix)
    res["aritmetica"] = {f"custo_mix_q{100*q:.1f}_pct": round(100 * cost_per_cycle(0.30, q), 4)
                         for q in (0.001, 0.005, 0.01, 0.015, 0.02)}
    print(json.dumps(res["aritmetica"], indent=1))
    OUT.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
