"""BitChem rodada 2026-12-15 04:13 -03: robustez do canario.

Proximo passo de 03:43: (a) ruido de observacao maior (2-3 p.p.) e
deriva exogena da linha de base entre B=0 e os degraus; (b) canario
pre-declarado unico (tipo de maior retencao-base observada entre os
nao-primeiros) contra o maximo entre tipos, que tem vies de selecao
pelo ruido. Contingencia declarada em 03:43: se a deriva derrubar o
canario, testar canario diferencial (queda do nao-subsidiado menos
queda media) -- entra desde o inicio como braco, limiares varridos.

Definicoes (mesma regua de 03:43): 4 mundos x v pos/neg x bases
giro/estoque/saida, bilateral p10 (sonda e selecao de braco com ruido
de referencia de 1 p.p., FIXOS entre cenarios: isola a observacao da
guarda), grade grossa B=0,02..0,08, pico0.5, k=5 observacoes por
degrau, viavel = raiz no teto e perda de giro <=5 p.p.; inviavel
conta 0; sem raiz para e reverte; 40 replicacoes; sorteio novo.
Semente pareada entre cenarios (mesmos sorteios subjacentes; so
sigma/deriva mudam), para a comparacao entre cenarios nao misturar
sorteio novo. Cenarios de observacao da guarda (hipotese declarada):
- sigma_obs em {1, 2, 3} p.p. por observacao (media de k=5: ruido
  efetivo 0,45/0,89/1,34 p.p.), deriva 0;
- deriva exogena em {-4, -8} p.p. com sigma=1: choque comum de
  retencao aplicado SO as observacoes dos degraus (agregada e por
  tipo), depois da linha de base e da selecao de braco -- um choque
  de v entre a linha de base e a escalada, sem culpa da taxa.
Regras (todas pico0.5 OU sinal, exceto a referencia):
- pico (referencia de 03:43);
- dupla_max8: maior queda entre nao-primeiros > 8 p.p. (vencedora);
- dupla_pre8: queda do canario unico pre-declarado (maior retencao
  base OBSERVADA entre nao-primeiros, escolhido antes dos degraus)
  > 8 p.p.;
- dupla_dif4/dif6 e dif6_solo: (maior queda entre nao-primeiros)
  menos (queda media dos nao-primeiros) > 4/6 p.p. Correcao de
  premissa por diagnostico deterministico: a media dos 4 tipos
  inclui o subsidiado, cuja retencao SOBE, e o diferencial ja nasce
  grande no degrau viavel (rotacao pos/giro B=0,02: 7,9 p.p.; escala
  x2 neg/estoque B=0,06 viavel: 7,2) -- media dos nao-primeiros da
  3,4 e 0,9 nos mesmos degraus, e 9,5 no inviavel da rotacao.
  dif6_solo tira o pico, que tambem e sensivel a deriva (compara
  com a linha de base pre-choque), para isolar o sinal;
- dupla_did8: coorte testemunha (controle sem taxa nem subsidio,
  observada nos degraus com o mesmo k; linha de base do controle =
  linha de base agregada observada) estima a deriva comum, e a
  guarda dupla (pico + canario8) roda sobre as series AJUSTADAS
  pela deriva estimada (diferenca-em-diferencas). Custo declarado:
  manter uma coorte fora do tratamento e observa-la;
- ex_post_bilateral (teto de dose sobre o braco escolhido).
Criterio pre-registrado (03:43): manter a rotacao v positivo/giro
perto do ex post sem perder o caso caro (original v negativo/estoque).
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, V_NEG, V_POS
from bilateral_probe import choose_arm
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from dual_guard import step_data2
from level_guard import B_REF, HONEST, K_OBS, REPS, SIGMA, probe_order
from peak_fine import COARSE, P
from tax_bases import metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "canary_robust_2026-12-15.json")
SCENARIOS = {"sigma1": (1.0, 0.0), "sigma2": (2.0, 0.0),
             "sigma3": (3.0, 0.0), "deriva-4": (1.0, -4.0),
             "deriva-8": (1.0, -8.0)}
RULES = ("pico", "dupla_max8", "dupla_pre8", "dupla_dif4",
         "dupla_dif6", "dif6_solo", "dupla_did8",
         "ex_post_bilateral")


def apply_guard(steps, base_ret, base_tipo, first, pre, rule):
    peak = base_ret
    prev_gain, prev_b, prev_feas = 0.0, 0.0, True
    for st in steps:
        if rule == "ex_post_bilateral":
            continue
        if st["sem_raiz"]:
            return prev_gain, prev_b, prev_feas
        quedas = [base_tipo[i] - st["obs_tipo"][i] for i in range(4)]
        can_max = max(quedas[i] for i in range(4) if i != first)
        nf = [quedas[i] for i in range(4) if i != first]
        dif = can_max - statistics.mean(nf)
        pico = st["obs"] < peak - 0.5
        # DiD: deriva estimada pela coorte testemunha neste degrau
        drift_est = st["obs_controle"] - base_ret
        pico_adj = (st["obs"] - drift_est) < peak - 0.5
        can_adj = can_max + drift_est
        trig = {
            "pico": pico,
            "dupla_max8": pico or can_max > 8,
            "dupla_pre8": pico or quedas[pre] > 8,
            "dupla_dif4": pico or dif > 4,
            "dupla_dif6": pico or dif > 6,
            "dif6_solo": dif > 6,
            "dupla_did8": pico_adj or can_adj > 8,
        }[rule]
        if trig:
            return prev_gain, prev_b, prev_feas
        peak = max(peak, st["obs"] - drift_est
                   if rule == "dupla_did8" else st["obs"])
        prev_gain, prev_b, prev_feas = st["ganho"], st["B"], st["viavel"]
    if rule == "ex_post_bilateral":
        best = max(steps, key=lambda st: st["ganho"])
        return best["ganho"], best["B"], best["viavel"]
    return prev_gain, prev_b, prev_feas


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_grossa_B": COARSE, "B_ref_sonda": B_REF,
           "fracao_sonda": P, "sigma_sonda": SIGMA,
           "k_obs_por_degrau": K_OBS, "replicacoes_ruido": REPS,
           "cenarios": {k: {"sigma_obs_pp": v[0], "deriva_pp": v[1]}
                        for k, v in SCENARIOS.items()},
           "mundos": {}}
    totals = {sc: {r: [] for r in RULES} for sc in SCENARIOS}
    infeas = {sc: {r: [] for r in RULES} for sc in SCENARIOS}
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
                bentry = {}
                for sc, (sigma, drift) in SCENARIOS.items():
                    rng = random.Random(
                        hash((nome, v_nome, base, P, "canario-robusto"))
                        & 0xFFFFFFFF)
                    per_rule = {r: {"ganhos": [], "B_parada": [],
                                    "inviavel": 0} for r in RULES}
                    for _ in range(REPS):
                        def obs_mean(x):
                            return statistics.mean(
                                x + rng.gauss(0, sigma)
                                for _ in range(K_OBS))
                        base_ret = obs_mean(ref0["ret_necessidade_pct"])
                        base_tipo = [obs_mean(x) for x in
                                     ref0["retencao_por_tipo_pct"]]
                        ordem = probe_order(P, true_a, vs, rng)
                        arms = [ordem, list(reversed(ordem))]
                        idx = choose_arm(arm_cache, base, true_a, vs,
                                         arms, ref0, rng)
                        order = arms[idx]
                        first = order[0]
                        pre = max((i for i in range(4) if i != first),
                                  key=lambda i: base_tipo[i])
                        steps = []
                        for b in COARSE:
                            d = dict(step_data2(cache, base, true_a, vs,
                                                order, b, ref0))
                            if not d["sem_raiz"]:
                                d["obs"] = obs_mean(
                                    d["ret_true"] + drift)
                                d["obs_tipo"] = [
                                    obs_mean(x + drift)
                                    for x in d["ret_tipo_true"]]
                                d["obs_controle"] = obs_mean(
                                    ref0["ret_necessidade_pct"] + drift)
                            steps.append(d)
                        for rule in RULES:
                            g, bp, feas = apply_guard(
                                steps, base_ret, base_tipo, first, pre,
                                rule)
                            per_rule[rule]["ganhos"].append(g)
                            per_rule[rule]["B_parada"].append(bp)
                            if bp > 0 and not feas:
                                per_rule[rule]["inviavel"] += 1
                    sentry = {}
                    for rule in RULES:
                        gs = per_rule[rule]["ganhos"]
                        totals[sc][rule].append(statistics.mean(gs))
                        infeas[sc][rule].append(
                            per_rule[rule]["inviavel"] / REPS)
                        sentry[rule] = {
                            "ganho_medio_pp": round(
                                statistics.mean(gs), 2),
                            "B_parada_medio": round(statistics.mean(
                                per_rule[rule]["B_parada"]), 3),
                            "frac_pouso_inviavel": round(
                                per_rule[rule]["inviavel"] / REPS, 2)}
                    bentry[sc] = sentry
                    print(nome, v_nome, base, sc,
                          {r: sentry[r]["ganho_medio_pp"]
                           for r in RULES})
                entry[v_nome]["bases"][base] = bentry
        res["mundos"][nome] = entry
    res["resumo_24_combinacoes"] = {
        sc: {r: {"soma_ganhos_medios_pp": round(sum(totals[sc][r]), 1),
                 "combinacoes_maior_1pp": sum(x > 1
                                             for x in totals[sc][r]),
                 "frac_media_pouso_inviavel": round(
                     statistics.mean(infeas[sc][r]), 3)}
             for r in RULES}
        for sc in SCENARIOS}
    res["nota"] = (
        "Robustez do canario8: sigma de observacao da guarda 1/2/3 "
        "p.p. e deriva exogena comum -4/-8 p.p. nos degraus (sonda e "
        "selecao de braco fixas em 1 p.p.). Canario pre-declarado = "
        "maior retencao base observada entre nao-primeiros. "
        "Diferencial = maior queda nao-primeira menos queda media "
        "dos nao-primeiros. DiD = guarda dupla ajustada pela deriva "
        "estimada numa coorte testemunha sem tratamento. "
        "Inviavel conta 0. Sorteio novo: nao reproduz 03:43.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
