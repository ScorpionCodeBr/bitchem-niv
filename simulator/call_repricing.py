"""BitChem: reprecificar a peca chamada pela regua real de opcoes (22:13).

Pergunta deixada em 21:43: a peca chamada declarada (p_c=2%/ano sobre
A=250, perda esperada fixa 5,0/ano = 0,71% da demanda 702) e
incompativel com o IVOL real (~66% a.a., percentil 97, skew 25d
-12,9: put cara, lognormal sem sorriso subestima). Substituir a peca
pela perda esperada da put e refazer o buraco por escala e por queda
sobrevivivel d: quanto do "buraco fechando" de hoje sobrevive?

Contabilidade sem dupla contagem: o custo de cauda do sistema e um so
-- a perda esperada do buraco de cobertura alem de d, demanda x
E[perda do haircut] (put de strike 1-d dividida por 1-d, 21:43).
Quem paga e escolha de desenho, nao soma: ou o travador insura o
detentor (cobra a put no pi), ou o detentor sofre o haircut (exige
desconto/rendimento da put). Nos dois casos o piso do sistema carrega
a put uma vez. Piso novo por unidade de escrow E=702/(1-d):
  contrato 0,50% x h + residual 0,05% x (1-h) + put_total/E,
com h=A/E (A=250 chamavel, autoridade minima) e as demais pecas de
20:13/20:43/21:13 intactas. Comparacao: piso antigo com p_c=2%.

Horizontes da put (declarados, nenhum inventado):
- 30d rolada: perda esperada de 30 dias (horizonte do IVOL) x 12,
  strike resetado a cada mes -- custo anual de renovar a protecao.
- 1a extrapolado: vol constante por 1 ano, perda terminal -- nao e
  preco de mercado de 1a, e extrapolacao declarada (21:43).
Sigma: IVOL real de hoje 0,66 e sensibilidade 0,30/0,40/0,50 (dia de
estresse nao e dia tipico; a conclusao tem de sobreviver a sigma
baixo para valer). Saidas: buraco p.p./ano sobre a demanda a 5x/10x,
quem trava, spread liquido necessario para zerar o buraco, e sigma
de equilibrio (buraco=0) por d e escala -- saida, nao premissa.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.581,70 as 01:11 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
IVOL 65,97% as 01:03 UTC; fiat so termometro), nao evidencia
historica. Nenhuma moeda inventada tem compradores hoje; demanda e
oferta sao hipoteses declaradas.
"""
import json, math
from pathlib import Path

from escrow_offer import pi_star, supply, DEMAND, NET_SPREAD
from escrow_quantity import segments, A, CONTRACT, RESIDUAL, P_CALL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "call_repricing_2026-12-13.json"
DROPS = (0.20, 0.30, 0.40, 0.50)
SIGMAS = (0.30, 0.40, 0.50, 0.66)


def _n(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def expected_loss(d, sigma, years):
    """Perda esperada do haircut (fracao da demanda), put lognormal."""
    k = 1 - d
    d1 = (math.log(1 / k) + 0.5 * sigma ** 2 * years) / (sigma * math.sqrt(years))
    d2 = d1 - sigma * math.sqrt(years)
    return (k * _n(-d2) - _n(-d1)) / k


def put_annual(d, sigma, horizon):
    if horizon == "30d_rolada":
        return expected_loss(d, sigma, 30 / 365) * 12
    return expected_loss(d, sigma, 1.0)  # 1a extrapolado


def design(d, sigma=None, horizon="30d_rolada", scales=(5, 10)):
    """sigma=None -> peca antiga declarada p_c=2%/ano."""
    esc = DEMAND / (1 - d)
    h = A / esc
    if sigma is None:
        tail_total = P_CALL * A  # 5,0/ano fixo
    else:
        tail_total = DEMAND * put_annual(d, sigma, horizon)
    fl = CONTRACT * h + RESIDUAL * (1 - h) + tail_total / esc
    segs = segments(fl)
    out = {"queda_sobrevivivel_d": d, "escrow": round(esc, 1),
           "custo_cauda_ano": round(tail_total, 2),
           "custo_cauda_sobre_demanda_aa": round(tail_total / DEMAND, 5),
           "piso_aa": round(fl, 5), "escalas": {}}
    for m in scales:
        pi = pi_star(m, 24, segs, target=esc)
        cost = None if pi is None else pi * esc / DEMAND
        out["escalas"][str(m)] = {
            "pi_star_aa": None if pi is None else round(pi, 5),
            "custo_sobre_demanda_aa": None if cost is None else round(cost, 5),
            "buraco_pp_aa": None if cost is None else round(cost - NET_SPREAD, 5),
            "spread_necessario_aa": None if cost is None else round(cost, 5),
            "quem_trava": None if pi is None else supply(pi, m, 24, segs)[1]}
    return out


def sigma_breakeven(d, scale, horizon):
    """Sigma em que o buraco zera; None se nem sigma->0 fecha."""
    def buraco(s):
        return design(d, s, horizon, scales=(scale,))["escalas"][str(scale)]["buraco_pp_aa"]
    if buraco(0.05) is None or buraco(0.05) > 0:
        return None
    lo, hi = 0.05, 1.50
    for _ in range(50):
        mid = (lo + hi) / 2
        b = buraco(mid)
        if b is None or b > 0:
            hi = mid
        else:
            lo = mid
    return round(lo, 4)


def main():
    res = {"demanda": DEMAND, "absorcao_A": A,
           "spread_liquido_real_aa": NET_SPREAD,
           "peca_antiga": {"p_c_aa": P_CALL, "perda_esperada_ano": P_CALL * A},
           "referencia_peca_antiga": [design(d) for d in DROPS],
           "reprecificado": {}, "sigma_equilibrio_buraco_zero": {}}
    for horizon in ("30d_rolada", "1a_extrapolado"):
        res["reprecificado"][horizon] = {
            f"sigma_{s}": [design(d, s, horizon) for d in DROPS] for s in SIGMAS}
        res["sigma_equilibrio_buraco_zero"][horizon] = {
            f"d_{int(d*100)}pct": {f"escala_{m}x": sigma_breakeven(d, m, horizon)
                                   for m in (5, 10)} for d in DROPS}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    # resumo legivel: buraco a 5x/10x por sigma e d, horizonte 30d rolada
    for horizon in ("30d_rolada", "1a_extrapolado"):
        print(horizon)
        for s in SIGMAS:
            for des in res["reprecificado"][horizon][f"sigma_{s}"]:
                e = des["escalas"]
                print(f" sigma={s} d={des['queda_sobrevivivel_d']:.0%} "
                      f"cauda={des['custo_cauda_sobre_demanda_aa']:.2%}/ano "
                      f"buraco5x={e['5']['buraco_pp_aa']:.2%} "
                      f"buraco10x={e['10']['buraco_pp_aa']:.2%} "
                      f"trava10x={e['10']['quem_trava']}")
    print("sigma_equilibrio", json.dumps(res["sigma_equilibrio_buraco_zero"]))


if __name__ == "__main__":
    main()
