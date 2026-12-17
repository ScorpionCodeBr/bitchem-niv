"""BitChem rodada 2026-12-15 00:43 -03: escalada de B com guarda observavel.

Proximo passo de 00:13: a sonda aprende QUEM e o tipo marginal, mas os
ganhos eram no melhor B ex post; passar do ponto cai no penhasco de
viabilidade. Pergunta: subir B em degraus observando so NIVEIS (giro
retido e retencao por necessidade realizados, com ruido) e parar por
regra declarada recupera quanto do ganho ex post, sem oraculo sobre o
contrafactual sem taxa?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua: 4 mundos x v pos/neg x bases giro/estoque/saida,
  alocacao da sonda de 00:13 (p=10% ou 25%, sigma=1 p.p. na retencao
  observada da sonda, alfa fresco), taxa = menor raiz no teto
  realista arrecadando B, viavel = raiz no teto e perda de giro
  <=5 p.p. contra a mesma alocacao sem taxa. Ganho = retencao por
  necessidade contra B=0 sem taxa; inviavel conta 0 (protocolo
  reverte).
- ESCALADA: B = 0,01..0,09 %/estoque em degraus de 0,01. A sonda e
  refeita a cada degrau com ruido novo (ressalva pessimista declarada:
  a alocacao pode trocar de ordem entre degraus; uma sonda unica com
  ordem fixa seria mais barata e estavel).
- OBSERVACAO: o protocolo ve giro_retido e ret_necessidade realizados
  com ruido gaussiano de 1 p.p. em cada nivel, inclusive a linha de
  base observada em B=0. Ele NAO ve o contrafactual sem taxa nem a
  perda relativa que define viabilidade.
- REGRAS DE PARADA (ao disparar em B, reverte ao degrau anterior;
  sem raiz no teto tambem para e reverte):
  giro2.5 / giro5: giro observado caiu > limiar (p.p.) abaixo do
  nivel observado em B=0; marginal: ganho marginal observado de
  ret_necessidade entre degraus <= 0; comb2.5 / comb5: giro OU
  marginal. Referencias: sem_guarda (vai ate 0,09), B_fixo_0.05 e
  melhor_B_ex_post na mesma trajetoria (oraculo de parada).
- 40 replicacoes de ruido por combinacao; as regras sao aplicadas
  sobre a mesma trajetoria observada, entao a comparacao entre regras
  nao carrega ruido de amostragem entre elas.
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, V_NEG, V_POS
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from probe_learn import B_GRID, evaluate, probe_alloc
from shrunk_budget import smallest_root
from tax_bases import BASES, metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "guard_escalation_2026-12-15.json")
HONEST = ("giro", "estoque", "saida")
PROBE_FRACS = (0.10, 0.25)
SIGMA = 0.01          # ruido da sonda (fracao de retencao)
SIGMA_OBS_PP = 1.0    # ruido dos niveis observados (p.p.)
REPS = 40
RULES = ("giro2.5", "giro5", "marginal", "comb2.5", "comb5",
         "sem_guarda", "B_fixo_0.05", "melhor_B_ex_post")


def trajectory(base, true_a, sig_a, vs, p, ref0, rng):
    """Por degrau: ganho verdadeiro viavel, viavel, niveis observados."""
    obs_giro0 = ref0["giro_retido_pct"] + rng.gauss(0, SIGMA_OBS_PP)
    obs_ret0 = ref0["ret_necessidade_pct"] + rng.gauss(0, SIGMA_OBS_PP)
    steps = []
    for b in B_GRID:
        s, _ = probe_alloc(b, p, true_a, sig_a, vs, SIGMA, "fresco", rng)
        gain, feas = evaluate(base, s, true_a, vs, b, ref0)
        rate = smallest_root(base, s, true_a, vs, b, BASES[base][1], n=40)
        if rate is None:
            steps.append({"B": b, "ganho": 0.0, "viavel": False,
                          "sem_raiz": True, "obs_giro": None,
                          "obs_ret": None})
            continue
        m = metrics(base, s, true_a, vs, rate)
        steps.append({"B": b, "ganho": gain, "viavel": feas,
                      "sem_raiz": False,
                      "obs_giro": m["giro_retido_pct"]
                      + rng.gauss(0, SIGMA_OBS_PP),
                      "obs_ret": m["ret_necessidade_pct"]
                      + rng.gauss(0, SIGMA_OBS_PP)})
    return obs_giro0, obs_ret0, steps


def apply_rule(rule, obs_giro0, obs_ret0, steps):
    """Retorna (ganho, B_parada). Disparo em B reverte ao anterior."""
    if rule == "melhor_B_ex_post":
        best = max(steps, key=lambda st: st["ganho"])
        return best["ganho"], best["B"]
    if rule == "B_fixo_0.05":
        st = [x for x in steps if x["B"] == 0.05][0]
        return st["ganho"], 0.05
    prev_gain, prev_b, prev_obs_ret = 0.0, 0.0, obs_ret0
    for st in steps:
        if st["sem_raiz"]:
            return prev_gain, prev_b
        giro_drop = obs_giro0 - st["obs_giro"]
        marginal = st["obs_ret"] - prev_obs_ret
        fire = (
            (rule == "giro2.5" and giro_drop > 2.5)
            or (rule == "giro5" and giro_drop > 5.0)
            or (rule == "marginal" and marginal <= 0)
            or (rule == "comb2.5" and (giro_drop > 2.5 or marginal <= 0))
            or (rule == "comb5" and (giro_drop > 5.0 or marginal <= 0)))
        if fire:
            return prev_gain, prev_b
        prev_gain, prev_b, prev_obs_ret = st["ganho"], st["B"], st["obs_ret"]
    return prev_gain, prev_b


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_B": B_GRID, "fracoes_sonda": list(PROBE_FRACS),
           "sigma_sonda": SIGMA, "sigma_obs_pp": SIGMA_OBS_PP,
           "replicacoes_ruido": REPS, "mundos": {}}
    totals = {p: {r: [] for r in RULES} for p in PROBE_FRACS}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        s0, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, 0.0)
        entry = {"alfa_verdadeiro": true_a, "alfa_sinal": sig_a}
        for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
            ref0 = metrics("giro", s0, true_a, vs, 0.0)
            entry[v_nome] = {"ref_B0_sem_taxa": ref0, "bases": {}}
            for base in HONEST:
                bentry = {}
                for p in PROBE_FRACS:
                    rng = random.Random(
                        hash((nome, v_nome, base, p, "guarda"))
                        & 0xFFFFFFFF)
                    per_rule = {r: {"ganhos": [], "B_parada": []}
                                for r in RULES}
                    for _ in range(REPS):
                        og0, or0, steps = trajectory(
                            base, true_a, sig_a, vs, p, ref0, rng)
                        for rule in RULES:
                            g, bp = apply_rule(rule, og0, or0, steps)
                            per_rule[rule]["ganhos"].append(g)
                            per_rule[rule]["B_parada"].append(bp)
                    bentry[f"p{p}"] = {}
                    for rule in RULES:
                        gs = per_rule[rule]["ganhos"]
                        totals[p][rule].append(statistics.mean(gs))
                        bentry[f"p{p}"][rule] = {
                            "ganho_medio_pp": round(statistics.mean(gs), 2),
                            "frac_ganho_maior_1pp": round(
                                sum(g > 1 for g in gs) / REPS, 2),
                            "B_parada_medio": round(statistics.mean(
                                per_rule[rule]["B_parada"]), 3)}
                    print(nome, v_nome, base, f"p{p}",
                          {r: bentry[f"p{p}"][r]["ganho_medio_pp"]
                           for r in RULES})
                entry[v_nome]["bases"][base] = bentry
        res["mundos"][nome] = entry
    res["resumo_24_combinacoes"] = {
        f"p{p}": {r: {"soma_ganhos_medios_pp": round(sum(v), 1),
                      "combinacoes_maior_1pp": sum(x > 1 for x in v)}
                  for r, v in totals[p].items()}
        for p in PROBE_FRACS}
    res["nota"] = (
        "Sonda refeita a cada degrau com ruido novo (pessimista "
        "declarado). Protocolo observa niveis com ruido de 1 p.p., "
        "nunca o contrafactual sem taxa. Disparo reverte ao degrau "
        "anterior; inviavel conta 0. Melhor B ex post e oraculo de "
        "parada na mesma trajetoria.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
