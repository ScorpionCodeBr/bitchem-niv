"""BitChem: precificar o alfa declarado pelo lado da demanda (00:43, 14/12).

Pergunta deixada em 00:13: a aresta viavel e quantidade (d) + alfa=1
alem de -d, sem promessa. Mas alfa nao e gratis: quem compra banda com
cauda descoberta cobra desconto. Quanto, por personalidade, e o
desconto cabe no spread que paga a trava?

Metodo declarado (hipotese, nao fato; nenhuma moeda inventada tem
compradores hoje):
- Clientes: snapshot vivo do nanocosmo forward apos a rodada 38
  (300 clientes, caixas individuais como vividos desde a genese).
- Contrato NIV(d): dentro da banda paga 1; alem de queda d em T=2 anos,
  detentor perde L(p_T)=max(0, 1 - p_T/(1-d)) (alfa=1 na cauda).
- Distribuicao de p_T: lognormal com vol = IVOL real de 23:13
  (65,89%/ano). Duas medidas declaradas que bracketam o preco da cauda:
  (a) risk-neutral (drift log = -vol^2/2): E[L] = preco da put de 00:13,
      o que o mercado cobraria para tirar a cauda do detentor;
  (b) mediana-flat fisica (drift log = 0, mediana de p_T = 1):
      expectativa subjetiva de quem nao embute premio de risco de vol.
- Utilidade: a mesma do nanocosm_forward (softmax, sem ruido nesta
  rodada para a curva de demanda ficar limpa), com um termo novo
  declarado: u_NIV e u_sNIV perdem ra * E[L] (aversao a risco da
  personalidade x perda esperada da cauda no horizonte). Premium p
  entra como no forward: u_NIV -= 6p.
- Premium emergente p*(d): o p que zera o fluxo agregado, i.e. faz a
  alocacao-alvo agregada em NIV+sNIV igualar a alocacao atual vivida
  (74,6% da riqueza). Abaixo dele entra dinheiro, acima sai.
- Comparacao: desconto |p*| amortizado em 2 anos (|p*|/2 ao ano, aprox.
  declarada) contra custo de trava lock(d) de 00:13 por escala M e
  contra o spread liquido real de 1,19%/ano. Se o desconto anualizado
  passa do spread, o alfa "gratis" da fronteira era custo escondido
  no preco de emissao.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.452,47 as 03:41 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica.
"""
import json, math
from pathlib import Path
from statistics import NormalDist

from escrow_offer import DEMAND, NET_SPREAD, pi_star
from frontier_triangle import bs_put
from nanocosm import PERSONALITIES, ASSETS

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alfa_demand_2026-12-14.json"
T, IVOL = 2.0, 0.6589
N = NormalDist().cdf


def tail_stats(d, measure):
    """E[L], P(L>0), perda no percentil 5 de p_T, para L=max(0,1-p/(1-d))."""
    k = 1 - d  # strike em p_T
    if measure == "risk_neutral":
        # E[L] = put(S=1,K=k)/k? Nao: L = max(0,1-p/k) = max(0,k-p)/k
        e_l = bs_put(1.0, k, T, IVOL) / k
        drift = -IVOL ** 2 / 2
    else:  # mediana-flat: ln p_T ~ N(0, s^2); E[max(0,k-p)] fechada:
        # k*N(ln k/s) - exp(s^2/2)*N(ln k/s - s)
        s = IVOL * math.sqrt(T)
        e_put = (k * N(math.log(k) / s)
                 - math.exp(s ** 2 / 2) * N(math.log(k) / s - s))
        e_l = e_put / k
        drift = 0.0
    s = IVOL * math.sqrt(T)
    p_loss = N((math.log(k) - drift * T) / s)
    p5 = math.exp(drift * T - 1.6449 * s)
    loss_p5 = max(0.0, 1 - p5 / k)
    return {"E_L": round(e_l, 4), "P_perda": round(p_loss, 4),
            "perda_p5": round(loss_p5, 4)}


def target_shares(clients, e_l, premium):
    """Alocacao-alvo (softmax do forward, sem ruido) agregada e por tipo."""
    perceived_vol = {"BTC": 0.49, "NIV": 0.17, "VOL": 1.05,
                     "sNIV": 0.16, "bNIV": 0.25}
    exp_ret = {"BTC": 0.10, "NIV": 0.0, "VOL": 0.05, "sNIV": 0.027,
               "bNIV": 0.01}
    agg = {a: 0.0 for a in ASSETS}
    by_kind = {}
    for c in clients:
        ra, sp, yh, mo, lq = PERSONALITIES[c["kind"]]
        util = {}
        for a in ASSETS:
            u = (yh * exp_ret[a] * 4 - ra * perceived_vol[a] ** 2 * 2
                 + sp * (0.5 - perceived_vol[a])
                 - lq * (0.3 if a in ("sNIV", "bNIV") else 0))
            if a in ("NIV", "sNIV"):
                u -= ra * e_l  # cauda descoberta cobra da utilidade
            if a == "NIV":
                u -= premium * 6
            # sem o termo-limiar do bNIV do forward (u -= 1 se premium >
            # -1%): e artefato da dinamica de crise e cria descontinuidade
            # na curva de demanda estatica; declarado aqui.
            util[a] = u
        mx = max(util.values())
        exps = {a: math.exp((util[a] - mx) * 2.2) for a in ASSETS}
        tot = sum(exps.values())
        bk = by_kind.setdefault(c["kind"], {"wealth": 0.0,
                                            **{a: 0.0 for a in ASSETS}})
        bk["wealth"] += c["wealth"]
        for a in ASSETS:
            w = exps[a] / tot
            agg[a] += c["wealth"] * w
            bk[a] += c["wealth"] * w
    tw = sum(c["wealth"] for c in clients)
    agg = {a: agg[a] / tw for a in ASSETS}
    by_kind = {k: {a: round(v[a] / v["wealth"], 4) for a in ASSETS}
               for k, v in by_kind.items()}
    return agg, by_kind


def premium_star(clients, e_l, current_share):
    lo, hi = -0.40, 0.40
    f = lambda p: (lambda ag: ag["NIV"] + ag["sNIV"])(
        target_shares(clients, e_l, p)[0]) - current_share
    if f(lo) < 0:
        return None  # nem a -40% a demanda volta ao nivel atual
    if f(hi) > 0:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def certainty_equivalents(clients, d, measure):
    """Preco maximo por personalidade sem coeficiente livre: CE CRRA
    (aversao ra da personalidade) do payoff NIV(d)=min(1,p_T/(1-d)) em
    2 anos, contra garantia total (payoff 1, CE=1) e contra BTC puro
    (payoff p_T). Integracao numerica sobre z normal padrao.
    Mediana-flat = expectativa subjetiva declarada; risk-neutral
    embute premio de risco de vol E aversao (teto, dupla contagem
    declarada)."""
    drift = -IVOL ** 2 / 2 if measure == "risk_neutral" else 0.0
    s = IVOL * math.sqrt(T)
    k = 1 - d
    # grade de z com pesos normais (trapezio, -7..7)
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
                     "CE_BTC": round(ce_btc, 4),
                     "prefere_NIV_a_par_vs_BTC": ce_niv > ce_btc}
        share = wealth_kind.get(kind, 0) / tw
        agg_disc += share * (1 - ce_niv)
        agg_vs_btc += share * (ce_niv / ce_btc - 1)
    return {"por_tipo": out,
            "desconto_agregado_ponderado_riqueza": round(agg_disc, 4),
            "desconto_agregado_anualizado_aa": round(agg_disc / T, 5),
            "premio_CE_vs_BTC_agregado": round(agg_vs_btc, 4)}


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    clients = [c for c in fwd["clients"] if not c["bankrupt"]]
    tw = sum(c["wealth"] for c in clients)
    current = sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
                  for c in clients) / tw
    rows = []
    for d in (0.30, 0.40, 0.50, 0.60, 0.80):
        e0 = DEMAND / (1 - d)
        lock = {}
        for m in (5, 10, 20):
            pi = pi_star(m, target=e0)
            lock[f"M{m}"] = None if pi is None else round(pi * e0 / DEMAND, 5)
        row = {"d": d, "lock_aa": lock}
        for measure in ("risk_neutral", "mediana_flat"):
            ts = tail_stats(d, measure)
            p_star = premium_star(clients, ts["E_L"], current)
            agg0, by0 = target_shares(clients, ts["E_L"], 0.0)
            row[measure] = {
                **ts,
                "premium_star": None if p_star is None else round(p_star, 4),
                "desconto_anualizado_aa": None if p_star is None
                else round(-p_star / T, 5),
                "alvo_NIV_sNIV_a_premium_zero": round(
                    agg0["NIV"] + agg0["sNIV"], 4),
                "alvo_por_tipo_a_premium_zero": {
                    k: round(v["NIV"] + v["sNIV"], 4)
                    for k, v in by0.items()}}
            if p_star is not None:
                _, by_star = target_shares(clients, ts["E_L"], p_star)
                row[measure]["alvo_por_tipo_no_premium_star"] = {
                    k: round(v["NIV"] + v["sNIV"], 4)
                    for k, v in by_star.items()}
            row[measure]["equivalente_certeza"] = certainty_equivalents(
                clients, d, measure)
        rows.append(row)
    # controle: d -> garantia total hipotetica (E[L]=0), premium que o
    # mesmo modelo daria sem cauda nenhuma
    p_guar = premium_star(clients, 0.0, current)
    res = {"rodada_forward": fwd["rounds"], "btc_usd_termometro":
           fwd["last_btc_usd"], "premium_forward_atual":
           round(fwd["premium"], 4),
           "alocacao_atual_NIV_sNIV": round(current, 4),
           "spread_liquido_aa": NET_SPREAD, "T_anos": T, "ivol": IVOL,
           "premium_star_garantia_total_hipotetica":
           None if p_guar is None else round(p_guar, 4),
           "linhas": rows}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(f"atual NIV+sNIV={current:.1%} premium_forward={fwd['premium']:.2%} "
          f"p*(garantia total)={p_guar:.2%}")
    for r in rows:
        for measure in ("risk_neutral", "mediana_flat"):
            m = r[measure]
            print(f"d={r['d']:.2f} {measure:13s} E[L]={m['E_L']:.1%} "
                  f"P(perda)={m['P_perda']:.1%} p5={m['perda_p5']:.1%} "
                  f"p*={m['premium_star']:.2%} desc_aa="
                  f"{m['desconto_anualizado_aa']:.2%} alvo@p0="
                  f"{m['alvo_NIV_sNIV_a_premium_zero']:.1%} "
                  f"lockM5={r['lock_aa']['M5']} lockM10={r['lock_aa']['M10']}")


if __name__ == "__main__":
    main()
