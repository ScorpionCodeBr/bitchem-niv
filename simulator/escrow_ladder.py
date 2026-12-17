"""BitChem: escada de vencimentos do escrow externo (trava a prazo).

Pergunta deixada pela rodada de 16:43: sem trava a prazo, o escrow
externo e a VOL com outro nome (o primeiro a sair no crash). Com
vencimentos escalonados e sem saida antecipada, a fuga vira lenta:
num crash de D meses, so a fracao D/T do escrow externo vence (T =
prazo medio da escada, vencimentos uniformes declarados) e pode nao
renovar. Quanto buffer isso exige, a que custo, e o que acontece se
a renovacao em pleno crash exigir premio maior?

Base (rodada 22, external_escrow.py, pi = 0,5%/ano, m = 0):
demanda estavel 702, promessa pool 0,5x pos-crash de -50% (k=1,00,
escrow 702, interno 94, gap externo 608) e de -70% (k=1,67, escrow
1.170, gap 1.076). Reguas reais de hoje: BTC emprestado ~0%/ano ao
supridor, spread liquido 1,19%/ano, bruto estavel fiat ~3,3%/ano;
funding BTC exchange de referência +0,0026%/8h as 19:00 UTC (+2,89% APR, longs
pagando shorts). Marco zero: cenario declarado, nao evidencia.

Parametros inventados declarados:
- Curva de premio por prazo pi(T) = 0,30%/ano + 0,04 p.p./mes de
  prazo (T=6m -> 0,54%/ano; T=12m -> 0,78%/ano; T=24m -> 1,26%/ano),
  ancorada so no ponto doce pi~0,5%/ano da rodada anterior e na
  regua real de BTC emprestado ~0%/ano (liquido). Sensibilidade:
  inclinacao dobrada.
- Nao-renovacao dos vencidos durante o crash: 50% ou 100%.
- Premio de renovacao em crash: pi sobe para 2,0%/ano (4x o ponto
  doce) so na tranche que vence e renova; quem paga e a sNIV/tomador
  via spread.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "escrow_ladder_2026-12-13.json"
SRC = json.loads((BASE / "state" / "simulator_state"
                  / "external_escrow_2026-12-13.json").read_text())
NET = SRC["rulers_aa"]["net_spread"]
GROSS = SRC["rulers_aa"]["gross_stable"]
TERMS = (1, 3, 6, 12, 24)          # meses
DURATIONS = (1, 3, 6, 12)          # meses de crash
NONRENEW = (0.5, 1.0)
PI_CRASH = 0.02


def pi_term(term_m, slope=0.0004):
    return 0.003 + slope * term_m


def main():
    rows = []
    bases = [r for r in SRC["rows"]
             if r["target_scarcity_m"] == 0.0
             and r["premium_escrow_aa"] == 0.005]
    for b in bases:
        demand, need = b["demand_stable"], b["escrow_needed"]
        internal, gap = b["internal_supply"], b["external_gap"]
        for term in TERMS:
            for dur in DURATIONS:
                for nr in NONRENEW:
                    f = min(1.0, dur / term) * nr  # fracao do gap que sai
                    coverage = (internal + gap * (1 - f)) / need
                    buffer = 1.0 / (1 - f) if f < 1 else None
                    for slope_name, slope in (("base", 0.0004),
                                              ("dobrada", 0.0008)):
                        pi = pi_term(term, slope)
                        cost = (pi * (internal + buffer * gap) / demand
                                if buffer else None)
                        rows.append({
                            "crash_promise": b["crash_promise"], "k": b["k"],
                            "demand_stable": demand, "escrow_needed": need,
                            "internal_supply": internal, "external_gap": gap,
                            "term_months": term, "crash_months": dur,
                            "nonrenewal_of_matured": nr,
                            "gap_fraction_lost": round(f, 3),
                            "pool_coverage_no_buffer": round(coverage, 3),
                            "buffer_factor_on_gap": (round(buffer, 3)
                                                     if buffer else None),
                            "slope": slope_name,
                            "pi_term_aa": round(pi, 4),
                            "cost_per_stable_aa": (round(cost, 4)
                                                   if cost else None),
                            "cost_vs_net_spread": (round(cost / NET, 2)
                                                   if cost else None),
                            "cost_vs_gross_stable": (round(cost / GROSS, 2)
                                                     if cost else None),
                            "maturing_per_month": round(gap / term, 1),
                            "maturing_per_month_vs_demand": round(
                                gap / term / demand, 3),
                        })
        # renovacao em crash: tranche que vence num crash de 3 meses
        # so renova a pi=2%/ano; custo extra anual por estavel
        for term in TERMS:
            maturing = gap * min(1.0, 3 / term)
            extra = maturing * (PI_CRASH - pi_term(term)) / demand
            rows.append({
                "crash_promise": b["crash_promise"], "k": b["k"],
                "renewal_spike": True, "term_months": term,
                "crash_months": 3, "maturing_in_crash": round(maturing, 1),
                "pi_crash_aa": PI_CRASH,
                "extra_cost_per_stable_aa": round(extra, 4),
                "extra_vs_net_spread": round(extra / NET, 2),
                "total_cost_per_stable_aa": round(
                    pi_term(term) * need / demand + extra, 4),
            })

    result = {"base_round": SRC["round"],
              "btc_usd_thermometer": SRC["btc_usd_thermometer"],
              "rulers_aa": SRC["rulers_aa"], "rows": rows}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    for r in rows:
        if (r.get("slope") == "base" and r["crash_months"] == 3
                and r["nonrenewal_of_matured"] == 1.0):
            print(f"promessa -{r['crash_promise']:.0%} T={r['term_months']}m "
                  f"crash3m nao-renova100% perde_gap={r['gap_fraction_lost']:.0%} "
                  f"cobertura_sem_buffer={r['pool_coverage_no_buffer']} "
                  f"buffer={r['buffer_factor_on_gap']}x pi={r['pi_term_aa']*100:.2f}%/ano "
                  f"custo={r['cost_per_stable_aa']*100:.2f}%/ano "
                  f"({r['cost_vs_net_spread']}x liq) "
                  if r['cost_per_stable_aa'] is not None else
                  f"promessa -{r['crash_promise']:.0%} T={r['term_months']}m "
                  f"crash3m nao-renova100% perde_gap={r['gap_fraction_lost']:.0%} "
                  f"cobertura_sem_buffer={r['pool_coverage_no_buffer']} "
                  f"buffer=impossivel (gap inteiro vence) "
                  f"vence/mes={r['maturing_per_month']} "
                  f"({r['maturing_per_month_vs_demand']:.1%} da demanda)")
    for r in rows:
        if r.get("renewal_spike"):
            print(f"renovacao promessa -{r['crash_promise']:.0%} T={r['term_months']}m "
                  f"vence_no_crash={r['maturing_in_crash']} "
                  f"extra={r['extra_cost_per_stable_aa']*100:.2f}%/ano "
                  f"({r['extra_vs_net_spread']}x liq) "
                  f"total={r['total_cost_per_stable_aa']*100:.2f}%/ano")
    for r in rows:
        if (r.get("slope") == "dobrada" and r["crash_months"] == 3
                and r["nonrenewal_of_matured"] == 1.0
                and r["term_months"] in (6, 12)):
            print(f"inclinacao dobrada promessa -{r['crash_promise']:.0%} "
                  f"T={r['term_months']}m pi={r['pi_term_aa']*100:.2f}%/ano "
                  f"custo={r['cost_per_stable_aa']*100:.2f}%/ano "
                  f"({r['cost_vs_net_spread']}x liq)")
    for r in rows:
        if (r.get("slope") == "base" and r["crash_months"] == 12
                and r["nonrenewal_of_matured"] == 1.0
                and r["term_months"] in (12, 24)):
            print(f"crash longo promessa -{r['crash_promise']:.0%} T={r['term_months']}m "
                  f"crash12m perde_gap={r['gap_fraction_lost']:.0%} "
                  f"cobertura={r['pool_coverage_no_buffer']} "
                  f"buffer={r['buffer_factor_on_gap']}")


if __name__ == "__main__":
    main()
