"""BitChem rodada 2026-12-15 02:13 -03: guarda de pico em grade fina.

Proximo passo de 01:43: a guarda de pico0.5/p=10% capturou ~79% do
ex post na grade grossa (degraus de 0,02 %/estoque), mas o sucesso
depende de a queda pos-pico num degrau grosso superar o limiar antes
de o degrau inviavel ser aceito. Com degraus de 0,01 a queda por
degrau cai pela metade. Pergunta: o disparo ainda chega antes do
pouso inviavel, ou e preciso (a) limiar adaptativo ao tamanho do
degrau (0,25 p.p., metade) ou (b) confirmar o disparo com um segundo
lote de observacoes (paciencia dupla) antes de reverter?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua de level_guard.py/peak_guard.py: 4 mundos x v pos/neg
  x bases giro/estoque/saida, sonda unica com ordem fixa (B_ref=0,02,
  p=10%, sigma=1 p.p., alfa fresco), nivel observado = media de k=5
  observacoes com ruido de 1 p.p. cada, viavel = raiz no teto e
  perda de giro <=5 p.p.; inviavel conta 0; sem raiz para e reverte;
  40 replicacoes, regras sobre a mesma trajetoria. O protocolo nunca
  ve o contrafactual sem taxa.
- GRADE FINA: B = 0,01..0,08 em degraus de 0,01. A grade grossa
  (0,02/0,04/0,06/0,08) roda na MESMA semente por combinacao como
  referencia interna (ordem da sonda identica; ruido de observacao
  nao e o mesmo sorteio degrau a degrau, ressalva declarada).
- REGRAS: pico0.5_fino, pico0.25_fino (limiar adaptativo: metade do
  limiar para metade do degrau), pico0.5_confirmado (disparo so
  reverte se um segundo lote independente de k=5 no mesmo degrau
  tambem ficar abaixo de pico-0,5; senao o degrau e aceito),
  pico0.5_grosso (referencia), sem_guarda_fino, B_fixo_0.04,
  ex_post_fino, ex_post_grosso.
- Cache deterministico por (ordem da sonda, B): ganho/viabilidade/
  retencao verdadeira nao dependem do ruido de observacao, entao o
  cache nao muda o modelo, so a velocidade.
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, V_NEG, V_POS
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from level_guard import (B_REF, HONEST, K_OBS, REPS, SIGMA,
                         SIGMA_OBS_PP, alloc_fixed_order, probe_order)
from probe_learn import evaluate
from shrunk_budget import smallest_root
from tax_bases import BASES, metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "peak_fine_2026-12-15.json")
P = 0.10
FINE = [round(0.01 * i, 2) for i in range(1, 9)]
COARSE = [0.02, 0.04, 0.06, 0.08]
RULES = ("pico0.5_fino", "pico0.25_fino", "pico0.5_confirmado",
         "pico0.5_grosso", "sem_guarda_fino", "B_fixo_0.04",
         "ex_post_fino", "ex_post_grosso")


def step_data(cache, base, true_a, vs, order, b, ref0):
    key = (order, b)
    if key not in cache:
        s = alloc_fixed_order(b, P, list(order), true_a)
        gain, feas = evaluate(base, s, true_a, vs, b, ref0)
        rate = smallest_root(base, s, true_a, vs, b,
                             BASES[base][1], n=40)
        if rate is None:
            cache[key] = {"B": b, "ganho": 0.0, "viavel": False,
                          "sem_raiz": True, "ret_true": None}
        else:
            m = metrics(base, s, true_a, vs, rate)
            cache[key] = {"B": b, "ganho": gain, "viavel": feas,
                          "sem_raiz": False,
                          "ret_true": m["ret_necessidade_pct"]}
    return cache[key]


def apply_peak(steps, base_mean, thresh, confirm=False):
    peak = base_mean
    prev_gain, prev_b, prev_feas = 0.0, 0.0, True
    for st in steps:
        if st["sem_raiz"]:
            return prev_gain, prev_b, prev_feas
        obs = st["obs"]
        if obs < peak - thresh:
            if confirm and not (st["obs2"] < peak - thresh):
                pass  # segundo lote nao confirma: aceita o degrau
            else:
                return prev_gain, prev_b, prev_feas
        peak = max(peak, obs)
        prev_gain, prev_b, prev_feas = st["ganho"], st["B"], st["viavel"]
    return prev_gain, prev_b, prev_feas


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_fina_B": FINE, "grade_grossa_B": COARSE,
           "B_ref_sonda": B_REF, "fracao_sonda": P, "sigma_sonda": SIGMA,
           "sigma_obs_pp": SIGMA_OBS_PP, "k_obs_por_degrau": K_OBS,
           "replicacoes_ruido": REPS, "mundos": {}}
    totals = {r: [] for r in RULES}
    infeas = {r: [] for r in RULES}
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
                    hash((nome, v_nome, base, P, "pico-fino"))
                    & 0xFFFFFFFF)
                per_rule = {r: {"ganhos": [], "B_parada": [],
                                "inviavel": 0} for r in RULES}
                for _ in range(REPS):
                    order = tuple(probe_order(P, true_a, vs, rng))
                    base_mean = statistics.mean(
                        ref0["ret_necessidade_pct"]
                        + rng.gauss(0, SIGMA_OBS_PP)
                        for _ in range(K_OBS))
                    fine, coarse = [], []
                    for b in FINE:
                        d = dict(step_data(cache, base, true_a, vs,
                                           order, b, ref0))
                        if not d["sem_raiz"]:
                            d["obs"] = statistics.mean(
                                d["ret_true"] + rng.gauss(0, SIGMA_OBS_PP)
                                for _ in range(K_OBS))
                            d["obs2"] = statistics.mean(
                                d["ret_true"] + rng.gauss(0, SIGMA_OBS_PP)
                                for _ in range(K_OBS))
                        fine.append(d)
                        if b in COARSE:
                            coarse.append(d)
                    out = {
                        "pico0.5_fino": apply_peak(fine, base_mean, 0.5),
                        "pico0.25_fino": apply_peak(fine, base_mean, 0.25),
                        "pico0.5_confirmado": apply_peak(
                            fine, base_mean, 0.5, confirm=True),
                        "pico0.5_grosso": apply_peak(coarse, base_mean, 0.5),
                        "sem_guarda_fino": apply_peak(fine, base_mean, 1e9),
                    }
                    bf = [x for x in fine if x["B"] == 0.04][0]
                    out["B_fixo_0.04"] = (bf["ganho"], 0.04, bf["viavel"])
                    for nm, steps in (("ex_post_fino", fine),
                                      ("ex_post_grosso", coarse)):
                        best = max(steps, key=lambda st: st["ganho"])
                        out[nm] = (best["ganho"], best["B"], best["viavel"])
                    for rule in RULES:
                        g, bp, feas = out[rule]
                        per_rule[rule]["ganhos"].append(g)
                        per_rule[rule]["B_parada"].append(bp)
                        if bp > 0 and not feas:
                            per_rule[rule]["inviavel"] += 1
                bentry = {}
                for rule in RULES:
                    gs = per_rule[rule]["ganhos"]
                    totals[rule].append(statistics.mean(gs))
                    infeas[rule].append(per_rule[rule]["inviavel"] / REPS)
                    bentry[rule] = {
                        "ganho_medio_pp": round(statistics.mean(gs), 2),
                        "frac_ganho_maior_1pp": round(
                            sum(g > 1 for g in gs) / REPS, 2),
                        "B_parada_medio": round(statistics.mean(
                            per_rule[rule]["B_parada"]), 3),
                        "frac_pouso_inviavel": round(
                            per_rule[rule]["inviavel"] / REPS, 2)}
                entry[v_nome]["bases"][base] = bentry
                print(nome, v_nome, base,
                      {r: bentry[r]["ganho_medio_pp"] for r in RULES})
        res["mundos"][nome] = entry
    res["resumo_24_combinacoes"] = {
        r: {"soma_ganhos_medios_pp": round(sum(totals[r]), 1),
            "combinacoes_maior_1pp": sum(x > 1 for x in totals[r]),
            "frac_media_pouso_inviavel": round(
                statistics.mean(infeas[r]), 3)}
        for r in RULES}
    res["nota"] = (
        "Grade fina 0,01-0,08, p=10%, guarda de pico0.5 e variantes "
        "(limiar 0,25 adaptativo; confirmacao por segundo lote k=5). "
        "Grade grossa na mesma semente como referencia interna; ruido "
        "de observacao nao e o mesmo sorteio degrau a degrau entre "
        "grades. Inviavel conta 0.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
