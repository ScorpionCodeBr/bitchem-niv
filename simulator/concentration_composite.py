"""BitChem rodada 2026-12-14 20:13 -03: teto de concentracao + sinal composto.

Proximo passo de 19:43. A janela longa de alfa resolveu o wash, mas
expoe que alfa era proxy da correlacao alfa x giro: na rotacao, a
urgencia por alfa despeja 100% do orcamento no tipo recem-necessitado
de menor giro. Perguntas: (1) teto de participacao no orcamento por
tipo (25%/40%) quanto custa em giro e quanto compra em cobertura?
(2) sinal composto sobrevive a quebra da correlacao sem reabrir wash?

Correcao de unidade declarada: min(alfa, giro) literal nao faz sentido
(alfa ~0,03-0,12, giro ~0,5-4; o min seria sempre alfa). Sinal
composto = min(alfa/alfa_medio_ponderado, giro/giro_medio_ponderado),
ambos em janela de 60 dias. E o elo mais fraco: so pontua alto quem
precisa sair E gira.

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13-19:43 (4 tipos, orcamento 0,0508%/estoque/ciclo, bruto 2,38%,
retencao logistica, v positivo/negativo). Mundos: ORIGINAL (alfa
verdadeiro = historico), ESCALA x2 (alfa dobra, sinal de janela ainda
no historico) e ROTACAO (alfa novo inverso, sinal ainda no historico;
e variante APRENDIDA, sinal = alfa novo). Alocacao urgencia pelo
sinal, teto fisico s_i <= alfa_verdadeiro x bruto, teto de
concentracao w_i*s_i <= teto x orcamento, sobra redistribui ao
proximo do ranking. Metricas: giro retido, retencao ponderada por
estoque, retencao ponderada por necessidade (w x alfa) e pior
retencao entre tipos -- porque giro e cobertura sao objetivos
distintos (19:43) e uma metrica so esconde o abandono.
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, BRUTO, TYPES, V_NEG, V_POS, onus
from alpha_window import equal, giro
from internal_discount import retention

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "concentration_composite_2026-12-14.json")
OLD = [a for _, _, a in TYPES]
GIRO = [g for _, g, _ in TYPES]
A_MEAN = sum(w * a for (w, _, _), a in zip(TYPES, OLD, strict=True))
G_MEAN = sum(w * g for (w, g, _), g in zip(TYPES, GIRO, strict=True))
WORLDS = {
    "original": (OLD, OLD),
    "escala_x2_janela": ([min(2 * a, 0.24) for a in OLD], OLD),
    "rotacao_janela": ([0.12, 0.08, 0.05, 0.03], OLD),
    "rotacao_aprendida": ([0.12, 0.08, 0.05, 0.03], [0.12, 0.08, 0.05, 0.03]),
}
CAPS = (1.0, 0.40, 0.25)


def composite(signal_alpha):
    return [min(a / A_MEAN, g / G_MEAN)
            for a, g in zip(signal_alpha, GIRO, strict=True)]


def alloc(signal, true_alpha, cap_share):
    caps = [min(a * BRUTO, cap_share * BUDGET / TYPES[i][0])
            for i, a in enumerate(true_alpha)]
    s, rem = [0.0] * 4, BUDGET
    for i in sorted(range(4), key=lambda k: -signal[k]):
        add = min(caps[i], rem / TYPES[i][0])
        s[i] = add
        rem -= TYPES[i][0] * add
        if rem <= 1e-12:
            break
    return s, rem


def metrics(s, true_alpha):
    out = {"giro_pos_neg_pct": [giro(s, true_alpha, V_POS),
                                giro(s, true_alpha, V_NEG)],
           "s_por_tipo_pct": [round(x, 4) for x in s],
           "participacao_orcamento_pct": [
               round(100 * TYPES[i][0] * s[i] / BUDGET, 1)
               for i in range(4)]}
    for nome, vs in (("pos", V_POS), ("neg", V_NEG)):
        rets = [retention(onus(a) - si, v)
                for si, a, v in zip(s, true_alpha, vs, strict=True)]
        need = [TYPES[i][0] * true_alpha[i] for i in range(4)]
        out[f"ret_estoque_{nome}_pct"] = round(
            100 * sum(w * r for (w, _, _), r in zip(TYPES, rets, strict=True)), 1)
        out[f"ret_necessidade_{nome}_pct"] = round(
            100 * sum(n * r for n, r in zip(need, rets, strict=True)) / sum(need), 1)
        out[f"pior_tipo_{nome}_pct"] = round(100 * min(rets), 1)
    return out


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "mundos": {},
           "alfa_medio": round(A_MEAN, 4), "giro_medio": round(G_MEAN, 3)}
    for nome, (true_a, sig_a) in WORLDS.items():
        entry = {"alfa_verdadeiro": true_a, "alfa_sinal": sig_a,
                 "sinal_composto": [round(x, 3) for x in composite(sig_a)],
                 "igual": metrics(equal(true_a), true_a), "regras": {}}
        print(nome, "igual giro", entry["igual"]["giro_pos_neg_pct"],
              "composto", entry["sinal_composto"])
        for sinal_nome, signal in (("alfa", sig_a),
                                   ("composto", composite(sig_a))):
            for cap in CAPS:
                s, rem = alloc(signal, true_a, cap)
                m = metrics(s, true_a)
                m["orcamento_nao_gasto_pct"] = round(100 * rem / BUDGET, 2)
                entry["regras"][f"{sinal_nome}_teto{int(cap*100)}"] = m
                print(" ", sinal_nome, cap, "giro", m["giro_pos_neg_pct"],
                      "nec", m["ret_necessidade_pos_pct"],
                      m["ret_necessidade_neg_pct"],
                      "pior", m["pior_tipo_pos_pct"],
                      m["pior_tipo_neg_pct"],
                      "part", m["participacao_orcamento_pct"])
        res["mundos"][nome] = entry
    # Wash do composto: o sinal e o elo mais fraco, logo o atacante
    # lava o componente que estiver limitando -- se giro ja e alto,
    # basta lavar alfa (custo de 19:43: honesto se f > bruto/W); se
    # alfa ja e alto, basta lavar giro: elevar o giro medio de W dias
    # em dg (unidades de giro) exige W*dg*estoque de volume falso,
    # custo f*W*dg por estoque; beneficio maximo bruto por estoque.
    # Em unidades normalizadas (dg = G_MEAN x d_sinal), limiar
    # f > bruto/(W*G_MEAN). O composto NAO soma os custos: o limiar
    # efetivo e o MENOR dos dois, ou seja o do giro.
    W = 60
    res["wash"] = {
        "W": W,
        "f_limiar_via_alfa_pct": round(BRUTO / W, 4),
        "f_limiar_via_giro_pct": round(BRUTO / (W * G_MEAN), 4),
        "nota": "composto = elo mais fraco: atacante lava so o "
                "componente limitante; limiar efetivo e o menor "
                "(giro), nao a soma. Com f realista 0,05-0,1% "
                "(19:13) segue honesto em W=60, mas a margem cai "
                "pelo fator giro_medio=1,3."}
    print("wash", res["wash"])
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
