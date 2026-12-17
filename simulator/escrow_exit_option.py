"""BitChem: decomposicao da reserva do ocioso e saida antecipada (rodada 20:13).

Pergunta deixada em 19:43: a reserva de 0,2%/ano do ocioso e' hipotese
declarada. Se o risco de contrato de protocolo novo empurrar a reserva
para ~2%/ano, o buraco volta em qualquer escala. Aqui decompoe-se a
reserva em tres pecas declaradas e testa-se um desenho que a REDUZ em
vez de paga-la: trava com saida antecipada penalizada (opcao de liquidez).

Pecas da reserva (24m, %/ano, declaradas e ancoradas nas reguas de hoje:
BTC emprestado ~0%/ano ao supridor; estavel fiat ~3,3%/ano bruto;
funding perp +5,00% APR as 21:50 UTC, longs pagando shorts):
  iliquidez: probabilidade q de precisar do BTC em 24m x custo de
    contorno c (tomar emprestado contra outro ativo / vender com pressa).
    Declarado: q=20% em 24m, c=5% do valor -> 0,50%/ano.
  contrato: probabilidade anual de falha/exploit do contrato novo p_f x
    perda dado o evento (LGD). Declarado: p_f=1%/ano, LGD=50% -> 0,50%/ano.
    (Plataforma estabelecida com saida rapida: p_f menor e LGD menor --
    e' por isso que a regua real de ~0%/ano nao transfere direto.)
  correlacao/chamada: o escrow e' chamado (perde BTC) justamente no crash
    em que o BTC do travador ja caiu. Probabilidade anual de chamada com
    perda p_c x haircut h. Declarado: p_c=2%/ano, h=25% -> 0,50%/ano.
Total decomposto: 1,50%/ano -- 7,5x os 0,2%/ano assumidos ate 19:43.
Sensibilidade varre cada peca.

Desenho testado: saida antecipada pagando penalidade f (% do principal,
em BTC, vai para o fundo de reserva). O travador com necessidade de
liquidez paga min(c, f) em vez de c: a peca iliquidez cai para
q*min(c,f)/2 anos. Mas a saida tem PORTAO: so' sai se a cobertura do
escrow estiver acima do alvo (regra do excedente da VOL, achado anterior:
saida instantanea irrestrita contamina). No crash, o portao fecha --
exatamente quando a saida vale mais. Modelamos: fracao g das necessidades
de liquidez ocorre com portao fechado (correlacao necessidade-crash);
nessas, paga c inteiro. g varrido: 0 (independente) a 0,8 (forte).
A penalidade f nao e' gratis para o sistema: quem sai reduz o escrow;
o fundo recebe f mas perde cobertura futura -- contamos so' o efeito na
reserva (pi*), e registramos a receita de penalidades esperada a parte.

Reusa a oferta de 19:43 (escrow_offer.py): pi* que trava 999,9 = 1,42x a
demanda 702, custo sobre demanda = pi x 1,42, buraco some se
pi <= 0,84%/ano. Segmentos: ocioso 60% (reserva = decomposta, variavel),
cauteloso 25% a 1,0%/ano, fundo 15% a 3,3%/ano. Marco zero: cenario
declarado ancorado no BTC real de hoje, nao evidencia historica.
"""
import json
from pathlib import Path
from escrow_offer import pi_star, supply, DEMAND, ESCROW, RATIO, PI_BREAKEVEN

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "escrow_exit_option_2026-12-13.json"

# pecas declaradas (%/ano)
Q_LIQ, C_LIQ = 0.20, 0.05      # prob. em 24m, custo de contorno
P_FAIL, LGD = 0.01, 0.50       # falha de contrato ao ano, perda dado evento
P_CALL, HAIRCUT = 0.02, 0.25   # chamada com perda ao ano, haircut


def reservation(penalty=None, gate_closed_frac=0.0,
                q=Q_LIQ, c=C_LIQ, p_fail=P_FAIL, lgd=LGD,
                p_call=P_CALL, haircut=HAIRCUT):
    illiq_cost = c if penalty is None else (
        gate_closed_frac * c + (1 - gate_closed_frac) * min(c, penalty))
    parts = {"iliquidez": q * illiq_cost / 2,
             "contrato": p_fail * lgd,
             "correlacao_chamada": p_call * haircut}
    return sum(parts.values()), parts


def segments(res_ocioso):
    return [("ocioso", 0.60, res_ocioso), ("cauteloso", 0.25, 0.010),
            ("fundo_rendimento", 0.15, 0.033)]


def row(label, res, pool_mults=(2, 3, 5, 10)):
    out = {"cenario": label, "reserva_ocioso_aa": round(res, 5), "escalas": {}}
    for m in pool_mults:
        pi = pi_star(m, 24, segments(res))
        out["escalas"][str(m)] = {
            "pi_star_aa": None if pi is None else round(pi, 5),
            "custo_sobre_demanda_aa": None if pi is None else round(pi * RATIO, 5),
            "buraco_pp_aa": None if pi is None else round((pi - PI_BREAKEVEN) * RATIO, 5),
            "quem_trava": supply(pi, m, 24, segments(res))[1] if pi is not None else None}
    return out


def main():
    res = {"demanda": DEMAND, "escrow": ESCROW, "razao": round(RATIO, 4),
           "pi_sem_buraco_aa": round(PI_BREAKEVEN, 5), "cenarios": []}

    base, parts = reservation()
    res["decomposicao_base_aa"] = {k: round(v, 5) for k, v in parts.items()}
    res["reserva_base_aa"] = round(base, 5)
    res["cenarios"].append(row("assumido_ate_1943_reserva_0,2pct", 0.002))
    res["cenarios"].append(row("decomposto_sem_saida", base))

    # saida antecipada: penalidade f, portao fechado em fracao g das necessidades
    for f in (0.01, 0.02, 0.03):
        for g in (0.0, 0.5, 0.8):
            r, p = reservation(penalty=f, gate_closed_frac=g)
            res["cenarios"].append(row(f"saida_f={f:.0%}_portao_fechado_g={g:.0%}", r))

    # sensibilidade das pecas que a saida NAO resolve
    for label, kw in [("contrato_p_f=0,2pct", dict(p_fail=0.002)),
                      ("contrato_p_f=3pct", dict(p_fail=0.03)),
                      ("chamada_p_c=0,5pct", dict(p_call=0.005)),
                      ("chamada_p_c=5pct_h=40pct", dict(p_call=0.05, haircut=0.40)),
                      ("tudo_otimista", dict(q=0.10, c=0.03, p_fail=0.002,
                                             p_call=0.005, haircut=0.25)),
                      ("tudo_pessimista", dict(q=0.30, c=0.08, p_fail=0.03,
                                               p_call=0.05, haircut=0.40))]:
        r, _ = reservation(penalty=0.02, gate_closed_frac=0.5, **kw)
        res["cenarios"].append(row(label + "_com_saida_f=2pct_g=50pct", r))

    # consistencia: contrato+chamada incidem sobre TODOS os segmentos,
    # nao so o ocioso (senao o cauteloso a 1,0%/ano vira fornecedor marginal
    # irrealista quando o ocioso decomposto passa de 1,0%/ano)
    for label, segs in [
            ("base_saida_f2_g50_todos_os_segmentos",
             [("ocioso", 0.60, 0.0135), ("cauteloso", 0.25, 0.020),
              ("fundo_rendimento", 0.15, 0.043)]),
            ("otimista_todos_os_segmentos",
             [("ocioso", 0.60, 0.0035), ("cauteloso", 0.25, 0.011),
              ("fundo_rendimento", 0.15, 0.034)])]:
        entry = {"cenario": label, "escalas": {}}
        for m in (2, 3, 5, 10, 20):
            pi = pi_star(m, 24, segs)
            entry["escalas"][str(m)] = {
                "pi_star_aa": round(pi, 5),
                "custo_sobre_demanda_aa": round(pi * RATIO, 5),
                "buraco_pp_aa": round((pi - PI_BREAKEVEN) * RATIO, 5),
                "quem_trava": supply(pi, m, 24, segs)[1]}
        res["cenarios"].append(entry)

    # receita esperada de penalidades (fundo de reserva), por ano sobre escrow
    # so' o ocioso travado sai; q/2 ao ano, portao aberto (1-g)
    res["receita_penalidade_aa_sobre_escrow"] = {
        f"f={f:.0%}_g={g:.0%}": round(0.60 * (Q_LIQ / 2) * (1 - g) * f, 5)
        for f in (0.01, 0.02, 0.03) for g in (0.0, 0.5, 0.8)}

    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
