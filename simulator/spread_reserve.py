"""BitChem: reserva so do spread do controlador (rodada 2026-12-13 08:13).

Candidata 3 da rodada 07:13: abandonar a venda de upside como
financiadora; a reserva nasce so do spread entre o juro que o tomador
paga e o rendimento que o sNIV recebe, com a VOL existindo apenas como
tranche de primeira perda nao vendida (neutron puro: o residuo do pool
acima do senior absorve a queda antes do senior).

Reguas reais de hoje (2026-12-13, buscadas nesta rodada):
- USDC no maior mercado de emprestimo: supply 3,28% a.a., borrow
  4,47% a.a. (spread de mercado 1,19 p.p.).
- BTC emprestado: supply <0,01% a.a., borrow 0,31% a.a. no maior
  mercado de BTC encapsulado -- detentor de BTC aceita ~0.
Cenarios de spread por 1 NIV senior/ano:
  mercado_cheio: tomador paga 4,47, sNIV recebe 3,28 -> spread 1,19%
  detentor_zero: tomador paga 4,47, sNIV recebe ~0    -> spread 4,47%
  tomador_barato: tomador paga 2,00 (base rate real de mercado novo),
                  sNIV recebe ~0                       -> spread 2,00%
  sem_spread: controle, spread 0.
Comparacao: venda fracionada f=1/12 da rodada 07:43 rendeu premio de
~0,071/ano por NIV no caminho plano.

Mecanica: pool V comeca 4,0 por 1 senior (CR 400%); a cada ano o
spread entra na reserva R (em BTC, generoso: coletado no inicio do ano,
acompanha a variacao do BTC daquele ano); V e R variam pelo caminho
declarado. Senior recebe min(1, V+R) ao fim; haircut medido tambem no
pior ano do caminho. Mesmos 5 caminhos de renewal.py + 2 caudas
declaradas (-85%, -90% no ano 1) porque nos 5 caminhos o pool sozinho
ja cobre o senior e a reserva nunca e chamada. Cenarios sao hipoteses,
nao evidencia; marco zero segue valendo para o nanocosmo forward.
"""
import json
from pathlib import Path

from renewal import PATHS

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "spread_reserve_2026-12-13.json")

SPREADS = {"sem_spread": 0.0, "mercado_cheio_1.19": 0.0119,
           "tomador_barato_2.00": 0.0200, "detentor_zero_4.47": 0.0447}
ALL_PATHS = {**PATHS,
             "cauda_-85_depois_plano": [-0.85, 0.0, 0.0, 0.0, 0.0],
             "cauda_-90_depois_plano": [-0.90, 0.0, 0.0, 0.0, 0.0]}


def run(path, spread):
    v, reserve, worst_haircut = 4.0, 0.0, 0.0
    for r in path:
        reserve += spread  # coletado no inicio do ano (generoso)
        v *= (1 + r)
        reserve *= (1 + r)  # reserva em BTC cai/sobe junto
        worst_haircut = max(worst_haircut, 1.0 - min(1.0, v + reserve))
    senior = min(1.0, v + reserve)
    return {"pool_final": round(v, 4), "reserva_final": round(reserve, 4),
            "senior_recebe": round(senior, 4),
            "haircut_senior_pct": round(100 * (1 - senior), 2),
            "pior_haircut_no_caminho_pct": round(100 * worst_haircut, 2),
            "tomador_residuo": round(max(v - 1.0, 0.0), 4)}


def main():
    rows = {}
    for name, path in ALL_PATHS.items():
        rows[name] = {k: run(path, s) for k, s in SPREADS.items()}
        print(name)
        for k, r in rows[name].items():
            print(" ", k, json.dumps(r, ensure_ascii=False))
    # anos de spread (BTC plano) para acumular reserva-alvo, por cenario
    build = {k: {f"reserva_{t:.0%}": (round(t / s, 1) if s else None)
                 for t in (0.10, 0.25, 0.50)} for k, s in SPREADS.items()}
    print("anos_para_acumular (BTC plano):", json.dumps(build))
    OUT.write_text(json.dumps({"caminhos": rows, "anos_para_acumular": build},
                              indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
