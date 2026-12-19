"""BitChem rodada 2026-12-14 19:13 -03: wash trading de alfa.

Proximo passo de 18:43. A alocacao por alfa (urgencia/franquia) era o
desenho robusto de segunda ordem, mas alfa verificado pode ser
manufaturado: comerciante com descontador B relacionado (ou giro
circular) simula necessidade de saida pagando so a taxa da circularidade
f (% sobre o valor lavado), porque o desconto bruto volta para ele.
Pergunta: a que f a corrida de alfa falso colapsa a alocacao, e algum
teto (alfa maximo, s maximo, alfa <= giro) salva o sinal -- ou so uma
defesa que encarece fingir (alfa liquido com lockup, auditoria com bond)?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo de
16:13-18:43 (4 tipos, dois mundos v x giro, orcamento 0,0508%/estoque/
ciclo, bruto 2,38%, retencao logistica). Cada tipo escolhe alfa'
reportado >= alfa verdadeiro (grade 0,005 ate 0,24), payoff = s_i -
f*(alfa'-alfa) em p.p. de estoque/ciclo; equilibrio por melhor resposta
iterada a partir do honesto. Regras sobre alfa': urgencia (maior alfa'
primeiro ate o teto alfa'xbruto; empate rateia proporcional ao teto),
franquia d=0,12 (18:43), proporcional theta. Defesas: teto de alfa'
0,12; teto de s 0,08/0,12; e o custo efetivo de fingir via lockup
(alfa liquido: fundos fora por T dias, custo de oportunidade nas reguas
reais 1,19%/mes e 3,8%/ano) ou bond auditavel (p*P por unidade falsa).
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, BRUTO, TYPES, V_NEG, V_POS, evaluate

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "wash_alpha_2026-12-14.json"
TRUE_A = [a for _, _, a in TYPES]
FEES = (0.05, 0.1, 0.5, 1.0, 2.0, 5.0)


def alloc_urgency(rep, cap_alpha=None, cap_s=None):
    eff = [min(a, cap_alpha) if cap_alpha else a for a in rep]
    caps_r = [min(a * BRUTO, cap_s) if cap_s else a * BRUTO for a in eff]
    s, rem, i = [0.0] * 4, BUDGET, 0
    order = sorted(range(4), key=lambda k: -eff[k])
    while i < 4 and rem > 1e-12:
        j = i
        while j < 4 and abs(eff[order[j]] - eff[order[i]]) < 1e-12:
            j += 1
        grp = order[i:j]
        need = sum(TYPES[k][0] * caps_r[k] for k in grp)
        if rem >= need:
            for k in grp:
                s[k] = caps_r[k]
            rem -= need
        else:
            for k in grp:
                s[k] = caps_r[k] * rem / need if need else 0.0
            rem = 0.0
        i = j
    return s


def alloc_proportional(rep):
    th = BUDGET / sum(w * a * BRUTO for (w, _, _), a in zip(TYPES, rep, strict=True))
    return [th * a * BRUTO for a in rep]


def alloc_franchise(rep, d=0.12):
    base = [max(0.0, a * BRUTO - d) for a in rep]
    den = sum(w * b for (w, _, _), b in zip(TYPES, base, strict=True))
    if den <= 0:
        return [0.0] * 4
    th = BUDGET / den
    return [min(rep[i] * BRUTO, th * base[i]) for i in range(4)]


RULES = {
    "urgencia": alloc_urgency,
    "franquia_d012": alloc_franchise,
    "proporcional": alloc_proportional,
    "urgencia_teto_alfa_012": lambda r: alloc_urgency(r, cap_alpha=0.12),
    "urgencia_teto_s_008": lambda r: alloc_urgency(r, cap_s=0.08),
    "urgencia_teto_s_012": lambda r: alloc_urgency(r, cap_s=0.12),
}


def nash(rule, fee, amax=0.24):
    rep = TRUE_A[:]
    for _ in range(200):
        changed = False
        for i in range(4):
            best_pay, best_a, a = None, rep[i], TRUE_A[i]
            while a <= amax + 1e-9:
                trial = rep[:]
                trial[i] = round(a, 4)
                pay = rule(trial)[i] - fee * (a - TRUE_A[i])
                if best_pay is None or pay > best_pay + 1e-12:
                    best_pay, best_a = pay, round(a, 4)
                a += 0.005
            if abs(best_a - rep[i]) > 1e-9:
                rep[i], changed = best_a, True
        if not changed:
            break
    return rep, rule(rep)


def outcome(rep, s, fee):
    giros = [round(100 * evaluate(s, vs)[2], 1) for vs in (V_POS, V_NEG)]
    wash_waste = sum(w * fee * (r - a)
                     for (w, _, a), r in zip(TYPES, rep, strict=True))
    return {"alfa_reportado": rep,
            "s_por_tipo_pct": [round(x, 4) for x in s],
            "giro_retido_pos_neg_pct": giros,
            "giro_minimo_pct": min(giros),
            "desperdicio_wash_pct_estoque": round(wash_waste, 4),
            "desperdicio_como_fracao_orcamento":
                round(wash_waste / BUDGET, 3)}


def fee_threshold(rule):
    """Menor f (bisseccao) em que o equilibrio volta a ser honesto."""
    lo, hi = 0.0, 20.0
    for _ in range(40):
        mid = (lo + hi) / 2
        rep, _ = nash(rule, mid)
        if max(r - a for r, a in zip(rep, TRUE_A, strict=True)) < 1e-9:
            hi = mid
        else:
            lo = mid
    return round(hi, 3)


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "regras": {}, "defesas": {}}
    for nome, rule in RULES.items():
        entry = {"honesto": outcome(TRUE_A, rule(TRUE_A), 0.0),
                 "equilibrios_por_taxa_wash_pct": {},
                 "taxa_limiar_honestidade_pct": fee_threshold(rule)}
        for fee in FEES:
            rep, s = nash(rule, fee)
            entry["equilibrios_por_taxa_wash_pct"][str(fee)] = \
                outcome(rep, s, fee)
        res["regras"][nome] = entry
        print(nome, "honesto giro", entry["honesto"]["giro_retido_pos_neg_pct"],
              "f*=", entry["taxa_limiar_honestidade_pct"])
        for fee in FEES:
            e = entry["equilibrios_por_taxa_wash_pct"][str(fee)]
            print("  f", fee, "alfa'", e["alfa_reportado"], "s",
                  e["s_por_tipo_pct"], "giro", e["giro_retido_pos_neg_pct"],
                  "desperdicio/orc", e["desperdicio_como_fracao_orcamento"])

    # Defesa lockup: alfa liquido exige fundos fora T dias; custo por
    # unidade de alfa fingido = regua * T. T necessario p/ f efetivo = f*.
    for nome in ("urgencia", "franquia_d012", "proporcional"):
        f_star = res["regras"][nome]["taxa_limiar_honestidade_pct"]
        res["defesas"][f"lockup_{nome}"] = {
            "f_estrela_pct": f_star,
            "dias_a_119pct_mes": round(f_star / 1.19 * 30, 1),
            "dias_a_38pct_ano": round(f_star / 3.8 * 365, 1)}
        print("lockup", nome, res["defesas"][f"lockup_{nome}"])
    # Bond auditavel: p*P por unidade falsa precisa superar f*.
    res["defesas"]["bond_auditoria"] = {
        "nota": "p(ser pego) x P(multa por unidade de alfa falso) > f* "
                "da regra; ex. urgencia f*~2-5 p.p./unidade: com p=10%, "
                "P de 20-50 p.p. por unidade, ou seja bond de 2-5% do "
                "estoque para fingir 0,10 de alfa"}
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
