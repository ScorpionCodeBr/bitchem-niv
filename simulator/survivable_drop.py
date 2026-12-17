"""BitChem: queda sobrevivivel d como parametro + haircut alem dela (21:43).

Pergunta deixada em 21:13: escrow para d=20% (878, h=28,5%) com haircut
de resgate automatico alem de -20% vs escrow para d=30% (1.003) sem
haircut ate -30%: qual o ocioso trava mais barato, e quem paga a
diferenca (detentor da NIV via haircut, ou travador via premio)?

Desenho: E(d) = demanda/(1-d), demanda 702. Ate a queda d, cobertura
>=1 e resgate integral. Alem de d, haircut pre-comprometido h(D) =
(1-D)/(1-d) = cobertura c (alfa=1 de 18:13: sem premio de primeiro a
sair, promessa efetiva = escrow por construcao). A perda do detentor
numa queda D>d e 1-c; degradar nao cria BTC, so decide quem reconhece.

Custo do travador: pecas de 20:13/20:43/21:13 (autoridade minima,
chamavel A=250 fixo, contrato 0,50% sobre o chamavel, residual 0,05%
sobre a presenca, chamada esperada 5,0/ano fixa, iliquidez do ocioso
0,35% sobre E). Conservador: o haircut NAO reduz a chamada esperada
do travador neste modelo -- se reduzisse, o desenho d menor ficaria
ainda mais barato para travar e a conta cairia mais no detentor.

Comparacao honesta sem inventar probabilidade: economia anual do
desenho d menor (p.p./ano sobre a demanda) vs perda extra condicional
do detentor numa queda D. Probabilidade anual de equilibrio p* =
economia / perda extra condicional: se o evento de cauda for mais
frequente que p*, o detentor paga mais em expectativa do que o
sistema economiza; se for menos, economiza. p* e saida, nao premissa.
Nenhuma moeda inventada tem compradores hoje; demanda e oferta sao
hipoteses declaradas. Marco zero: cenario declarado ancorado no BTC
real de hoje (US$ 47.670,01 as 00:41 UTC de 14/12, exchange de referência BTC/USDT
via feed de mercado; fiat so termometro), nao evidencia historica.
"""
import json, math
from pathlib import Path

from escrow_offer import pi_star, supply, DEMAND, NET_SPREAD
from escrow_quantity import floor, segments, A

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "survivable_drop_2026-12-13.json"
DROPS = (0.10, 0.20, 0.30, 0.40, 0.50)
TAIL = (0.30, 0.40, 0.50, 0.60, 0.70)


def design(d, scales=(5, 10)):
    esc = DEMAND / (1 - d)
    h = A / esc
    fl = floor(h, 0.0)
    segs = segments(fl)
    out = {"queda_sobrevivivel_d": d, "escrow": round(esc, 1),
           "razao_sobre_demanda": round(esc / DEMAND, 3),
           "haircut_chamavel_h": round(h, 4),
           "presenca": round(esc - A, 1), "escalas": {},
           "perda_detentor_se_queda": {}}
    for m in scales:
        pi = pi_star(m, 24, segs, target=esc)
        out["escalas"][str(m)] = {
            "pi_star_aa": None if pi is None else round(pi, 5),
            "custo_sobre_demanda_aa": None if pi is None else round(pi * esc / DEMAND, 5),
            "buraco_pp_aa": None if pi is None else round(pi * esc / DEMAND - NET_SPREAD, 5),
            "quem_trava": None if pi is None else supply(pi, m, 24, segs)[1]}
    for D in TAIL:
        c = min(1.0, (1 - D) / (1 - d))
        out["perda_detentor_se_queda"][f"{int(D*100)}pct"] = {
            "cobertura": round(c, 4), "perda_haircut": round(1 - c, 4)}
    return out


def main():
    designs = [design(d) for d in DROPS]
    # p* de equilibrio: desenho d menor vs d=30% (referencia 21:13)
    ref = designs[2]
    breakeven = {}
    for des in designs:
        if des["queda_sobrevivivel_d"] >= 0.30:
            continue
        entry = {}
        for m in ("5", "10"):
            saving = (ref["escalas"][m]["buraco_pp_aa"]
                      - des["escalas"][m]["buraco_pp_aa"])
            entry[f"economia_escala_{m}x_pp_aa"] = round(saving, 5)
            for D in TAIL:
                key = f"{int(D*100)}pct"
                extra = (des["perda_detentor_se_queda"][key]["perda_haircut"]
                         - ref["perda_detentor_se_queda"][key]["perda_haircut"])
                if extra > 0:
                    entry[f"p_equilibrio_ano_{m}x_queda_{key}"] = round(saving / extra, 4)
                    entry[f"perda_extra_condicional_{key}"] = round(extra, 4)
        breakeven[f"d_{int(des['queda_sobrevivivel_d']*100)}pct_vs_d30"] = entry
    # simetrico: quanto custa comprar d=40/50% em vez de 30%, e o que
    # o detentor ganha condicionalmente
    upgrade = {}
    for des in designs:
        if des["queda_sobrevivivel_d"] <= 0.30:
            continue
        entry = {}
        for m in ("5", "10"):
            extra_cost = (des["escalas"][m]["buraco_pp_aa"]
                          - ref["escalas"][m]["buraco_pp_aa"])
            entry[f"custo_extra_escala_{m}x_pp_aa"] = round(extra_cost, 5)
            for D in TAIL:
                key = f"{int(D*100)}pct"
                gain = (ref["perda_detentor_se_queda"][key]["perda_haircut"]
                        - des["perda_detentor_se_queda"][key]["perda_haircut"])
                if gain > 0:
                    entry[f"p_equilibrio_ano_{m}x_queda_{key}"] = round(extra_cost / gain, 4)
        upgrade[f"d_{int(des['queda_sobrevivivel_d']*100)}pct_vs_d30"] = entry
    # Regua real de cauda: IVOL exchange de opções de referência 66,4% a.a. (30d, 23:15 UTC de
    # 13/12). Perda esperada do haircut = put lognormal strike (1-d)
    # dividida por (1-d), sem reposicao externa apos a chamada.
    # T=30d e o horizonte do IVOL; T=1a e extrapolacao declarada
    # (vol constante), nao preco de mercado de 1a.
    def _n(x):
        return 0.5 * (1 + math.erf(x / math.sqrt(2)))

    def expected_loss(d, sigma, years):
        k = 1 - d
        d1 = (math.log(1 / k) + 0.5 * sigma ** 2 * years) / (sigma * math.sqrt(years))
        d2 = d1 - sigma * math.sqrt(years)
        return (k * _n(-d2) - _n(-d1)) / k, _n(-d2)

    ivol = {}
    for sigma in (0.30, 0.40, 0.50, 0.664):
        for years, label in ((30 / 365, "30d"), (1.0, "1a_extrapolado")):
            row = {}
            for d in DROPS:
                loss, breach = expected_loss(d, sigma, years)
                row[f"d_{int(d*100)}pct"] = {
                    "perda_esperada_detentor": round(loss, 5),
                    "prob_romper_d": round(breach, 4)}
            row["diferenca_d20_menos_d30"] = round(
                row["d_20pct"]["perda_esperada_detentor"]
                - row["d_30pct"]["perda_esperada_detentor"], 5)
            ivol[f"sigma_{sigma}_{label}"] = row
    res = {"demanda": DEMAND, "absorcao_A": A, "regua_ivol": ivol,
           "spread_liquido_real_aa": NET_SPREAD,
           "desenhos": designs, "equilibrio_d_menor": breakeven,
           "equilibrio_d_maior": upgrade}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
