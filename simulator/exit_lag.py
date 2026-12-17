"""BitChem: o caixa externo chega atrasado — o pico interino derruba o equilibrio?

Pergunta deixada pela rodada de 14:13: o modelo era estatico (capacidade e
demanda respondem ao mesmo delta no mesmo instante). Na pratica o sinal e
instantaneo e o caixa externo chega com atraso. Hipotese declarada desta
rodada, ancorada no BTC real de hoje (US$ 47.896,59 as 17:41 UTC, exchange de referência
BTC/USDT via feed de mercado; fiat so termometro), IVOL ~67% e RV30 92,39% como
estresse, crash -70% sobre CR de genese 400% (cenario declarado, marco zero):

- Demanda de saida E(delta) como em exit_elasticity.py, mas as ordens
  CHEGAM ao longo do tempo: fracao acumulada a_d(t)=1-exp(-t/tau_d),
  tau_d varrido (0,25h/1h — sinal em minutos).
- Pool externo comprometido (0,5x posicoes estaveis) tambem chega:
  a_p(t)=1-exp(-t/tau_p), tau_p varrido (0/1/6/24/72/168h). Caixa interno
  (alfa 25%) e instantaneo.
- A cada t, delta_t = menor delta <=20% que limpa a demanda acumulada
  chegada contra a capacidade acumulada disponivel. Registramos o PICO
  interino de delta e se ha fila interina, mesmo quando o ponto fixo
  final (t->inf, o de 14:13) existe.
- Quebra de confianca declarada: se o pico interino passar de delta_break
  (10/15/20% varridos), o desconto passa a ser lido como bad debt e eta
  dobra dali em diante; testamos se o ponto fixo final sobrevive.
- Braco circuit breaker: pausa declarada de resgate por P horas desde
  t=0 (sem impressao de delta, sem amplificacao do sinal; ordens
  fundamentais fazem fila com rateio). O pool chega durante a pausa;
  na reabertura o sistema salta direto ao equilibrio com a_p(P) do pool,
  sem pico interino. Custo: quem precisava sair (E0 fundamental) espera
  P; medimos o volume atrasado e o custo de espera pela regua real de
  emprestimo estavel de hoje (~3,8% a.a., a mesma do nanocosmo) e, como
  sensibilidade declarada, venda forcada no secundario durante a pausa
  ao desconto interino que existiria sem pausa. Quem paga: o que sai
  paga tempo (ou o desconto, se vender); quem fica ganha a estabilidade.
  Taxa de liquidez estilo fundo monetario transferiria esse custo de
  quem fica para quem sai — aqui so medimos o tamanho, nao escolhemos taxa.
"""
import json
import math
from pathlib import Path

from exit_elasticity import (capacity, exit_demand, internal_curve,
                             DELTA_CAP, SIGMAS)
from niv_c_auction import clients, SHRINK
from residual_put_discount import put_discount
from trust_binary import ALPHA

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "exit_lag_2026-12-13.json"
CR_POST, TAU_DAYS, LAM, POOL_MULT = 1.20, 30.0, 2.0, 0.5
ETAS = (5.0, 10.0)
DELTA0S = (0.05, 0.15)
TAU_DS = (0.25, 1.0, 6.0, 24.0)  # horas, chegada da demanda
TAU_PS = (0.0, 0.083, 0.25, 0.5, 1.0, 6.0, 24.0, 72.0)  # horas, pool
BREAKS = (0.10, 0.15, 0.20)
PAUSES = (6.0, 24.0, 72.0, 168.0)
STEP = 0.0002
LENDING_AA = 0.038            # regua real usada no nanocosmo


def clearing_at(curve, e0, stable, pool, delta_min, delta0, eta, a_d, a_p):
    """Menor delta<=teto limpando demanda chegada x capacidade disponivel."""
    import bisect
    thresholds, prefix = curve
    n = int(DELTA_CAP / STEP)
    for i in range(n + 1):
        delta = i * STEP
        j = bisect.bisect_right(thresholds, delta)
        cap = prefix[j - 1] if j else 0.0
        if delta > delta_min:
            cap += a_p * pool * (1 - math.exp(-(delta - delta_min) / delta0))
        if cap >= a_d * exit_demand(e0, stable, eta, delta):
            return delta
    return None


def peak(curve, e0, stable, pool, delta_min, delta0, eta, tau_d, tau_p):
    """Pico interino de delta e fila interina, t de minutos a 30 dias."""
    worst, queue, t_worst = 0.0, False, None
    t = 0.01
    while t <= 24 * 30:
        a_d = 1 - math.exp(-t / tau_d)
        a_p = 1.0 if tau_p == 0 else 1 - math.exp(-t / tau_p)
        d = clearing_at(curve, e0, stable, pool, delta_min, delta0,
                        eta, a_d, a_p)
        if d is None:
            queue = True
            if t_worst is None:
                t_worst = t
            worst = DELTA_CAP
        elif d > worst:
            worst, t_worst = d, t
        t *= 1.25
    final = clearing_at(curve, e0, stable, pool, delta_min, delta0,
                        eta, 1.0, 1.0)
    return worst, queue, t_worst, final


def main():
    state, cs = clients()
    stable = sum(c["stable"] for c in cs)
    curve = internal_curve(cs)
    e0 = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
    pool = POOL_MULT * stable
    grid = []
    for sigma_name, sigma in SIGMAS.items():
        delta_min = LAM * put_discount(CR_POST, sigma, TAU_DAYS)
        for delta0 in DELTA0S:
            for eta in ETAS:
                for tau_d in TAU_DS:
                    for tau_p in TAU_PS:
                        worst, queue, t_worst, final = peak(
                            curve, e0, stable, pool, delta_min, delta0,
                            eta, tau_d, tau_p)
                        row = {"sigma_regime": sigma_name, "delta0": delta0,
                               "eta": eta, "tau_d_h": tau_d, "tau_p_h": tau_p,
                               "delta_min": round(delta_min, 4),
                               "peak_discount": round(worst, 4),
                               "interim_queue": queue,
                               "t_peak_h": round(t_worst, 2) if t_worst else None,
                               "final_discount": round(final, 4) if final is not None else None,
                               "breaks": {}}
                        for br in BREAKS:
                            triggered = worst > br
                            survives = None
                            if triggered:
                                d2 = clearing_at(curve, e0, stable, pool,
                                                 delta_min, delta0, 2 * eta,
                                                 1.0, 1.0)
                                survives = d2 is not None
                                row["breaks"][f"{br:g}"] = {
                                    "triggered": True,
                                    "final_after_eta_x2": round(d2, 4) if d2 is not None else None,
                                    "survives": survives}
                            else:
                                row["breaks"][f"{br:g}"] = {"triggered": False,
                                                            "survives": True}
                        grid.append(row)
    # Braco circuit breaker: pausa P, pool chega, sem pico interino.
    breaker = []
    for sigma_name, sigma in SIGMAS.items():
        delta_min = LAM * put_discount(CR_POST, sigma, TAU_DAYS)
        for delta0 in DELTA0S:
            for eta in ETAS:
                for pause in PAUSES:
                    for tau_p in (6.0, 24.0, 72.0):
                        a_p = 1 - math.exp(-pause / tau_p)
                        d = clearing_at(curve, e0, stable, pool, delta_min,
                                        delta0, eta, 1.0, a_p)
                        breaker.append({
                            "sigma_regime": sigma_name, "delta0": delta0,
                            "eta": eta, "pause_h": pause, "tau_p_h": tau_p,
                            "pool_arrived_frac": round(a_p, 3),
                            "reopen_discount": round(d, 4) if d is not None else None,
                            "queue_at_reopen": d is None,
                            "delayed_volume_e0": round(e0, 1),
                            "wait_cost_lending_ruler": round(
                                e0 * LENDING_AA * pause / 24 / 365, 4)})
    result = {"round": state["rounds"], "btc_usd_thermometer": state["last_btc_usd"],
              "stable_total": round(stable, 1), "e0": round(e0, 1),
              "anchors": {"lambda": LAM, "pool_mult": POOL_MULT,
                          "alpha_internal": ALPHA, "delta_cap": DELTA_CAP,
                          "lending_aa": LENDING_AA},
              "grid": grid, "circuit_breaker": breaker}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"round={state['rounds']} stable={stable:.1f} e0={e0:.1f}")
    for row in grid:
        if row["tau_d_h"] == 0.25:
            print(row["sigma_regime"], "d0", row["delta0"], "eta", row["eta"],
                  "tau_p", row["tau_p_h"],
                  "pico", f"{row['peak_discount']*100:.2f}%",
                  "fila" if row["interim_queue"] else "",
                  "t_pico_h", row["t_peak_h"],
                  "final", None if row["final_discount"] is None
                  else f"{row['final_discount']*100:.2f}%")
    print("breaker sample (ivol,d0=0.05,eta5,tau_p72):")
    for b in breaker:
        if (b["sigma_regime"].startswith("ivol") and b["delta0"] == 0.05
                and b["eta"] == 5.0 and b["tau_p_h"] == 72.0):
            print(" pausa", b["pause_h"], "pool_frac", b["pool_arrived_frac"],
                  "reabertura", b["reopen_discount"], "fila", b["queue_at_reopen"],
                  "custo_espera", b["wait_cost_lending_ruler"])


if __name__ == "__main__":
    main()
