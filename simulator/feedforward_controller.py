"""BitChem rodada 2026-12-14 10:43 -03: controlador feedforward de h.

Hipotese declarada (proximo passo de 10:13). O proporcional corrige o
windup mas equilibra com offset = custo/k e nao salva o choque grande
no regime fragil (q=1%, choque 7,5 p.p.: ruina ciclo 11). Pergunta:
inferir o custo agregado da propria variacao da reserva
(delta_reserva = h - custo - choque, observavel sem medir t nota a
nota) e usar h = custo_inferido + k*(alvo - reserva) segura o choque
grande sem cruzar a tolerancia do baixo giro (0,30%/ciclo)?

Armadilha declarada antes de rodar: no ciclo do choque, a inferencia
ingenuua le o choque unico como custo recorrente (custo_obs = custo +
1,5% do estoque) e a media movel carrega esse fantasma por varios
ciclos -- feedforward ingenuo pode ser PIOR que o proporcional,
expulsando o baixo giro por um custo que ja passou. Variantes:
  ff_ingenuo : EMA do custo observado (alfa_ff), sem protecao
  ff_clip    : custo_obs limitado a custo_inferido + teto_incremento
               (estimador robusto: choque nao vira custo recorrente)
  ff_teto_tol: ff_clip com h limitado a tolerancia do baixo giro
               (anti-ionizacao: nunca expulsa quem gira pouco; a
               reserva se repoe devagar se custo < tolerancia)
  prop       : proporcional de 10:13, referencia
Modelo de segmentos/custo/saida identico a exit_spiral.py.
"""
import json, math
from pathlib import Path
from exit_spiral import cost_per_cycle, H_MAX, LOSS, TARGET

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "feedforward_controller_2026-12-14.json"
TOL_LOW = 0.003


def simulate(q, share_high0=0.30, shock_cycle=6, shock_delta_t=0.075,
             cycles=60, controller='ff_clip', k=0.2, alfa_ff=0.3,
             clip_inc=0.001, e_max=0.5, scale=0.0005, reentry=0.05,
             reserve0=TARGET, second_shock_cycle=None):
    low, high = 1 - share_high0, share_high0
    reserve = reserve0
    cost_inf = cost_per_cycle(share_high0, q)  # prior declarado = custo inicial
    h = cost_inf
    traj = []
    for n in range(cycles):
        stock = low + high
        x = high / stock if stock else 1.0
        cost = cost_per_cycle(x, q)
        shock = shock_delta_t * LOSS if n in (shock_cycle, second_shock_cycle) else 0.0
        reserve_before = reserve
        reserve += h - cost - shock
        traj.append({"ciclo": n, "h_pct": round(100 * h, 4),
                     "custo_real_pct": round(100 * cost, 4),
                     "custo_inferido_pct": round(100 * cost_inf, 4),
                     "reserva_pct": round(100 * reserve, 3),
                     "estoque": round(stock, 4),
                     "frac_alto_giro_pct": round(100 * x, 2)})
        if reserve < 0:
            traj[-1]["evento"] = "reserva_ruina"
            break
        # inferencia: custo_obs = h - delta_reserva (inclui choque!)
        cost_obs = h - (reserve - reserve_before)
        if controller == 'ff_ingenuo':
            cost_inf = (1 - alfa_ff) * cost_inf + alfa_ff * cost_obs
        elif controller in ('ff_clip', 'ff_teto_tol'):
            cost_obs_clip = min(cost_obs, cost_inf + clip_inc)
            cost_inf = max(0.0, (1 - alfa_ff) * cost_inf + alfa_ff * cost_obs_clip)
        # controlador
        if controller == 'prop':
            h = k * (TARGET - reserve)
        else:
            h = cost_inf + k * (TARGET - reserve)
        cap = TOL_LOW if controller == 'ff_teto_tol' else H_MAX
        h = min(cap, max(0.0, h))
        # saida/reentrada (identico a exit_spiral)
        for name in ("low", "high"):
            tol = TOL_LOW if name == "low" else H_MAX
            cur = low if name == "low" else high
            init = (1 - share_high0) if name == "low" else share_high0
            exit_frac = 0.0 if h <= tol else e_max * (1 - math.exp(-(h - tol) / scale))
            cur *= (1 - exit_frac)
            if h < tol:
                cur += reentry * max(0.0, init - cur)
            if name == "low":
                low = cur
            else:
                high = cur
    return traj


def verdict(traj):
    last = traj[-1]
    h_max = max(t["h_pct"] for t in traj)
    stock_min = min(t["estoque"] for t in traj)
    if last.get("evento") == "reserva_ruina":
        return f"RUINA ciclo {last['ciclo']}, h_max {h_max}%/ciclo, estoque_min {stock_min}"
    return (f"estavel: estoque {last['estoque']} (min {stock_min}), alto giro "
            f"{last['frac_alto_giro_pct']}%, h {last['h_pct']}% (max {h_max}%), "
            f"reserva {last['reserva_pct']}%, custo_inf {last['custo_inferido_pct']}% "
            f"vs real {last['custo_real_pct']}%")


def main():
    scenarios = {}
    for ctrl in ('prop', 'ff_ingenuo', 'ff_clip', 'ff_teto_tol'):
        scenarios[f"q1_choque7.5_{ctrl}"] = dict(q=0.01, controller=ctrl)
        scenarios[f"q1_choque2.5_{ctrl}"] = dict(q=0.01, controller=ctrl, shock_delta_t=0.025)
        scenarios[f"q0.1_choque7.5_{ctrl}"] = dict(q=0.001, controller=ctrl)
    # sensibilidade do estimador robusto
    scenarios["q1_choque7.5_ff_clip_alfa0.1"] = dict(q=0.01, controller='ff_clip', alfa_ff=0.1)
    scenarios["q1_choque7.5_ff_clip_alfa0.6"] = dict(q=0.01, controller='ff_clip', alfa_ff=0.6)
    scenarios["q1_choque7.5_ff_clip_k0.05"] = dict(q=0.01, controller='ff_clip', k=0.05)
    scenarios["q1_choque7.5_ff_teto_tol_k0.05"] = dict(q=0.01, controller='ff_teto_tol', k=0.05)
    # segundo choque enquanto a reserva ainda se repoe (ciclo 12)
    scenarios["q1_dois_choques7.5_ff_teto_tol"] = dict(q=0.01, controller='ff_teto_tol', second_shock_cycle=12)
    scenarios["q1_dois_choques7.5_ff_clip"] = dict(q=0.01, controller='ff_clip', second_shock_cycle=12)
    scenarios["q1_dois_choques7.5_prop"] = dict(q=0.01, controller='prop', second_shock_cycle=12)
    # regime em que custo inicial ja supera a tolerancia: teto nao pode salvar
    scenarios["q1.5_choque7.5_ff_teto_tol"] = dict(q=0.015, controller='ff_teto_tol')
    scenarios["q1.5_choque7.5_ff_clip"] = dict(q=0.015, controller='ff_clip')
    # prior errado: custo inferido inicial nao e conhecido na pratica;
    # aqui o prior e o custo inicial exato -- declarar o vies e testar
    # via alfa alto (esquece o prior rapido) ja coberto acima.
    res = {"cenarios": {}}
    for name, kw in scenarios.items():
        traj = simulate(**kw)
        res["cenarios"][name] = {"veredito": verdict(traj), "trajetoria": traj}
        print(name, "->", verdict(traj))
    # tempo de reposicao da reserva sob teto (custo q1 mix30 vs tol)
    res["aritmetica"] = {
        "custo_q1_mix30_pct_ciclo": round(100 * cost_per_cycle(0.30, 0.01), 4),
        "tol_baixo_pct": 100 * TOL_LOW,
        "folga_sob_teto_pp_ciclo": round(100 * (TOL_LOW - cost_per_cycle(0.30, 0.01)), 4),
        "ciclos_repor_choque_1.5pct_sob_teto": round(0.015 / (TOL_LOW - cost_per_cycle(0.30, 0.01)), 1),
        "custo_q1.5_mix30_pct_ciclo": round(100 * cost_per_cycle(0.30, 0.015), 4),
    }
    print(json.dumps(res["aritmetica"], indent=1))
    OUT.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
