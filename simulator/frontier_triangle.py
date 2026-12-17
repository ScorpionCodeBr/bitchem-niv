"""BitChem: fronteira unica quantidade x alfa x promessa (rodada 00:13, 14/12).

Pergunta deixada em 23:43: fechar o triangulo. Para cada d (haircut /
sobrecolateralizacao, escrow E0=D/(1-d)), tres formas de pagar o mesmo
sinistro terminal max(0, D - E0*p_T):
  1. quantidade: travar E0 hoje; custo anual pi*(M,E0)*E0 na curva de
     oferta declarada de 19:43 (escrow_offer.pi_star), por escala de
     pool M = pool enderecavel / demanda.
  2. promessa: put europeia strike D sobre o valor do escrow, T=2a,
     vol = IVOL real de 23:13 (65,89%), r=0; premio anualizado sobre D.
  3. alfa: detentor absorve fracao a do sinistro (markdown declarado);
     na sangria declarada (-50% em 24m) ele perde a*max(0,D-E0*0,5)/D.
     Cobrir so a fracao (1-a) escala o premio linearmente (payoff
     escalado), logo a fronteira alfa x promessa e uma reta por d.

Orcamento: spread liquido real de 1,19%/ano sobre D (regua de hoje) --
tem de pagar travador (quantidade) + seguro (promessa) juntos. Pergunta:
existe d em que lock(d) + put(d) <= 1,19%/ano, a que escala M? E onde a
put residual (strike ja fundo porque d e alto) fica peca marginal barata
em vez de principal?

Marco zero: hipotese declarada ancorada no BTC real de hoje
(US$ 47.643,01 as 03:11 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica. Nenhuma moeda inventada
tem compradores hoje; demanda, oferta e mercado da put sao hipoteses
declaradas.
"""
import json, math
from pathlib import Path
from statistics import NormalDist

from escrow_offer import DEMAND, NET_SPREAD, pi_star

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "frontier_triangle_2026-12-14.json"
D, T, IVOL = DEMAND, 2.0, 0.6589
N = NormalDist().cdf


def bs_put(S, K, T, vol, r=0.0):
    d1 = (math.log(S / K) + (r + vol ** 2 / 2) * T) / (vol * math.sqrt(T))
    d2 = d1 - vol * math.sqrt(T)
    return K * math.exp(-r * T) * N(-d2) - S * N(-d1)


def row(d, ms=(3, 5, 10, 20, 50)):
    e0 = D / (1 - d)
    claim_bleed = max(0.0, D - e0 * 0.5)
    put_aa = bs_put(e0, D, T, IVOL) / T / D
    lock = {}
    for m in ms:
        pi = pi_star(m, target=e0)
        lock[f"M{m}"] = None if pi is None else {
            "pi_aa": round(pi, 5),
            "custo_sobre_demanda_aa": round(pi * e0 / D, 5),
            "lock_mais_put_aa": round(pi * e0 / D + put_aa, 5),
            "cabe_no_spread": pi * e0 / D + put_aa <= NET_SPREAD}
    return {"d": d, "escrow": round(e0, 1), "strike_p": round(1 - d, 3),
            "sinistro_sangria": round(claim_bleed, 1),
            "perda_detentor_alfa1_sangria": round(claim_bleed / D, 4),
            "put_anualizado_sobre_demanda": round(put_aa, 5),
            "lock": lock}


def main():
    rows = [row(round(0.05 * i, 2)) for i in range(0, 19)]  # d 0..0,90
    # otimo por escala: d que minimiza lock+put; e menor d que cabe
    summary = {}
    for m in (3, 5, 10, 20, 50):
        cand = [(r["lock"][f"M{m}"]["lock_mais_put_aa"], r["d"]) for r in rows
                if r["lock"][f"M{m}"]]
        best = min(cand)
        fits = [r["d"] for r in rows if r["lock"][f"M{m}"]
                and r["lock"][f"M{m}"]["cabe_no_spread"]]
        # put marginal: put_aa <= 0,30%/ano (um quarto do orcamento)
        marg = [r["d"] for r in rows
                if r["put_anualizado_sobre_demanda"] <= 0.0030]
        summary[f"M{m}"] = {
            "d_otimo_lock_mais_put": best[1],
            "custo_minimo_aa": best[0],
            "cabe_no_spread_1_19": best[0] <= NET_SPREAD,
            "menor_d_que_cabe": min(fits) if fits else None,
            "menor_d_put_marginal_0_30": min(marg) if marg else None}
    # fronteira alfa: em d=0,40 e d=0,50, preco de zerar cada p.p. de
    # perda do detentor na sangria via put parcial (reta)
    alfa = {}
    for d in (0.30, 0.40, 0.50, 0.60):
        r = row(d)
        alfa[f"d{int(d*100)}"] = {
            "perda_sangria_alfa1": r["perda_detentor_alfa1_sangria"],
            "put_inteira_aa": r["put_anualizado_sobre_demanda"],
            "put_meia_aa": round(r["put_anualizado_sobre_demanda"] / 2, 5),
            "perda_sangria_alfa_meio": round(
                r["perda_detentor_alfa1_sangria"] / 2, 4)}
    res = {"demanda": D, "T_anos": T, "ivol": IVOL,
           "spread_liquido_aa": NET_SPREAD, "linhas": rows,
           "resumo_por_escala": summary, "fronteira_alfa": alfa}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for r in rows:
        lk = " ".join(f"M{m}={r['lock'][f'M{m}']['lock_mais_put_aa']:.2%}"
                      if r["lock"][f"M{m}"] else f"M{m}=--"
                      for m in (5, 10, 20))
        print(f"d={r['d']:.2f} E0={r['escrow']:7.1f} sangria={r['sinistro_sangria']:6.1f} "
              f"perda={r['perda_detentor_alfa1_sangria']:.1%} put={r['put_anualizado_sobre_demanda']:.2%}/a {lk}")
    print(json.dumps(summary, indent=1))
    print(json.dumps(alfa, indent=1))


if __name__ == "__main__":
    main()
