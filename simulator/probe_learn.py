"""BitChem rodada 2026-12-15 00:13 -03: sonda-e-aprende a margem.

Proximo passo de 23:43: a triagem por margem sem oraculo so sobrevive
num canto estreito (alfa fresco + sinal de v certo). Pergunta: gastar
uma fracao de B como SONDA em cada tipo, estimar a resposta marginal
de retencao observada e concentrar o restante no tipo de maior margem
estimada destrava o ganho nos mundos de sinal velho -- a um custo de
sonda menor que o ganho?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua: 4 mundos x v pos/neg, bases giro/estoque/saida, taxa =
  menor raiz no teto realista arrecadando B, viavel = raiz no teto e
  perda de giro <=5 p.p. contra a mesma alocacao sem taxa. Ganho =
  retencao ponderada por necessidade contra B=0 sem taxa.
- SONDA: fracao p de B dividida igualmente entre os 4 tipos
  (s_i = p*B/(4*w_i)). A sonda NAO e custo afundado: ela fica como
  primeira tranche do subsidio; o custo dela e so a ma alocacao
  (igualitaria em vez de concentrada). Ressalva otimista declarada:
  a observacao da sonda e limpa (sem a taxa incidindo durante a
  sonda); se a sonda fosse um periodo separado financiado pela taxa,
  o custo seria maior.
- ESTIMATIVA: m_i = alfa_i * (ret_obs_sonda - ret_obs_base)/s_sonda_i,
  com ruido gaussiano sigma (fracao de retencao) em cada observacao,
  independente. Dois cenarios de alfa: FRESCO (protocolo observa o
  fluxo de uso corrente durante a sonda) e SINAL (alfa velho da
  janela, como em 23:43). v nunca e observado: a derivada medida ja
  carrega o efeito de v.
- RESTANTE: (1-p)*B concentrado por ordem decrescente de m_i
  estimado, teto fisico s_i <= alfa_verdadeiro_i * BRUTO (onus bruto
  observavel pelo uso; declarado). Sem re-sonda: desenho de uma
  rodada so.
- B em grade 0,01..0,09 %/estoque. Duas leituras: B fixo = 0,05
  (perto do orcamento atual, ancora executavel) e melhor B ex post
  (teto, ainda oraculo sobre quando parar). Inviavel conta ganho 0
  na media (protocolo reverte), e a fracao viavel e reportada.
- Referencias: oraculo guloso de 23:13 no mesmo B (caminho
  recalculado) e a regra de parada sem oraculo de 23:43.
"""
import json
import random
import statistics
from pathlib import Path

from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS, onus
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from internal_discount import retention
from marginal_allocator import greedy_path
from shrunk_budget import smallest_root
from tax_bases import BASES, metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "probe_learn_2026-12-15.json")
NO_ORACLE = (BASE / "state" / "simulator_state"
             / "marginal_no_oracle_2026-12-14.json")
HONEST = ("giro", "estoque", "saida")
BRUTO = 2.38
B_GRID = [round(0.01 * k, 2) for k in range(1, 10)]
PROBE_FRACS = (0.10, 0.25, 0.50)
SIGMAS = (0.0, 0.01, 0.03)
REPS = 60


def evaluate(base, s, true_a, vs, b, ref0):
    """Ganho viavel (pp) ou 0 se inviavel; retorna (ganho, viavel)."""
    rate = smallest_root(base, s, true_a, vs, b, BASES[base][1], n=40)
    if rate is None:
        return 0.0, False
    m = metrics(base, s, true_a, vs, rate)
    m0 = metrics(base, s, true_a, vs, 0.0)
    if m0["giro_retido_pct"] - m["giro_retido_pct"] > 5.0:
        return 0.0, False
    return m["ret_necessidade_pct"] - ref0["ret_necessidade_pct"], True


def probe_alloc(b, p, true_a, sig_a, vs, sigma, alpha_src, rng):
    s = [p * b / (4 * TYPES[i][0]) for i in range(4)]
    alphas = true_a if alpha_src == "fresco" else sig_a
    m_est = []
    for i in range(4):
        ret_base = retention(onus(true_a[i]), vs[i])
        ret_probe = retention(onus(true_a[i]) - s[i], vs[i])
        if sigma > 0:
            ret_base += rng.gauss(0, sigma)
            ret_probe += rng.gauss(0, sigma)
        m_est.append(alphas[i] * (ret_probe - ret_base) / s[i])
    rest = (1 - p) * b
    for i in sorted(range(4), key=lambda j: -m_est[j]):
        room = (true_a[i] * BRUTO - s[i]) * TYPES[i][0]
        add = min(rest, max(room, 0.0))
        s[i] += add / TYPES[i][0]
        rest -= add
        if rest <= 1e-12:
            break
    return s, m_est


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    no_or = json.loads(NO_ORACLE.read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "grade_B": B_GRID, "fracoes_sonda": list(PROBE_FRACS),
           "sigmas_retencao": list(SIGMAS), "replicacoes_ruido": REPS,
           "mundos": {}}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        _, floor20, _ = alloc_cov(signal, true_a, sig_a, 0.20)
        b_top = BUDGET + floor20
        s0, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, 0.0)
        entry = {"alfa_verdadeiro": true_a, "alfa_sinal": sig_a}
        for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
            ref0 = metrics("giro", s0, true_a, vs, 0.0)
            entry[v_nome] = {"ref_B0_sem_taxa": ref0, "bases": {}}
            for base in HONEST:
                # oraculo guloso no mesmo B (caminho de 23:13)
                path = greedy_path(base, true_a, vs, b_top)
                oracle_at = {}
                for b in B_GRID:
                    cand = [x for x in path if abs(x[0] - b) < 0.0006]
                    if cand:
                        bb, bs, brate, bm, bm0 = cand[0]
                        feas = (bm0["giro_retido_pct"]
                                - bm["giro_retido_pct"] <= 5.0)
                        oracle_at[str(b)] = round(
                            bm["ret_necessidade_pct"]
                            - ref0["ret_necessidade_pct"], 1) if feas else 0.0
                    else:
                        oracle_at[str(b)] = None
                parada = (no_or["mundos"][nome][v_nome]["bases"][base]
                          ["crencas"]["plana"]["regra_parada_protocolo"])
                bentry = {"oraculo_mesmo_B_pp": oracle_at,
                          "sem_oraculo_parada_plana_pp": parada.get(
                              "ganho_necessidade_vs_B0_pp"),
                          "sonda": {}}
                for alpha_src in ("fresco", "sinal"):
                    for p in PROBE_FRACS:
                        for sigma in SIGMAS:
                            rng = random.Random(
                                hash((nome, v_nome, base, alpha_src,
                                      p, sigma)) & 0xFFFFFFFF)
                            per_b = {}
                            for b in B_GRID:
                                gains, feas_n = [], 0
                                reps = 1 if sigma == 0 else REPS
                                for _ in range(reps):
                                    s, _ = probe_alloc(
                                        b, p, true_a, sig_a, vs, sigma,
                                        alpha_src, rng)
                                    g, feas = evaluate(
                                        base, s, true_a, vs, b, ref0)
                                    gains.append(g)
                                    feas_n += feas
                                per_b[str(b)] = {
                                    "ganho_medio_pp": round(
                                        statistics.mean(gains), 2),
                                    "frac_viavel": round(feas_n / reps, 2),
                                    "frac_ganho_maior_1pp": round(
                                        sum(g > 1 for g in gains) / reps, 2)}
                            best_b = max(per_b, key=lambda k: per_b[k][
                                "ganho_medio_pp"])
                            key = f"{alpha_src}_p{p}_sigma{sigma}"
                            bentry["sonda"][key] = {
                                "por_B": per_b,
                                "B_fixo_0.05": per_b["0.05"],
                                "melhor_B_ex_post": {
                                    "B": float(best_b),
                                    **per_b[best_b]}}
                            print(nome, v_nome, base, key,
                                  "B.05", per_b["0.05"]["ganho_medio_pp"],
                                  "melhorB", best_b,
                                  per_b[best_b]["ganho_medio_pp"],
                                  "oraculo.05", oracle_at["0.05"])
                entry[v_nome]["bases"][base] = bentry
        res["mundos"][nome] = entry
    res["nota"] = (
        "Sonda fica como primeira tranche (custo = ma alocacao, nao "
        "afundado) e observacao limpa sem taxa durante a sonda: "
        "otimista declarado. Inviavel conta 0 na media. Melhor B ex "
        "post ainda e oraculo sobre quando parar; B fixo 0,05 e a "
        "ancora executavel.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
