"""BitChem: a alternativa do nucleo vira stablecoin fiat rendendo (02:43, 14/12).

Pergunta deixada em 02:13: o nucleo de demanda (~0,74) sobreviveu a
taxa de 1,31-3,69%/ano porque o beneficio CE dele era medido contra
BTC puro (10,9-44,2%/ano). E se a alternativa real do nucleo for
stablecoin fiat rendendo ~3,3%/ano (regua real conferida nesta
rodada: USDC em protocolo de lending de referência rede de contratos de referência 3,21-3,35%/ano em 13-14/12)?

Achado de metodo antes do teste: a retencao das rodadas de 01:43 e
02:13 era NORMALIZADA (retention_kind divide por logistica(b/tau)),
ou seja, com taxa zero ninguem saia por construcao, qualquer que
fosse o beneficio. Aquilo media sobrevivencia CONDICIONAL a adocao
inicial, nao adocao. Aqui a participacao e absoluta:
participacao_k = logistica((b_k + lambda + rendimento_detentor
- taxa)/tau), sobre a demanda potencial (pesos do forward somam 1),
com reentrada livre a cada vencimento mensal e equilibrio estatico
mensal D = soma_k w_k * participacao_k(taxa(D)) resolvido por
varredura/bissecao (taxa cresce com D, logo raiz unica quando existe).

Beneficio contra fiat: CE da NIV curta (30d, d=50%, IVOL real
65,89% de 23:13, mediana-flat, mesma grade de 01:13) contra certo
(1+3,3%)^T. Como a cauda de 30d a d=50% e desprezivel, CE_niv ~
0,99999 para TODOS os tipos: a diferenciacao por aversao a risco
some e o beneficio vira -3,25%/ano uniforme (o rendimento fiat
perdido). Ou seja: contra fiat rendendo, a NIV curta nao vende
seguro (o fiat ja e estavel); vende so o que o fiat nao tem.
lambda = premio de soberania/acesso/confianca declarado (hipotese
varrida, nao preco nem fato): quanto o detentor pagaria, em
%/ano, por nao depender de emissor fiat, nao ser congelavel, ou
ter acesso onde o fiat nao chega. lambda em {0;2;4;5;7;10}%/ano.
Rendimento ao detentor (variante sNIV): max(0, spread_liquido
1,19%/ano - custo de renovacao 2*pi); quando ha taxa, rendimento
e zero (o spread ja pagou o escrow; contar os dois seria dupla
contagem). Variante sem rendimento tambem rodada.

Oferta: mesma de 02:13 (correlated_supply.fee_pi): controle,
combinado leve (a=0,4, b=2 p.p.) e combinado forte (a=0,8,
b=4 p.p., c=0,4). M em {5;10;20}, sangrias -50% e -75% em 24
meses. Diagnosticos: D inicial (mes 0) e final (mes 24), taxa
final, e lambda minimo (bissecao) para D_final >= 0,50 e >= 0,74
(o nucleo de 02:13), a M=10.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.302,75 as 05:41 UTC de 14/12, exchange de referência BTC/USDT via
feed de mercado; fiat so termometro), nao evidencia historica. Nenhuma
moeda inventada tem compradores hoje; demanda, oferta e lambda
sao hipoteses declaradas.
"""
import json
import math
from pathlib import Path

from correlated_supply import fee_pi
from escrow_offer import NET_SPREAD
from nanocosm import PERSONALITIES
from renewal_exit import IVOL

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "fiat_alternative_2026-12-14.json")
TAU = 0.01
FIAT_YIELD = 0.033
T = 30 / 365


def ce_niv():
    s = IVOL * math.sqrt(T)
    pts = []
    n = 1401
    for i in range(n):
        z = -7 + 14 * i / (n - 1)
        w = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * 14 / (n - 1)
        p = math.exp(s * z)
        pts.append((w, min(1.0, p / 0.5)))
    out = {}
    for kind, (ra, *_r) in PERSONALITIES.items():
        if abs(ra - 1.0) < 1e-9:
            ce = math.exp(sum(w * math.log(max(v, 1e-12)) for w, v in pts))
        else:
            ce = (sum(w * v ** (1 - ra) for w, v in pts)) ** (1 / (1 - ra))
        out[kind] = ce
    return out


def benefit_vs_fiat():
    return {k: (ce / (1 + FIAT_YIELD) ** T - 1) / T
            for k, ce in ce_niv().items()}


_fee_cache = {}


def fee_pi_cached(m0, p_t, demand, a, b, c):
    # taxa so depende de (M, p_t, D, intensidade), nao de lambda:
    # cache com D arredondado acelera equilibrio e bissecao de lambda
    key = (m0, round(p_t, 6), round(demand, 4), a, b, c)
    if key not in _fee_cache:
        _fee_cache[key] = fee_pi(m0, p_t, demand, a, b, c)
    return _fee_cache[key]


def participation(benefits, weights, lam, fee, holder_yield):
    return sum(w * 1 / (1 + math.exp(
        -(benefits[k] + lam + holder_yield - fee) / TAU))
        for k, w in weights.items())


def equilibrium(m0, p_t, benefits, weights, lam, a, b, c, with_yield):
    """D* mensal: participacao absoluta contra taxa(D)."""
    def gap(d):
        fee, pi, d_max, _pool, _segs = fee_pi_cached(m0, p_t, max(d, 1e-9),
                                              a, b, c)
        if fee is None:
            return None, None, d_max
        hy = max(0.0, NET_SPREAD - 2 * max(pi, 0.0)) if with_yield else 0.0
        return (participation(benefits, weights, lam, fee, hy) - d,
                fee, hy)
    lo, hi = 0.0, 1.0
    g_lo, _, _ = gap(lo)
    g_hi, fee_hi, _ = gap(hi)
    if g_hi is None:  # nem a demanda potencial fecha o escrow
        # teto fisico: D nao passa do financiavel
        fee, pi, d_max, _p, _s = fee_pi_cached(m0, p_t, 1.0, a, b, c)
        hi = min(1.0, 0.999 * d_max)
        g_hi, fee_hi, _ = gap(hi)
        if g_hi is not None and g_hi > 0:
            return hi, fee_hi, True
    for _ in range(60):
        mid = (lo + hi) / 2
        g, fee, _hy = gap(mid)
        if g is None:
            hi = mid
            continue
        if g > 0:
            lo = mid
        else:
            hi = mid
    d = (lo + hi) / 2
    _g, fee, _hy = gap(d)
    return d, fee, False


def run(m0, benefits, weights, lam, a=0.0, b=0.0, c=0.0,
        drop=0.5, months=24, with_yield=True):
    rows = []
    for t in range(months + 1):
        p_t = (1 - drop) ** (t / months)
        d, fee, capped = equilibrium(m0, p_t, benefits, weights,
                                     lam, a, b, c, with_yield)
        rows.append({"mes": t, "p_t": round(p_t, 4),
                     "demanda": round(d, 4),
                     "taxa_detentor_aa": round(fee, 5),
                     "teto_fisico": capped})
    return {"linhas": rows, "demanda_inicial": rows[0]["demanda"],
            "demanda_final": rows[-1]["demanda"],
            "taxa_final_aa": rows[-1]["taxa_detentor_aa"]}


def min_lambda(benefits, weights, a, b, c, drop, target,
               with_yield=True):
    def ok(lam):
        return run(10, benefits, weights, lam, a, b, c,
                   drop, with_yield=with_yield)["demanda_final"] >= target
    if not ok(0.30):
        return None
    lo, hi = -0.05, 0.30
    for _ in range(30):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return round(hi, 4)


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    clients = [cl for cl in fwd["clients"] if not cl["bankrupt"]]
    holdings = {}
    for cl in clients:
        holdings[cl["kind"]] = holdings.get(cl["kind"], 0.0) + \
            cl["wealth"] * (cl["w"]["NIV"] + cl["w"]["sNIV"])
    tot = sum(holdings.values())
    weights = {k: v / tot for k, v in holdings.items()}
    benefits = benefit_vs_fiat()
    ces = ce_niv()

    intensities = {
        "controle": dict(a=0.0, b=0.0, c=0.0),
        "combinado_leve": dict(a=0.4, b=0.02, c=0.0),
        "combinado_forte": dict(a=0.8, b=0.04, c=0.4),
    }
    scenarios = {}
    for name, kw in intensities.items():
        for drop in (0.5, 0.75):
            for m0 in (5, 10, 20):
                for lam in (0.0, 0.02, 0.04, 0.05, 0.07, 0.10):
                    key = f"{name}_-{int(drop*100)}_M{m0}_lam{lam:.0%}"
                    scenarios[key] = run(m0, benefits, weights, lam,
                                         drop=drop, **kw)
    # variante sem rendimento ao detentor, so o caso central
    scenarios["combinado_leve_-50_M10_lam5%_sem_rendimento"] = run(
        10, benefits, weights, 0.05, drop=0.5, with_yield=False,
        **intensities["combinado_leve"])
    scenarios["combinado_forte_-50_M10_lam5%_sem_rendimento"] = run(
        10, benefits, weights, 0.05, drop=0.5, with_yield=False,
        **intensities["combinado_forte"])

    thresholds = {}
    for name, kw in intensities.items():
        for drop in (0.5, 0.75):
            thresholds[f"{name}_-{int(drop*100)}_M10"] = {
                "lambda_min_D_final_050": min_lambda(
                    benefits, weights, drop=drop, target=0.50, **kw),
                "lambda_min_D_final_074": min_lambda(
                    benefits, weights, drop=drop, target=0.74, **kw)}

    res = {"rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "rendimento_fiat_aa": FIAT_YIELD, "tau": TAU,
           "spread_liquido_aa": NET_SPREAD,
           "ce_niv_30d_por_tipo": {k: round(v, 6)
                                   for k, v in ces.items()},
           "beneficio_vs_fiat_aa_por_tipo": {
               k: round(v, 5) for k, v in benefits.items()},
           "composicao_demanda_potencial": {
               k: round(v, 4) for k, v in weights.items()},
           "intensidades": intensities,
           "limiares_lambda": thresholds,
           "cenarios": scenarios}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print("CE NIV:", {k: round(v, 6) for k, v in ces.items()})
    print("beneficio vs fiat:", {k: f"{v:.2%}" for k, v in benefits.items()})
    for name, r in scenarios.items():
        print(f"{name}: D0={r['demanda_inicial']:.3f} "
              f"D24={r['demanda_final']:.3f} "
              f"taxa24={r['taxa_final_aa']:.2%}/ano")
    print("limiares lambda:", json.dumps(thresholds, indent=1))


if __name__ == "__main__":
    main()
