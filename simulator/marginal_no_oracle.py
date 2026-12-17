"""BitChem rodada 2026-12-14 23:43 -03: alocador por margem SEM oraculo.

Proximo passo de 23:13: o alocador guloso por margem liquida virou o
sinal em metade das combinacoes, mas escolhia o tipo com alfa e v
VERDADEIROS (oraculo) e concentrava tudo num tipo (triagem, nao
cobertura). Pergunta: o ganho sobrevive quando o protocolo decide no
mundo ACREDITADO -- alfa = sinal de janela (sig_a de cada mundo) e v
estimado -- e o resultado e medido no mundo verdadeiro?

Definicoes declaradas (hipotese, marco zero):
- Mesma regua de 23:13: 4 mundos x v pos/neg, bases honestas
  (giro/estoque/saida), B em passos de 0,001%/estoque ate
  atual+piso c=20%, taxa = menor raiz dentro do teto realista,
  viavel = raiz no teto e perda de giro <=5 p.p. contra a mesma
  alocacao sem taxa (medido no mundo verdadeiro).
- Crenca sobre v, tres cenarios: CORRETA (sinal certo -- teto
  otimista, protocolo nao ve v), PLANA (v igual para todos, media
  0,275 -- ignorancia neutra) e INVERTIDA (sinal errado -- caso
  adversarial pedido em 23:13).
- A cada passo o guloso maximiza a retencao ponderada por
  necessidade ACREDITADA, com taxa acreditada (menor raiz no mundo
  acreditado). Teto fisico acreditado s_i <= alfa_sinal x BRUTO:
  se o sinal superestima alfa, o protocolo paga alem do onus
  verdadeiro -- desperdicio real, nao corrigido a posteriori.
- Realizado: mesma alocacao s, taxa = menor raiz no mundo
  VERDADEIRO para arrecadar o mesmo B; sem raiz no teto = inviavel
  naquele B (a taxa acreditada nao arrecada o prometido).
- Duas leituras de B: (a) melhor B viavel ex post (teto, ainda
  oraculo sobre quando parar); (b) regra de parada do protocolo:
  para no primeiro passo cujo ganho acreditado marginal <= 0.
  So (b) e desenho executavel sem oraculo.
- Referencia: ganho do oraculo de 23:13 no mesmo mundo/v/base.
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
       / "marginal_no_oracle_2026-12-14.json")
ORACLE = (BASE / "state" / "simulator_state"
          / "marginal_allocator_2026-12-14.json")
HONEST = ("giro", "estoque", "saida")
STEP = 0.001
BRUTO = 2.38
V_FLAT = [sum(V_POS) / 4.0] * 4


def believed_vs(cenario, vs_true):
    if cenario == "correta":
        return list(vs_true)
    if cenario == "plana":
        return list(V_FLAT)
    return V_NEG if vs_true is V_POS else V_POS  # invertida


def greedy_path_no_oracle(base, true_a, sig_a, vs_true, vs_belief, b_top):
    """Caminho guloso decidido na crenca; cada passo avaliado no
    mundo verdadeiro. Retorna lista de dicts por passo."""
    cap = BASES[base][1]
    caps_belief = [a * BRUTO for a in sig_a]
    s = [0.0] * 4
    path = []
    b = 0.0
    # retencao acreditada em B=0 (para a regra de parada)
    prev_belief = metrics(base, s, sig_a, vs_belief, 0.0)[
        "ret_necessidade_pct"]
    while b < b_top - 1e-12:
        db = min(STEP, b_top - b)
        best = None
        for i in range(4):
            if s[i] + db / TYPES[i][0] > caps_belief[i] + 1e-12:
                continue
            cand = list(s)
            cand[i] += db / TYPES[i][0]
            rate_b = smallest_root(base, cand, sig_a, vs_belief,
                                   b + db, cap, n=80)
            if rate_b is None:
                continue
            m_b = metrics(base, cand, sig_a, vs_belief, rate_b)
            if best is None or (m_b["ret_necessidade_pct"]
                                > best[3]["ret_necessidade_pct"]):
                best = (cand, i, rate_b, m_b)
        if best is None:
            break
        cand, tipo, rate_b, m_b = best
        marginal_belief = m_b["ret_necessidade_pct"] - prev_belief
        s = cand
        b += db
        # realizado no mundo verdadeiro
        rate_t = smallest_root(base, s, true_a, vs_true, b, cap, n=80)
        m_t = (metrics(base, s, true_a, vs_true, rate_t)
               if rate_t is not None else None)
        m_t0 = metrics(base, s, true_a, vs_true, 0.0)
        feas = (m_t is not None
                and m_t0["giro_retido_pct"] - m_t["giro_retido_pct"]
                <= 5.0)
        path.append({
            "B_pct_estoque": round(b, 4), "tipo_escolhido": tipo + 1,
            "s_por_tipo": [round(x, 4) for x in s],
            "taxa_acreditada_pct": round(rate_b, 4),
            "ret_nec_acreditada_pct": m_b["ret_necessidade_pct"],
            "ganho_marginal_acreditado_pp": round(marginal_belief, 3),
            "taxa_realizada_pct": (round(rate_t, 4)
                                   if rate_t is not None else None),
            "com_taxa_verdadeiro": m_t,
            "mesma_alocacao_sem_taxa": m_t0,
            "viavel": feas})
        prev_belief = m_b["ret_necessidade_pct"]
        if marginal_belief <= 0:
            path[-1]["parada_protocolo"] = True
            break
    return path


def summarize(path, ref0):
    feas = [p for p in path if p["viavel"]]
    out = {"passos": len(path), "passos_viaveis": len(feas),
           "passos_sem_raiz_verdadeira": sum(
               1 for p in path if p["taxa_realizada_pct"] is None)}
    if feas:
        bb = max(feas, key=lambda p: p["com_taxa_verdadeiro"][
            "ret_necessidade_pct"])
        out["melhor_B_ex_post"] = {
            "B_pct_estoque": bb["B_pct_estoque"],
            "s_por_tipo": bb["s_por_tipo"],
            "ganho_necessidade_vs_B0_pp": round(
                bb["com_taxa_verdadeiro"]["ret_necessidade_pct"]
                - ref0["ret_necessidade_pct"], 1),
            "pior_tipo_pct": bb["com_taxa_verdadeiro"]["pior_tipo_pct"],
            "retencao_por_tipo_pct": bb["com_taxa_verdadeiro"][
                "retencao_por_tipo_pct"]}
    # regra de parada: ultimo passo antes do marginal <=0 (ou o
    # proprio, se for o primeiro); se nunca parou, B maximo do caminho
    stop = None
    for idx, p in enumerate(path):
        if p.get("parada_protocolo"):
            stop = path[idx - 1] if idx > 0 else None
            break
    if stop is None and path and not path[-1].get("parada_protocolo"):
        stop = path[-1]
    if stop is not None and stop["com_taxa_verdadeiro"] is not None:
        out["regra_parada_protocolo"] = {
            "B_pct_estoque": stop["B_pct_estoque"],
            "viavel": stop["viavel"],
            "s_por_tipo": stop["s_por_tipo"],
            "ganho_necessidade_vs_B0_pp": round(
                stop["com_taxa_verdadeiro"]["ret_necessidade_pct"]
                - ref0["ret_necessidade_pct"], 1),
            "pior_tipo_pct": stop["com_taxa_verdadeiro"][
                "pior_tipo_pct"]}
    elif stop is None:
        out["regra_parada_protocolo"] = {
            "B_pct_estoque": 0.0,
            "nota": "primeiro passo ja tem ganho acreditado <=0; "
                    "protocolo nao comeca",
            "ganho_necessidade_vs_B0_pp": 0.0}
    else:
        out["regra_parada_protocolo"] = {
            "B_pct_estoque": stop["B_pct_estoque"],
            "viavel": False,
            "nota": "sem raiz verdadeira no B de parada"}
    return out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    oracle = json.loads(ORACLE.read_text())
    res = {"nanocosmo_rounds": state["rounds"],
           "orcamento_atual_pct_estoque": round(BUDGET, 4),
           "passo_pct_estoque": STEP, "mundos": {}}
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
                ora = oracle["mundos"][nome][v_nome][base].get(
                    "melhor_liquido", {})
                bentry = {"oraculo_2313_ganho_pp": ora.get(
                    "ganho_necessidade_vs_B0_pp"),
                    "oraculo_2313_B_pct": ora.get("B_pct_estoque"),
                    "crencas": {}}
                for cenario in ("correta", "plana", "invertida"):
                    path = greedy_path_no_oracle(
                        base, true_a, sig_a, vs,
                        believed_vs(cenario, vs), b_top)
                    summ = summarize(path, ref0)
                    summ["caminho"] = path
                    bentry["crencas"][cenario] = summ
                    print(nome, v_nome, base, cenario,
                          "oraculo", bentry["oraculo_2313_ganho_pp"],
                          "expost",
                          summ.get("melhor_B_ex_post", {}).get(
                              "ganho_necessidade_vs_B0_pp"),
                          "parada",
                          summ["regra_parada_protocolo"].get(
                              "ganho_necessidade_vs_B0_pp"),
                          "B_parada",
                          summ["regra_parada_protocolo"].get(
                              "B_pct_estoque"),
                          "sem_raiz",
                          summ["passos_sem_raiz_verdadeira"])
                entry[v_nome]["bases"][base] = bentry
        res["mundos"][nome] = entry
    res["nota"] = (
        "Decisao no mundo acreditado (alfa do sinal, v por cenario), "
        "resultado no mundo verdadeiro. Melhor B ex post ainda e "
        "oraculo sobre quando parar; so a regra de parada e desenho "
        "executavel. Teto fisico acreditado pode pagar alem do onus "
        "verdadeiro quando o sinal superestima alfa.")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
