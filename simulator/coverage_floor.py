"""BitChem rodada 2026-12-14 21:13 -03: piso em unidade de cobertura.

Proximo passo de 20:43. Piso em participacao do orcamento e cosmetico:
espalhado sobre o estoque do tipo abandonado, vira s minusculo. A
promessa "cobertura para quem precisa sair" em unidade certa e
s_i >= c x onus_i. Perguntas: (1) c = 10%/20%/30% cabe no orcamento
atual (0,0508%/estoque/ciclo), quanto consome antes da urgencia e o
que sobra para giro, com composto + teto de 40%? (2) orcamento
endogeno: que taxa tau sobre o giro retido financiaria c = 20% sem
subsidio externo -- quem paga, e a taxa e plausivel frente as reguas
reais (taxa de troca 0,05-0,1%, antecipacao 1,19%/mes)?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13-20:43. O piso e calculado sobre o onus ESTIMADO pelo alfa do
sinal (janela de 60 dias), nao sobre o alfa verdadeiro -- e o que o
protocolo consegue observar; na rotacao com janela atrasada, o piso
promete cobertura ao tipo errado. Teto fisico s_i <= alfa_verdadeiro
x bruto e teto de concentracao de 40% do orcamento valem tambem na
fase do piso; se o piso nao cabe, ele e rateado proporcionalmente
(ninguem recebe o c prometido) e a urgencia recebe zero -- e essa a
medida de "nao cabe". Orcamento endogeno: receita = tau x volume de
giro retido (sum w_i g_i retencao_i, giros por ciclo); tau resolve
tau = B / volume(B) por ponto fixo, para B = orcamento atual e para
B = orcamento atual + custo integral do piso c=20% (piso por cima,
bolo de urgencia intacto).
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, BRUTO, TYPES, V_NEG, V_POS, onus
from concentration_composite import WORLDS, composite, metrics
from internal_discount import retention

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "coverage_floor_2026-12-14.json")
CAP = 0.40
CS = (0.0, 0.10, 0.20, 0.30)


def alloc_cov(signal, true_alpha, sig_alpha, c, budget=BUDGET):
    caps = [min(a * BRUTO, CAP * budget / TYPES[i][0])
            for i, a in enumerate(true_alpha)]
    want = [min(caps[i], c * onus(sig_alpha[i])) for i in range(4)]
    floor_cost = sum(TYPES[i][0] * want[i] for i in range(4))
    if floor_cost > budget:  # nao cabe: rateio proporcional
        k = budget / floor_cost
        return [x * k for x in want], floor_cost, 0.0
    s = list(want)
    rem = budget - floor_cost
    for i in sorted(range(4), key=lambda k: -signal[k]):
        add = min(caps[i] - s[i], rem / TYPES[i][0])
        if add > 0:
            s[i] += add
            rem -= TYPES[i][0] * add
        if rem <= 1e-12:
            break
    return s, floor_cost, rem


def retained_volume(s, true_alpha, vs):
    return sum(w * g * retention(onus(a) - si, v)
               for si, (w, g, _), a, v in zip(s, TYPES, true_alpha, vs, strict=True))


def tau_for_budget(signal, true_alpha, sig_alpha, c, budget):
    """Ponto fixo: tau (% por giro) tal que tau x volume = budget.
    Volume avaliado na alocacao que esse orcamento financia; iterar
    nao muda a alocacao (budget fixo), so reporta os dois mundos v."""
    s, floor_cost, _ = alloc_cov(signal, true_alpha, sig_alpha, c, budget)
    return {nome: round(budget / retained_volume(s, true_alpha, vs), 4)
            for nome, vs in (("pos", V_POS), ("neg", V_NEG))}, floor_cost


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "mundos": {}}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        entry = {"alfa_verdadeiro": true_a, "alfa_sinal": sig_a,
                 "onus_sinal_pct": [round(onus(a), 4) for a in sig_a],
                 "pisos_cobertura": {}}
        print(nome, "onus_sinal", entry["onus_sinal_pct"])
        for c in CS:
            s, floor_cost, rem = alloc_cov(signal, true_a, sig_a, c)
            m = metrics(s, true_a)
            m["custo_piso_pct_orcamento"] = round(100 * floor_cost / BUDGET, 1)
            m["cobertura_realizada_s_sobre_onus_verdadeiro"] = [
                round(si / onus(a), 3) for si, a in zip(s, true_a, strict=True)]
            entry["pisos_cobertura"][f"c{int(c*100)}"] = m
            print(" c", c, "custo_piso%", m["custo_piso_pct_orcamento"],
                  "giro", m["giro_pos_neg_pct"],
                  "nec", m["ret_necessidade_pos_pct"],
                  m["ret_necessidade_neg_pct"],
                  "pior", m["pior_tipo_pos_pct"], m["pior_tipo_neg_pct"],
                  "cob_real", m["cobertura_realizada_s_sobre_onus_verdadeiro"])
        # Orcamento endogeno para c=20%: tau que financia o orcamento
        # atual e tau que financia atual + piso integral por cima.
        _, floor_cost20, _ = alloc_cov(signal, true_a, sig_a, 0.20)
        tau_atual, _ = tau_for_budget(signal, true_a, sig_a, 0.20, BUDGET)
        b_extra = BUDGET + floor_cost20
        tau_extra, _ = tau_for_budget(signal, true_a, sig_a, 0.20, b_extra)
        entry["orcamento_endogeno_c20"] = {
            "custo_piso_c20_pct_estoque": round(floor_cost20, 4),
            "tau_pct_por_giro_orcamento_atual": tau_atual,
            "tau_pct_por_giro_atual_mais_piso": tau_extra,
            "orcamento_necessario_pct_estoque": round(b_extra, 4)}
        print(" endogeno c20", entry["orcamento_endogeno_c20"])
        res["mundos"][nome] = entry
    res["nota_tau"] = (
        "tau e % cobrado sobre cada unidade de giro retido por ciclo. "
        "Comparacao: taxa de troca cripto realista 0,05-0,1% por "
        "operacao (19:13); se tau necessario fica nessa faixa, quem "
        "paga a cobertura e quem gira -- o comerciante financia o "
        "proprio seguro e o do poupador de baixo giro. Mas tau incide "
        "sobre o giro que a retencao mantem: taxar demais derruba a "
        "retencao que gera a receita (ponto fixo avaliado so no "
        "volume, sem elasticidade da taxa sobre v -- proximo passo).")
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
