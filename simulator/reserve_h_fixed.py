"""BitChem rodada 2026-12-14 09:43 -03: h fixo pre-comprometido + reserva.

Hipotese declarada sobre o estado de hoje (marco zero respeitado).
Herdado de 09:13: no vencimento compulsorio, custo/ciclo = t*perda e
h de equilibrio = t*perda; teto de arbitragem 0,50%/ciclo. Pergunta:
h FIXO (ex. 0,50%/ciclo) com reserva absorvendo o erro h - t*perda
evita medir t (sem registro/triagem)? Dimensionar a reserva, o tempo
ate a ruina quando o drift e negativo, e se o spread do tomador
(regua real 3,8%/ano) financia o deficit sem recriar triagem.

Modelo declarado: ciclo = tenor 30d (mu=12/ano de limpeza no
vencimento); dt/dt = spin*q*(1-t) - mu*t; custo/ciclo = t*perda;
reserva_{n+1} = reserva_n + h - custo_n (+ spread, quando ligado).
Choque de lista: t salta de uma vez (expansao retroativa da lista).
"""
import json, math
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "reserve_h_fixed_2026-12-14.json"

H = 0.005            # 0,50%/ciclo, teto de arbitragem de 08:13/09:13
LOSS = 0.20
MU = 12.0            # tenor 30d
BORROWER_RATE = 0.038  # regua real de emprestimo estavel ja usada


def t_steady(spin, q, mu=MU):
    g = spin * q
    return g / (g + mu)


def drift_per_cycle(spin, q, loss=LOSS, h=H):
    """h - t*perda em regime, fracao do estoque/ciclo. >0 reserva cresce."""
    return h - t_steady(spin, q) * loss


def ruin_cycles(reserve0, spin, q, loss=LOSS, h=H):
    d = drift_per_cycle(spin, q, loss, h)
    return math.inf if d >= 0 else reserve0 / (-d)


def shock_cost(delta_t, loss=LOSS):
    """Expansao retroativa da lista: custo unico delta_t*perda, em
    multiplos de h (ciclos de premio que o choque consome)."""
    return {"custo_pct_estoque": round(100 * delta_t * loss, 4),
            "em_ciclos_de_h": round(delta_t * loss / H, 2)}


def spread_income_per_cycle(loan_share, rate=BORROWER_RATE):
    """Spread do tomador por ciclo de 30d, fracao do estoque."""
    return loan_share * rate / 12


def simulate(spin, q, reserve0, cycles=36, loss=LOSS, h=H,
             shock_cycle=None, shock_delta_t=0.0, loan_share=0.0):
    t = t_steady(spin, q)
    reserve, traj = reserve0, []
    for n in range(cycles):
        if shock_cycle is not None and n == shock_cycle:
            t = min(1.0, t + shock_delta_t)
        cost = t * loss
        reserve += h - cost + spread_income_per_cycle(loan_share)
        traj.append({"ciclo": n, "t": round(t, 6),
                     "custo_pct": round(100 * cost, 4),
                     "reserva_pct": round(100 * reserve, 4)})
        # t evolui um mes: geracao spin*q, limpeza mu no vencimento
        g = spin * q
        t = t + (g * (1 - t) - MU * t) / 12
        if reserve < 0:
            break
    return traj


def main():
    scenarios = {
        "media_spin12_q0.1%": (12, 0.001),
        "comerciante_semanal_q0.1%": (52, 0.001),
        "comerciante_semanal_q1%": (52, 0.01),
        "diario_q0.1%": (365, 0.001),
        "diario_q0.01%": (365, 0.0001),
        "poupador_spin2_q1%": (2, 0.01),
    }
    res = {
        "h_fixo_pct_ciclo": 100 * H, "perda": LOSS, "tenor_dias": 30,
        "regime": {
            name: {
                "t_steady_pct": round(100 * t_steady(spin, q), 4),
                "custo_ciclo_pct": round(100 * t_steady(spin, q) * LOSS, 4),
                "drift_reserva_pct_ciclo": round(100 * drift_per_cycle(spin, q), 4),
                "ruina_ciclos_reserva1.5pct": (
                    "nunca (drift>=0)" if math.isinf(ruin_cycles(0.015, spin, q))
                    else round(ruin_cycles(0.015, spin, q), 1)),
            } for name, (spin, q) in scenarios.items()
        },
        # fronteira: h fixo so e sustentavel se t_steady*perda <= h,
        # i.e. spin*q <= mu*h/(perda-h) -- um teto sobre spin*q, nao sobre t medido
        "fronteira_spin_q_max": round(MU * H / (LOSS - H), 4),
        "choques_lista": {f"delta_t={dt:.1%}": shock_cost(dt)
                          for dt in (0.025, 0.075, 0.20)},
        "spread_tomador_pct_ciclo": {
            f"loan_share={ls:.0%}": round(100 * spread_income_per_cycle(ls), 4)
            for ls in (0.10, 0.30, 0.50)},
        # deficit do cenario semanal q=1% e cobertura pelo spread
        "deficit_semanal_q1_pct_ciclo": round(
            -100 * drift_per_cycle(52, 0.01), 4),
        "cobertura_spread_30pct_do_deficit": round(
            spread_income_per_cycle(0.30) / (-drift_per_cycle(52, 0.01)), 3),
        # trajetoria: cenario bom + choque de lista no ciclo 6, reserva 1,5%
        "traj_semanal_q0.1_choque7.5pp_ciclo6_reserva1.5": simulate(
            52, 0.001, 0.015, shock_cycle=6, shock_delta_t=0.075),
        "traj_semanal_q1_reserva1.5_sem_spread": simulate(52, 0.01, 0.015),
        "traj_semanal_q1_reserva1.5_spread30": simulate(
            52, 0.01, 0.015, loan_share=0.30),
        # acumular a reserva inicial a partir do excedente do cenario bom
        "ciclos_para_acumular_1.5pct_no_cenario_bom": round(
            0.015 / drift_per_cycle(52, 0.001), 1),
        "ciclos_para_acumular_1.5pct_spin12_q0.1": round(
            0.015 / drift_per_cycle(12, 0.001), 1),
    }
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
