"""BitChem rodada 2026-12-14 20:43 -03: piso + teto (banda).

Proximo passo de 20:13. O composto + teto de 40% protege o agregado,
mas em todo mundo ha um tipo com retencao perto de zero e o teto so
troca quem ele e. Perguntas: (1) piso minimo de 5%/10%/15% do
orcamento por tipo, combinado ao teto de 40% e ao sinal composto de
janela de 60 dias, salva o pior tipo nos dois mundos de v? (2) quanto
giro o piso custa? (3) piso lavavel reabre wash por outra porta --
entrar (ou fatiar identidade) so para colher o piso?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13-20:13 (4 tipos, orcamento 0,0508%/estoque/ciclo, bruto 2,38%,
retencao logistica, v positivo/negativo, 4 mundos). Alocacao em duas
fases: primeiro cada tipo recebe o piso (limitado pelo teto fisico
s_i <= alfa_verdadeiro x bruto e pelo teto de 40%); o que o piso nao
consegue absorver fisicamente volta ao bolo; depois o restante vai
pela urgencia do sinal composto ate o teto de 40%. Piso e por CLASSE
(tipo observavel), nao por conta -- a analise de fatiamento abaixo
mede o que acontece se a implementacao errar isso.
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, BRUTO, TYPES
from concentration_composite import WORLDS, composite, metrics

BASE = Path(__file__).resolve().parents[1]
OUT = (BASE / "state" / "simulator_state"
       / "floor_band_2026-12-14.json")
CAP = 0.40
FLOORS = (0.0, 0.05, 0.10, 0.15)


def alloc_band(signal, true_alpha, floor_share):
    caps = [min(a * BRUTO, CAP * BUDGET / TYPES[i][0])
            for i, a in enumerate(true_alpha)]
    s = [min(caps[i], floor_share * BUDGET / TYPES[i][0])
         for i in range(4)]
    rem = BUDGET - sum(TYPES[i][0] * s[i] for i in range(4))
    for i in sorted(range(4), key=lambda k: -signal[k]):
        add = min(caps[i] - s[i], rem / TYPES[i][0])
        if add > 0:
            s[i] += add
            rem -= TYPES[i][0] * add
        if rem <= 1e-12:
            break
    return s, rem


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "mundos": {}}
    for nome, (true_a, sig_a) in WORLDS.items():
        signal = composite(sig_a)
        entry = {"alfa_verdadeiro": true_a, "pisos": {}}
        print(nome, "composto", [round(x, 3) for x in signal])
        for f in FLOORS:
            s, rem = alloc_band(signal, true_a, f)
            m = metrics(s, true_a)
            m["orcamento_nao_gasto_pct"] = round(100 * rem / BUDGET, 2)
            entry["pisos"][f"piso{int(f*100)}"] = m
            print(" piso", f, "giro", m["giro_pos_neg_pct"],
                  "nec", m["ret_necessidade_pos_pct"],
                  m["ret_necessidade_neg_pct"],
                  "pior", m["pior_tipo_pos_pct"],
                  m["pior_tipo_neg_pct"],
                  "part", m["participacao_orcamento_pct"])
        res["mundos"][nome] = entry
    # Wash do piso, tres portas:
    # (a) Entrante pequeno colhendo o piso inteiro: o teto fisico
    #     limita a participacao a w*alfa*bruto/orcamento; para colher
    #     o piso f inteiro precisa w >= f*orcamento/(alfa*bruto).
    # (b) Fatiamento de identidade: se o piso for por CONTA e nao por
    #     classe, um detentor com participacao fisica maxima
    #     w*alfa*bruto/orcamento fatia em k contas e reivindica k*f,
    #     ate esse teto fisico. Com f=10%, k=6 ja reivindica 60%.
    # (c) Fingir a classe (wash de alfa/giro para entrar na classe do
    #     piso): mesmo limiar de 20:13, f_taxa > bruto/(W*giro_medio)
    #     = 0,031% em W=60 -- o piso nao barateia nem encarece essa
    #     porta; ele so muda o premio de quem ja esta dentro.
    res["wash_piso"] = {
        "w_minimo_para_colher_piso_pct_do_estoque": {
            f"piso{int(f*100)}_alfa{a}": round(
                100 * f * BUDGET / (a * BRUTO), 2)
            for f in (0.05, 0.10, 0.15) for a in (0.03, 0.12)},
        "participacao_fisica_maxima_por_tipo_pct": [
            round(100 * w * a * BRUTO / BUDGET, 1)
            for (w, _, a) in TYPES],
        "nota": "piso por classe observavel: entrante pequeno nao "
                "colhe piso inteiro (teto fisico), e fingir a classe "
                "custa o mesmo wash de 20:13. Piso por conta: "
                "fatiamento reivindica k x piso ate o teto fisico "
                "de 56-75% do orcamento -- catastrofico. A distincao "
                "classe x conta e a decisao de implementacao que "
                "decide se o piso e seguro."}
    print("wash", json.dumps(res["wash_piso"], ensure_ascii=False))
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
