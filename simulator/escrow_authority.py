"""BitChem: piso de confianca do escrow -- o que reduz, o que so realoca
(rodada 20:43).

Pergunta deixada em 20:13: a reserva decomposta do ocioso (1,35%/ano com
saida antecipada f=2%, g=50%) tem um piso de confianca de 1,0%/ano
(contrato 0,50 + chamada/correlacao 0,50) que escala e opcao de liquidez
nao removem. Candidatos a atacar o piso: seguro mutuo entre travadores e
escrow em camadas. Aqui os dois sao testados contra uma terceira ideia que
a decomposicao sugere: separacao de autoridade (menor privilegio).

Contabilidade que governa tudo (conservacao): no evento de chamada
(p_c=2%/ano declarado), o sistema precisa absorver A = h x escrow =
25% x 999,9 = 250,0 (0,356x a demanda 702). A perda esperada anual da
chamada e' p_c x A = 5,0/ano, venha ela de quem vier. Nenhum desenho
interno reduz esse numero: seguro mutuo, tranches e caps so decidem QUEM
paga e com que markup de aversao a risco (lambda). O que um desenho pode
reduzir e' (a) o markup lambda, alocando a perda em quem cobra menos por
risco, e (b) perdas que NAO sao a chamada -- em especial a peca contrato,
que hoje incide sobre o escrow inteiro embora o sistema so precise de
autoridade sobre A.

Desenhos testados (pecas declaradas de 20:13, segmentos consistentes:
ocioso 1,35 = iliquidez 0,35 + contrato 0,50 + chamada 0,50; cauteloso
2,00 = base 1,00 + piso 1,00; fundo 4,30 = base 3,30 + piso 1,00):

1. Seguro mutuo: pool dos proprios travadores paga o haircut da chamada.
   A chamada e' sistemica (crash): todos sao chamados juntos, correlacao
   ~1, entao o pool nao diversifica -- ou cobra premio = perda esperada x
   (1+loading), ou pre-funda reserva de h x escrow (capital extra travado,
   com suas proprias pecas de iliquidez/contrato). So ganha se a reserva
   atual embutir markup lambda sobre a perda esperada; lambda e' hipotese
   nao medida, varrido em {0; 0,5; 1,0}. Nota: o modelo de 20:13 precificou
   a peca chamada pela perda esperada pura (lambda=0 implicito).

2. Autoridade minima (menor privilegio): so a camada chamavel C = A
   (25% do escrow) fica sob autoridade do contrato; os outros 75% ficam
   em timelock/multisig do travador -- provam presenca, nao podem ser
   movidos pelo contrato, saem no vencimento. A peca contrato passa a
   incidir so sobre C: 0,50% x 25% = 0,125%/ano sobre o escrow. A peca
   chamada nao muda (o mesmo travador fornece C e presenca pro-rata; a
   perda esperada continua p_c x A). Risco residual da camada presenca
   (falha de timelock/custodia) varrido: p2 em {0; 0,1%/ano; 0,5%/ano} com
   LGD 50% sobre os 75%. Preco do desenho: em crash mais fundo que o
   declarado, o sistema nao pode chamar alem de A -- e' o cap h=25% ja
   assumido, agora imposto pelo desenho em vez de prometido; alem dele
   vale o regime de degradacao de 18:13.

3. Cap de haircut menor (controle): h=10% exige escrow de A/0,10 =
   2.500 (3,56x a demanda) para a mesma absorcao A. A peca chamada por
   unidade de escrow cai, mas iliquidez+contrato incidem sobre 2,5x mais
   capital: custo total sobe. Espalhar a perda mais fina nao barateia
   enquanto lambda for linear; so baratearia com aversao fortemente
   convexa, nao medida.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.725,79 as 23:41 UTC, exchange de referência BTC/USDT via feed de mercado; fiat so
termetro), nao evidencia historica. Nenhuma moeda inventada tem
compradores hoje; oferta e demanda sao hipoteses declaradas.
"""
import json
from pathlib import Path
from escrow_offer import pi_star, supply, DEMAND, ESCROW, RATIO, PI_BREAKEVEN

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "escrow_authority_2026-12-13.json"

# pecas declaradas (%/ano sobre o escrow), rodada 20:13
ILLIQ = 0.0035        # ocioso, com saida antecipada f=2%, g=50%
CONTRACT = 0.0050     # p_f 1%/ano x LGD 50%
CALL = 0.0050         # p_c 2%/ano x haircut 25%
H = 0.25              # haircut da chamada sobre o escrow
ABSORB = H * ESCROW   # A: absorcao necessaria no evento = 250,0


def segments(floor):
    """floor = contrato+chamada apos o desenho; bases de 20:13."""
    return [("ocioso", 0.60, ILLIQ + floor),
            ("cauteloso", 0.25, 0.010 + floor),
            ("fundo_rendimento", 0.15, 0.033 + floor)]


def row(label, floor, scales=(5, 10, 20), ratio=RATIO, target=ESCROW):
    segs = segments(floor)
    out = {"cenario": label, "piso_contrato_chamada_aa": round(floor, 5),
           "reserva_ocioso_aa": round(ILLIQ + floor, 5), "escalas": {}}
    for m in scales:
        pi = pi_star(m, 24, segs, target=target)
        out["escalas"][str(m)] = {
            "pi_star_aa": None if pi is None else round(pi, 5),
            "custo_sobre_demanda_aa": None if pi is None else round(pi * ratio, 5),
            "buraco_pp_aa": None if pi is None else round(pi * ratio - 0.0119, 5),
            "quem_trava": None if pi is None else supply(pi, m, 24, segs)[1]}
    return out


def main():
    res = {"demanda": DEMAND, "escrow": ESCROW, "razao": round(RATIO, 4),
           "absorcao_evento_A": round(ABSORB, 1),
           "perda_esperada_chamada_ano": round(0.02 * ABSORB, 2),
           "pi_sem_buraco_aa": round(PI_BREAKEVEN, 5), "cenarios": []}

    # base 20:13 consistente
    res["cenarios"].append(row("base_2013_piso_1,00pct", CONTRACT + CALL))

    # 1. seguro mutuo: premio substitui a peca chamada precificada com
    # markup lambda; loading do pool sobre a perda esperada
    for lam in (0.0, 0.5, 1.0):
        for loading in (0.10, 0.25):
            floor_sem = CONTRACT + CALL * (1 + lam)
            floor_com = CONTRACT + CALL * (1 + loading)
            entry = row(f"seguro_mutuo_lambda={lam}_loading={loading:.0%}",
                        floor_com, scales=(5, 10))
            entry["piso_sem_seguro_mesmo_lambda_aa"] = round(floor_sem, 5)
            entry["ganho_no_piso_pp"] = round(floor_sem - floor_com, 5)
            res["cenarios"].append(entry)
    # pre-fundo sistemico: reserva h x escrow travada a mais; custo das
    # pecas iliquidez+contrato sobre o capital extra, por ano sobre demanda
    res["seguro_mutuo_prefundo"] = {
        "reserva_extra": round(H * ESCROW, 1),
        "custo_pecas_sobre_capital_extra_pp_demanda_aa":
            round(H * RATIO * (ILLIQ + CONTRACT), 5),
        "nota": "correlacao ~1 no crash: pool sem pre-fundo e' promessa; "
                "com pre-fundo, o capital extra paga iliquidez+contrato"}

    # 2. autoridade minima: contrato so sobre a camada chamavel C=A (25%);
    # risco residual da camada presenca (timelock) varrido
    for p2 in (0.0, 0.001, 0.005):
        floor = CONTRACT * H + p2 * 0.50 * (1 - H) + CALL
        res["cenarios"].append(
            row(f"autoridade_minima_residual_timelock_p2={p2:.1%}", floor))
    # sensibilidade: camada chamavel maior que A (folga operacional)
    for f in (0.50, 0.75):
        floor = CONTRACT * f + 0.001 * 0.50 * (1 - f) + CALL
        res["cenarios"].append(
            row(f"autoridade_camada_chamavel_{f:.0%}_p2=0,1%", floor,
                scales=(5, 10)))

    # 3. controle: cap de haircut menor, mesma absorcao A, mais escrow
    for h in (0.10, 0.15):
        esc = ABSORB / h
        floor = CONTRACT + 0.02 * h  # chamada por unidade cai; contrato nao
        res["cenarios"].append(
            row(f"cap_haircut_{h:.0%}_escrow_{esc/DEMAND:.2f}x", floor,
                scales=(5, 10, 20), ratio=esc / DEMAND, target=esc))

    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
