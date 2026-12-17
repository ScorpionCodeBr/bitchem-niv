"""BitChem: degradacao pre-comprometida do resgate x relogio demanda+escada.

Pergunta deixada pela rodada de 17:43: a demanda encolhe ~5x devagar
demais para acompanhar o vencimento da escada de escrow (cobertura 0,17
aos 12 meses no cenario base). Uma promessa que degrada de forma
pre-comprometida junto com a cobertura -- resgate a min(1, cobertura^alfa)
-- desliga a erosao de confianca (a promessa encolhe na velocidade do
escrow, sem corrida) ou cria vantagem de primeiro a sair e acelera a
fuga do comerciante e do conservador?

Base (mesma da rodada anterior, demand_crash.py):
- Demanda estavel inicial 702 (promessa pool 0,5x pos-crash de -50%,
  k=1,00, escrow 702, interno 94, gap externo 608), composicao por
  personalidade lida do nanocosmo forward de hoje e escalada para 702.
- Escada T=12m, buffer 1,33x (desenho custeado) e 1,0x, 100% de
  nao-renovacao dos vencidos. E_agendado(t) = 94 + buffer*608*(1-t/12).
- Cenarios hipoteticos declarados: -50% em 3m e plato, -70% em 6m,
  -50% lento em 12m. Ancorados no BTC real de hoje; nao sao evidencia.
- Fluxos mensais inventados declarados, identicos aos de
  demand_crash.py: fuga interna para estabilidade, resgate por
  liquidez, compra do fundo, resgate forcado de alavancados, erosao
  de confianca. Sem fuga externa e sem teto nesta rodada (isolar o
  efeito da degradacao; o teto ja foi testado as 17:43).

Regimes de degradacao (alfa = 0,5 / 1,0 / 1,5):
- haircut_resgate: quem resgata recebe h = min(1, c^alfa) por unidade
  de face; a face e extinta por inteiro e a parte retida (1-h) fica
  no pool (E = E_agendado + retido acumulado; abstracao declarada:
  e o mesmo relogio da rodada anterior mais o retido, um teto
  otimista para o pool). A perda cai em quem sai.
- markdown_R: o valor de resgate de TODAS as unidades cai para h
  (R degradando); quem fica carrega a perda marcada na hora, nao so
  quem sai. Aritmetica do pool identica; muda o comportamento:
  sem vantagem de primeiro a sair, mas a perda visivel e de todos.
- Emissao nova sob degradacao: quem entra paga valor de mercado e
  recebe face = valor/h (compra unidade barata); a promessa efetiva
  D*h nao cresce com a entrada, so a face. Cobertura de face vira
  metrica errada sob degradacao; a metrica certa e a promessa efetiva.

Comportamento inventado declarado (sensibilidade incluida):
- Credibilidade da regra: erosao de confianca multiplicada por
  (1-cred), cred em {0; 0,5; 1}. Regra pre-comprometida e auditavel
  deveria reduzir o panico de "cobertura < 1"; quanto, ninguem mediu.
- Vantagem de primeiro a sair (so haircut_resgate): saida extra mensal
  beta * max(0, h - c) * (sp+/2,5), beta = 0,20. Se h > c, quem sai
  recebe mais que a fatia pro-rata do pool e dilui quem fica: sair
  cedo paga. Se h <= c, nao ha premio de corrida por este canal.
- Liquidez gross-up: o comerciante que precisa levantar X de caixa
  resgata X/h de face. A necessidade de liquidez nao encolhe com o
  haircut; a face queimada por mes cresce quando h cai.
- markdown_R: erosao proporcional a perda visivel da unidade (1-h),
  nao a (1-c), com o mesmo fator de credibilidade.

Aritmetica que nao depende de coeficiente: h - c e o premio de
primeiro a sair por unidade; com alfa=1, h=c e a promessa efetiva
D*h e identica ao escrow E por construcao -- solvencia salva, mas a
unidade vale c, ou seja, a perda da unidade e 1-c. Degradar nao cria
BTC; so decide quem reconhece a perda e quando.
"""
import json
from pathlib import Path

from demand_crash import DEMAND0, GAP, INTERNAL, LEVERAGE, composition
from nanocosm import PERSONALITIES

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "degradation_2026-12-13.json"
FWD = json.loads((BASE / "state" / "simulator_state"
                  / "nanocosm_forward.json").read_text())
SCENARIOS = {"-50%_em_3m": (0.50, 3), "-70%_em_6m": (0.70, 6),
             "-50%_em_12m": (0.50, 12)}
BETA_FIRST_MOVER = 0.20


def run(scenario="-50%_em_3m", buffer=1.33, regime="baseline",
        alpha=1.0, cred=0.5):
    depth, months = SCENARIOS[scenario]
    S, B = composition()
    D = sum(S.values())
    withheld = cum_payout = cum_out_face = cum_in_value = 0.0
    exits = {k: 0.0 for k in PERSONALITIES}
    path, d_prev = [], 0.0
    for t in range(1, 13):
        d = depth * min(t / months, 1.0)
        dd = d - d_prev
        escrow_sched = INTERNAL + buffer * GAP * max(0.0, 1 - t / 12)
        escrow = escrow_sched + withheld
        c = escrow / D if D > 0 else 1.0
        h = 1.0 if regime == "baseline" else min(1.0, c ** alpha)
        inflow_value = outflow_face = 0.0
        newS, newB = {}, {}
        for k, (ra, sp, yh, mo, lq) in PERSONALITIES.items():
            sp_f = max(sp, 0) / 2.5
            flow_in_value = min(0.25 * sp_f * d, 0.9) * B[k] * (1 - d)
            if regime == "baseline":
                conf = 0.04 * max(0.0, 1 - c) * sp_f
            elif regime == "haircut_resgate":
                conf = (0.04 * max(0.0, 1 - c) * sp_f * (1 - cred)
                        + BETA_FIRST_MOVER * max(0.0, h - c) * sp_f)
            else:  # markdown_R
                conf = 0.04 * max(0.0, 1 - h) * sp_f * (1 - cred)
            liq_need = lq * 0.03 * d * S[k]
            other_out = (max(mo, 0) * 0.5 * dd
                         + (LEVERAGE.get(k, 1.0) - 1) * 0.15 * dd
                         + conf) * S[k]
            flow_out_face = min(liq_need / max(h, 0.05) + other_out,
                                0.9 * S[k])
            flow_in_face = flow_in_value / max(h, 0.05)
            inflow_value += flow_in_value
            outflow_face += flow_out_face
            exits[k] += flow_out_face
            newS[k] = S[k] - flow_out_face + flow_in_face
            newB[k] = B[k] - (flow_in_value / (1 - d) if d < 1 else 0.0)
        S, B = newS, newB
        D = sum(S.values())
        payout = h * outflow_face
        withheld += (1 - h) * outflow_face
        cum_payout += payout
        cum_out_face += outflow_face
        cum_in_value += inflow_value
        escrow_end = escrow_sched + withheld
        c_end = escrow_end / D if D > 0 else None
        h_end = 1.0 if regime == "baseline" else min(1.0, c_end ** alpha)
        path.append({"month": t, "drawdown": round(d, 3),
                     "demand_face": round(D, 1),
                     "escrow_sched": round(escrow_sched, 1),
                     "withheld_cum": round(withheld, 1),
                     "coverage_face": round(c_end, 3),
                     "h": round(h_end, 3),
                     "effective_promise": round(D * h_end, 1),
                     "unit_loss": round(1 - h_end, 3),
                     "first_mover_premium": round(max(0.0, h_end - c_end), 3),
                     "outflow_face": round(outflow_face, 1),
                     "payout": round(payout, 1)})
        d_prev = d
    return {"scenario": scenario, "buffer": buffer, "regime": regime,
            "alpha": alpha if regime != "baseline" else None,
            "cred": cred if regime != "baseline" else None,
            "demand_face_3m": path[2]["demand_face"],
            "demand_face_6m": path[5]["demand_face"],
            "demand_face_12m": path[11]["demand_face"],
            "coverage_3m": path[2]["coverage_face"],
            "coverage_6m": path[5]["coverage_face"],
            "coverage_12m": path[11]["coverage_face"],
            "h_3m": path[2]["h"], "h_6m": path[5]["h"],
            "h_12m": path[11]["h"],
            "effective_promise_12m": path[11]["effective_promise"],
            "unit_loss_12m": path[11]["unit_loss"],
            "withheld_cum_12m": round(withheld, 1),
            "cum_payout_12m": round(cum_payout, 1),
            "cum_out_face_12m": round(cum_out_face, 1),
            "cum_in_value_12m": round(cum_in_value, 1),
            "exits_by_kind_face": {k: round(v, 1) for k, v in exits.items()},
            "stable_by_kind_12m": {k: round(v, 1) for k, v in S.items()},
            "path": path}


def main():
    analytic = []
    for c in (0.9, 0.7, 0.5, 0.3, 0.17):
        row = {"coverage": c}
        for alpha in (0.5, 1.0, 1.5):
            h = c ** alpha
            row[f"alpha_{alpha}"] = {"h": round(h, 3),
                                     "first_mover_premium": round(h - c, 3),
                                     "unit_loss": round(1 - h, 3)}
        analytic.append(row)
    rows = [run(regime="baseline")]
    for regime in ("haircut_resgate", "markdown_R"):
        for alpha in (0.5, 1.0, 1.5):
            rows.append(run(regime=regime, alpha=alpha))
    sens = []
    for cred in (0.0, 0.5, 1.0):
        for regime in ("haircut_resgate", "markdown_R"):
            for alpha in (0.5, 1.0):
                sens.append(run(regime=regime, alpha=alpha, cred=cred))
    other = []
    for scenario in SCENARIOS:
        other.append(run(scenario=scenario, regime="baseline"))
        other.append(run(scenario=scenario, regime="haircut_resgate",
                         alpha=1.0))
        other.append(run(scenario=scenario, regime="markdown_R",
                         alpha=0.5))
    no_buffer = [run(buffer=1.0, regime="baseline"),
                 run(buffer=1.0, regime="haircut_resgate", alpha=1.0)]
    result = {"round": FWD["rounds"], "btc_usd_thermometer": FWD["last_btc_usd"],
              "demand0": DEMAND0, "internal": INTERNAL, "gap": GAP,
              "beta_first_mover": BETA_FIRST_MOVER,
              "analytic": analytic, "rows": rows, "sensitivity_cred": sens,
              "other_scenarios": other, "no_buffer": no_buffer}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print("analitico: c -> h (premio 1o a sair) por alfa")
    for r in analytic:
        print(f"  c={r['coverage']:.2f} " + "  ".join(
            f"a={a}: h={r[f'alpha_{a}']['h']:.3f} "
            f"premio={r[f'alpha_{a}']['first_mover_premium']:+.3f}"
            for a in (0.5, 1.0, 1.5)))
    for r in rows + no_buffer:
        print(f"{r['regime']:16s} alfa={r['alpha']} buffer={r['buffer']} "
              f"Dface12={r['demand_face_12m']} cob12={r['coverage_12m']} "
              f"h12={r['h_12m']} promessa_efetiva12={r['effective_promise_12m']} "
              f"perda_unidade12={r['unit_loss_12m']:.1%} "
              f"retido={r['withheld_cum_12m']} pago={r['cum_payout_12m']} "
              f"saiu_face={r['cum_out_face_12m']}")
        print(f"    saidas face: comerciante={r['exits_by_kind_face']['comerciante']} "
              f"conservador={r['exits_by_kind_face']['conservador']} "
              f"poupador={r['exits_by_kind_face']['poupador']}")
    print("sensibilidade credibilidade:")
    for r in sens:
        print(f"  {r['regime']:16s} alfa={r['alpha']} cred={r['cred']} "
              f"Dface12={r['demand_face_12m']} cob12={r['coverage_12m']} "
              f"h12={r['h_12m']} retido={r['withheld_cum_12m']} "
              f"comerciante={r['exits_by_kind_face']['comerciante']} "
              f"conservador={r['exits_by_kind_face']['conservador']}")
    print("outros cenarios:")
    for r in other:
        print(f"  {r['scenario']:12s} {r['regime']:16s} alfa={r['alpha']} "
              f"Dface12={r['demand_face_12m']} cob12={r['coverage_12m']} "
              f"h12={r['h_12m']} perda_unidade={r['unit_loss_12m']:.1%}")


if __name__ == "__main__":
    main()
