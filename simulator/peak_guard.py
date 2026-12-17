"""BitChem rodada 2026-12-15 01:43 -03: guarda de pico.

Proximo passo de 01:13: a guarda de nivel contra a linha de base
protege do fundo, nao do excesso -- no caso mais caro (original
v negativo/estoque) o penhasco de viabilidade fica ACIMA da base e o
nivel nunca dispara. Pergunta: parar e reverter quando a media
observada (k=5) cai um limiar abaixo do MAXIMO observado ate o
degrau anterior (incluindo a base), em vez de abaixo do comeco,
recupera o caso caro sem perder o paraquedas da rotacao? E a
combinacao pico+nivel (dispara o que vier primeiro)?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua e mesma trajetoria de level_guard.py (01:13): 4 mundos
  x v pos/neg x bases giro/estoque/saida, sonda unica com ordem fixa
  (B_ref=0,02, p=10% ou 25%, sigma=1 p.p., alfa fresco), degraus de
  0,02 %/estoque (0,02-0,08), nivel observado = media de k=5
  observacoes com ruido de 1 p.p. cada, viavel = raiz no teto e
  perda de giro <=5 p.p.; inviavel conta 0; sem raiz para e reverte;
  40 replicacoes, regras sobre a mesma trajetoria. O protocolo nunca
  ve o contrafactual sem taxa.
- REGRAS NOVAS: pico0.5 / pico1.0 / pico2.0: media observada do
  degrau < maximo observado (base + degraus anteriores) - limiar
  (p.p.) dispara e reverte ao degrau anterior. Ressalva declarada:
  o maximo de medias ruidosas tem vies para cima (o pico observado
  superestima o pico verdadeiro), entao limiar pequeno dispara por
  ruido mesmo sem dano.
- COMBINACOES: pico+nivel0.5 (pico0.5 OU nivel0.5) e pico+nivel1.0
  (pico1.0 OU nivel1.0).
- REFERENCIAS na mesma trajetoria: nivel0.5, sem_guarda,
  B_fixo_0.04, melhor_B_ex_post (oraculo de parada na grade grossa).
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from level_guard import (B_GRID, B_REF, HONEST, K_OBS, PROBE_FRACS,
                         REPS, SIGMA, SIGMA_OBS_PP, trajectory)
from tax_bases import metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "peak_guard_2026-12-15.json")
RULES = ("pico0.5", "pico1.0", "pico2.0", "pico+nivel0.5",
         "pico+nivel1.0", "nivel0.5", "sem_guarda", "B_fixo_0.04",
         "melhor_B_ex_post")
PEAK_THRESH = {"pico0.5": 0.5, "pico1.0": 1.0, "pico2.0": 2.0,
               "pico+nivel0.5": 0.5, "pico+nivel1.0": 1.0}
LEVEL_THRESH = {"nivel0.5": 0.5, "pico+nivel0.5": 0.5,
                "pico+nivel1.0": 1.0}


def apply_rule(rule, base_mean, steps):
    if rule == "melhor_B_ex_post":
        best = max(steps, key=lambda st: st["ganho"])
        return best["ganho"], best["B"]
    if rule == "B_fixo_0.04":
        st = [x for x in steps if x["B"] == 0.04][0]
        return st["ganho"], 0.04
    peak = base_mean
    prev_gain, prev_b = 0.0, 0.0
    for st in steps:
        if st["sem_raiz"]:
            return prev_gain, prev_b
        obs = st["obs_ret_media"]
        if rule in PEAK_THRESH and obs < peak - PEAK_THRESH[rule]:
            return prev_gain, prev_b
        if rule in LEVEL_THRESH and obs < base_mean - LEVEL_THRESH[rule]:
            return prev_gain, prev_b
        peak = max(peak, obs)
        prev_gain, prev_b = st["ganho"], st["B"]
    return prev_gain, prev_b


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_B": B_GRID, "B_ref_sonda": B_REF,
           "fracoes_sonda": list(PROBE_FRACS), "sigma_sonda": SIGMA,
           "sigma_obs_pp": SIGMA_OBS_PP, "k_obs_por_degrau": K_OBS,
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
                        hash((nome, v_nome, base, p, "pico"))
                        & 0xFFFFFFFF)
                    per_rule = {r: {"ganhos": [], "B_parada": []}
                                for r in RULES}
                    for _ in range(REPS):
                        bm, steps = trajectory(base, true_a, vs, p,
                                               ref0, rng)
                        for rule in RULES:
                            g, bp = apply_rule(rule, bm, steps)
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
        "Guarda de pico: dispara quando a media observada (k=5) cai "
        "um limiar abaixo do maximo observado ate o degrau anterior "
        "(incluindo a base); disparo reverte ao degrau anterior; "
        "inviavel conta 0. Mesma grade grossa e sonda unica de "
        "level_guard.py; trajetorias novas (semente 'pico'), entao os "
        "numeros nao sao comparaveis 1:1 com os de 01:13.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
