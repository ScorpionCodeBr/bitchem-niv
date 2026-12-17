"""BitChem: oferta do escrow e pi de equilibrio por escala (rodada 19:43).

Pergunta deixada pela rodada de 19:13: quem trava 1,42x a demanda por
24 meses a pi=1,26%/ano (curva pi(T) inventada), num mercado onde BTC
emprestado rende ~0%/ano ao supridor (regua real de 15:13) e estavel
fiat rende ~3,3%/ano? Aqui pi nao e assumido: e resolvido como o
premio que faz a oferta declarada igualar o escrow necessario.

Desenho de referencia (18:43/19:13): demanda estavel 702, escrow
999,9 = 1,42x, T=24m, spread liquido real 1,19%/ano. Custo sobre a
demanda = pi x 1,42; o buraco some se pi <= 1,19/1,42 = 0,84%/ano.

Oferta declarada (hipotese, nao fato; nenhuma moeda inventada tem
compradores hoje): pool enderecavel de BTC = M x demanda. Tres
segmentos com reserva anual declarada, ancorada nas reguas reais:
  ocioso   60% do pool, reserva 0,2%/ano (ja aceita ~0 emprestando BTC;
           cobra so iliquidez/contrato);
  cauteloso 25%, reserva 1,0%/ano;
  fundo de rendimento 15%, reserva 3,3%/ano (regua do estavel fiat:
           e o custo de oportunidade declarado dele).
Fracao travada de cada segmento: logistica em (pi - reserva), mesma
sensibilidade 300/unidade da rodada de 15:43. Prazo: reserva sobe
0,25 p.p./ano de trava alem de 1 ano (premio de prazo declarado).
Varremos M (escala: demanda pequena x grande frente ao pool de BTC),
T e a composicao dos segmentos. Marco zero: cenario declarado
ancorado no BTC real de hoje, nao evidencia historica.
"""
import json, math
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "escrow_offer_2026-12-13.json"

DEMAND, ESCROW = 702.0, 999.9
RATIO = ESCROW / DEMAND            # 1,42x
NET_SPREAD = 0.0119                # regua real de hoje
PI_BREAKEVEN = NET_SPREAD / RATIO  # pi que zera o buraco
SLOPE = 300.0
SEGMENTS = [("ocioso", 0.60, 0.002), ("cauteloso", 0.25, 0.010),
            ("fundo_rendimento", 0.15, 0.033)]


def supply(pi, pool_mult, tenor_m=24, segments=SEGMENTS, slope=SLOPE):
    term = 0.0025 * max(0.0, tenor_m / 12 - 1)
    tot, by = 0.0, {}
    for name, share, res in segments:
        frac = 1 / (1 + math.exp(-slope * (pi - res - term)))
        by[name] = round(pool_mult * DEMAND * share * frac, 1)
        tot += pool_mult * DEMAND * share * frac
    return tot, by


def pi_star(pool_mult, tenor_m=24, segments=SEGMENTS, slope=SLOPE,
            target=ESCROW):
    if supply(0.20, pool_mult, tenor_m, segments, slope)[0] < target:
        return None  # nem a 20%/ano fecha: pool pequeno demais
    lo, hi = -0.01, 0.20
    for _ in range(80):
        mid = (lo + hi) / 2
        if supply(mid, pool_mult, tenor_m, segments, slope)[0] < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def row(pool_mult, tenor_m=24, segments=SEGMENTS, slope=SLOPE):
    pi = pi_star(pool_mult, tenor_m, segments, slope)
    if pi is None:
        return {"pool_mult": pool_mult, "tenor_m": tenor_m, "pi_star_aa": None}
    _, by = supply(pi, pool_mult, tenor_m, segments, slope)
    return {"pool_mult": pool_mult, "tenor_m": tenor_m,
            "pi_star_aa": round(pi, 5),
            "custo_sobre_demanda_aa": round(pi * RATIO, 5),
            "buraco_aa": round(pi * RATIO - NET_SPREAD, 5),
            "travado_por_segmento": by,
            "fracao_do_pool_travada": round(ESCROW / (pool_mult * DEMAND), 4)}


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    alive = [c for c in fwd["clients"] if not c["bankrupt"]]
    stable = sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"]) for c in alive)
    btc_slice = sum(c["wealth"] * c["w"]["BTC"] for c in alive)

    scales = [row(m) for m in (1.5, 2, 3, 5, 10, 20, 50)]
    tenors = [row(5, t) for t in (6, 12, 24, 36)]
    # sensibilidade: composicao pessimista (pouco ocioso) e otimista
    pess = [("ocioso", 0.30, 0.002), ("cauteloso", 0.40, 0.010),
            ("fundo_rendimento", 0.30, 0.033)]
    otim = [("ocioso", 0.80, 0.002), ("cauteloso", 0.15, 0.010),
            ("fundo_rendimento", 0.05, 0.033)]
    sens = {"pessimista_M5": row(5, segments=pess),
            "pessimista_M20": row(20, segments=pess),
            "otimista_M5": row(5, segments=otim),
            "slope150_M5": row(5, slope=150.0),
            "slope600_M5": row(5, slope=600.0)}
    # escala maxima (M minimo) em que pi* <= breakeven: busca binaria em M
    lo, hi = RATIO, 200.0
    for _ in range(60):
        mid = (lo + hi) / 2
        pi = pi_star(mid)
        if pi is None or pi > PI_BREAKEVEN:
            lo = mid
        else:
            hi = mid
    out = {"round": fwd["rounds"], "btc_usd_thermometer": fwd["last_btc_usd"],
           "stable_now": round(stable, 1), "internal_btc_slice": round(btc_slice, 1),
           "demand_ref": DEMAND, "escrow_ref": ESCROW, "ratio": round(RATIO, 4),
           "pi_breakeven_aa": round(PI_BREAKEVEN, 5),
           "pool_mult_minimo_sem_buraco": round(hi, 2),
           "demanda_max_frac_do_pool_sem_buraco": round(1 / hi, 4),
           "escalas_T24": scales, "prazos_M5": tenors, "sensibilidade": sens}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
