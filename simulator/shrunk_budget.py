"""BitChem rodada 2026-12-14 22:43 -03: orcamento encolhido.

Proximo passo de 22:13: nenhuma base honesta (giro/estoque/saida)
financia o orcamento atual (0,0508%/estoque/ciclo) nem atual+piso
c=20% sem expulsar quem a cobertura quer reter; a entrada financia
pelo churn e fica fora. Pergunta invertida: qual B MAXIMO cada base
honesta financia dentro do teto realista declarado, perdendo no
maximo 5 p.p. de giro retido -- e o que esse B compra de cobertura?

Definicoes declaradas (hipotese, marco zero):
- Para cada B candidato, a alocacao e s(B) = alloc_cov composto,
  teto 40%, piso c=20% (se B < custo do piso, piso rateado, urgencia
  zero -- como 21:13). A taxa da base tem de arrecadar exatamente B
  (menor raiz <= teto realista de 22:13), com custo abatendo v e
  retencao respondendo (mesma regua de 21:43/22:13).
- "Perder <=5 p.p. de giro" = giro retido com taxa >= giro retido da
  MESMA alocacao s(B) sem taxa, menos 5 p.p. (dano da taxa isolado).
- O que B compra, liquido: retencao ponderada por necessidade
  (w_i x alfa_i) e giro retido COM taxa, comparados a (a) B=0 sem
  taxa (nada) e (b) B atual sem taxa (pagador externo ideal).
  Se o liquido ficar abaixo de (a), o esquema se autofinancia
  destruindo mais retencao do que a cobertura cria.
- Varredura B de 0 a atual+piso c=20% em passos de 0,0005%/estoque.
  B viavel pode nao ser intervalo (raiz some/aparece); reporta-se o
  maximo viavel e se ha buracos abaixo dele.
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, V_NEG, V_POS, onus
from concentration_composite import WORLDS, composite
from coverage_floor import alloc_cov
from tax_bases import BASES, metrics, revenue

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "shrunk_budget_2026-12-14.json")
HONEST = ("giro", "estoque", "saida")
MAX_LOSS_PP = 5.0
STEP = 0.0005


def smallest_root(base, s, true_alpha, vs, budget, cap, n=400):
    prev_t, prev_f = 0.0, -budget
    for k in range(1, n + 1):
        t = cap * k / n
        f = revenue(base, s, true_alpha, vs, t)[0] - budget
        if prev_f < 0 <= f:
            lo, hi, flo = prev_t, t, prev_f
            for _ in range(50):
                mid = (lo + hi) / 2
                fm = revenue(base, s, true_alpha, vs, mid)[0] - budget
                if (fm < 0) == (flo < 0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            return (lo + hi) / 2
        prev_t, prev_f = t, f
    return None


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "perda_maxima_giro_pp": MAX_LOSS_PP, "mundos": {}}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        _, floor20, _ = alloc_cov(signal, true_a, sig_a, 0.20)
        b_top = BUDGET + floor20
        entry = {"custo_piso_c20_pct_estoque": round(floor20, 4),
                 "atual_mais_piso_pct_estoque": round(b_top, 4)}
        # referencias: B=0 sem taxa; B atual sem taxa
        s0, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, 0.0)
        s_cur, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, BUDGET)
        for v_nome, vs in (("pos", V_POS), ("neg", V_NEG)):
            ref0 = metrics("giro", s0, true_a, vs, 0.0)
            ref_cur = metrics("giro", s_cur, true_a, vs, 0.0)
            entry[v_nome] = {"ref_B0_sem_taxa": ref0,
                             "ref_B_atual_sem_taxa": ref_cur}
            for base in HONEST:
                cap = BASES[base][1]
                feasible = []
                b = STEP
                while b <= b_top + 1e-9:
                    s, _, _ = alloc_cov(signal, true_a, sig_a, 0.20, b)
                    rate = smallest_root(base, s, true_a, vs, b, cap)
                    if rate is not None:
                        m = metrics(base, s, true_a, vs, rate)
                        m0 = metrics(base, s, true_a, vs, 0.0)
                        loss = m0["giro_retido_pct"] - m["giro_retido_pct"]
                        if loss <= MAX_LOSS_PP:
                            feasible.append((b, rate, m, m0, loss))
                    b += STEP
                if feasible:
                    # melhor liquido: B viavel que maximiza a retencao
                    # por necessidade COM taxa (pode ser menor que Bmax)
                    bb, brate, bm, _, bloss = max(
                        feasible, key=lambda x: x[2]["ret_necessidade_pct"])
                    best = {"B_pct_estoque": round(bb, 4),
                            "taxa_pct": round(brate, 4),
                            "perda_giro_pp": round(bloss, 1),
                            "com_taxa": bm,
                            "ganho_necessidade_vs_B0_pp": round(
                                bm["ret_necessidade_pct"]
                                - ref0["ret_necessidade_pct"], 1),
                            "ganho_giro_vs_B0_pp": round(
                                bm["giro_retido_pct"]
                                - ref0["giro_retido_pct"], 1)}
                    b, rate, m, m0, loss = feasible[-1]
                    gaps = round((b - STEP * len(feasible)) / STEP)
                    out = {
                        "B_max_viavel_pct_estoque": round(b, 4),
                        "B_max_sobre_atual_pct": round(100 * b / BUDGET, 1),
                        "taxa_pct": round(rate, 4),
                        "teto_realista_pct": cap,
                        "perda_giro_vs_mesma_alocacao_pp": round(loss, 1),
                        "com_taxa": m,
                        "mesma_alocacao_sem_taxa": m0,
                        "ganho_necessidade_vs_B0_pp": round(
                            m["ret_necessidade_pct"]
                            - ref0["ret_necessidade_pct"], 1),
                        "ganho_giro_vs_B0_pp": round(
                            m["giro_retido_pct"]
                            - ref0["giro_retido_pct"], 1),
                        "necessidade_vs_B_atual_externo_pp": round(
                            m["ret_necessidade_pct"]
                            - ref_cur["ret_necessidade_pct"], 1),
                        "cobertura_min_s_sobre_onus_sinal": round(min(
                            si / onus(a) for si, a in zip(
                                alloc_cov(signal, true_a, sig_a, 0.20, b)[0],
                                sig_a, strict=True)), 3),
                        "passos_inviaveis_abaixo_do_maximo": int(gaps),
                        "melhor_liquido_necessidade": best}
                else:
                    out = {"B_max_viavel_pct_estoque": 0.0}
                entry[v_nome][base] = out
                print(nome, v_nome, base, "Bmax",
                      out["B_max_viavel_pct_estoque"],
                      "taxa", out.get("taxa_pct"),
                      "perda", out.get("perda_giro_vs_mesma_alocacao_pp"),
                      "nec", out.get("com_taxa", {}).get(
                          "ret_necessidade_pct"),
                      "nec_B0", ref0["ret_necessidade_pct"],
                      "nec_atual_ext", ref_cur["ret_necessidade_pct"],
                      "giro", out.get("com_taxa", {}).get(
                          "giro_retido_pct"),
                      "giro_B0", ref0["giro_retido_pct"],
                      "melhorB", out.get("melhor_liquido_necessidade",
                                         {}).get("B_pct_estoque"),
                      "melhor_ganho_nec_pp", out.get(
                          "melhor_liquido_necessidade", {}).get(
                              "ganho_necessidade_vs_B0_pp"))
        res["mundos"][nome] = entry
    res["nota"] = (
        "B viavel exige menor raiz dentro do teto realista E perda de "
        "giro <=5 p.p. vs a mesma alocacao sem taxa. Cobertura liquida "
        "e comparada a B=0 e ao B atual pago por fora: autofinanciar "
        "so vale se o liquido superar B=0.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
