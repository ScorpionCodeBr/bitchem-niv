"""BitChem: oferta correlacionada na sangria (02:13, 14/12).

Pergunta deixada em 01:43: a saida do detentor estabiliza a renovacao
(feedback negativo), mas e a OFERTA? Na sangria, quem trava o escrow
tambem empobrece e pode querer liquidez de volta justamente quando o
escrow em quantidade de BTC precisa dobrar. E o padrao da VOL: quem
absorve o choque precisa querer absorver no choque. A que escala M o
racionamento aparece ja na sangria de -50% se a oferta encolher junto?

Base identica a 01:43 (NIV curta 30d, d=50%, rolagem mensal, taxa ao
detentor = excesso do custo 2*pi sobre o spread liquido real de
1,19%/ano, beneficio CE por tipo, retencao tau=1 p.p., composicao do
forward vivido). So muda a curva de oferta declarada de 19:43, agora
funcao do estresse s = 1 - p_t (hipoteses declaradas, nao fatos):
- migracao de segmento: fatia ociosa 60% -> 60% - a*s; o que sai vai
  para o fundo de rendimento (reserva 3,3%/ano, regua fiat real).
  a em {0; 0,4; 0,8}: a -50%, ocioso = 60%/40%/20% do pool.
- reserva do ocioso sobe: 0,2%/ano + b*s, b em {0; 2; 4} p.p.;
  cauteloso sobe metade. a -50% e b=4: ocioso cobra 2,2%/ano.
- canal pool: pool_mult = M*p_t*(1 - c*s), c em {0; 0,4}: alem de
  valer menos, parte do BTC enderecavel sai do alcance (venda,
  margem, liquidez). Separado dos outros canais de proposito.
Cenarios: M em {5;10;20}, sangria -50% e -75% em 24 meses.
Diagnosticos: demanda final, taxa final, mes do racionamento (nem
pi=20%/ano fecha), e M minimo (bissecao) para nao racionar no mes 24
e para taxa final <= 1%/ano, em cada intensidade de correlacao.

Marco zero: cenario declarado ancorado no BTC real de hoje
(US$ 47.310,03 as 05:11 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica. Nenhuma moeda
inventada tem compradores hoje; demanda e oferta sao hipoteses.
"""
import json
from pathlib import Path

from escrow_offer import DEMAND, NET_SPREAD, supply as _supply
from renewal_exit import ce_benefit_aa, retention_kind

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "correlated_supply_2026-12-14.json"
TAU = 0.01


def segments_at(s, a, b):
    idle = max(0.05, 0.60 - a * s)
    fund = 1.0 - 0.25 - idle
    return [("ocioso", idle, 0.002 + b * s),
            ("cauteloso", 0.25, 0.010 + 0.5 * b * s),
            ("fundo_rendimento", fund, 0.033)]


def pi_star(pool_mult, target, segments):
    if _supply(0.20, pool_mult, 1, segments)[0] < target:
        return None
    lo, hi = -0.01, 0.20
    for _ in range(45):
        mid = (lo + hi) / 2
        if _supply(mid, pool_mult, 1, segments)[0] < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def fee_pi(m0, p_t, demand, a, b, c):
    s = 1 - p_t
    pool = m0 * p_t * (1 - c * s)
    segs = segments_at(s, a, b)
    pi = pi_star(pool, 2.0 * demand * DEMAND, segs)
    if pi is None:
        max_supply, _ = _supply(0.20, pool, 1, segs)
        return None, None, max_supply / (2.0 * DEMAND), pool, segs
    return max(0.0, 2 * max(pi, 0.0) - NET_SPREAD), pi, None, pool, segs


def run(m0, benefits, weights, a=0.0, b=0.0, c=0.0, drop=0.5, months=24):
    demand_k = dict(weights)
    rows, first_rationed = [], None
    for t in range(months + 1):
        p_t = (1 - drop) ** (t / months)
        demand = sum(demand_k.values())
        fee, pi, d_max, pool, segs = fee_pi(m0, p_t, demand, a, b, c)
        rationed = False
        if fee is None:
            if first_rationed is None:
                first_rationed = t
            scale = 0.999 * d_max / demand
            demand_k = {k: v * scale for k, v in demand_k.items()}
            demand = sum(demand_k.values())
            fee, pi, _, pool, segs = fee_pi(m0, p_t, demand, a, b, c)
            rationed = True
        nxt = {k: demand_k[k] * retention_kind(fee, benefits[k], TAU)
               for k in demand_k}
        rows.append({"mes": t, "p_t": round(p_t, 4),
                     "demanda": round(demand, 4),
                     "pi_bruto_aa": round(pi, 5),
                     "custo_renovacao_aa": round(2 * max(pi, 0.0), 5),
                     "taxa_detentor_aa": round(fee, 5),
                     "racionado": rationed,
                     "pool_mult_efetivo": round(pool, 3),
                     "ocioso_fatia": round(segs[0][1], 3),
                     "ocioso_reserva_aa": round(segs[0][2], 5),
                     "demanda_proximo_mes": round(sum(nxt.values()), 4)})
        demand_k = nxt
    return {"linhas": rows, "primeiro_racionamento_mes": first_rationed,
            "demanda_final": rows[-1]["demanda"],
            "taxa_final_aa": rows[-1]["taxa_detentor_aa"],
            "custo_final_aa": rows[-1]["custo_renovacao_aa"]}


def min_m(benefits, weights, a, b, c, drop, criterion):
    """Menor M (bissecao 2..60) que satisfaz o criterio no mes 24."""
    def ok(m):
        r = run(m, benefits, weights, a, b, c, drop)
        if criterion == "sem_racionar":
            return r["primeiro_racionamento_mes"] is None
        return (r["primeiro_racionamento_mes"] is None
                and r["taxa_final_aa"] <= 0.01)
    if not ok(60):
        return None
    lo, hi = 2.0, 60.0
    for _ in range(28):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return round(hi, 2)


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
    benefits = ce_benefit_aa()

    intensities = {
        "controle_0143": dict(a=0.0, b=0.0, c=0.0),
        "migracao_leve_a04": dict(a=0.4, b=0.0, c=0.0),
        "migracao_forte_a08": dict(a=0.8, b=0.0, c=0.0),
        "reserva_b02": dict(a=0.0, b=0.02, c=0.0),
        "reserva_b04": dict(a=0.0, b=0.04, c=0.0),
        "pool_c04": dict(a=0.0, b=0.0, c=0.4),
        "combinado_leve": dict(a=0.4, b=0.02, c=0.0),
        "combinado_forte": dict(a=0.8, b=0.04, c=0.4),
    }
    scenarios = {}
    for name, kw in intensities.items():
        for drop in (0.5, 0.75):
            for m0 in (5, 10, 20):
                scenarios[f"{name}_-{int(drop*100)}_M{m0}"] = run(
                    m0, benefits, weights, drop=drop, **kw)
    thresholds = {}
    for name, kw in intensities.items():
        for drop in (0.5, 0.75):
            thresholds[f"{name}_-{int(drop*100)}"] = {
                "M_min_sem_racionar": min_m(benefits, weights, drop=drop,
                                            criterion="sem_racionar", **kw),
                "M_min_taxa_final_ate_1pct": min_m(
                    benefits, weights, drop=drop,
                    criterion="taxa", **kw)}
    res = {"rodada_forward": fwd["rounds"],
           "btc_usd_termometro": fwd["last_btc_usd"],
           "spread_liquido_aa": NET_SPREAD, "tau": TAU,
           "beneficio_CE_aa_por_tipo": {k: round(v, 5)
                                        for k, v in benefits.items()},
           "composicao_demanda_inicial": {k: round(v, 4)
                                          for k, v in weights.items()},
           "intensidades": intensities, "limiares_M": thresholds,
           "cenarios": scenarios}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for name, r in scenarios.items():
        print(f"{name}: D={r['demanda_final']:.3f} "
              f"taxa={r['taxa_final_aa']:.2%}/ano "
              f"custo={r['custo_final_aa']:.2%}/ano "
              f"racionado_desde={r['primeiro_racionamento_mes']}")
    print("limiares:", json.dumps(thresholds, indent=1))


if __name__ == "__main__":
    main()
