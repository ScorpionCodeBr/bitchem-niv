"""BitChem/NIV — crise integrada da familia v1 (fatias 11 e 12 da regua).

Cenario HIPOTETICO DECLARADO (nao e evidencia historica, nao e forward):
crash do BTC de -50% e -75%, rapido (7 dias) e lento (90 dias), com a
VOL SEM COMPRADOR A PRECO NENHUM durante toda a crise, atravessando
NIV / sNIV / bNIV / Kc / reserva ao mesmo tempo.

Perguntas (regua v1.0, docs/pt-BR/A-regua-v1.md):
  11 — ninguem compra VOL na crise: quem absorve, quanto o senior
       perde, o que acontece com resgate e contracao?
  12 — cascata completa: limiar, liquidacao gradual, bad debt medido
       em -50%/-75%, waterfall reserva -> VOL -> haircut senior,
       nessa ordem, sem buraco.

Contabilidade (o ponto que nao pode errar): a VOL e o EXCESSO do
cofre sobre o credito senior (equity do cunhador tokenizado,
vol_tranche.py). Ela NAO e caixa extra alem do cofre: contar cofre
+ VOL como dois ativos seria dupla contagem. Por isso a waterfall
e de ATRIBUICAO DE PERDA e de caixa ao mesmo tempo, sem somar duas
vezes:
  caixa que paga o senior = cofre + reserva + Kc + bNIV (teto: face);
  perda absorvida pela VOL = excesso inicial do cofre que evaporou.
Ordem da waterfall (SPEC-v1.md / tarefa): reserva -> VOL -> haircut
do senior. Kc e bNIV entram como auxiliares declarados entre a VOL
e o haircut (a SPEC diz que Kc nao e pilar de solvencia; bNIV e
capital de contracao). Equity do cunhador = VOL aqui (mesmo pool).

Unidades: face senior inicial Q = 100 unidades internas (ponto focal,
nao peg em fiat; fiat nem aparece). Ativos sao quantidades de BTC
normalizadas (preco inicial = 1 unidade de valor); o crash multiplica
o VALOR de todo ativo denominado em BTC — inclusive reserva, Kc e
bNIV, que sao pro-ciclicos por construcao. Nenhum preco de moeda e
inventado: nao ha preco de mercado da NIV/VOL neste modelo, so face,
colateral e regras. Onde o preco de mercado importaria (desconto do
bNIV, saida de quem vende ao liquidante), o modelo assume o pior
caso declarado (bNIV aposenta face pelo valor integral, sem ganho
de desconto) ou nao conta o ganho.

Parametros de params_v1.py quando existem: CR de liquidacao 1,5,
bonus 10%, grade 2%. Demais numeros sao hipotese declarada abaixo,
com origem; sensibilidade mostra o que muda se eles mudarem.

Mecanica diaria (deterministica, sem aleatoriedade):
  - preco do BTC cai geometricamente ate o alvo no prazo do cenario;
  - se CR do cofre < 1,5, liquidacao gradual aposenta ate 2% da face
    inicial por dia (teto de simulator.py), pagando ao liquidante
    (1 + bonus) x face aposentada em BTC do cofre. Liquidante existe
    (compra BTC com desconto de bonus); quem nao tem comprador e a
    VOL. Abaixo de CR = 1 + bonus, liquidar VAZA valor do senior
    para o liquidante — o modelo mede esse vazamento, nao o esconde;
  - VOL nao sai do pool (regra do excedente: em estresse o excedente
    e zero e o resgate fecha sozinho) e nenhum capital junior novo
    entra (sem comprador a preco nenhum = sem recap junior);
  - sNIV (30,8% de Q, cenario declarado) esta travado 30 dias: no
    crash rapido nao resgata nem corre; no lento vence no meio.
    Mesmo haircut percentual do NIV (mesma carga +1): a diferenca
    e liquidez, nao senioridade;
  - Kc: cobertura 2,34% de Q em calma (contrato pre-crash, vale no
    crash rapido, dentro dos 30 dias); no lento rola em estresse e
    a cobertura vigente cai para 0,23% de Q (params_v1.py). O
    colateral do Kc e BTC travado: vale o preco pos-crash;
  - bNIV: capital travado hipotetico de 5% de Q (grade 0/5/10 na
    sensibilidade; nao ha parametro congelado de estoque de bNIV),
    em BTC, injetado na contracao pelo valor pos-crash;
  - reserva: 25% de Q em BTC (reserve_ratio de simulator.py, nao
    congelado em params_v1.py — rotulado como herdado do simulador).

Bad debt = face senior restante - caixa disponivel apos a waterfall
(>= 0). Haircut senior = bad debt / face inicial (e tambem sobre a
restante). Conservacao de BTC (quantidades) verificada por assert
em todo cenario: BTC inicial = BTC a liquidantes + BTC ao senior +
residuo (VOL/reserva/Kc/bNIV nao usados).

Limites honestos: R (BTC/moeda no resgate) e mantido na face focal;
se o controlador revalorizasse R, o haircut apareceria como deriva
de R, nao como bad debt — a perda economica e a mesma, muda o nome.
Sem preco de mercado, nao se mede desconto de fila de resgate nem
ganho de desconto do bNIV. Demanda nova (cunhador novo, comprador
de VOL) e zero por hipotese do cenario, nao por medicao.

Uso: python3 crise_integrada.py   (stdlib, sem rede)
Saida: tabela no terminal + JSON em
../state/simulator_state/crise_integrada_<data>.json
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from params_v1 import get as _param

# --- parametros congelados (params_v1.py) ---
CR_LIQUIDACAO = _param("cr_liquidacao")        # 1,5
BONUS = _param("bonus_liquidacao")             # 0,10
# cobertura Kc: orcamento fixo, quantidade flutuante (SPEC-v1.md)
KC_COBERTURA_CALMA = 0.0234                    # 2,34% de Q (sigma 49%)
KC_COBERTURA_ESTRESSE = 0.0023                 # 0,23% de Q (sigma 100%)

# --- hipoteses declaradas do cenario (nao sao parametros congelados) ---
Q = 100.0                    # face senior inicial (NIV + sNIV)
CR_INICIAL = 1.5             # cunhagem a CR=1,5 (SPEC-v1.md); grade: 4,0
RESERVA_FRAC = 0.25          # reserve_ratio de simulator.py (herdado)
SNIV_FRAC = 0.308            # share emprestado cenario mercado-cheio
                             # (share_sniv_minimo.py); usado como share
                             # travado em sNIV, hipotese declarada
BNIV_FRAC = 0.05             # estoque de bNIV: sem parametro; grade 0/5/10
LIQ_CAP_DIA = 0.02           # teto de liquidacao/dia (simulator.py)
SNIV_TRAVA_DIAS = 30         # meia-vida do sNIV (SPEC-v1.md)
KC_PRAZO_DIAS = 30           # prazo do Kc (SPEC-v1.md)

CENARIOS = (
    # (nome, crash, dias)
    ("-50% rapido (7d)", -0.50, 7),
    ("-50% lento (90d)", -0.50, 90),
    ("-75% rapido (7d)", -0.75, 7),
    ("-75% lento (90d)", -0.75, 90),
)


@dataclass
class Resultado:
    cenario: str
    crash: float
    dias: int
    cr_inicial: float
    bniv_frac: float
    # face / liquidacao
    face_inicial: float = Q
    face_liquidada: float = 0.0
    face_restante: float = Q
    bonus_vazado: float = 0.0          # valor (pos-crash) ao liquidante
    dia_primeira_liquidacao: int | None = None
    # caixa da waterfall (valores pos-crash)
    cofre_final: float = 0.0
    reserva_usada: float = 0.0
    reserva_restante: float = 0.0
    kc_pago: float = 0.0
    bniv_injetado: float = 0.0
    caixa_senior: float = 0.0
    # perdas por classe
    vol_inicial: float = 0.0
    vol_final: float = 0.0
    vol_perda: float = 0.0
    bad_debt: float = 0.0
    haircut_sobre_inicial: float = 0.0
    haircut_sobre_restante: float = 0.0
    sniv_travado_no_fundo: float = 0.0
    conservacao_ok: bool = False
    notas: list = field(default_factory=list)


def rodar(crash: float, dias: int, cr_inicial: float = CR_INICIAL,
          bniv_frac: float = BNIV_FRAC, reserva_frac: float = RESERVA_FRAC,
          nome: str = "") -> Resultado:
    """Um cenario deterministico. Quantidades em BTC normalizado
    (preco inicial 1); valores = quantidade x preco do dia."""
    r = Resultado(cenario=nome or f"{crash:+.0%}/{dias}d", crash=crash,
                  dias=dias, cr_inicial=cr_inicial, bniv_frac=bniv_frac)

    # balanco inicial (quantidades de BTC; preco inicial = 1)
    cofre_btc = cr_inicial * Q
    reserva_btc = reserva_frac * Q
    # Kc vigente: contrato de calma se o crash cabe no prazo de 30d;
    # no lento, rolagem em estresse derruba a cobertura vigente.
    kc_cobertura = (KC_COBERTURA_CALMA if dias <= KC_PRAZO_DIAS
                    else KC_COBERTURA_ESTRESSE)
    kc_btc = kc_cobertura * Q
    bniv_btc = bniv_frac * Q
    btc_inicial = cofre_btc + reserva_btc + kc_btc + bniv_btc

    r.vol_inicial = max(cofre_btc - Q, 0.0)   # excesso = equity/VOL
    face = Q
    face_liquida = Q * (1.0 - SNIV_FRAC)      # NIV livre; sNIV travado
    pago_liquidantes_btc = 0.0
    preco_final = 1.0 + crash

    for dia in range(1, dias + 1):
        preco = math.exp(math.log1p(crash) * dia / dias)
        if dia == SNIV_TRAVA_DIAS + 1:
            face_liquida = face               # sNIV venceu: tudo liquido
        cr = (cofre_btc * preco) / face if face > 0 else math.inf
        if cr < CR_LIQUIDACAO and cofre_btc > 0 and face > 0:
            # liquidacao gradual: aposenta face, paga (1+bonus) em BTC.
            # So aposenta face liquida (sNIV travado nao e aposentado
            # via liquidacao enquanto travado — hipotese declarada).
            teto_valor = cofre_btc * preco / (1.0 + BONUS)
            aposenta = min(LIQ_CAP_DIA * Q, face_liquida, face, teto_valor)
            if aposenta > 1e-12:
                if r.dia_primeira_liquidacao is None:
                    r.dia_primeira_liquidacao = dia
                paga_btc = aposenta * (1.0 + BONUS) / preco
                cofre_btc -= paga_btc
                pago_liquidantes_btc += paga_btc
                r.bonus_vazado += aposenta * BONUS
                face -= aposenta
                face_liquida -= aposenta
                r.face_liquidada += aposenta

    r.face_restante = face
    r.sniv_travado_no_fundo = (Q * SNIV_FRAC if dias <= SNIV_TRAVA_DIAS
                               else 0.0)

    # --- waterfall no fundo: reserva -> VOL -> (Kc, bNIV) -> haircut ---
    r.cofre_final = cofre_btc * preco_final
    deficit = max(face - r.cofre_final, 0.0)

    reserva_valor = reserva_btc * preco_final
    r.reserva_usada = min(reserva_valor, deficit)
    deficit -= r.reserva_usada
    r.reserva_restante = reserva_valor - r.reserva_usada

    # VOL: absorve perdendo o excesso; nao injeta caixa alem do cofre.
    r.vol_final = max(r.cofre_final - face, 0.0)
    r.vol_perda = r.vol_inicial - r.vol_final

    kc_valor = kc_btc * preco_final
    r.kc_pago = min(kc_valor, deficit)
    deficit -= r.kc_pago

    bniv_valor = bniv_btc * preco_final
    r.bniv_injetado = min(bniv_valor, deficit)
    deficit -= r.bniv_injetado

    r.bad_debt = deficit
    r.caixa_senior = min(face, r.cofre_final + r.reserva_usada
                         + r.kc_pago + r.bniv_injetado)
    r.haircut_sobre_inicial = r.bad_debt / Q
    r.haircut_sobre_restante = r.bad_debt / face if face > 0 else 0.0

    # --- conservacao de BTC (quantidades, nao valores) ---
    # BTC ao senior: caixa paga em BTC ao preco final; residuo fica
    # com VOL (excesso do cofre), reserva/Kc/bNIV nao usados.
    pago_senior_btc = r.caixa_senior / preco_final
    residuo_btc = (cofre_btc + reserva_btc + kc_btc + bniv_btc
                   - pago_senior_btc)
    total = pago_liquidantes_btc + pago_senior_btc + residuo_btc
    assert abs(total - btc_inicial) < 1e-6, (total, btc_inicial)
    assert residuo_btc >= -1e-9, residuo_btc
    # face: inicial = liquidada + restante (sem resgate no cenario base)
    assert abs(Q - r.face_liquidada - face) < 1e-9
    # waterfall sem buraco: deficit inicial = coberturas + bad debt
    deficit0 = max(face - r.cofre_final, 0.0)
    coberto = r.reserva_usada + r.kc_pago + r.bniv_injetado + r.bad_debt
    assert abs(deficit0 - coberto) < 1e-6, (deficit0, coberto)
    r.conservacao_ok = True
    return r


def corrida_sequencial(r: Resultado) -> dict:
    """Variante de resgate: NIV liquido corre e resgata a face ate o
    caixa acabar; quem fica (incl. sNIV travado) leva o haircut todo.
    Aritmetica sobre o resultado base — preco de mercado nao entra,
    resgate e a face (R) enquanto houver caixa. Hipotese declarada:
    todos os liquidos tentam resgatar no fundo."""
    liquido = r.face_restante * (1.0 - SNIV_FRAC) \
        if r.dias <= SNIV_TRAVA_DIAS else r.face_restante
    caixa = r.caixa_senior
    pago_corrida = min(liquido, caixa)
    resto_face = r.face_restante - pago_corrida
    resto_caixa = caixa - pago_corrida
    haircut_resto = (1.0 - resto_caixa / resto_face) if resto_face > 0 else 0.0
    return {"face_liquida_que_corre": round(liquido, 2),
            "pago_a_face_na_corrida": round(pago_corrida, 2),
            "face_que_sobra": round(resto_face, 2),
            "haircut_de_quem_sobra": round(haircut_resto, 4)}


def cr_breakeven(crash: float, dias: int) -> float:
    """CR inicial minimo para bad debt zero (bisseccao, com liquidacao
    e vazamento de bonus incluidos)."""
    lo, hi = 1.0, 20.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if rodar(crash, dias, cr_inicial=mid).bad_debt > 1e-9:
            lo = mid
        else:
            hi = mid
    return hi


def main() -> None:
    print("BitChem/NIV — crise integrada (fatias 11+12)")
    print("Cenario hipotetico declarado; VOL sem comprador a preco nenhum;")
    print(f"face senior Q={Q:.0f} (NIV+sNIV), CR inicial {CR_INICIAL} "
          f"(cunhagem SPEC-v1), reserva {RESERVA_FRAC:.0%} de Q em BTC,")
    print(f"sNIV travado {SNIV_FRAC:.1%} de Q/30d, bNIV {BNIV_FRAC:.0%} de Q "
          f"(hipotese), Kc 2,34% calma -> 0,23% estresse, bonus {BONUS:.0%}.")
    print()
    cab = (f"{'cenario':<18} {'face liq.':>9} {'face rest.':>10} "
           f"{'cofre':>7} {'reserva':>8} {'Kc':>6} {'bNIV':>6} "
           f"{'VOL perde':>10} {'bonus vaz.':>10} {'BAD DEBT':>9} "
           f"{'haircut/Q':>9}")
    print(cab)
    print("-" * len(cab))
    resultados = []
    for nome, crash, dias in CENARIOS:
        r = rodar(crash, dias, nome=nome)
        resultados.append(r)
        print(f"{nome:<18} {r.face_liquidada:>9.2f} {r.face_restante:>10.2f} "
              f"{r.cofre_final:>7.2f} {r.reserva_usada:>8.2f} "
              f"{r.kc_pago:>6.2f} {r.bniv_injetado:>6.2f} "
              f"{r.vol_perda:>10.2f} {r.bonus_vazado:>10.2f} "
              f"{r.bad_debt:>9.2f} {r.haircut_sobre_inicial:>9.1%}")
    print()
    print("Quem perde quanto (por cenario, unidades de face; Q=100):")
    for r in resultados:
        corrida = corrida_sequencial(r)
        print(f"  {r.cenario}: VOL/equity perde {r.vol_perda:.2f} de "
              f"{r.vol_inicial:.2f} iniciais; reserva consumida "
              f"{r.reserva_usada:.2f} (sobra {r.reserva_restante:.2f}); "
              f"Kc paga {r.kc_pago:.2f}; bNIV injeta {r.bniv_injetado:.2f}; "
              f"liquidante captura bonus {r.bonus_vazado:.2f}; "
              f"senior (NIV e sNIV, mesmo %) haircut "
              f"{r.haircut_sobre_restante:.1%} da face restante "
              f"(bad debt {r.bad_debt:.2f}).")
        if r.bad_debt > 0:
            print(f"    se o NIV liquido correr e resgatar a face: "
                  f"{corrida['pago_a_face_na_corrida']:.2f} saem inteiros, "
                  f"sobram {corrida['face_que_sobra']:.2f} de face com "
                  f"haircut de {corrida['haircut_de_quem_sobra']:.1%} "
                  f"(sNIV travado esta nesse resto).")
    print()
    print("Limite instantaneo (crash em 1 dia, liquidacao quase nao age):")
    for crash in (-0.50, -0.75):
        ri = rodar(crash, 1)
        print(f"  {crash:.0%} em 1d: bad debt {ri.bad_debt:.2f} "
              f"({ri.haircut_sobre_inicial:.1%} de Q)")
    print()
    print("Sensibilidade (bad debt; o resto das hipoteses igual):")
    for rotulo, kw in (("CR inicial 4,0 (legado simulator/vol 75%)",
                        {"cr_inicial": 4.0}),
                       ("bNIV 0% de Q", {"bniv_frac": 0.0}),
                       ("bNIV 10% de Q", {"bniv_frac": 0.10}),
                       ("reserva 0% de Q", {"reserva_frac": 0.0})):
        linha = "  ".join(
            f"{nome}: {rodar(c, d, **kw).bad_debt:.2f}"
            for nome, c, d in CENARIOS)
        print(f"  {rotulo:<42} {linha}")
    print()
    print("CR inicial minimo para bad debt ZERO (com liquidacao/bonus):")
    breakevens = {}
    for nome, crash, dias in CENARIOS:
        be = cr_breakeven(crash, dias)
        breakevens[nome] = round(be, 3)
        print(f"  {nome:<18} CR >= {be:.2f}  (cunhagem v1 e 1,50)")
    print()
    pior = max(resultados, key=lambda r: r.bad_debt)
    print("Veredito:")
    print(f"  - A CR de cunhagem 1,5, nem -50% rapido escapa: bad debt "
          f"{resultados[0].bad_debt:.2f} ({resultados[0].haircut_sobre_inicial:.1%} "
          f"de Q). No pior cenario ({pior.cenario}) bad debt "
          f"{pior.bad_debt:.2f} ({pior.haircut_sobre_inicial:.1%} de Q).")
    print("  - VOL sem comprador nao drena o pool (regra do excedente "
          "segura), mas tambem nao recapitaliza: quem absorve e o "
          "excesso ja travado + reserva; esgotados, o haircut e do "
          "senior. Kc/bNIV sao troco na escala do crash (<= ~4 de Q).")
    print("  - Bad debt zero no lento NAO e estabilidade: e desalavancagem "
          "forcada — a liquidacao aposenta 93-94% da face (o sistema "
          "encolhe a ~6-7% do tamanho) e quem saiu vendeu ao liquidante "
          "a preco de mercado que este modelo nao inventa; o bonus "
          "vazado e 9,3-9,4 de Q. O senior que SOBRA fica inteiro; a "
          "classe senior como um todo, nao necessariamente. Abaixo de "
          "CR 1,1 liquidar ainda vaza valor ao liquidante.")
    print("  - Gatilho no limite: cunhagem a CR 1,5 = limiar de "
          "liquidacao 1,5, entao qualquer queda liquida desde o dia 1. "
          "Nao ha folga entre cunhar e liquidar no desenho v1.")
    print("  - Zero bad debt em -75% RAPIDO pede CR inicial ~3,66 "
          "(espessura VOL ~73% do cofre), nao 1,5; em -50% rapido, "
          "~1,63. O breakeven lento menor (1,11/1,49) so vale aceitando "
          "encolher o sistema via liquidacao. Ou a v1 declara haircut "
          "em crash severo rapido como regra, ou sobe a massa. Decisao "
          "de desenho registrada com numeros — nao fingida.")
    print("  Conservacao de BTC e da waterfall: assert OK nos 4 cenarios.")

    saida = {
        "data": date.today().isoformat(),
        "tipo": "cenario hipotetico declarado (nao evidencia, nao forward)",
        "hipoteses": {
            "Q_face_senior": Q, "cr_inicial": CR_INICIAL,
            "reserva_frac_Q_btc": RESERVA_FRAC, "sniv_frac_Q": SNIV_FRAC,
            "bniv_frac_Q": BNIV_FRAC, "kc_cobertura_calma": KC_COBERTURA_CALMA,
            "kc_cobertura_estresse": KC_COBERTURA_ESTRESSE,
            "cr_liquidacao_params_v1": CR_LIQUIDACAO, "bonus_params_v1": BONUS,
            "vol_sem_comprador": True, "vol_resgate": "so excedente (fecha em estresse)",
        },
        "cenarios": [
            {**{k: (round(v, 4) if isinstance(v, float) else v)
                for k, v in vars(r).items() if k != "notas"},
             "corrida_sequencial": corrida_sequencial(r)}
            for r in resultados],
        "cr_breakeven_bad_debt_zero": breakevens,
    }
    destino = (Path(__file__).resolve().parent.parent
               / "state" / "simulator_state"
               / f"crise_integrada_{date.today().isoformat()}.json")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(saida, indent=1, ensure_ascii=False),
                       encoding="utf-8")
    print(f"\nJSON: {destino}")


if __name__ == "__main__":
    main()
