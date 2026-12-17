"""BitChem: tenor da escada x markdown -- quanto tempo comprar para a
degradacao nunca precisar disparar (perda da unidade <= 5% aos 12m).

Pergunta deixada pela rodada de 18:13: o markdown de R com alfa=0,5 foi
o unico regime que nao acelerou a fuga, mas com escada T=12m a unidade
perdeu 52% aos 12 meses no cenario base (-50% em 3m, 100% de
nao-renovacao). Acoplar o markdown ao tenor: para qual T
(12/18/24/36/60 meses) e qual buffer a perda da unidade fica <= 5%
(criterio pre-registrado, aqui aplicado ao cenario declarado de 12m),
e quanto custa esse tenor nas reguas reais de hoje?

Base identica as rodadas anteriores (demand_crash.py/degradation.py):
demanda estavel 702, escrow interno 94, gap externo 608, composicao por
personalidade do nanocosmo forward, fluxos mensais inventados
declarados (fuga interna, liquidez com gross-up, compra do fundo,
resgate forcado, erosao de confianca com credibilidade 0,5), cenario
hipotetico declarado -50% em 3m e plato (sensibilidade: -70% em 6m;
nao-renovacao de 50% em vez de 100%). Generalizacao desta rodada:
escrow_agendado(t) = 94 + buffer*608*max(0, 1 - nr*t/T), com nr =
fracao dos vencidos que nao renova. Replica confere em T=12, buffer
1,33, markdown alfa=0,5 (rodada 18:13: h12=0,482, saem 170,2 de face).

Aritmetica que nao depende de coeficiente: perda da unidade <= 5% com
markdown alfa=0,5 exige cobertura c >= 0,95^2 = 0,9025 em todo mes;
com alfa=1 (ou promessa par sem degradacao, perda latente) exige
c >= 0,95. O markdown alfa=0,5 nao cria escrow: ele apenas tolera
cobertura 0,9025 onde a promessa par ja estaria insolvente em 5% --
a diferenca entre os dois desenhos e de 5 p.p. de cobertura, nao uma
ordem de grandeza. Quem compra a estabilidade e o tenor/buffer.

Preco do tenor (curva inventada declarada da rodada 17:13, ancorada
no ponto pi~0,5%/ano e na regua real BTC emprestado ~0%/ano):
pi(T) = 0,30%/ano + 0,04 p.p./mes de prazo (sensibilidade: inclinacao
dobrada). Custo por estavel = pi(T) * (94 + buffer*608) / 702.
Reguas reais de hoje: spread liquido 1,19%/ano, bruto estavel fiat
~3,3%/ano, BTC emprestado ~0%/ano ao supridor; funding BTC exchange de referência
+0,0046%/8h as 21:10 UTC (+5,0% APR, longs pagando shorts) -- funding
e renda de quem esta short, nao orcamento do escrow, e nao entra como
pagador aqui. Ninguem mediu oferta de BTC travado por 36-60 meses a
pi(T): a curva e hipotese, e a pergunta "quem trava BTC por 5 anos a
~2,7%/ano?" fica declarada, nao respondida.
"""
import json
from pathlib import Path

from demand_crash import DEMAND0, GAP, INTERNAL, LEVERAGE, composition
from nanocosm import PERSONALITIES

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "tenor_markdown_2026-12-13.json"
FWD = json.loads((BASE / "state" / "simulator_state"
                  / "nanocosm_forward.json").read_text())
SCENARIOS = {"-50%_em_3m": (0.50, 3), "-70%_em_6m": (0.70, 6)}
NET_SPREAD, GROSS = 0.0119, 0.033
TARGET_H = 0.95


def pi_term(term_m, slope=0.0004):
    return 0.003 + slope * term_m


def run(tenor=12, buffer=1.33, alpha=0.5, scenario="-50%_em_3m",
        nonrenew=1.0, cred=0.5):
    depth, months = SCENARIOS[scenario]
    S, B = composition()
    D = sum(S.values())
    withheld = cum_out = 0.0
    exits = {k: 0.0 for k in PERSONALITIES}
    path, d_prev = [], 0.0
    for t in range(1, 13):
        d = depth * min(t / months, 1.0)
        dd = d - d_prev
        escrow_sched = INTERNAL + buffer * GAP * max(
            0.0, 1 - nonrenew * t / tenor)
        escrow = escrow_sched + withheld
        c = escrow / D if D > 0 else 1.0
        h = min(1.0, c ** alpha)
        outflow_face = 0.0
        newS, newB = {}, {}
        for k, (ra, sp, yh, mo, lq) in PERSONALITIES.items():
            sp_f = max(sp, 0) / 2.5
            flow_in_value = min(0.25 * sp_f * d, 0.9) * B[k] * (1 - d)
            conf = 0.04 * max(0.0, 1 - h) * sp_f * (1 - cred)
            liq_need = lq * 0.03 * d * S[k]
            other_out = (max(mo, 0) * 0.5 * dd
                         + (LEVERAGE.get(k, 1.0) - 1) * 0.15 * dd
                         + conf) * S[k]
            flow_out_face = min(liq_need / max(h, 0.05) + other_out,
                                0.9 * S[k])
            flow_in_face = flow_in_value / max(h, 0.05)
            outflow_face += flow_out_face
            exits[k] += flow_out_face
            newS[k] = S[k] - flow_out_face + flow_in_face
            newB[k] = B[k] - (flow_in_value / (1 - d) if d < 1 else 0.0)
        S, B = newS, newB
        D = sum(S.values())
        withheld += (1 - h) * outflow_face
        cum_out += outflow_face
        escrow_end = escrow_sched + withheld
        c_end = escrow_end / D if D > 0 else None
        h_end = min(1.0, c_end ** alpha)
        path.append({"month": t, "demand_face": round(D, 1),
                     "escrow": round(escrow_end, 1),
                     "coverage": round(c_end, 3), "h": round(h_end, 3),
                     "unit_loss": round(1 - h_end, 3)})
        d_prev = d
    h_min = min(p["h"] for p in path)
    return {"tenor_m": tenor, "buffer": buffer, "alpha": alpha,
            "scenario": scenario, "nonrenew": nonrenew,
            "demand_face_12m": path[11]["demand_face"],
            "coverage_12m": path[11]["coverage"],
            "h_12m": path[11]["h"], "h_min_12m": h_min,
            "unit_loss_12m": path[11]["unit_loss"],
            "unit_loss_max": round(1 - h_min, 3),
            "cum_out_face": round(cum_out, 1),
            "exits_comerciante": round(exits["comerciante"], 1),
            "exits_conservador": round(exits["conservador"], 1),
            "path": path}


def min_buffer(tenor, alpha=0.5, scenario="-50%_em_3m", nonrenew=1.0):
    """Menor buffer (grade 0,01) com h>=0,95 em todos os 12 meses."""
    b = 0.50
    while b <= 4.001:
        r = run(tenor=tenor, buffer=round(b, 2), alpha=alpha,
                scenario=scenario, nonrenew=nonrenew)
        if r["h_min_12m"] >= TARGET_H:
            return round(b, 2), r
        b += 0.01
    return None, r


def priced(tenor, buffer):
    escrow0 = INTERNAL + buffer * GAP
    out = {"escrow_initial": round(escrow0, 1),
           "escrow_over_demand": round(escrow0 / DEMAND0, 3),
           "external_locked": round(buffer * GAP, 1)}
    for name, slope in (("base", 0.0004), ("dobrada", 0.0008)):
        pi = pi_term(tenor, slope)
        cost = pi * escrow0 / DEMAND0
        out[f"pi_{name}_aa"] = round(pi, 4)
        out[f"cost_{name}_aa"] = round(cost, 4)
        out[f"cost_{name}_vs_net"] = round(cost / NET_SPREAD, 2)
        out[f"cost_{name}_vs_gross"] = round(cost / GROSS, 2)
    return out


def main():
    replica = run(tenor=12, buffer=1.33, alpha=0.5)
    grid = [run(tenor=t, buffer=b)
            for t in (12, 18, 24, 36, 60) for b in (1.0, 1.33, 1.5, 2.0)]
    solved = []
    for alpha in (0.5, 1.0):
        for t in (12, 18, 24, 36, 60, 120):
            b, r = min_buffer(t, alpha=alpha)
            row = {"alpha": alpha, "tenor_m": t, "min_buffer": b,
                   "h_min_12m": r["h_min_12m"], "h_12m": r["h_12m"],
                   "coverage_12m": r["coverage_12m"],
                   "demand_face_12m": r["demand_face_12m"]}
            if b:
                row.update(priced(t, b))
            solved.append(row)
    sens = []
    for scenario, nr in (("-70%_em_6m", 1.0), ("-50%_em_3m", 0.5)):
        for t in (24, 36, 60):
            b, r = min_buffer(t, scenario=scenario, nonrenew=nr)
            row = {"scenario": scenario, "nonrenew": nr, "tenor_m": t,
                   "min_buffer": b, "h_min_12m": r["h_min_12m"]}
            if b:
                row.update(priced(t, b))
            sens.append(row)
    # sem buffer nenhum: qual tenor sozinho segura h>=0,95?
    tenor_only = None
    for t in range(12, 601):
        if run(tenor=t, buffer=1.0)["h_min_12m"] >= TARGET_H:
            tenor_only = t
            break
    result = {"round": FWD["rounds"], "btc_usd_thermometer": FWD["last_btc_usd"],
              "funding_reference_exchange_8h": 0.000046, "demand0": DEMAND0,
              "internal": INTERNAL, "gap": GAP,
              "coverage_needed_alpha05": TARGET_H ** 2,
              "coverage_needed_alpha10": TARGET_H,
              "replica_T12_buffer133": replica, "grid": grid,
              "solved_min_buffer": solved, "sensitivity": sens,
              "tenor_only_buffer1_months": tenor_only}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"replica T12 buffer1,33 markdown a=0,5: h12={replica['h_12m']} "
          f"saiu_face={replica['cum_out_face']} (18:13: h12=0,482 saiu=170,2)")
    print("grade (cenario base, markdown a=0,5):")
    for r in grid:
        print(f"  T={r['tenor_m']:3d}m buffer={r['buffer']:.2f} "
              f"Dface12={r['demand_face_12m']} cob12={r['coverage_12m']} "
              f"h12={r['h_12m']} perda_unidade_max={r['unit_loss_max']:.1%}")
    print("buffer minimo p/ h>=0,95 nos 12 meses + preco do tenor:")
    for r in solved:
        print(f"  alfa={r['alpha']} T={r['tenor_m']:3d}m "
              f"buffer_min={r['min_buffer']} escrow0={r.get('escrow_initial')} "
              f"({r.get('escrow_over_demand')}x demanda) "
              f"pi={r.get('pi_base_aa', 0)*100:.2f}%/ano "
              f"custo={r.get('cost_base_aa', 0)*100:.2f}%/ano "
              f"({r.get('cost_base_vs_net')}x liq, "
              f"inclinacao dobrada {r.get('cost_dobrada_aa', 0)*100:.2f}%/ano "
              f"= {r.get('cost_dobrada_vs_net')}x liq)")
    print("sensibilidade:")
    for r in sens:
        print(f"  {r['scenario']} nao-renova={r['nonrenew']} T={r['tenor_m']}m "
              f"buffer_min={r['min_buffer']} custo={r.get('cost_base_aa', 0)*100:.2f}%/ano "
              f"({r.get('cost_base_vs_net')}x liq)")
    print(f"tenor sozinho (buffer=1,0) p/ h>=0,95: {tenor_only} meses")


if __name__ == "__main__":
    main()
