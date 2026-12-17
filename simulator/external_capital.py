"""BitChem: capital externo fecha o leilão da NIV-c? E quanto custa a fila?

Pergunta deixada pela rodada de 11:43: dentro do nanocosmo fechado, a
saída da NIV-c no crash (-50% declarado, contração de 1/3) só fecha se
>= ~metade do caixa seco pós-crash comprar; senão há fila, não desconto.
Mas no mundo real há detentores de BTC fora do sistema. Esta rodada
modela (1) a curva de oferta desse capital externo e (2) o custo da fila
para quem não vende, comparando com os limiares D* de 11:13.

Âncoras reais (réguas registradas hoje, fiat só termômetro):
- BTC emprestado rende ~0,00% a.a. (supply) / custa 0,31% a.a. (borrow):
  o custo de oportunidade do capital paciente em BTC é quase zero.
- USDC borrow 4,46% a.a.: custo de emergência de quem precisa de caixa
  e não consegue vender (piso do custo da fila; penalidade comercial de
  não pagar fornecedor é varrida como múltiplo declarado disso).
- Spread de mercado 1,19% a.a.

Hipóteses declaradas e varridas (nunca fato):
- Tamanho do pool externo = múltiplo M das posições estáveis do
  nanocosmo (0,5x a 20x). No mundo real o BTC fora de qualquer sistema
  NIV é ordens de magnitude maior; M pequeno = adoção grande da NIV.
- Fração do pool disposta a comprar a desconto delta:
  phi(delta) = 1 - exp(-delta/delta0), delta0 varrido (1%, 2%, 5%, 10%)
  como escala de confiança/informação: delta0 pequeno = capital externo
  confia no resgate e entra por desconto pequeno; delta0 grande =
  desconfiança, só entra com desconto fundo. Nenhum preço inventado:
  o desconto de limpeza é o menor delta em que caixa interno
  (alfa varrido) + externo absorvem a oferta de saída.
- Fila: se nem a delta=20% fecha, quem vende espera W dias (varrido
  7/30/90) pagando custo diário = múltiplo P (1x/5x/20x) da taxa real
  de emergência 4,46% a.a. D_fila comparável ao D*:
  D_i = q_i*(1-d)*custo_espera / s_i.
"""
import json
import math
from pathlib import Path

from niv_c_auction import clients, SPREAD_REAL, SHRINK

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "external_capital_2026-12-13.json"

USDC_BORROW = 0.0446   # régua real de hoje
BTC_LEND = 0.0000      # régua real de hoje (supply ~0)
D_STAR = {"conservador": 0.033, "comerciante": 0.052, "arbitrador": 0.127}  # 11:13


def clearing(cs, exit_vol, alpha, k, pool_mult, delta0, stable_total):
    """Menor desconto (grade 0,01%) em que interno+externo absorvem a saída."""
    internal = [(SPREAD_REAL + c["ra"] * k, alpha * c["dry"]) for c in cs]
    pool = pool_mult * stable_total
    for i in range(0, 2001):
        delta = i * 0.0001
        cap = sum(v for thr, v in internal if thr <= delta)
        cap += pool * (1 - math.exp(-delta / delta0)) if delta > 0 else 0.0
        if cap >= exit_vol:
            return delta, cap
    return None, pool * (1 - math.exp(-0.20 / delta0)) + sum(v for _, v in internal)


def main():
    state, cs = clients()
    stable_total = sum(c["stable"] for c in cs)
    dry_total = sum(c["dry"] for c in cs)
    exit_vol = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)

    grid = []
    for alpha in (0.10, 0.25, 0.50):
        for pool_mult in (0.0, 0.5, 1.0, 2.0, 5.0, 20.0):
            for delta0 in (0.01, 0.02, 0.05, 0.10):
                delta, cap = clearing(cs, exit_vol, alpha, 0.01,
                                      pool_mult, delta0, stable_total)
                grid.append({"alpha_internal": alpha, "pool_mult": pool_mult,
                             "delta0_trust": delta0,
                             "clears": delta is not None,
                             "clearing_discount": round(delta, 4) if delta is not None else None})

    # custo da fila: D por personalidade, espera W x penalidade P
    queue = []
    for wait in (7, 30, 90):
        for pen in (1, 5, 20):
            wait_cost = USDC_BORROW * pen * wait / 365.0
            row = {"wait_days": wait, "penalty_mult_of_usdc_borrow": pen,
                   "wait_cost_frac": round(wait_cost, 4), "d_queue_by_kind": {}}
            for kind in sorted(set(c["kind"] for c in cs)):
                ks = [c for c in cs if c["kind"] == kind and c["stable"] > 0]
                st = sum(c["stable"] for c in ks)
                q = sum(c["stable"] * c["q"] for c in ks) / st
                s_ = sum(c["stable"] * c["s"] for c in ks) / st
                row["d_queue_by_kind"][kind] = round(q * (1 - SHRINK) * wait_cost / s_, 4)
            queue.append(row)

    result = {"round": state["rounds"], "btc_usd_thermometer": state["last_btc_usd"],
              "stable_total": round(stable_total, 2), "dry_total": round(dry_total, 2),
              "exit_volume": round(exit_vol, 2),
              "anchors_real": {"usdc_borrow": USDC_BORROW, "btc_lend_supply": BTC_LEND,
                               "spread": SPREAD_REAL},
              "d_star_from_1113": D_STAR,
              "external_grid_k_1pct": grid, "queue_cost": queue}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    # resumo legível
    print(f"stable={stable_total:.1f} dry={dry_total:.1f} exit={exit_vol:.1f}")
    for g in grid:
        if g["alpha_internal"] == 0.25:
            print(g)
    for r in queue:
        print(r["wait_days"], r["penalty_mult_of_usdc_borrow"],
              {k: r["d_queue_by_kind"][k] for k in D_STAR})


if __name__ == "__main__":
    main()
