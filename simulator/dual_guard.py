"""BitChem rodada 2026-12-15 03:43 -03: guarda dupla (giro x canario).

Proximo passo de 03:13: guarda dupla sobre a bilateral p10 -- pico0.5
na retencao OU queda do giro retido observado alem de limiar contra a
linha de base em B=0 -- para recuperar a rotacao v positivo/giro sem
perder o caso caro nem a escala x2 v negativo.

Correcao de premissa antes de rodar (diagnostico deterministico
declarado): o giro observado SOBE acima da linha de base mesmo no
degrau inviavel (rotacao pos/giro, ordem com tipo 1 primeiro: giro
65,3% em B=0 -> 67,3% em B=0,02 viavel -> 67,9% em B=0,04 inviavel,
perda contrafactual de giro 4,4 -> 10,2 p.p.). O subsidio mascara o
dano da taxa no nivel do giro: giro contra B=0 mede o efeito liquido,
nao a inviabilidade. A guarda de giro entra mesmo assim, como
proposta, para medir o fracasso; e entra uma variante com o segundo
sinal que separa os efeitos:

- CANARIO: maior queda de retencao, contra a linha de base em B=0,
  entre os tipos que NAO sao o primeiro da ordem escolhida (quem nao
  recebe o restante concentrado sente a taxa quase sem o subsidio).
  Retencao por tipo ja e observavel na sonda (sigma declarado);
  mesma telemetria de uso, sem custo extra de observacao (ressalva:
  se exigisse lote separado, o custo de obs dobraria).
  Diagnostico: rotacao pos/giro canario cai 5,3 p.p. no degrau viavel
  e 15,5 no inviavel; original neg/estoque cai 2,5/5,6 nos viaveis e
  11,0 no inviavel; escala x2 neg/estoque cai <=1,6 (tudo viavel).
  Limiares varridos como hipotese declarada: 5/8/11 p.p. (nao
  otimizados ex post sobre o resultado; a grade e o teste).

Definicoes (mesma regua de 03:13): 4 mundos x v pos/neg x bases
giro/estoque/saida, bilateral p10 (bracos descendente/reverso da
ordem estimada com sonda de 10%, selecao pelo nivel observado em
B_ref=0,02, k=5 por braco), grade grossa B=0,02..0,08, pico0.5,
k=5 observacoes por degrau com ruido de 1 p.p. (retencao, giro e
retencao por tipo do mesmo lote), viavel = raiz no teto e perda de
giro <=5 p.p.; inviavel conta 0; sem raiz para e reverte; 40
replicacoes; sorteio novo (nao reproduz 03:13).
Regras: bilateral_pico (referencia), dupla_giro2/dupla_giro5,
dupla_canario5/8/11, canario8_solo (sem pico, isola o sinal),
oraculo_viabilidade (para antes do primeiro degrau inviavel/sem
raiz: teto sequencial de qualquer guarda, diagnostico),
ex_post_bilateral (oraculo de dose sobre o braco escolhido).
Criterio pre-registrado (03:13): recuperar parte relevante dos
+2,24/+1,58 da rotacao v positivo/giro sem perder o caso caro
(original v negativo/estoque, +9,42) nem as bases da escala x2
v negativo (+1,45/+3,54/+2,88).
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, V_NEG, V_POS
from bilateral_probe import choose_arm
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from level_guard import (B_REF, HONEST, K_OBS, REPS, SIGMA,
                         SIGMA_OBS_PP, alloc_fixed_order, probe_order)
from peak_fine import COARSE, P
from probe_learn import evaluate
from shrunk_budget import smallest_root
from tax_bases import BASES, metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "dual_guard_2026-12-15.json")
RULES = ("bilateral_pico", "dupla_giro2", "dupla_giro5",
         "dupla_canario5", "dupla_canario8", "dupla_canario11",
         "canario8_solo", "oraculo_viabilidade", "ex_post_bilateral")


def step_data2(cache, base, true_a, vs, order, b, ref0):
    key = (tuple(order), b)
    if key not in cache:
        s = alloc_fixed_order(b, P, list(order), true_a)
        gain, feas = evaluate(base, s, true_a, vs, b, ref0)
        rate = smallest_root(base, s, true_a, vs, b,
                             BASES[base][1], n=40)
        if rate is None:
            cache[key] = {"B": b, "ganho": 0.0, "viavel": False,
                          "sem_raiz": True}
        else:
            m = metrics(base, s, true_a, vs, rate)
            cache[key] = {"B": b, "ganho": gain, "viavel": feas,
                          "sem_raiz": False,
                          "ret_true": m["ret_necessidade_pct"],
                          "giro_true": m["giro_retido_pct"],
                          "ret_tipo_true": m["retencao_por_tipo_pct"]}
    return cache[key]


def apply_guard(steps, base_ret, base_giro, base_tipo, first, rule):
    peak = base_ret
    prev_gain, prev_b, prev_feas, seen = 0.0, 0.0, True, 0
    for st in steps:
        if rule == "ex_post_bilateral":
            continue
        if st["sem_raiz"]:
            return prev_gain, prev_b, prev_feas, seen
        seen += 1
        if rule == "oraculo_viabilidade" and not st["viavel"]:
            return prev_gain, prev_b, prev_feas, seen
        canario = max(base_tipo[i] - st["obs_tipo"][i]
                      for i in range(4) if i != first)
        giro_queda = base_giro - st["obs_giro"]
        pico = st["obs"] < peak - 0.5
        trig = {
            "bilateral_pico": pico,
            "dupla_giro2": pico or giro_queda > 2,
            "dupla_giro5": pico or giro_queda > 5,
            "dupla_canario5": pico or canario > 5,
            "dupla_canario8": pico or canario > 8,
            "dupla_canario11": pico or canario > 11,
            "canario8_solo": canario > 8,
            "oraculo_viabilidade": False,
        }[rule]
        if trig:
            return prev_gain, prev_b, prev_feas, seen
        peak = max(peak, st["obs"])
        prev_gain, prev_b, prev_feas = st["ganho"], st["B"], st["viavel"]
    if rule == "ex_post_bilateral":
        best = max(steps, key=lambda st: st["ganho"])
        return best["ganho"], best["B"], best["viavel"], 0
    return prev_gain, prev_b, prev_feas, seen


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_grossa_B": COARSE, "B_ref_sonda": B_REF,
           "fracao_sonda": P, "sigma_sonda": SIGMA,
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
                arm_cache = {}
                rng = random.Random(
                    hash((nome, v_nome, base, P, "guarda-dupla"))
                    & 0xFFFFFFFF)
                per_rule = {r: {"ganhos": [], "B_parada": [],
                                "inviavel": 0} for r in RULES}
                for _ in range(REPS):
                    def obs_mean(x):
                        return statistics.mean(
                            x + rng.gauss(0, SIGMA_OBS_PP)
                            for _ in range(K_OBS))
                    base_ret = obs_mean(ref0["ret_necessidade_pct"])
                    base_giro = obs_mean(ref0["giro_retido_pct"])
                    base_tipo = [obs_mean(x) for x in
                                 ref0["retencao_por_tipo_pct"]]
                    ordem = probe_order(P, true_a, vs, rng)
                    arms = [ordem, list(reversed(ordem))]
                    idx = choose_arm(arm_cache, base, true_a, vs, arms,
                                     ref0, rng)
                    order = arms[idx]
                    steps = []
                    for b in COARSE:
                        d = dict(step_data2(cache, base, true_a, vs,
                                            order, b, ref0))
                        if not d["sem_raiz"]:
                            d["obs"] = obs_mean(d["ret_true"])
                            d["obs_giro"] = obs_mean(d["giro_true"])
                            d["obs_tipo"] = [obs_mean(x) for x in
                                             d["ret_tipo_true"]]
                        steps.append(d)
                    for rule in RULES:
                        g, bp, feas, _seen = apply_guard(
                            steps, base_ret, base_giro, base_tipo,
                            order[0], rule)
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
        "Guarda dupla sobre bilateral p10: pico0.5 OU queda de giro "
        "observado vs B=0 (2/5 p.p.) OU canario (maior queda de "
        "retencao dos tipos nao-primeiros vs B=0; 5/8/11 p.p.). "
        "Giro observado sobe acima da base mesmo inviavel (subsidio "
        "mascara a taxa). Mesmo lote k=5 mede retencao/giro/tipos. "
        "Inviavel conta 0. Sorteio novo: nao reproduz 03:13.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
