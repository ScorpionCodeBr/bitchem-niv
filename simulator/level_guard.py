"""BitChem rodada 2026-12-15 01:13 -03: guarda de nivel com paciencia.

Proximo passo de 00:43: as guardas de giro e de marginal reprovaram
por medicao (giro pune o objetivo; derivada de degrau pequeno e menor
que o ruido). Pergunta: parar so quando o NIVEL do repositório
(retencao por necessidade observada, media de k observacoes por
degrau) cai abaixo da linha de base observada em B=0 por um limiar
declarado, com degraus maiores e ordem da sonda fixada uma unica vez,
recupera quanto do ganho ex post?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua: 4 mundos x v pos/neg x bases giro/estoque/saida,
  taxa = menor raiz no teto realista arrecadando B, viavel = raiz no
  teto e perda de giro <=5 p.p. contra a mesma alocacao sem taxa.
  Ganho = retencao por necessidade contra B=0 sem taxa; inviavel
  conta 0 (protocolo reverte). O protocolo nunca ve o contrafactual
  sem taxa nem a perda de giro que define viabilidade.
- SONDA UNICA: ordem estimada uma so vez, com sonda de fracao p de
  B_ref=0,02 %/estoque, sigma=1 p.p., alfa fresco (como 00:13). Para
  cada B, a alocacao mantem a tranche igualitaria p*B e concentra o
  restante na ORDEM FIXA (sem re-sonda: corrige a ressalva pessimista
  de 00:43). Teto fisico s_i <= alfa_verdadeiro_i * BRUTO.
- ESCALADA: degraus de 0,02 %/estoque: B = 0,02/0,04/0,06/0,08.
- OBSERVACAO COM PACIENCIA: em B=0 e em cada degrau, k=5 observacoes
  do nivel de retencao por necessidade, ruido gaussiano de 1 p.p.
  cada; o protocolo usa a media (ruido efetivo ~0,45 p.p.).
- REGRAS (disparo em B reverte ao degrau anterior; sem raiz no teto
  tambem para e reverte): nivel0.5 / nivel1.0: media observada do
  degrau < media da linha de base - limiar (p.p.). Referencias na
  mesma trajetoria: sem_guarda (vai ate 0,08 ou sem raiz),
  B_fixo_0.04, melhor_B_ex_post (oraculo de parada na grade grossa).
- p em {10%, 25%}; 40 replicacoes de ruido por combinacao; regras
  sobre a mesma trajetoria observada.
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS, onus
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from internal_discount import retention
from probe_learn import BRUTO, evaluate
from shrunk_budget import smallest_root
from tax_bases import BASES, metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "level_guard_2026-12-15.json")
HONEST = ("giro", "estoque", "saida")
B_GRID = [0.02, 0.04, 0.06, 0.08]
B_REF = 0.02
PROBE_FRACS = (0.10, 0.25)
SIGMA = 0.01          # ruido da sonda (fracao de retencao)
SIGMA_OBS_PP = 1.0    # ruido de cada observacao de nivel (p.p.)
K_OBS = 5
REPS = 40
RULES = ("nivel0.5", "nivel1.0", "sem_guarda", "B_fixo_0.04",
         "melhor_B_ex_post")


def probe_order(p, true_a, vs, rng):
    """Ordem fixa: margem estimada pela sonda unica em B_REF."""
    s = [p * B_REF / (4 * TYPES[i][0]) for i in range(4)]
    m_est = []
    for i in range(4):
        ret_base = retention(onus(true_a[i]), vs[i]) + rng.gauss(0, SIGMA)
        ret_probe = (retention(onus(true_a[i]) - s[i], vs[i])
                     + rng.gauss(0, SIGMA))
        m_est.append(true_a[i] * (ret_probe - ret_base) / s[i])
    return sorted(range(4), key=lambda j: -m_est[j])


def alloc_fixed_order(b, p, order, true_a):
    s = [p * b / (4 * TYPES[i][0]) for i in range(4)]
    rest = (1 - p) * b
    for i in order:
        room = (true_a[i] * BRUTO - s[i]) * TYPES[i][0]
        add = min(rest, max(room, 0.0))
        s[i] += add / TYPES[i][0]
        rest -= add
        if rest <= 1e-12:
            break
    return s


def trajectory(base, true_a, vs, p, ref0, rng):
    order = probe_order(p, true_a, vs, rng)
    base_mean = statistics.mean(
        ref0["ret_necessidade_pct"] + rng.gauss(0, SIGMA_OBS_PP)
        for _ in range(K_OBS))
    steps = []
    for b in B_GRID:
        s = alloc_fixed_order(b, p, order, true_a)
        gain, feas = evaluate(base, s, true_a, vs, b, ref0)
        rate = smallest_root(base, s, true_a, vs, b, BASES[base][1], n=40)
        if rate is None:
            steps.append({"B": b, "ganho": 0.0, "viavel": False,
                          "sem_raiz": True, "obs_ret_media": None})
            continue
        m = metrics(base, s, true_a, vs, rate)
        obs = statistics.mean(
            m["ret_necessidade_pct"] + rng.gauss(0, SIGMA_OBS_PP)
            for _ in range(K_OBS))
        steps.append({"B": b, "ganho": gain, "viavel": feas,
                      "sem_raiz": False, "obs_ret_media": obs})
    return base_mean, steps


def apply_rule(rule, base_mean, steps):
    if rule == "melhor_B_ex_post":
        best = max(steps, key=lambda st: st["ganho"])
        return best["ganho"], best["B"]
    if rule == "B_fixo_0.04":
        st = [x for x in steps if x["B"] == 0.04][0]
        return st["ganho"], 0.04
    thresh = {"nivel0.5": 0.5, "nivel1.0": 1.0}.get(rule)
    prev_gain, prev_b = 0.0, 0.0
    for st in steps:
        if st["sem_raiz"]:
            return prev_gain, prev_b
        if thresh is not None and st["obs_ret_media"] < base_mean - thresh:
            return prev_gain, prev_b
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
                        hash((nome, v_nome, base, p, "nivel"))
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
        "Ordem da sonda fixada uma unica vez (sonda em B_ref=0,02); "
        "degraus de 0,02; nivel observado = media de k=5 observacoes "
        "com ruido de 1 p.p. cada. Disparo reverte ao degrau anterior; "
        "inviavel conta 0. Grade grossa: o ex post aqui nao e "
        "comparavel 1:1 com a grade fina de 00:43.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res["resumo_24_combinacoes"], indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
