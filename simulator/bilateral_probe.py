"""BitChem rodada 2026-12-15 03:13 -03: sonda bilateral (direcao).

Proximo passo de 02:43: o desenho de dose fechou (degrau grosso 0,02,
pico0.5, k=5); o erro que sobra e a DIRECAO da sonda -- nos mundos de
rotacao v positivo/giro o ganho ex post existe (+1,3 a +1,7 p.p.) e
todas as guardas entregam ~0 porque a ordem estimada aponta para o
lado errado. Pergunta: sonda bilateral recupera esses mundos sem
perder o caso caro (original v negativo/estoque)?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua: 4 mundos x v pos/neg x bases giro/estoque/saida,
  grade grossa B=0,02/0,04/0,06/0,08, guarda pico0.5 com k=5
  observacoes por degrau (ruido 1 p.p. cada), viavel = raiz no teto
  e perda de giro <=5 p.p.; inviavel conta 0; sem raiz para e
  reverte; 40 replicacoes. Alocacao mantem tranche igualitaria
  p=10% em todas as regras (so a ORDEM muda).
- SONDA UNICA (referencia): ordem descendente da margem estimada com
  sonda p=10% em B_ref=0,02, como antes.
- BILATERAL 5+5: sonda dividida -- ordem estimada com sonda de 5%
  (mais ruidosa: sigma fixo de 1 p.p. sobre tranche menor); dois
  bracos com ordens opostas (descendente e reversa). Antes de
  escalar, cada braco e observado em B_ref=0,02 com k=5 observacoes
  do nivel de retencao; escala o braco de maior nivel observado.
  Custo extra: 10 observacoes de selecao.
- BILATERAL p10 (diagnostico): mesmos dois bracos, mas ordem
  descendente estimada com sonda cheia de 10% (sem custo de dividir;
  isola o efeito da selecao de braco do custo de afinar a sonda).
- BILATERAL ORACULO DE BRACO: bracos 5+5, escolha pelo nivel
  VERDADEIRO em B_ref (teto do que a selecao observada pode fazer).
- Referencias: B_fixo_0.04 (ordem da sonda unica), ex_post_grosso
  (oraculo de dose sobre a ordem unica) e ex_post_dois_bracos
  (oraculo de dose E direcao sobre os bracos 5+5).
- Numeros nao reproduzem 02:43 (sorteio novo, declarado).
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, V_NEG, V_POS
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from level_guard import (B_REF, HONEST, K_OBS, REPS, SIGMA,
                         SIGMA_OBS_PP, probe_order)
from peak_fine import COARSE, P, step_data
from tax_bases import metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "bilateral_probe_2026-12-15.json")
RULES = ("unica_p10", "bilateral_5_5", "bilateral_p10",
         "bilateral_oraculo_braco", "B_fixo_0.04",
         "ex_post_grosso", "ex_post_dois_bracos")


def steps_for(cache, base, true_a, vs, order, ref0, obs_cache, rng):
    steps = []
    for b in COARSE:
        d = dict(step_data(cache, base, true_a, vs, tuple(order), b, ref0))
        if not d["sem_raiz"]:
            key = (tuple(order), b)
            if key not in obs_cache:
                obs_cache[key] = statistics.mean(
                    d["ret_true"] + rng.gauss(0, SIGMA_OBS_PP)
                    for _ in range(K_OBS))
            d["obs"] = obs_cache[key]
        steps.append(d)
    return steps


def apply_peak(steps, base_mean, thresh=0.5):
    peak = base_mean
    prev_gain, prev_b, prev_feas, seen = 0.0, 0.0, True, 0
    for st in steps:
        if st["sem_raiz"]:
            return prev_gain, prev_b, prev_feas, seen
        seen += 1
        if st["obs"] < peak - thresh:
            return prev_gain, prev_b, prev_feas, seen
        peak = max(peak, st["obs"])
        prev_gain, prev_b, prev_feas = st["ganho"], st["B"], st["viavel"]
    return prev_gain, prev_b, prev_feas, seen


def choose_arm(cache, base, true_a, vs, arms, ref0, rng, oracle=False):
    """Retorna indice do braco escolhido (0=desc, 1=reversa)."""
    scores = []
    for order in arms:
        d = step_data(cache, base, true_a, vs, tuple(order), B_REF, ref0)
        if d["sem_raiz"]:
            scores.append(-1e9)
        elif oracle:
            scores.append(d["ret_true"])
        else:
            scores.append(statistics.mean(
                d["ret_true"] + rng.gauss(0, SIGMA_OBS_PP)
                for _ in range(K_OBS)))
    return 0 if scores[0] >= scores[1] else 1


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_grossa_B": COARSE, "B_ref_sonda": B_REF,
           "fracao_sonda_unica": P, "sigma_sonda": SIGMA,
           "sigma_obs_pp": SIGMA_OBS_PP, "k_obs_por_degrau": K_OBS,
           "replicacoes_ruido": REPS, "mundos": {}}
    totals = {r: [] for r in RULES}
    infeas = {r: [] for r in RULES}
    obscost = {r: [] for r in RULES}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        s0, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, 0.0)
        entry = {"alfa_verdadeiro": true_a, "alfa_sinal": sig_a}
        for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
            ref0 = metrics("giro", s0, true_a, vs, 0.0)
            entry[v_nome] = {"ref_B0_sem_taxa": ref0, "bases": {}}
            for base in HONEST:
                cache = {}
                rng = random.Random(
                    hash((nome, v_nome, base, P, "sonda-bilateral"))
                    & 0xFFFFFFFF)
                per_rule = {r: {"ganhos": [], "B_parada": [],
                                "inviavel": 0, "obs": []} for r in RULES}
                escolha_reversa = {"bilateral_5_5": 0, "bilateral_p10": 0,
                                   "bilateral_oraculo_braco": 0}
                for _ in range(REPS):
                    obs_cache = {}
                    base_mean = statistics.mean(
                        ref0["ret_necessidade_pct"]
                        + rng.gauss(0, SIGMA_OBS_PP)
                        for _ in range(K_OBS))
                    ordem_unica = probe_order(P, true_a, vs, rng)
                    ordem_5 = probe_order(P / 2, true_a, vs, rng)
                    arms5 = [ordem_5, list(reversed(ordem_5))]
                    arms10 = [ordem_unica, list(reversed(ordem_unica))]
                    out = {}
                    st_unica = steps_for(cache, base, true_a, vs,
                                         ordem_unica, ref0, obs_cache, rng)
                    out["unica_p10"] = (apply_peak(st_unica, base_mean),
                                        K_OBS)
                    for rule, arms, oracle in (
                            ("bilateral_5_5", arms5, False),
                            ("bilateral_p10", arms10, False),
                            ("bilateral_oraculo_braco", arms5, True)):
                        idx = choose_arm(cache, base, true_a, vs, arms,
                                         ref0, rng, oracle=oracle)
                        escolha_reversa[rule] += idx
                        st = steps_for(cache, base, true_a, vs, arms[idx],
                                       ref0, obs_cache, rng)
                        out[rule] = (apply_peak(st, base_mean),
                                     K_OBS + 2 * K_OBS)
                    bf = [x for x in st_unica if x["B"] == 0.04][0]
                    out["B_fixo_0.04"] = ((bf["ganho"], 0.04,
                                           bf["viavel"], 0), 0)
                    best = max(st_unica, key=lambda st: st["ganho"])
                    out["ex_post_grosso"] = ((best["ganho"], best["B"],
                                              best["viavel"], 0), 0)
                    todos = []
                    for arms in (arms5,):
                        for order in arms:
                            todos += steps_for(cache, base, true_a, vs,
                                               order, ref0, obs_cache, rng)
                    best2 = max(todos, key=lambda st: st["ganho"])
                    out["ex_post_dois_bracos"] = ((best2["ganho"],
                                                   best2["B"],
                                                   best2["viavel"], 0), 0)
                    for rule in RULES:
                        (g, bp, feas, seen), extra = out[rule]
                        per_rule[rule]["ganhos"].append(g)
                        per_rule[rule]["B_parada"].append(bp)
                        obs = (extra + K_OBS * seen) if extra else 0
                        per_rule[rule]["obs"].append(obs)
                        if bp > 0 and not feas:
                            per_rule[rule]["inviavel"] += 1
                bentry = {"frac_escolha_braco_reverso": {
                    r: round(c / REPS, 2)
                    for r, c in escolha_reversa.items()}}
                for rule in RULES:
                    gs = per_rule[rule]["ganhos"]
                    totals[rule].append(statistics.mean(gs))
                    infeas[rule].append(per_rule[rule]["inviavel"] / REPS)
                    obscost[rule].append(
                        statistics.mean(per_rule[rule]["obs"]))
                    bentry[rule] = {
                        "ganho_medio_pp": round(statistics.mean(gs), 2),
                        "frac_ganho_maior_1pp": round(
                            sum(g > 1 for g in gs) / REPS, 2),
                        "B_parada_medio": round(statistics.mean(
                            per_rule[rule]["B_parada"]), 3),
                        "frac_pouso_inviavel": round(
                            per_rule[rule]["inviavel"] / REPS, 2),
                        "obs_medias_gastas": round(
                            statistics.mean(per_rule[rule]["obs"]), 1)}
                entry[v_nome]["bases"][base] = bentry
                print(nome, v_nome, base,
                      {r: bentry[r]["ganho_medio_pp"] for r in RULES},
                      "reversa", bentry["frac_escolha_braco_reverso"])
        res["mundos"][nome] = entry
    res["resumo_24_combinacoes"] = {
        r: {"soma_ganhos_medios_pp": round(sum(totals[r]), 1),
            "combinacoes_maior_1pp": sum(x > 1 for x in totals[r]),
            "frac_media_pouso_inviavel": round(
                statistics.mean(infeas[r]), 3),
            "soma_obs_medias": round(sum(obscost[r]), 0)}
        for r in RULES}
    res["nota"] = (
        "Sonda bilateral: bracos descendente/reverso da ordem estimada; "
        "selecao pelo nivel observado em B_ref=0,02 (k=5 por braco) "
        "antes de escalar na grade grossa pico0.5 k=5. bilateral_5_5 "
        "estima a ordem com sonda de 5%; bilateral_p10 com 10% "
        "(diagnostico). Inviavel conta 0. Sorteio novo: nao reproduz "
        "02:43.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
