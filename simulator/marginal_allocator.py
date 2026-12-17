"""BitChem rodada 2026-12-14 23:13 -03: alocador conjunto por margem.

Proximo passo de 22:43: encolher B com o alocador vigente (sinal/piso)
e liquido-negativo em qualquer escala, mas o alocador ficou fixo.
Pergunta: um alocador que mira a margem certa -- cada incremento de B
vai ao tipo de maior ganho LIQUIDO de retencao ponderada por
necessidade, ja descontada a perda da taxa que financia o incremento
-- vira o sinal do autofinanciamento interno?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua de 21:43-22:43: 4 mundos x v pos/neg, bases honestas
  (giro/estoque/saida), tetos realistas de 22:13, taxa = menor raiz
  que arrecada exatamente B, custo abate v, retencao responde.
- Alocador marginal (guloso): B cresce em passos de 0,001%/estoque
  ate atual+piso c=20%; a cada passo, testa dar o incremento a cada
  tipo e fica com o que maximiza ret_necessidade COM taxa. Sem piso
  c, sem teto de concentracao de 40% (concentrar e o ponto do teste);
  teto fisico s_i <= alfa_i x BRUTO (nao subsidia alem do onus bruto).
- Guloso nao e otimo global: se nem ele virar o sinal, fica a ressalva
  declarada; se virar, o ganho e piso do otimo, nao teto.
- Referencias: B=0 sem taxa; alocador vigente no mesmo B (22:43);
  alocador marginal SEM taxa no mesmo B (pagador externo ideal com
  alocacao otima de margem -- separa ganho de alocacao de perda da taxa).
- Viabilidade: raiz dentro do teto realista e perda de giro <=5 p.p.
  contra a mesma alocacao sem taxa (criterio de 22:43).
"""
import json
from pathlib import Path

from auction_heterogeneity import BUDGET, TYPES, V_NEG, V_POS
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from shrunk_budget import smallest_root
from tax_bases import BASES, metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "marginal_allocator_2026-12-14.json")
HONEST = ("giro", "estoque", "saida")
STEP = 0.001
BRUTO = 2.38  # caps() de auction_heterogeneity: alfa x 2,38


def greedy_path(base, true_a, vs, b_top):
    """Retorna lista de (B, s, rate, metrics_com_taxa, metrics_sem_taxa)
    ao longo do caminho guloso; para quando nao ha raiz no teto."""
    cap = BASES[base][1]
    caps = [a * BRUTO for a in true_a]
    s = [0.0] * 4
    path = []
    b = 0.0
    while b < b_top - 1e-12:
        db = min(STEP, b_top - b)
        best = None
        for i in range(4):
            if s[i] + db / TYPES[i][0] > caps[i] + 1e-12:
                continue
            cand = list(s)
            cand[i] += db / TYPES[i][0]
            rate = smallest_root(base, cand, true_a, vs, b + db, cap,
                                 n=200)
            if rate is None:
                continue
            m = metrics(base, cand, true_a, vs, rate)
            if best is None or (m["ret_necessidade_pct"]
                                > best[2]["ret_necessidade_pct"]):
                best = (cand, rate, m)
        if best is None:
            break
        s, rate, m = best
        b += db
        path.append((round(b, 4), list(s), rate, m,
                     metrics(base, s, true_a, vs, 0.0)))
    return path


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "passo_pct_estoque": STEP, "mundos": {}}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        _, floor20, _ = alloc_cov(signal, true_a, sig_a, 0.20)
        b_top = BUDGET + floor20
        s0, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, 0.0)
        entry = {"custo_piso_c20_pct_estoque": round(floor20, 4)}
        for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
            ref0 = metrics("giro", s0, true_a, vs, 0.0)
            entry[v_nome] = {"ref_B0_sem_taxa": ref0}
            for base in HONEST:
                path = greedy_path(base, true_a, vs, b_top)
                feas = [(b, s, rate, m, m0) for b, s, rate, m, m0 in path
                        if m0["giro_retido_pct"] - m["giro_retido_pct"]
                        <= 5.0]
                out = {"passos_com_raiz": len(path),
                       "B_max_com_raiz_pct": path[-1][0] if path else 0.0,
                       "passos_viaveis": len(feas)}
                if feas:
                    # melhor liquido viavel e primeiro passo (derivada)
                    bb, bs, brate, bm, bm0 = max(
                        feas, key=lambda x: x[3]["ret_necessidade_pct"])
                    # alocador vigente no mesmo B, mesma base/taxa
                    s_old, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, bb)
                    rate_old = smallest_root(base, s_old, true_a, vs, bb,
                                             BASES[base][1], n=200)
                    m_old = (metrics(base, s_old, true_a, vs, rate_old)
                             if rate_old is not None else None)
                    out["melhor_liquido"] = {
                        "B_pct_estoque": bb,
                        "taxa_pct": round(brate, 4),
                        "s_por_tipo": [round(x, 4) for x in bs],
                        "com_taxa": bm,
                        "mesma_alocacao_sem_taxa": bm0,
                        "ganho_necessidade_vs_B0_pp": round(
                            bm["ret_necessidade_pct"]
                            - ref0["ret_necessidade_pct"], 1),
                        "ganho_giro_vs_B0_pp": round(
                            bm["giro_retido_pct"]
                            - ref0["giro_retido_pct"], 1),
                        "alocador_vigente_mesmo_B": m_old,
                        "ganho_vs_vigente_pp": (
                            round(bm["ret_necessidade_pct"]
                                  - m_old["ret_necessidade_pct"], 1)
                            if m_old else None)}
                    fb, _, frate, fm, _ = feas[0]
                    out["primeiro_passo"] = {
                        "B_pct_estoque": fb, "taxa_pct": round(frate, 4),
                        "ganho_necessidade_vs_B0_pp": round(
                            fm["ret_necessidade_pct"]
                            - ref0["ret_necessidade_pct"], 2)}
                    # B viavel maximo e seu liquido
                    lb, _, lrate, lm, _ = feas[-1]
                    out["B_max_viavel"] = {
                        "B_pct_estoque": lb, "taxa_pct": round(lrate, 4),
                        "ganho_necessidade_vs_B0_pp": round(
                            lm["ret_necessidade_pct"]
                            - ref0["ret_necessidade_pct"], 1),
                        "com_taxa": lm}
                entry[v_nome][base] = out
                ml = out.get("melhor_liquido", {})
                print(nome, v_nome, base,
                      "Bmax_raiz", out["B_max_com_raiz_pct"],
                      "viaveis", out["passos_viaveis"],
                      "melhorB", ml.get("B_pct_estoque"),
                      "ganho_pp", ml.get("ganho_necessidade_vs_B0_pp"),
                      "vs_vigente", ml.get("ganho_vs_vigente_pp"),
                      "s", ml.get("s_por_tipo"))
        res["mundos"][nome] = entry
    res["nota"] = (
        "Alocador guloso por margem liquida, sem piso nem teto de "
        "concentracao, teto fisico alfa x BRUTO. Guloso nao e otimo "
        "global: ganho positivo e piso do otimo; ganho negativo nao "
        "prova impossibilidade, prova que a margem gulosa nao basta.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
