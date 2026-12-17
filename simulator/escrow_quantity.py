"""BitChem: quantidade de escrow -- mesma absorcao A, haircut concentrado
(rodada 21:13).

Pergunta deixada em 20:43: com autoridade minima, so A=250,0 precisam ser
chamaveis e 750,0 sao presenca. O escrow de 999,9 (1,42x a demanda 702)
esta superdimensionado? Testar mesma absorcao A com escrow menor
(haircut concentrado h=40-60%, razao 0,6-0,9x a demanda): onde a
economia de capital para de compensar o markup de concentracao e a
perda da funcao presenca, e quem ainda trava.

Contabilidade (pecas declaradas de 20:13/20:43, %/ano sobre o escrow E):
- camada chamavel C = A = 250,0 fixa (autoridade minima); presenca
  P = E - A em timelock do travador.
- contrato: 0,50% so sobre C -> 0,50% x A/E = 0,50% x h.
- residual timelock: p2=0,1%/ano x LGD 50% sobre P -> 0,05% x (1-h).
- chamada: perda esperada p_c x A = 5,0/ano fixa; por unidade de
  escrow, 2% x h. Markup de concentracao lambda(h) sobre a peca
  chamada: hipotese declarada, varrida -- lambda=0 (linear, modelo
  atual), e formas convexas lambda = k x (h-0,25) com k em {1;2;4}
  (a h=60%, lambda = 0,35/0,70/1,40). Nao medido.
- iliquidez do ocioso 0,35% sobre E inteiro; bases cauteloso 1,00%,
  fundo 3,30% (20:13). Segmentos consistentes de 20:13.

O que a presenca compra (e o modelo de custo nao precifica):
1. Lastro de resgate: E e o BTC que respalda a demanda 702 em termos
   da unidade (preco de genese). Cobertura de resgate simultaneo =
   E/702. E < 702 e lastro fracionario: a moeda deixa de ser
   sobrecolateralizada e passa a depender de nem todos resgatarem --
   outro desenho, nao este. Com queda d do BTC, cobertura =
   E(1-d)/702 (termos da unidade, cenario declarado).
2. Fonte de reposicao negociada apos a chamada (a presenca nao e
   movida pelo contrato; reposicao e renovacao, problema de 06:43).
3. Sinal anti-fuga / compromisso: nao precificado aqui.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.752,73 as 00:11 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica. Nenhuma moeda inventada
tem compradores hoje; oferta e demanda sao hipoteses declaradas.
"""
import json
from pathlib import Path
from escrow_offer import pi_star, supply, DEMAND, ESCROW, NET_SPREAD

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "escrow_quantity_2026-12-13.json"

A = 250.0          # absorcao no evento de chamada (20:43)
ILLIQ = 0.0035
CONTRACT = 0.0050  # sobre a camada chamavel
RESIDUAL = 0.001 * 0.50  # p2 x LGD sobre a presenca
P_CALL = 0.02


def floor(h, lam):
    return CONTRACT * h + RESIDUAL * (1 - h) + P_CALL * h * (1 + lam)


def segments(fl):
    return [("ocioso", 0.60, ILLIQ + fl),
            ("cauteloso", 0.25, 0.010 + fl),
            ("fundo_rendimento", 0.15, 0.033 + fl)]


def row(h, lam=0.0, scales=(5, 10)):
    esc = A / h
    ratio = esc / DEMAND
    fl = floor(h, lam)
    segs = segments(fl)
    out = {"haircut_h": h, "escrow": round(esc, 1),
           "razao_sobre_demanda": round(ratio, 3),
           "presenca": round(esc - A, 1),
           "cobertura_resgate_simultaneo": round(ratio, 3),
           "cobertura_apos_queda_btc_30pct": round(ratio * 0.7, 3),
           "piso_contrato_residual_chamada_aa": round(fl, 5),
           "reserva_ocioso_aa": round(ILLIQ + fl, 5),
           "lambda_concentracao": round(lam, 3), "escalas": {}}
    for m in scales:
        pi = pi_star(m, 24, segs, target=esc)
        out["escalas"][str(m)] = {
            "pi_star_aa": None if pi is None else round(pi, 5),
            "custo_sobre_demanda_aa": None if pi is None else round(pi * ratio, 5),
            "buraco_pp_aa": None if pi is None else round(pi * ratio - NET_SPREAD, 5),
            "quem_trava": None if pi is None else supply(pi, m, 24, segs)[1]}
    return out


def main():
    res = {"demanda": DEMAND, "absorcao_A": A, "escrow_referencia": ESCROW,
           "spread_liquido_real_aa": NET_SPREAD, "cenarios": []}

    # 1. contabilidade pura (lambda=0): h de 25% (referencia) a 100%
    for h in (0.25, 0.30, 0.356, 0.40, 0.50, 0.60, 0.80, 1.00):
        res["cenarios"].append(row(h))

    # 2. markup de concentracao convexo declarado: lambda = k*(h-0,25)
    for k in (1, 2, 4):
        for h in (0.40, 0.50, 0.60):
            res["cenarios"].append(row(h, lam=k * (h - 0.25), scales=(10,)))

    # 3. lambda de equilibrio: markup que apaga o ganho vs h=25% a 10x
    base = row(0.25, scales=(10,))["escalas"]["10"]["buraco_pp_aa"]
    breakeven = {}
    for h in (0.356, 0.40, 0.50, 0.60, 1.00):
        lo, hi = 0.0, 20.0
        for _ in range(60):
            mid = (lo + hi) / 2
            b = row(h, lam=mid, scales=(10,))["escalas"]["10"]["buraco_pp_aa"]
            if b is None or b > base:
                hi = mid
            else:
                lo = mid
        breakeven[str(h)] = {"lambda_equilibrio": round(lo, 3),
                             "buraco_base_h25_pp": base}
    res["lambda_equilibrio_vs_h25_10x"] = breakeven

    # 4. piso de solvencia: escrow minimo para cobertura >= 1 apos queda d
    res["escrow_minimo_cobertura_1"] = {
        f"queda_{int(d*100)}pct": {"escrow": round(DEMAND / (1 - d), 1),
                                   "razao": round(1 / (1 - d), 3),
                                   "h_implicito": round(A * (1 - d) / DEMAND, 3)}
        for d in (0.0, 0.10, 0.20, 0.30, 0.50)}

    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
