"""BitChem: escrow pre-posicionado (tau_p=0) x promessa com atraso + pausa.

Pergunta deixada pela rodada de 14:43. Hipotese declarada, ancorada no BTC
real de hoje (US$ 47.934,23 as 18:11 UTC, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro) e nas reguas reais de emprestimo de hoje
(2026-12-13, agregador de dados DeFi/protocolo de lending de referência): BTC emprestado rende ~0% a.a. ao supridor
(BTC encapsulado, duas emissões ~0,00-0,03%), estavel fiat rende ~3,3% a.a. (USDC supply).
Marco zero: cenario declarado, nao evidencia historica.

Tres formas de ter o pool externo de 0,5x posicoes estaveis pronto:
A) Escrow em BTC travado on-chain desde a genese (tau_p=0 por construcao).
   Carrego ~0 pela regua real (quem empresta BTC hoje ja aceita ~0), MAS
   risco de correlacao errada: no crash o escrow vale menos em termos de
   NIV exatamente quando e chamado. Dimensionamos o escrow pre-crash k
   necessario para entregar 0,5x pos-crash, e o desconto de equilibrio
   (exit_lag.clearing_at, eta=5, delta0=5%, IVOL) se k for so 0,5.
B) Escrow em estavel fiat (USDC): valor estavel no crash, carrego real
   3,3% a.a. sobre 0,5x = 1,65% a.a. sobre as posicoes estaveis — e
   contamina a independencia (lastro fiat pela porta dos fundos).
C) Promessa com atraso + pausa (14:43): carrego zero em tempo normal,
   custo concentrado no evento: quem sai vende no secundario ao desconto
   interino ou espera. Comparamos custo anual certo de A/B contra custo
   esperado de C varrendo a probabilidade anual declarada do evento.

Quem paga o carrego: medimos a taxa anual sobre posicoes estaveis que
emissao/spread precisaria cobrar, e o desconto sobre o rendimento real
de sNIV (regua estavel 3,3-3,8%) se o carrego sair do rendimento.
"""
import json
from pathlib import Path

from exit_elasticity import exit_demand, internal_curve, SIGMAS
from exit_lag import clearing_at, LAM, POOL_MULT, TAU_DAYS, CR_POST
from niv_c_auction import clients, SHRINK
from residual_put_discount import put_discount

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "escrow_carry_2026-12-13.json"
BTC_SUPPLY_AA = 0.0001      # regua real hoje: ~0% (0,00-0,03%)
STABLE_SUPPLY_AA = 0.033    # regua real hoje: USDC supply 3,3%
CRASHES = (0.3, 0.5, 0.7, 0.85)
ETA, DELTA0 = 5.0, 0.05


def main():
    state, cs = clients()
    stable = sum(c["stable"] for c in cs)
    curve = internal_curve(cs)
    e0 = sum(c["stable"] * c["q"] for c in cs) * (1 - SHRINK)
    pool_target = POOL_MULT * stable
    sigma = SIGMAS[[k for k in SIGMAS if k.startswith("ivol")][0]]
    delta_min = LAM * put_discount(CR_POST, sigma, TAU_DAYS)

    rows = []
    for crash in CRASHES:
        # A) escrow BTC dimensionado 0,5x pre-crash: entrega menos pos-crash
        eff = pool_target * (1 - crash)
        d_eff = clearing_at(curve, e0, stable, eff, delta_min, DELTA0,
                            ETA, 1.0, 1.0)
        # A') escrow BTC superdimensionado para entregar 0,5x pos-crash
        k_needed = POOL_MULT / (1 - crash)
        d_full = clearing_at(curve, e0, stable, pool_target, delta_min,
                             DELTA0, ETA, 1.0, 1.0)
        rows.append({
            "crash": crash,
            "escrow_btc_0.5x_pre_effective_pool_frac": round(eff / stable, 3),
            "clearing_discount_undersized": round(d_eff, 4) if d_eff is not None else None,
            "escrow_btc_k_needed_pre_frac_of_stable": round(k_needed, 3),
            "clearing_discount_full_pool": round(d_full, 4) if d_full is not None else None,
            "carry_btc_escrow_aa_frac_of_stable": round(k_needed * BTC_SUPPLY_AA, 5),
            "carry_stable_escrow_aa_frac_of_stable": round(POOL_MULT * STABLE_SUPPLY_AA, 5),
        })

    # C) custo esperado da promessa+pausa: no evento, volume fundamental E0
    # vende ao desconto interino (fila -> teto 20% declarado em 14:43) ou
    # espera; usamos perda declarada de 10/20% sobre E0 como sensibilidade.
    pause_cost = {}
    for loss_frac in (0.10, 0.20):
        for p_event in (0.05, 0.1, 0.25, 0.5, 1.0):
            pause_cost[f"loss{loss_frac}_p{p_event}"] = round(
                p_event * loss_frac * e0 / stable, 5)  # fracao das estaveis/ano

    result = {"round": state["rounds"], "btc_usd_thermometer": state["last_btc_usd"],
              "stable_niv_sniv": round(stable, 1), "e0": round(e0, 1),
              "pool_target": round(pool_target, 1),
              "rulers_aa": {"btc_supply": BTC_SUPPLY_AA,
                            "stable_supply": STABLE_SUPPLY_AA},
              "eta": ETA, "delta0": DELTA0, "delta_min": round(delta_min, 4),
              "escrow_rows": rows, "pause_expected_cost_frac_stable_aa": pause_cost}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"round={state['rounds']} stable={stable:.1f} e0={e0:.1f} "
          f"pool_alvo={pool_target:.1f} delta_min={delta_min*100:.2f}%")
    for r in rows:
        print(f"crash {r['crash']:.0%}: escrowBTC 0,5x pre -> pool efetivo "
              f"{r['escrow_btc_0.5x_pre_effective_pool_frac']:.2f}x, desconto "
              f"{r['clearing_discount_undersized']}; k necessario pre "
              f"{r['escrow_btc_k_needed_pre_frac_of_stable']:.2f}x estaveis, "
              f"desconto pool cheio {r['clearing_discount_full_pool']}; "
              f"carrego BTC {r['carry_btc_escrow_aa_frac_of_stable']*100:.3f}%/ano "
              f"vs estavel {r['carry_stable_escrow_aa_frac_of_stable']*100:.2f}%/ano "
              f"sobre estaveis")
    print("custo esperado pausa (fracao das estaveis/ano):", pause_cost)


if __name__ == "__main__":
    main()
