"""BitChem rodada 2026-12-15 02:43 -03: paciencia de observacao (k).

Proximo passo de 02:13: confirmar o disparo com segundo lote piorou
(chega tarde e pousa no degrau ruim). Alternativa: observar mais por
degrau ANTES de decidir (k=10/20 em vez de k=5), para pico0.5 na grade
grossa e pico0.25 na grade fina, medindo ganho por observacao gasta.
Se k=20 nao recuperar a vantagem sobre o B fixo na grade fina, a grade
grossa com k=5 fica como desenho de dose.

Definicoes declaradas (hipotese, marco zero):
- Mesma regua de peak_fine.py: 4 mundos x v pos/neg x bases
  giro/estoque/saida, sonda unica com ordem fixa (B_ref=0,02, p=10%),
  viavel = raiz no teto e perda de giro <=5 p.p.; inviavel conta 0;
  sem raiz para e reverte; 40 replicacoes.
- Ruido ANINHADO: sorteiam-se 20 observacoes por degrau (e na base);
  k=5 usa as 5 primeiras, k=10 as 10 primeiras, k=20 todas. Assim a
  comparacao entre k e sobre o mesmo sorteio (mais observacao =
  media mais precisa do mesmo mundo, nao outro mundo). Ressalva: os
  numeros de k=5 aqui nao reproduzem os de 02:13 (sorteio diferente).
- REGRAS: pico0.5_grosso k=5/10/20; pico0.25_fino k=5/10/20;
  pico0.5_fino k=10/20 (controle: paciencia sem limiar adaptativo);
  B_fixo_0.04, ex_post_fino, ex_post_grosso, sem_guarda_fino k=5.
- Custo: observacoes gastas = k x (1 lote de base + degraus
  observados ate parar, incluindo o degrau do disparo; degrau sem
  raiz nao e observado). Ganho por 100 observacoes = soma dos ganhos
  medios / soma das observacoes medias x 100, nas 24 combinacoes.
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, V_NEG, V_POS
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from level_guard import (B_REF, HONEST, SIGMA, SIGMA_OBS_PP,
                         probe_order)
from peak_fine import COARSE, FINE, P, step_data
from tax_bases import metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "peak_patience_2026-12-15.json")
REPS = 40
KS = (5, 10, 20)
RULES = ("pico0.5_grosso_k5", "pico0.5_grosso_k10", "pico0.5_grosso_k20",
         "pico0.25_fino_k5", "pico0.25_fino_k10", "pico0.25_fino_k20",
         "pico0.5_fino_k10", "pico0.5_fino_k20",
         "sem_guarda_fino_k5", "B_fixo_0.04",
         "ex_post_fino", "ex_post_grosso")


def apply_peak_k(steps, base_obs, thresh, k):
    """Retorna (ganho, B_parada, viavel, degraus_observados)."""
    peak = statistics.mean(base_obs[:k])
    prev_gain, prev_b, prev_feas = 0.0, 0.0, True
    seen = 0
    for st in steps:
        if st["sem_raiz"]:
            return prev_gain, prev_b, prev_feas, seen
        seen += 1
        obs = statistics.mean(st["obs20"][:k])
        if obs < peak - thresh:
            return prev_gain, prev_b, prev_feas, seen
        peak = max(peak, obs)
        prev_gain, prev_b, prev_feas = st["ganho"], st["B"], st["viavel"]
    return prev_gain, prev_b, prev_feas, seen


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_fina_B": FINE, "grade_grossa_B": COARSE,
           "B_ref_sonda": B_REF, "fracao_sonda": P, "sigma_sonda": SIGMA,
           "sigma_obs_pp": SIGMA_OBS_PP, "ks_testados": list(KS),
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
                    hash((nome, v_nome, base, P, "pico-paciencia"))
                    & 0xFFFFFFFF)
                per_rule = {r: {"ganhos": [], "B_parada": [],
                                "inviavel": 0, "obs": []} for r in RULES}
                for _ in range(REPS):
                    order = tuple(probe_order(P, true_a, vs, rng))
                    base_obs = [ref0["ret_necessidade_pct"]
                                + rng.gauss(0, SIGMA_OBS_PP)
                                for _ in range(20)]
                    fine, coarse = [], []
                    for b in FINE:
                        d = dict(step_data(cache, base, true_a, vs,
                                           order, b, ref0))
                        if not d["sem_raiz"]:
                            d["obs20"] = [d["ret_true"]
                                          + rng.gauss(0, SIGMA_OBS_PP)
                                          for _ in range(20)]
                        fine.append(d)
                        if b in COARSE:
                            coarse.append(d)
                    out = {}
                    for k in KS:
                        out[f"pico0.5_grosso_k{k}"] = (
                            apply_peak_k(coarse, base_obs, 0.5, k), k)
                        out[f"pico0.25_fino_k{k}"] = (
                            apply_peak_k(fine, base_obs, 0.25, k), k)
                    for k in (10, 20):
                        out[f"pico0.5_fino_k{k}"] = (
                            apply_peak_k(fine, base_obs, 0.5, k), k)
                    out["sem_guarda_fino_k5"] = (
                        apply_peak_k(fine, base_obs, 1e9, 5), 5)
                    bf = [x for x in fine if x["B"] == 0.04][0]
                    out["B_fixo_0.04"] = ((bf["ganho"], 0.04,
                                           bf["viavel"], 0), 0)
                    for nm, steps in (("ex_post_fino", fine),
                                      ("ex_post_grosso", coarse)):
                        best = max(steps, key=lambda st: st["ganho"])
                        out[nm] = ((best["ganho"], best["B"],
                                    best["viavel"], 0), 0)
                    for rule in RULES:
                        (g, bp, feas, seen), k = out[rule]
                        per_rule[rule]["ganhos"].append(g)
                        per_rule[rule]["B_parada"].append(bp)
                        per_rule[rule]["obs"].append(k * (1 + seen)
                                                    if k else 0)
                        if bp > 0 and not feas:
                            per_rule[rule]["inviavel"] += 1
                bentry = {}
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
                      {r: bentry[r]["ganho_medio_pp"] for r in RULES})
        res["mundos"][nome] = entry
    res["resumo_24_combinacoes"] = {
        r: {"soma_ganhos_medios_pp": round(sum(totals[r]), 1),
            "combinacoes_maior_1pp": sum(x > 1 for x in totals[r]),
            "frac_media_pouso_inviavel": round(
                statistics.mean(infeas[r]), 3),
            "soma_obs_medias": round(sum(obscost[r]), 0),
            "ganho_pp_por_100_obs": (
                round(100 * sum(totals[r]) / sum(obscost[r]), 2)
                if sum(obscost[r]) > 0 else None)}
        for r in RULES}
    res["nota"] = (
        "Paciencia de observacao k=5/10/20 com ruido aninhado (mesmo "
        "sorteio de 20 obs por degrau; k menor usa prefixo). Custo = "
        "k x (base + degraus observados ate parar). k=5 aqui nao "
        "reproduz 02:13 (sorteio diferente). Inviavel conta 0.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
