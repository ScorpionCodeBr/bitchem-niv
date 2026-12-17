"""BitChem rodada 2026-12-14 10:13 -03: espiral de saida do controlador.

Hipotese declarada sobre o estado de hoje (marco zero respeitado).
Herdado de 09:43: h nao mede t; um controlador por nivel de reserva
(mútua com dividendo) sobe h ate o teto 0,50%/ciclo quando a reserva
cai abaixo do alvo e o derruba quando ela sobra. Pergunta de 09:43:
se a saida no vencimento e livre, h alto no regime ruim expulsa quem
gira pouco (tolera menos h), o spin medio de quem fica sobe, o custo
t*perda sobe, a reserva cai mais e h sobe mais -- existe ponto fixo
estavel ou o regime ruim sempre desenrola?

Modelo declarado (dois segmentos, ciclo = tenor 30d, mu=12/ano):
  baixo giro: spin 2 (poupador), tolerancia h_tol_baixo
  alto giro : spin 52 (comerciante semanal), tolerancia = teto 0,50%
  spin_medio = media ponderada pelo estoque de cada segmento
  t_regime = spin_medio*q/(spin_medio*q+mu); custo = t*perda (20%)
  reserva_{n+1} = reserva_n + h_n - custo_n   (fracao do estoque)
  controlador integral: h_{n+1} = clamp(h_n + alfa*(alvo-reserva), 0, teto)
  saida: fracao do segmento que nao renova por ciclo = 0 se h<=h_tol,
         senao e_max*(1-exp(-(h-h_tol)/escala)) -- correcao nesta
         rodada: a sigmoide inicial vazava saida mesmo abaixo da
         tolerancia e fabricava a espiral; reentrada lenta em
         direcao ao estoque inicial quando h < h_tol (histerese:
         sair e rapido, voltar e lento).
Choque de lista: custo unico delta_t*perda debitado da reserva.
"""
import json, math
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "exit_spiral_2026-12-14.json"

H_MAX = 0.005
LOSS = 0.20
MU = 12.0
SPIN_LOW, SPIN_HIGH = 2.0, 52.0
TARGET = 0.03          # reserva-alvo 3% do estoque (09:43)
ALPHA = 0.10           # ganho do controlador: h move 10% do erro/ciclo


def spin_mean(share_high):
    return SPIN_LOW * (1 - share_high) + SPIN_HIGH * share_high


def cost_per_cycle(share_high, q):
    g = spin_mean(share_high) * q
    return (g / (g + MU)) * LOSS


def critical_share_high(q):
    """Fronteira de 09:43: spin*q <= mu*h/(perda-h). Acima desta fracao
    de alto giro, nem h no teto paga o custo de regime."""
    spin_max = MU * H_MAX / (LOSS - H_MAX)
    if SPIN_HIGH * q <= spin_max * q:
        pass
    x = (spin_max / q - SPIN_LOW) / (SPIN_HIGH - SPIN_LOW) if q else math.inf
    return x  # >1 significa: nem 100% alto giro quebra


def simulate(q, share_high0=0.30, tol_low=0.003, reserve0=TARGET,
             shock_cycle=None, shock_delta_t=0.0, cycles=60,
             e_max=0.5, scale=0.0005, reentry=0.05, alpha=ALPHA, controller='integral', k_prop=0.2):
    low, high = 1 - share_high0, share_high0   # estoque normalizado=1
    reserve, h = reserve0, cost_per_cycle(share_high0, q)
    traj = []
    for n in range(cycles):
        stock = low + high
        x = high / stock if stock else 1.0
        cost = cost_per_cycle(x, q)
        shock = shock_delta_t * LOSS if n == shock_cycle else 0.0
        reserve += h - cost - shock
        traj.append({"ciclo": n, "h_pct": round(100 * h, 4),
                     "custo_pct": round(100 * cost, 4),
                     "reserva_pct": round(100 * reserve, 3),
                     "estoque": round(stock, 4),
                     "frac_alto_giro_pct": round(100 * x, 2),
                     "spin_medio": round(spin_mean(x), 2)})
        if reserve < 0:
            traj[-1]["evento"] = "reserva_ruina"
            break
        # controlador por nivel de reserva (sem medir t)
        if controller == 'proporcional':
            # sem windup: h e funcao do nivel, nao acumula erro passado;
            # equilibrio com reserva abaixo do alvo (offset = custo/k)
            h = min(H_MAX, max(0.0, k_prop * (TARGET - reserve)))
        else:
            h = min(H_MAX, max(0.0, h + alpha * (TARGET - reserve)))
        # saida/reentrada por segmento no vencimento
        for name in ("low", "high"):
            tol = tol_low if name == "low" else H_MAX
            cur = low if name == "low" else high
            init = (1 - share_high0) if name == "low" else share_high0
            exit_frac = (0.0 if h <= tol else
                         e_max * (1 - math.exp(-(h - tol) / scale)))
            cur *= (1 - exit_frac)
            if h < tol:  # reentrada lenta (histerese)
                cur += reentry * max(0.0, init - cur)
            if name == "low":
                low = cur
            else:
                high = cur
    return traj


def verdict(traj):
    last = traj[-1]
    if last.get("evento") == "reserva_ruina":
        return f"RUINA no ciclo {last['ciclo']}"
    return (f"estavel: estoque {last['estoque']}, alto giro "
            f"{last['frac_alto_giro_pct']}%, h {last['h_pct']}%/ciclo, "
            f"reserva {last['reserva_pct']}%")


def main():
    res = {"fronteira": {}, "cenarios": {}}
    for q in (0.001, 0.003, 0.005, 0.01, 0.02):
        xc = critical_share_high(q)
        res["fronteira"][f"q={q:.1%}"] = {
            "spin_max_sustentavel": round(MU * H_MAX / (LOSS - H_MAX) / q, 1),
            "frac_alto_giro_critica_pct": (
                "nunca (nem 100% alto giro quebra)" if xc >= 1
                else round(100 * xc, 1)),
            "custo_inicial_mix30_pct_ciclo": round(100 * cost_per_cycle(0.30, q), 4),
            "custo_100pct_alto_giro_pct_ciclo": round(100 * cost_per_cycle(1.0, q), 4),
        }
    scenarios = {
        # q baixo: nem o pior mix quebra -> espiral nao tem para onde ir
        "q0.1_sem_choque": dict(q=0.001),
        "q0.1_choque_lista_7.5pp_ciclo6": dict(q=0.001, shock_cycle=6, shock_delta_t=0.075),
        # q intermediario: mix inicial sustenta, 100% alto giro nao
        "q1_sem_choque": dict(q=0.01),
        "q1_choque_lista_2.5pp_ciclo6": dict(q=0.01, shock_cycle=6, shock_delta_t=0.025),
        "q1_choque_lista_7.5pp_ciclo6": dict(q=0.01, shock_cycle=6, shock_delta_t=0.075),
        "q1_choque7.5_saida_lenta": dict(q=0.01, shock_cycle=6, shock_delta_t=0.075, e_max=0.15),
        "q1_choque7.5_controlador_rapido": dict(q=0.01, shock_cycle=6, shock_delta_t=0.075, alpha=0.30),
        "q1_choque7.5_reserva6pct": dict(q=0.01, shock_cycle=6, shock_delta_t=0.075, reserve0=0.06),
        "q1_choque7.5_tol_baixo_0.45pct": dict(q=0.01, shock_cycle=6, shock_delta_t=0.075, tol_low=0.0045),
        # correcao do windup: controlador proporcional
        "q0.1_choque7.5_proporcional_k0.2": dict(q=0.001, shock_cycle=6, shock_delta_t=0.075, controller='proporcional'),
        "q1_choque2.5_proporcional_k0.2": dict(q=0.01, shock_cycle=6, shock_delta_t=0.025, controller='proporcional'),
        "q1_choque7.5_proporcional_k0.2": dict(q=0.01, shock_cycle=6, shock_delta_t=0.075, controller='proporcional'),
        "q1_choque7.5_proporcional_k0.5": dict(q=0.01, shock_cycle=6, shock_delta_t=0.075, controller='proporcional', k_prop=0.5),
        "q1_sem_choque_proporcional_k0.2": dict(q=0.01, controller='proporcional'),
        # q alto: nem o mix inicial sustenta
        "q2_sem_choque": dict(q=0.02),
    }
    for name, kw in scenarios.items():
        traj = simulate(**kw)
        res["cenarios"][name] = {"veredito": verdict(traj), "trajetoria": traj}
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k == "fronteira"}, indent=1))
    for name, v in res["cenarios"].items():
        print(name, "->", v["veredito"])


if __name__ == "__main__":
    main()
