"""BitChem rodada 2026-12-14 19:43 -03: alfa liquido em janela longa.

Proximo passo de 19:13. Wash barato colapsou a alocacao por alfa; a
defesa sobrevivente era medir alfa como estoque-fora medio em janela
longa (~60 dias), porque fingir media exige lavar W vezes o volume.
Perguntas: (1) quanto custa a janela quando a necessidade sincera e
nova (choque subito)? (2) adiantamento parcial contra alfa recente,
com clawback pelo alfa liquido futuro, fecha a diferenca sem reabrir
o wash?

Modelo declarado (hipotese, nao evidencia; marco zero): mesmo mundo
de 16:13-19:13 (4 tipos, orcamento 0,0508%/estoque/ciclo, bruto
2,38%, retencao logistica, mundos v positivo/negativo). Sinal =
media movel de alfa em W dias (30/60/90); alocacao urgencia pelo
sinal, teto fisico s_i <= alfa_verdadeiro_i x bruto. Choques no dia 0:
ROTACAO (necessidade migra: alfa novo = [0,12; 0,08; 0,05; 0,03],
inverso do historico) e ESCALA (crash: alfa dobra para todos, teto
0,24). Nos dias t apos o choque, sinal = ((W-t) alfa_velho +
t alfa_novo)/W. Benchmarks: alfa corrente honesto (lavavel, 19:13) e
rateio igual. Adiantamento: s = (1-phi) urgencia(sinal_W) +
phi urgencia(alfa_recente), phi em {0,25; 0,5; 1}; clawback integral
da parte adiantada na proporcao nao confirmada pelo alfa liquido
futuro (media dos W dias seguintes). Wash: elevar a media de W dias
em Delta exige W*Delta de volume lavado (custo f por unidade-dia);
elevar o alfa recente em Delta exige Delta (um ciclo), mas o
clawback cobra de volta a parte nao confirmada.
"""
import json
from pathlib import Path
from auction_heterogeneity import BUDGET, BRUTO, TYPES, V_NEG, V_POS, onus
from internal_discount import retention

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "alpha_window_2026-12-14.json"
OLD = [a for _, _, a in TYPES]
SHOCKS = {"rotacao": [0.12, 0.08, 0.05, 0.03],
          "escala_x2": [min(2 * a, 0.24) for a in OLD]}
WINDOWS = (30, 60, 90)
DAYS = (0, 1, 3, 7, 14, 30, 60, 90)


def urgency(signal, true_alpha):
    """Maior sinal primeiro, teto fisico alfa_verdadeiro x bruto."""
    caps = [a * BRUTO for a in true_alpha]
    s, rem = [0.0] * 4, BUDGET
    for i in sorted(range(4), key=lambda k: -signal[k]):
        add = min(caps[i], rem / TYPES[i][0])
        s[i] = add
        rem -= TYPES[i][0] * add
        if rem <= 1e-12:
            break
    return s


def equal(true_alpha):
    caps = [a * BRUTO for a in true_alpha]
    s, rem, active = [0.0] * 4, BUDGET, list(range(4))
    while rem > 1e-12 and active:
        per = rem / sum(TYPES[i][0] for i in active)
        nxt = []
        for i in active:
            add = min(per, caps[i] - s[i])
            s[i] += add
            rem -= TYPES[i][0] * add
            if caps[i] - s[i] > 1e-12:
                nxt.append(i)
        if len(nxt) == len(active):
            break
        active = nxt
    return s


def giro(s, true_alpha, vs):
    rets = [retention(onus(a) - si, v)
            for si, a, v in zip(s, true_alpha, vs, strict=True)]
    tot = sum(w * g for w, g, _ in TYPES)
    return round(100 * sum(w * g * r for (w, g, _), r
                           in zip(TYPES, rets, strict=True)) / tot, 1)


def both(s, true_alpha):
    return [giro(s, true_alpha, V_POS), giro(s, true_alpha, V_NEG)]


def main():
    state = json.loads((BASE / "state" / "simulator_state"
                        / "nanocosm_forward.json").read_text())
    res = {"nanocosmo_rounds": state["rounds"], "choques": {},
           "wash": {}, "adiantamento": {}}
    for nome, new in SHOCKS.items():
        entry = {"alfa_velho": OLD, "alfa_novo": new,
                 "benchmark_alfa_corrente_honesto": both(urgency(new, new), new),
                 "benchmark_igual": both(equal(new), new),
                 "janelas": {}}
        print(nome, "corrente", entry["benchmark_alfa_corrente_honesto"],
              "igual", entry["benchmark_igual"])
        for W in WINDOWS:
            curve = {}
            for t in DAYS:
                k = min(t, W) / W
                signal = [(1 - k) * o + k * n for o, n in zip(OLD, new, strict=True)]
                curve[str(t)] = both(urgency(signal, new), new)
            entry["janelas"][str(W)] = curve
            print(" W", W, {t: curve[str(t)] for t in (0, 7, 30, 60)})
        res["choques"][nome] = entry

    # Wash contra a janela: ganho por Delta de media <= bruto (19:13);
    # custo = f * W * Delta. Honesto se f > bruto / W.
    for W in WINDOWS:
        res["wash"][f"W{W}"] = {
            "f_limiar_honestidade_pct": round(BRUTO / W, 4),
            "nota": "f realista 0,05-0,1% (19:13) ja supera o limiar "
                    "se W >= 48 dias; W=30 exige f > 0,079%"}
        print("wash W", W, res["wash"][f"W{W}"]["f_limiar_honestidade_pct"])

    # Adiantamento parcial + clawback, choque de rotacao.
    new = SHOCKS["rotacao"]
    for W in (60,):
        for phi in (0.25, 0.5, 1.0):
            for t in (0, 7):
                k = min(t, W) / W
                signal = [(1 - k) * o + k * n for o, n in zip(OLD, new, strict=True)]
                s_win, s_rec = urgency(signal, new), urgency(new, new)
                s = [(1 - phi) * a + phi * b for a, b in zip(s_win, s_rec, strict=True)]
                key = f"W{W}_phi{phi}_dia{t}"
                res["adiantamento"][key] = {
                    "s_por_tipo_pct": [round(x, 4) for x in s],
                    "giro_pos_neg_pct": both(s, new)}
                print(key, res["adiantamento"][key]["giro_pos_neg_pct"])
    # Clawback: quem fingiu alfa recente Delta sem necessidade real tem
    # alfa liquido futuro = alfa verdadeiro, logo devolve 100% da parte
    # adiantada nao confirmada; ganho liquido do wash = -f*Delta < 0
    # para qualquer f > 0, desde que o clawback seja executavel (bond/
    # retencao de s futuro). Custo sincero: choque temporario de D dias
    # que reverte -- alfa liquido confirma so D/W do adiantado.
    res["adiantamento"]["clawback"] = {
        "wash": "devolve 100% do adiantado nao confirmado; ganho "
                "liquido = -f*Delta, honesto para todo f>0 se o "
                "clawback for executavel",
        "choque_temporario_confirmacao_pct": {
            f"D{d}_W60": round(100 * d / 60, 1) for d in (3, 7, 14, 30)},
        "nota": "comerciante sincero de choque curto devolve a maior "
                "parte do adiantamento: o adiantamento vira emprestimo "
                "contra necessidade persistente, nao contra urgencia"}
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print("saved", OUT)


if __name__ == "__main__":
    main()
