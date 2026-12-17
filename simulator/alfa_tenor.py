"""BitChem: precificar o alfa declarado por tenor (01:13, 14/12).

Pergunta deixada em 00:43: o desconto de dois digitos contra garantia
total era de T=2 anos. Quem gira em dias (comerciante, spin alto) nao
compra 2 anos de cauda. Se o contrato for desenhado por tenor -- NIV
curta para giro, sNIV longa para poupanca -- o desconto de cada
segmento cai com o T dele? E o desconto incremental anualizado +
trava cabe no spread liquido real de 1,19%/ano?

Metodo declarado (hipotese, nao fato; nenhuma moeda inventada tem
compradores hoje):
- Mesmo contrato NIV(d) de 00:43: payoff min(1, p_T/(1-d)), alfa=1
  alem de queda d, vol = IVOL real de 23:13 (65,89%/ano), duas
  medidas (risk-neutral = teto com dupla contagem declarada;
  mediana-flat = expectativa subjetiva declarada).
- Tenores T = 30d / 90d / 1 ano / 2 anos, d = 40/50/60%.
- CE CRRA por personalidade (aversao ra do nanocosmo, sem coeficiente
  livre): desconto contra garantia total e preferencia a par contra
  BTC puro, por tenor. Desconto anualizado = desconto/T (aprox.
  declarada, mesma de 00:43).
- Trava por tenor: pi_star da curva de oferta declarada de 19:43 com
  tenor_m = T (premio de prazo declarado: +0,25 p.p./ano alem de
  1 ano), custo sobre a demanda = pi * E0/D, E0 = D/(1-d), escalas
  M=5 e M=10. Ressalva: trava curta transfere o risco de renovacao
  ao emissor/detentor (escada de 17:13 esvazia em crash longo);
  pi_star de 30d precifica a trava de hoje, nao a renovacao em crise.
- Rolagem: quem gira rola o contrato curto N=2anos/T vezes. Perda
  esperada acumulada aproximada = N * E[L_T] (strike reancorado a
  cada rolagem, saida a par no vencimento se solvente), comparada
  com E[L] do contrato unico de 2 anos. E a diferenca entre comprar
  cauda de crash rapido (curto, repetido, com opcao de sair) e cauda
  de sangria (longo, preso): o curto nao apaga a cauda, troca a
  cauda de nivel pela cauda de velocidade + risco de renovacao.
- Logit do nanocosmo (regua secundaria de 00:43, escala depende do
  coeficiente 6 inventado): premium p* que zera o fluxo agregado com
  termo -ra*E[L_T], desconto incremental contra a garantia hipotetica
  anualizado por T.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.323,60 as 04:11 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica.
"""
import json, math
from pathlib import Path
from statistics import NormalDist

from alfa_demand import premium_star, target_shares
from escrow_offer import DEMAND, NET_SPREAD, pi_star
from frontier_triangle import bs_put
from nanocosm import PERSONALITIES

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alfa_tenor_2026-12-14.json"
IVOL = 0.6589
N = NormalDist().cdf
TENORS = {"30d": 30 / 365, "90d": 90 / 365, "1ano": 1.0, "2anos": 2.0}


def tail_stats(d, T, measure):
    k = 1 - d
    s = IVOL * math.sqrt(T)
    if measure == "risk_neutral":
        e_l = bs_put(1.0, k, T, IVOL) / k
        drift = -IVOL ** 2 / 2
    else:
        e_put = (k * N(math.log(k) / s)
                 - math.exp(s ** 2 / 2) * N(math.log(k) / s - s))
        e_l = e_put / k
        drift = 0.0
    p_loss = N((math.log(k) - drift * T) / s)
    return e_l, p_loss


def certainty_equivalents(clients, d, T, measure):
    drift = -IVOL ** 2 / 2 if measure == "risk_neutral" else 0.0
    s = IVOL * math.sqrt(T)
    k = 1 - d
    pts = []
    n = 1401
    for i in range(n):
        z = -7 + 14 * i / (n - 1)
        w = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * 14 / (n - 1)
        p = math.exp(drift * T + s * z)
        pts.append((w, p, min(1.0, p / k)))
    wealth_kind = {}
    for c in clients:
        wealth_kind[c["kind"]] = wealth_kind.get(c["kind"], 0) + c["wealth"]
    tw = sum(wealth_kind.values())
    out, agg_disc, agg_vs_btc = {}, 0.0, 0.0
    for kind, (ra, *_rest) in PERSONALITIES.items():
        def ce(idx):
            if abs(ra - 1.0) < 1e-9:
                return math.exp(sum(pt[0] * math.log(max(pt[idx], 1e-12))
                                    for pt in pts))
            return (sum(pt[0] * pt[idx] ** (1 - ra)
                        for pt in pts)) ** (1 / (1 - ra))
        ce_niv, ce_btc = ce(2), ce(1)
        out[kind] = {"CE_NIV": round(ce_niv, 4),
                     "desconto_vs_garantia": round(1 - ce_niv, 4),
                     "desconto_anualizado_aa": round((1 - ce_niv) / T, 5),
                     "CE_BTC": round(ce_btc, 4),
                     "prefere_NIV_a_par_vs_BTC": ce_niv > ce_btc}
        share = wealth_kind.get(kind, 0) / tw
        agg_disc += share * (1 - ce_niv)
        agg_vs_btc += share * (ce_niv / ce_btc - 1)
    return {"por_tipo": out,
            "desconto_agregado": round(agg_disc, 4),
            "desconto_agregado_anualizado_aa": round(agg_disc / T, 5),
            "premio_CE_vs_BTC_agregado": round(agg_vs_btc, 4)}


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    clients = [c for c in fwd["clients"] if not c["bankrupt"]]
    tw = sum(c["wealth"] for c in clients)
    current = sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
                  for c in clients) / tw
    p_guar = premium_star(clients, 0.0, current)
    rows = []
    for d in (0.40, 0.50, 0.60):
        e0 = DEMAND / (1 - d)
        for tname, T in TENORS.items():
            lock = {}
            for m in (5, 10):
                pi = pi_star(m, tenor_m=max(1, round(T * 12)), target=e0)
                lock[f"M{m}"] = None if pi is None else round(
                    pi * e0 / DEMAND, 5)
            row = {"d": d, "tenor": tname, "T_anos": round(T, 4),
                   "lock_aa": lock}
            for measure in ("risk_neutral", "mediana_flat"):
                e_l, p_loss = tail_stats(d, T, measure)
                p_star = premium_star(clients, e_l, current)
                incr_aa = None if p_star is None else round(
                    (p_guar - p_star) / T, 5)
                n_rolls = 2.0 / T
                row[measure] = {
                    "E_L": round(e_l, 5), "P_perda": round(p_loss, 5),
                    "E_L_anualizado_aa": round(e_l / T, 5),
                    "rolagem_2anos_E_L_acumulado_aprox": round(
                        n_rolls * e_l, 5),
                    "rolagem_P_alguma_perda_aprox": round(
                        1 - (1 - p_loss) ** n_rolls, 5),
                    "premium_star": None if p_star is None else round(
                        p_star, 4),
                    "desconto_incremental_logit_aa": incr_aa,
                    "incremental_mais_trava_M10_aa": None if (
                        incr_aa is None or lock["M10"] is None) else round(
                        incr_aa + lock["M10"], 5),
                    "equivalente_certeza": certainty_equivalents(
                        clients, d, T, measure)}
            rows.append(row)
    # Renovacao na sangria declarada (-50% em 24 meses, rolagem mensal,
    # d=50%): o detentor sai a par a cada vencimento, mas o escrow em
    # quantidade de BTC tem de dobrar (E0 em valor constante, preco
    # metade) e o pool enderecavel em valor cai pela metade, logo
    # M_efetivo = M0 * p_t. pi de renovacao pela mesma curva declarada.
    renewal = []
    for month in (0, 6, 12, 18, 24):
        p_t = 0.5 ** (month / 24)
        entry = {"mes": month, "p_t": round(p_t, 4),
                 "escrow_qtd_btc_multiplo": round(1 / p_t, 3)}
        for m0 in (5, 10, 20):
            m_eff = m0 * p_t
            pi = pi_star(m_eff, tenor_m=1, target=DEMAND / 0.5)
            entry[f"M{m0}"] = {
                "M_efetivo": round(m_eff, 2),
                "pi_renovacao_aa": None if pi is None else round(pi, 5),
                "custo_sobre_demanda_aa": None if pi is None else round(
                    pi * 2.0, 5)}
        renewal.append(entry)
    res = {"renovacao_sangria_d50_rolagem_mensal": renewal,
           "rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "premium_forward_atual": round(fwd["premium"], 4),
           "alocacao_atual_NIV_sNIV": round(current, 4),
           "spread_liquido_aa": NET_SPREAD, "ivol": IVOL,
           "premium_star_garantia_total_hipotetica": round(p_guar, 4),
           "linhas": rows}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(f"atual NIV+sNIV={current:.1%} p*(garantia)={p_guar:.2%} "
          f"spread={NET_SPREAD:.2%}/ano")
    for r in rows:
        for measure in ("mediana_flat", "risk_neutral"):
            m = r[measure]
            ce = m["equivalente_certeza"]
            pref = [k for k, v in ce["por_tipo"].items()
                    if v["prefere_NIV_a_par_vs_BTC"]]
            print(f"d={r['d']:.2f} T={r['tenor']:5s} {measure:13s} "
                  f"E[L]={m['E_L']:.2%} P={m['P_perda']:.2%} "
                  f"E[L]/T={m['E_L_anualizado_aa']:.2%}/ano "
                  f"rola2a={m['rolagem_2anos_E_L_acumulado_aprox']:.2%} "
                  f"descCE={ce['desconto_agregado']:.2%} "
                  f"descCE/T={ce['desconto_agregado_anualizado_aa']:.2%}/ano "
                  f"incrLogit/T={m['desconto_incremental_logit_aa']} "
                  f"lockM5={r['lock_aa']['M5']} lockM10={r['lock_aa']['M10']} "
                  f"prefere_vs_BTC={','.join(pref)}")
    for e in renewal:
        print(f"renovacao mes={e['mes']:2d} p={e['p_t']:.3f} "
              f"qtdBTCx{e['escrow_qtd_btc_multiplo']:.2f} "
              + " ".join(f"M{m}:pi={e[f'M{m}']['pi_renovacao_aa']} "
                         f"custo={e[f'M{m}']['custo_sobre_demanda_aa']}"
                         for m in (5, 10, 20)))


if __name__ == "__main__":
    main()
