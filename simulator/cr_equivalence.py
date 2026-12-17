"""BitChem: equivalencia reserva de spread x CR inicial + queima (rodada 2026-12-13 08:43).

Pergunta deixada pela rodada 08:13: quanto de CR extra na genese substitui
quantos anos de spread em cada cauda, e spread pago em NIV e queimado
(reduz o passivo senior, sem correlacao com BTC) contra reserva em BTC?

Por 1 NIV senior, pool inicial 4,0 (CR 400%). Tres formas de colchao:
  cr_extra:  tomador trava 4,0+delta na genese. No crash de queda d, o
             colchao vale delta*(1-d) -- cai junto, mas existe desde o dia 1.
  reserva_btc: spread s/ano guardado em BTC (coletado no inicio de cada
             ano, generoso). Apos k anos com crash no ano k, vale
             s*k*(1-d) -- tambem cai junto e so existe depois de k anos.
  queima:    spread pago em NIV e queimado: passivo senior cai para
             1-s*k, sem correlacao com BTC. Reduz o shortfall absoluto
             em s*k cheios. Ressalva contabil: queimar nao cria BTC;
             alguem (tomador comprando NIV de detentores) pagou -- e
             transferencia real so se o pagamento vem de fora do pool.
Reguas reais de hoje (2026-12-13): spread mercado 1,19% (USDC borrow
4,46 - supply 3,27 no maior mercado), tomador barato 2,00%, detentor
zero 4,46%. Cenarios sao hipoteses declaradas, nao evidencia; marco
zero segue valendo para o nanocosmo forward.
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "cr_equivalence_2026-12-13.json")
SPREADS = {"mercado_1.19": 0.0119, "tomador_barato_2.00": 0.0200,
           "detentor_zero_4.46": 0.0446}
DELTAS = [0.10, 0.20, 0.40, 0.80]
DROPS = [0.75, 0.85, 0.90]
YEARS = [1, 3, 5, 10]


def haircut(pool, liability=1.0):
    return round(100 * max(0.0, 1 - pool / liability), 2)


def main():
    rows = {}
    for d in DROPS:
        base_pool = 4.0 * (1 - d)
        row = {"haircut_sem_colchao_pct": haircut(base_pool),
               "cr_extra": {f"+{dl:.2f}": haircut((4.0 + dl) * (1 - d))
                            for dl in DELTAS},
               "reserva_btc": {}, "queima": {}}
        for name, s in SPREADS.items():
            row["reserva_btc"][name] = {
                f"ano{k}": haircut(base_pool + s * k * (1 - d)) for k in YEARS}
            row["queima"][name] = {
                f"ano{k}": haircut(base_pool, 1 - s * k) for k in YEARS}
        rows[f"queda_-{d:.0%}"] = row
        print(f"queda -{d:.0%}:", json.dumps(row, ensure_ascii=False))
    # equivalencias: anos de spread para igualar delta de CR no shortfall
    equiv = {}
    for name, s in SPREADS.items():
        equiv[name] = {
            f"delta_{dl:.2f}": {
                "anos_reserva_btc": round(dl / s, 1),  # (1-d) cancela
                **{f"anos_queima_-{d:.0%}": round(dl * (1 - d) / s, 2)
                   for d in DROPS}}
            for dl in DELTAS}
    print("equivalencias:", json.dumps(equiv, ensure_ascii=False))
    OUT.write_text(json.dumps({"caudas": rows, "equivalencias": equiv},
                              indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
