"""BitChem: a oferta de escrow fecha 1,0-1,7x as posicoes estaveis?

Pergunta deixada pela rodada de 15:13. Hipotese declarada, ancorada no
nanocosmo forward (rodada 20, BTC real US$ 48.093,57 as 18:41 UTC,
exchange de referência BTC/USDT via feed de mercado; fiat so termometro) e nas reguas reais de
hoje: BTC emprestado ~0% a.a. ao supridor, estavel fiat ~3,3% a.a.
(agregador de dados DeFi/protocolo de lending de referência, rodada de 15:13); funding BTC mediano 0,0032%/8h
(3,50% APR) as 17:00 UTC (agregador de funding). Marco zero: cenario
declarado, nao evidencia historica.

Tres contas:
1) Teto fisico interno: quanto BTC os 300 clientes tem hoje (fatia BTC
   dos caixas) contra o escrow pre-crash necessario k x estaveis
   (k=0,71/1,00/1,67/3,33 para crash de 30/50/70/85%, rodada 15:13).
   Mesmo travando 100% do BTC interno, fecha?
2) Curva de oferta interna: cada cliente trava fracao dos seus BTC
   conforme premio anual oferecido pi + ganho esperado do desconto de
   crise (p_evento x utilizacao x delta/(1-delta), delta=5,18% do pool
   cheio) menos custo declarado de trava c_i (iliquidez + risco de
   contrato, por personalidade). Varremos pi de 0 a 3,3% a.a.
3) Se o teto interno nao fecha, quantos "detentores externos
   equivalentes" (mesma fatia BTC agregada do nanocosmo) seriam
   precisos, e qual desconto de equilibrio resulta se o escrow ficar
   limitado ao teto interno (clearing_at, eta=5, delta0=5%, IVOL).
"""
import json, math
from pathlib import Path

from exit_elasticity import internal_curve, SIGMAS
from exit_lag import clearing_at, LAM, POOL_MULT, TAU_DAYS, CR_POST
from nanocosm import PERSONALITIES
from niv_c_auction import clients, SHRINK
from residual_put_discount import put_discount

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "escrow_supply_2026-12-13.json"
DELTA_FULL = 0.0518          # desconto pool cheio (15:13)
ETA, DELTA0 = 5.0, 0.05
CRASHES = (0.3, 0.5, 0.7, 0.85)
P_EVENTS = (0.05, 0.1, 0.25, 0.5)     # probabilidade anual declarada
PREMIUMS = (0.0, 0.005, 0.01, 0.02, 0.033)  # premio anual oferecido


def lock_cost(kind):
    """Custo anual declarado de travar BTC: iliquidez + risco de contrato.

    Parametro inventado e declarado (nao e preco): 0,5% a.a. por unidade
    de necessidade de liquidez + 0,3% a.a. por unidade de aversao a
    risco. Maximalista (liquidez 0,1) custa ~0,29%; comerciante
    (liquidez 2,0) custa ~1,45%.
    """
    ra, _sp, _yh, _mo, lq = PERSONALITIES[kind]
    return 0.005 * lq + 0.003 * ra


def supply(cs_btc, premium, exp_gain):
    """BTC travado: fracao logistica dos BTC de cada cliente."""
    total, by_kind = 0.0, {}
    for kind, btc in cs_btc:
        yh = PERSONALITIES[kind][2]
        # sensibilidade 300 por unidade de retorno anual; fome de
        # rendimento desloca a disposicao
        z = 300 * (premium + exp_gain - lock_cost(kind)) + 0.5 * (yh - 0.8)
        frac = 1 / (1 + math.exp(-z))
        total += btc * frac
        by_kind[kind] = by_kind.get(kind, 0.0) + btc * frac
    return total, by_kind


def main():
    state, cs = clients()
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    alive = [c for c in fwd["clients"] if not c["bankrupt"]]
    stable = sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"]) for c in alive)
    btc_slice = sum(c["wealth"] * c["w"]["BTC"] for c in alive)
    total_wealth = sum(c["wealth"] for c in alive)
    cs_btc = [(c["kind"], c["wealth"] * c["w"]["BTC"]) for c in alive]
    curve = internal_curve(cs)
    e0 = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
    sigma = SIGMAS[[k for k in SIGMAS if k.startswith("ivol")][0]]
    delta_min = LAM * put_discount(CR_POST, sigma, TAU_DAYS)
    utilization = min(1.0, e0 / (POOL_MULT * stable))  # volume fundamental/pool

    bounds = []
    for crash in CRASHES:
        k = POOL_MULT / (1 - crash)
        need = k * stable
        eff_pool = btc_slice * (1 - crash)  # teto interno pos-crash
        d_cap = clearing_at(curve, e0, stable, eff_pool, delta_min,
                            DELTA0, ETA, 1.0, 1.0)
        bounds.append({
            "crash": crash, "k_needed": round(k, 3),
            "escrow_needed": round(need, 1),
            "internal_btc_ceiling_frac_of_need": round(btc_slice / need, 3),
            "external_equivalents_needed": round(need / btc_slice, 2),
            "clearing_discount_at_internal_ceiling":
                round(d_cap, 4) if d_cap is not None else None,
        })

    exp_gains = {f"p{p}": round(p * utilization * DELTA_FULL / (1 - DELTA_FULL), 5)
                 for p in P_EVENTS}
    exp_gains["p0.25_utilizacao_total"] = round(
        0.25 * DELTA_FULL / (1 - DELTA_FULL), 5)

    curve_rows = []
    for premium in PREMIUMS:
        for p in (0.1, 0.25):
            gain = p * utilization * DELTA_FULL / (1 - DELTA_FULL)
            locked, by_kind = supply(cs_btc, premium, gain)
            curve_rows.append({
                "premium_aa": premium, "p_event": p,
                "locked_internal": round(locked, 1),
                "locked_frac_of_stable": round(locked / stable, 3),
                "by_kind": {k: round(v, 1) for k, v in sorted(by_kind.items())},
            })

    result = {
        "round": fwd["rounds"], "btc_usd_thermometer": fwd["last_btc_usd"],
        "stable_niv_sniv": round(stable, 1),
        "internal_btc_slice": round(btc_slice, 1),
        "internal_btc_frac_of_stable": round(btc_slice / stable, 3),
        "total_wealth": round(total_wealth, 1),
        "total_wealth_frac_of_stable": round(total_wealth / stable, 3),
        "e0": round(e0, 1), "utilization_central": round(utilization, 3),
        "delta_full_pool": DELTA_FULL,
        "expected_discount_gain_aa_on_locked": exp_gains,
        "lock_cost_aa_by_kind": {k: round(lock_cost(k), 4)
                                 for k in PERSONALITIES},
        "bounds_by_crash": bounds,
        "supply_curve": curve_rows,
    }
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"round={fwd['rounds']} stable={stable:.1f} btc_interno={btc_slice:.1f} "
          f"({btc_slice/stable:.2f}x estaveis) riqueza_total={total_wealth:.1f} "
          f"({total_wealth/stable:.2f}x) utilizacao={utilization:.2f}")
    print("ganho esperado do desconto (%/ano sobre BTC travado):",
          {k: f"{v*100:.3f}%" for k, v in exp_gains.items()})
    for b in bounds:
        print(f"crash {b['crash']:.0%}: precisa {b['k_needed']:.2f}x "
              f"({b['escrow_needed']:.0f}); teto interno cobre "
              f"{b['internal_btc_ceiling_frac_of_need']:.0%}; externos "
              f"equivalentes {b['external_equivalents_needed']:.1f}x; desconto "
              f"no teto interno {b['clearing_discount_at_internal_ceiling']}")
    for r in curve_rows:
        print(f"premio {r['premium_aa']*100:.1f}%/ano p={r['p_event']}: trava "
              f"{r['locked_internal']:.0f} interno = "
              f"{r['locked_frac_of_stable']:.2f}x estaveis; por perfil "
              f"{r['by_kind']}")


if __name__ == "__main__":
    main()
