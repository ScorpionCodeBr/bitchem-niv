"""BitChem: acoplar saida e renovacao na sangria (01:43, 14/12).

Pergunta deixada em 01:13: a NIV curta (30d, d=50%) troca cauda de
nivel por risco de renovacao. Na sangria declarada (-50% em 24 meses)
com demanda constante, o custo de renovar o escrow a M=5 sobe de
0,71%/ano para 3,10%/ano e estoura o spread liquido real de
1,19%/ano. Mas demanda nao e constante: no vencimento mensal o
detentor sai a par. Se o emissor repassa o excesso via taxa, quem
fica? O sistema encolhe graciosamente (saida -> escrow necessario
menor -> renovacao mais barata) ou espirala (saida -> M efetivo
menor -> renovacao mais cara -> mais saida)?

Correcao de sinal declarada: na sangria, a saida MELHORA o M efetivo,
nao piora. Pool enderecavel em valor = M0 x demanda_inicial x p_t
(o pool e BTC, vale menos); escrow necessario em valor = 2 x D_t
(d=50%). Logo a razao pool/escrow = M0*p_t/(2*D_t): se D cai junto
com p, a razao fica constante. Espiral so existe se a taxa de saida
destruir algo alem da demanda (confianca, liquidez secundaria,
composicao adversa de quem fica) -- nao neste modelo-base; testamos
tambem uma variante com penalidade de confianca declarada.

Metodo (hipotese declarada, nao fato; nenhuma moeda inventada tem
compradores hoje):
- Sangria: p_t = 0,5^(t/24), t em meses 0..24; sensibilidades
  -50% em 6 meses e -75% em 24 meses.
- pi de renovacao: mesma curva de oferta declarada de 19:43
  (escrow_offer.pi_star, tenor 1 mes), alvo = 2*D_t, pool_mult =
  M0*p_t. Custo sobre a demanda = 2*pi. pi negativo da logistica e
  artefato ja declarado: aqui pi e truncado em 0 (ninguem e pago
  para travar neste desenho); o valor bruto fica no JSON.
- Taxa ao detentor f = max(0, 2*pi - spread_liquido 1,19%/ano):
  o spread paga primeiro, o excesso e repassado. f e derivado, nao
  escolhido.
- Beneficio de ficar por personalidade: premio CE da NIV curta
  (30d, d=50%, mediana-flat, IVOL real 65,89%) contra BTC puro,
  anualizado (mesma regua de 01:13, sem coeficiente livre). E o
  teto de taxa que cada tipo pagaria antes de preferir BTC puro.
- Retencao mensal: r_k(f) = logistica((b_k-f)/tau) /
  logistica(b_k/tau), tau declarado em {0,3; 1; 3} p.p./ano
  (sensibilidade, nao preco). Sem taxa, ninguem sai por este canal.
  Composicao inicial = participacao de cada tipo no NIV+sNIV vivido
  do nanocosmo forward (rodada 40).
- Dinamica sequencial com histerese: taxa anunciada sobre D_inicio,
  saida no vencimento, quem saiu nao volta automaticamente.
  Diagnostico estatico (M=5): raizes de D = D_inicio*R(f(D)) com
  reentrada livre, por varredura; mais de uma raiz = multiplicidade.
  (Iteracao simples desse mapa oscila: a saida derruba a taxa, a
  reentrada a levanta -- registrado, nao escondido.)
- Se nem pi=20%/ano fecha o escrow (pi_star=None), a demanda e
  racionada ao maximo financiavel: D_max = oferta(20%)/2.
- Variante confianca: beneficio b_k cai 2 p.p./ano por cada 10% de
  queda acumulada da demanda (declarado), para testar se um canal
  de contaminacao cria espiral de verdade.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.235,69 as 04:41 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica.
"""
import json, math
from pathlib import Path

from escrow_offer import DEMAND, NET_SPREAD, supply as _supply

_cache={}
def pi_star(pool_mult, tenor_m=1, target=None):
    key=(round(pool_mult,6),round(target,3))
    if key in _cache: return _cache[key]
    if _supply(0.20, pool_mult, tenor_m)[0] < target:
        _cache[key]=None; return None
    lo,hi=-0.01,0.20
    for _ in range(45):
        mid=(lo+hi)/2
        if _supply(mid, pool_mult, tenor_m)[0] < target: lo=mid
        else: hi=mid
    _cache[key]=(lo+hi)/2; return _cache[key]

def supply(pi, pool_mult, tenor_m=1):
    return _supply(pi, pool_mult, tenor_m)
from nanocosm import PERSONALITIES

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "renewal_exit_2026-12-14.json"
IVOL, D_TAIL, T = 0.6589, 0.50, 30 / 365


def ce_benefit_aa():
    """Premio CE anualizado da NIV 30d d=50% vs BTC puro, por tipo."""
    s = IVOL * math.sqrt(T)
    k = 1 - D_TAIL
    pts = []
    n = 1401
    for i in range(n):
        z = -7 + 14 * i / (n - 1)
        w = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) * 14 / (n - 1)
        p = math.exp(s * z)  # mediana-flat: drift log 0
        pts.append((w, p, min(1.0, p / k)))
    out = {}
    for kind, (ra, *_r) in PERSONALITIES.items():
        def ce(idx):
            if abs(ra - 1.0) < 1e-9:
                return math.exp(sum(pt[0] * math.log(max(pt[idx], 1e-12))
                                    for pt in pts))
            return (sum(pt[0] * pt[idx] ** (1 - ra) for pt in pts)) ** (1 / (1 - ra))
        out[kind] = (ce(2) / ce(1) - 1) / T
    return out


def fee_and_pi(m0, p_t, demand_rel):
    """Taxa repassada e pi de renovacao dados M0, preco relativo e D."""
    pool_mult = m0 * p_t
    target = 2.0 * demand_rel * DEMAND
    pi_raw = pi_star(pool_mult, tenor_m=1, target=target)
    if pi_raw is None:
        max_supply, _ = supply(0.20, pool_mult, tenor_m=1)
        return None, None, max_supply / (2.0 * DEMAND)
    pi = max(pi_raw, 0.0)
    return max(0.0, 2 * pi - NET_SPREAD), pi_raw, None


def retention(fee, benefits, weights, tau, confidence_penalty=0.0):
    tot = 0.0
    for kind, w in weights.items():
        b = benefits[kind] - confidence_penalty
        r = (1 / (1 + math.exp(-(b - fee) / tau))) / \
            (1 / (1 + math.exp(-b / tau)))
        tot += w * min(r, 1.0)
    return tot


def retention_kind(fee, benefit, tau, penalty=0.0):
    b = benefit - penalty
    r = (1 / (1 + math.exp(-(b - fee) / tau))) / \
        (1 / (1 + math.exp(-b / tau)))
    return min(r, 1.0)


def run(m0, tau, benefits, weights, drop=0.5, months=24, confidence=0.0):
    # demanda por tipo: quem sai, sai uma vez; a composicao evolui
    # (selecao favoravel/adversa fica visivel, nao e reaplicada)
    demand_k = dict(weights)
    rows = []
    for t in range(months + 1):
        p_t = (1 - drop) ** (t / months)
        demand = sum(demand_k.values())
        fee, pi_raw, d_max = fee_and_pi(m0, p_t, demand)
        rationed = False
        if fee is None:
            scale = 0.999 * d_max / demand
            demand_k = {k: v * scale for k, v in demand_k.items()}
            demand = sum(demand_k.values())
            fee, pi_raw, _ = fee_and_pi(m0, p_t, demand)
            rationed = True
        # dinamica sequencial: taxa anunciada sobre D_inicio, saida no
        # vencimento, quem saiu nao volta automaticamente (histerese).
        # Diagnostico estatico separado: raizes de D = D_inicio*R(f(D))
        # com reentrada livre, por varredura (iteracao simples oscila
        # quando a saida derruba a taxa a zero e todos querem voltar).
        pen = confidence * max(0.0, 1 - demand) / 0.10 * 0.02 \
            if confidence else 0.0
        nxt = {k: demand_k[k] * retention_kind(fee, benefits[k], tau, pen)
               for k in demand_k}
        d_hi = sum(nxt.values())
        roots = []
        if m0 == 5:
            prev = None
            for i in range(101):
                d = demand * (0.01 + 0.99 * i / 100)
                f, _, dm = fee_and_pi(m0, p_t, d)
                if f is None:
                    val = min(d, dm) - d
                else:
                    pen_d = confidence * max(0.0, 1 - d) / 0.10 * 0.02 \
                        if confidence else 0.0
                    val = sum(demand_k[k] * retention_kind(
                        f, benefits[k], tau, pen_d)
                        for k in demand_k) - d
                if prev is not None and prev[1] == 0:
                    roots.append(round(prev[0], 4))
                elif prev is not None and prev[1] * val < 0:
                    roots.append(round((prev[0] + d) / 2, 4))
                prev = (d, val)
        d_lo = roots[0] if roots else d_hi
        v_hi = nxt
        rows.append({
            "mes": t, "p_t": round(p_t, 4),
            "demanda_inicio": round(demand, 4),
            "composicao_inicio": {k: round(v / demand, 4)
                                  for k, v in demand_k.items()},
            "pi_bruto_aa": None if pi_raw is None else round(pi_raw, 5),
            "custo_renovacao_aa": None if pi_raw is None else round(
                2 * max(pi_raw, 0.0), 5),
            "taxa_detentor_aa": round(fee, 5),
            "retencao_mes": round(d_hi / demand, 4) if demand else 0.0,
            "demanda_proximo_mes": round(d_hi, 4),
            "raizes_estaticas_reentrada": roots,
            "equilibrio_baixo": round(d_lo, 4),
            "multiplicidade": len(roots) > 1,
            "racionado": rationed,
            "escrow_qtd_btc_rel": round(demand / p_t, 3),
            "razao_pool_escrow": round(m0 * p_t / (2 * demand), 3),
        })
        demand_k = v_hi  # caminho vivido sequencial
        if sum(demand_k.values()) < 1e-6:
            break
    return rows


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    clients = [c for c in fwd["clients"] if not c["bankrupt"]]
    holdings = {}
    for c in clients:
        holdings[c["kind"]] = holdings.get(c["kind"], 0.0) + \
            c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
    tot = sum(holdings.values())
    weights = {k: v / tot for k, v in holdings.items()}
    benefits = ce_benefit_aa()

    scenarios = {}
    for m0 in (5, 10, 20):
        for tau in (0.003, 0.01, 0.03):
            scenarios[f"M{m0}_tau{tau}"] = run(m0, tau, benefits, weights)
    scenarios["M5_tau0.01_rapida_-50em6m"] = run(
        5, 0.01, benefits, weights, drop=0.5, months=6)
    scenarios["M5_tau0.01_-75em24m"] = run(
        5, 0.01, benefits, weights, drop=0.75, months=24)
    scenarios["M10_tau0.01_-75em24m"] = run(
        10, 0.01, benefits, weights, drop=0.75, months=24)
    scenarios["M5_tau0.01_confianca"] = run(
        5, 0.01, benefits, weights, confidence=1.0)
    scenarios["M10_tau0.01_confianca"] = run(
        10, 0.01, benefits, weights, confidence=1.0)
    # controle rigido: demanda constante (reproduz 01:13, pi truncado)
    rigid = []
    for t in (0, 6, 12, 18, 24):
        p_t = 0.5 ** (t / 24)
        fee, pi_raw, _ = fee_and_pi(5, p_t, 1.0)
        rigid.append({"mes": t, "p_t": round(p_t, 4),
                      "custo_renovacao_aa": round(2 * max(pi_raw, 0.0), 5),
                      "taxa_detentor_aa": round(fee, 5)})

    res = {"rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "spread_liquido_aa": NET_SPREAD, "ivol": IVOL,
           "beneficio_CE_aa_por_tipo": {k: round(v, 5)
                                        for k, v in benefits.items()},
           "composicao_demanda_inicial": {k: round(v, 4)
                                          for k, v in weights.items()},
           "controle_demanda_rigida_M5": rigid,
           "cenarios": scenarios}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print("beneficio CE aa:", {k: f"{v:.2%}" for k, v in benefits.items()})
    print("composicao:", {k: f"{v:.1%}" for k, v in weights.items()})
    print("rigido M5:", rigid)
    for name, rows in scenarios.items():
        last = rows[-1]
        mult = [r["mes"] for r in rows if r["multiplicidade"]]
        rac = [r["mes"] for r in rows if r["racionado"]]
        print(f"{name}: D_final={last['demanda_inicio']:.3f} "
              f"taxa_final={last['taxa_detentor_aa']:.2%}/ano "
              f"custo_final={last['custo_renovacao_aa']} "
              f"escrowBTCrel={last['escrow_qtd_btc_rel']} "
              f"mult_meses={mult} racionado={rac}")
        for r in rows:
            if r["mes"] in (0, 6, 12, 18, 24) or r["mes"] == len(rows) - 1:
                print(f"  mes={r['mes']:2d} p={r['p_t']:.3f} D={r['demanda_inicio']:.3f} custo={r['custo_renovacao_aa']} taxa={r['taxa_detentor_aa']:.2%} ret={r['retencao_mes']:.3f} Dprox={r['demanda_proximo_mes']:.3f} raizes={r['raizes_estaticas_reentrada']} comp={r['composicao_inicio']}")


if __name__ == "__main__":
    main()
