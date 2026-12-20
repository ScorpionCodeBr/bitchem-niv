"""Teste direto de falencia no nanocosmo forward (fatia 04, modo hard).

O que o codigo promete (nanocosm_forward.advance): cliente com
wealth < 0.15 * initial apos o retorno da rodada vira bankrupt,
o residuo positivo vai ao reserve_pool, wealth e pesos zeram, e
bankrupt pula as rodadas seguintes (continue no inicio do laco).
Correcao 2026-12-17 (margin stop): posicao alavancada tem divida
de margem fixa e liquida a CR=1,5 antes do zero -- os testes do
fim do arquivo cobrem liquidacao, insolvencia pre-existente e
reentrada.

Cenario hipotetico declarado, como manda o marco zero: os precos
100 -> 90 -> 81 etc. sao apenas retornos hipoteticos de BTC entre
rodadas ("se cair 10%, entao..."), nao backtest historico nem preco
inventado de moeda alguma -- fiat aqui e so o termometro do retorno.
Estado 100% sintetico em arquivo temporario: STATE e redirecionado
para tmp em cada teste e restaurado no finally; o estado real em
state/simulator_state/nanocosm_forward.json nunca e lido nem
escrito por este arquivo.

Por que os numeros sao deterministicos e robustos: o RNG de
advance() tem semente fixa (rounds + 99) e os pesos novos sao
combinacao convexa dos pesos antigos com o alvo (speed 0.15, ou
0.5 para arbitrador). Com w inicial 100% BTC e r = -10%, o retorno
da carteira de um conservador (sem alavancagem) fica entre
aprox. -11,8% e -8,6% qualquer que seja o alvo sorteado (BTC -10%
com peso >= 0,85; o resto entre VOL -22% e bNIV -0,5% com peso
<= 0,15). Logo wealth 0,16 -> 0,141..0,146 (abaixo de 0,15: fali)
e wealth 0,175 -> >= 0,154 (acima: nao fali), sem depender do
sorteio. Com r = 0 os retornos dos ativos sao da ordem da fee
(~2e-6), entao wealth praticamente nao se move e o limiar pode
ser testado com margem de 1e-4.
"""

import copy
import json
import tempfile
from pathlib import Path

import nanocosm_forward as nf
from nanocosm import ASSETS

LIMIAR = 0.15  # fracao de initial abaixo da qual o cliente fali


def _cliente(kind="conservador", wealth=1.0, initial=1.0, w=None):
    """Cliente sintetico com livro consistente: pnl = wealth - initial."""
    peak = max(wealth, initial)
    return {
        "kind": kind,
        "wealth": wealth,
        "initial": initial,
        "peak": peak,
        "max_dd": min(0.0, wealth / peak - 1),
        "pnl": wealth - initial,
        "w": w or {"BTC": 1.0, "NIV": 0.0, "VOL": 0.0, "sNIV": 0.0, "bNIV": 0.0},
        "bankrupt": False,
    }


def _rodar(clientes, precos, reserve_pool=0.0):
    """Avanca o nanocosmo em estado temporario; devolve copia de cada rodada.

    precos: precos hipoteticos de BTC por rodada, a partir de
    last_btc_usd = 100 (100 -> 90 e o retorno hipotetico de -10%).
    """
    estado_real = nf.STATE
    with tempfile.TemporaryDirectory() as tmp:
        nf.STATE = Path(tmp) / "nanocosm_forward.json"
        assert nf.STATE != estado_real  # nunca o estado real do forward
        try:
            estado = {
                "genesis_date": "cenario-hipotetico",
                "genesis_btc_usd": 100.0,
                "last_btc_usd": 100.0,
                "last_update": "cenario-hipotetico",
                "niv_index": 1.0,
                "premium": 0.0,
                "reserve_pool": reserve_pool,
                "rounds": 0,
                "clients": copy.deepcopy(clientes),
            }
            nf.STATE.write_text(json.dumps(estado))
            return [copy.deepcopy(nf.advance(p)) for p in precos]
        finally:
            nf.STATE = estado_real


def test_abaixo_do_limiar_apos_retorno_adverso_fali():
    """(1) Cruzar o limiar por retorno adverso: bankrupt, wealth 0, pesos 0.

    Controle causal: o mesmo cliente, com retorno zero, NAO fali --
    quem mata e o retorno de -10%, nao o nivel inicial sozinho.
    """
    vitima = _cliente(wealth=0.16, initial=1.0)  # acima de 0,15

    (controle,) = _rodar([vitima], [100.0])      # r = 0
    c = controle["clients"][0]
    assert not c["bankrupt"] and c["wealth"] > LIMIAR * c["initial"]

    (depois,) = _rodar([vitima], [90.0])         # r = -10% hipotetico
    c = depois["clients"][0]
    assert c["bankrupt"] is True
    assert c["wealth"] == 0.0
    assert c["w"] == {a: 0.0 for a in ASSETS}
    # O residuo pre-transferencia estava de fato abaixo do limiar.
    residuo = depois["reserve_pool"]
    assert 0.0 < residuo < LIMIAR * c["initial"]


def test_residuo_positivo_integral_ao_reserve_pool_com_conservacao():
    """(2) Residuo positivo vai inteiro ao reserve_pool; nada surge do nada.

    Identidade de conservacao: (soma wealth + reserve) depois menos
    antes == soma dos ganhos/perdas da rodada (delta de pnl de todos,
    inclusive o falido, cujo pnl registra o ganho antes da
    transferencia do residuo).
    """
    clientes = [
        _cliente(wealth=0.16, initial=1.0),                    # vai falir
        _cliente(kind="poupador", wealth=2.0, initial=2.0),
        _cliente(kind="fundo", wealth=2.0, initial=2.0),
        _cliente(kind="maximalista", wealth=2.0, initial=2.0),
    ]
    reserve_antes = 0.5  # pool preexistente: so o delta e do residuo
    (depois,) = _rodar(clientes, [90.0], reserve_pool=reserve_antes)

    vitima = depois["clients"][0]
    assert vitima["bankrupt"] and vitima["wealth"] == 0.0
    assert all(not c["bankrupt"] for c in depois["clients"][1:])

    # Residuo integral: delta do pool == wealth da vitima logo antes
    # da transferencia (wealth_antes + ganho da rodada).
    ganho_vitima = vitima["pnl"] - clientes[0]["pnl"]
    residuo_esperado = clientes[0]["wealth"] + ganho_vitima
    assert residuo_esperado > 0.0
    assert abs((depois["reserve_pool"] - reserve_antes)
               - residuo_esperado) < 1e-12

    # Conservacao total da rodada.
    total_antes = sum(c["wealth"] for c in clientes) + reserve_antes
    total_depois = (sum(c["wealth"] for c in depois["clients"])
                    + depois["reserve_pool"])
    ganhos = sum(d["pnl"] - a["pnl"]
                 for a, d in zip(clientes, depois["clients"], strict=True))
    assert abs((total_depois - total_antes) - ganhos) < 1e-12


def test_falido_nao_participa_nem_ressuscita():
    """(3) Bankrupt pula as rodadas seguintes: nem ganha na alta,
    nem perde (nem deve) na queda, nem credita o pool de novo."""
    clientes = [
        _cliente(wealth=0.16, initial=1.0),                    # fali na 1a
        _cliente(kind="poupador", wealth=2.0, initial=2.0),    # sobrevive
    ]
    # r: -10% (morte), +50% (90->135), -50% (135->67,5), hipoteticos.
    rodadas = _rodar(clientes, [90.0, 135.0, 67.5])
    morte, alta, queda = rodadas

    falido_morte = morte["clients"][0]
    assert falido_morte["bankrupt"] and falido_morte["wealth"] == 0.0
    # O sobrevivente de fato se moveu nas rodadas seguintes (o teste
    # nao e vacuo: houve mercado, so o falido ficou fora).
    assert alta["clients"][1]["wealth"] > morte["clients"][1]["wealth"]
    assert queda["clients"][1]["wealth"] < alta["clients"][1]["wealth"]
    assert not queda["clients"][1]["bankrupt"]

    for estado in (alta, queda):
        falido = estado["clients"][0]
        assert falido["bankrupt"] is True
        assert falido["wealth"] == 0.0
        assert falido["w"] == {a: 0.0 for a in ASSETS}
        # Livro congelado no instante da morte: pnl/peak/max_dd iguais.
        assert falido["pnl"] == falido_morte["pnl"]
        assert falido["peak"] == falido_morte["peak"]
        assert falido["max_dd"] == falido_morte["max_dd"]
        # Residuo creditado uma unica vez, na rodada da morte.
        assert estado["reserve_pool"] == morte["reserve_pool"]
        # Historico de auditoria conta so os vivos.
        assert estado["history"][-1]["alive"] == 1


def test_logo_acima_do_limiar_nao_fali():
    """(4) Logo acima do limiar nao fali; logo abaixo fali mesmo sem
    retorno adverso -- o limiar e de nivel de wealth, nao de retorno."""
    # 0,1501 com r = 0: retornos ~fee (~1e-6) nao cruzam a margem 1e-4.
    (depois,) = _rodar([_cliente(wealth=0.1501, initial=1.0)], [100.0])
    c = depois["clients"][0]
    assert not c["bankrupt"]
    assert c["wealth"] > LIMIAR * c["initial"]
    assert abs(sum(c["w"].values()) - 1.0) < 1e-6  # continua alocado
    assert depois["reserve_pool"] == 0.0

    # 0,175 sofrendo o mesmo -10% que mata o cliente de 0,16: sobrevive.
    (depois,) = _rodar([_cliente(wealth=0.175, initial=1.0)], [90.0])
    c = depois["clients"][0]
    assert not c["bankrupt"] and c["wealth"] > LIMIAR * c["initial"]

    # Contraste: 0,1499 ja nasce abaixo e fali ate com r = 0.
    (depois,) = _rodar([_cliente(wealth=0.1499, initial=1.0)], [100.0])
    c = depois["clients"][0]
    assert c["bankrupt"] and c["wealth"] == 0.0
    assert depois["reserve_pool"] > 0.0


def test_falencia_nao_contamina_outros_alem_do_mercado():
    """(5) Contagio: com/sem o falido, os outros sao IDENTICOS na
    rodada da morte; na rodada seguinte a diferenca e pequena e
    limitada. Canais reais: premium via flow/total (sozinho,
    ~4e-5 relativo neste cenario) e deslocamento da sequencia do
    RNG ao pular o falido (domina: total medido 8,9e-4 relativo
    numa rodada de -10%; teto assertado 2e-3). O deslocamento do
    RNG e artefato de simulacao, nao economia: se um dia cada
    cliente tiver RNG proprio, este numero deve cair ao canal do
    premium."""
    w = {"BTC": 0.2, "NIV": 0.4, "VOL": 0.05, "sNIV": 0.3, "bNIV": 0.05}
    outros = [_cliente(kind=k, wealth=2.0, initial=2.0, w=dict(w))
              for k in ("conservador", "poupador", "fundo", "maximalista")]
    # Mesmo initial e mesmos pesos; so o wealth atual difere (perdas
    # passadas). A vitima e a primeira da lista: posicao em que o
    # deslocamento do RNG mais poderia contaminar os demais. Com
    # esses pesos e r = -10%, o retorno da carteira fica entre
    # -6,6% e -3,4% qualquer que seja o alvo (0,85 * retorno dos
    # pesos atuais + 0,15 * retorno do alvo): 0,155 -> no maximo
    # 0,1497 (fali garantido) e 1,0 -> no minimo 0,934 (sobrevive).
    com_morte = [_cliente(wealth=0.155, initial=1.0, w=dict(w))] + outros
    sem_morte = [_cliente(wealth=1.0, initial=1.0, w=dict(w))] + \
        copy.deepcopy(outros)

    # Rodada 1: r = -10% mata a vitima so no cenario A. Rodada 2:
    # r = -10% de novo (90 -> 81), ja com o falido fora do laco em A.
    a1, a2 = _rodar(com_morte, [90.0, 81.0])
    b1, b2 = _rodar(sem_morte, [90.0, 81.0])
    assert a1["clients"][0]["bankrupt"] and not b1["clients"][0]["bankrupt"]

    # Rodada da morte: retorno de mercado e sorteios identicos para
    # os outros (a falencia so zera a vitima, depois do ganho dela).
    for ca, cb in zip(a1["clients"][1:], b1["clients"][1:], strict=True):
        assert ca["wealth"] == cb["wealth"]
        assert ca["w"] == cb["w"]
        assert ca["pnl"] == cb["pnl"]
        assert not ca["bankrupt"]

    # Rodada seguinte: contagio existe (premium difere: flow/total
    # sem a vitima), mas o efeito no wealth dos outros e pequeno
    # frente ao retorno de mercado de -10% da rodada.
    assert a1["premium"] != b1["premium"]  # canal do premium e real
    for ca, cb in zip(a2["clients"][1:], b2["clients"][1:], strict=True):
        assert abs(ca["wealth"] / cb["wealth"] - 1) < 2e-3


def test_margin_stop_liquida_antes_do_zero_sem_bad_debt():
    """Margin stop (correcao 2026-12-17, apos A1/A4 do forward
    emulado): especulador (alavancagem 1,8, divida de margem
    0,8*wealth) 100% em VOL, r = -50% hipotetico. Antes da
    correcao o wealth cruzava o zero (retorno da carteira
    <= -76,9% x 1,8) e virava bad debt. Agora a posicao fecha
    ao longo do caminho quando o CR toca 1,5: equity pre-bonus
    = 0,5*divida = 0,40, bonus de 10% da divida (0,08) vai a
    reserva, sobra wealth 0,32 em NIV, desalavancado, sem falir
    e sem bad debt. Conservacao: wealth + reserva = 0,40 =
    1,0 + ganho de mercado registrado no pnl (-0,60)."""
    clientes = [_cliente(
        kind="especulador", wealth=1.0, initial=1.0,
        w={"BTC": 0.0, "NIV": 0.0, "VOL": 1.0, "sNIV": 0.0, "bNIV": 0.0})]
    (depois,) = _rodar(clientes, [50.0])  # r = -50% hipotetico
    c = depois["clients"][0]
    assert not c["bankrupt"]
    assert c["liquidations"] == 1 and c["deleveraged"] is True
    assert c["margin_debt"] == 0.0
    assert abs(c["wealth"] - 0.32) < 1e-12, c["wealth"]
    assert c["w"] == {"BTC": 0.0, "NIV": 1.0, "VOL": 0.0,
                      "sNIV": 0.0, "bNIV": 0.0}
    assert abs(depois["reserve_pool"] - 0.08) < 1e-12
    assert depois.get("bad_debt", 0.0) == 0.0
    ganho = c["pnl"] - clientes[0]["pnl"]
    assert abs(ganho - (-0.60)) < 1e-12, ganho
    total_depois = (c["wealth"] + depois["reserve_pool"]
                    - depois.get("bad_debt", 0.0))
    assert abs((total_depois - 1.0) - ganho) < 1e-12
    assert depois["history"][-1]["liquidations_round"] == 1


def test_insolvente_ja_na_entrada_registra_bad_debt_sem_apagar():
    """O livro de bad debt continua existindo para quem ja entra
    insolvente (gap atraves do gatilho / estado impossivel):
    wealth negativo com divida de margem nao some -- fali e a
    divida fica registrada, com conservacao. O margin stop
    impede cruzar o zero ao longo do caminho; nao finge que
    insolvencia pre-existente nao existe."""
    cliente = _cliente(kind="especulador", wealth=-0.1, initial=1.0)
    cliente.update({"margin_debt": 10.0, "deleveraged": False,
                    "liquidations": 0})
    (depois,) = _rodar([cliente], [100.0])  # r = 0
    c = depois["clients"][0]
    assert c["bankrupt"] and c["wealth"] == 0.0
    assert abs(depois.get("bad_debt", 0.0) - 0.1) < 1e-12
    ganho = c["pnl"] - cliente["pnl"]
    total_depois = (c["wealth"] + depois["reserve_pool"]
                    - depois.get("bad_debt", 0.0))
    assert abs((total_depois - cliente["wealth"]) - ganho) < 1e-12


def test_reentrada_so_com_margem_restaurada():
    """Cliente liquidado fica desalavancado em NIV enquanto
    wealth < initial; ao restaurar a margem inicial, pode
    realavancar (divida volta a (alavancagem-1)*wealth)."""
    base = _cliente(kind="especulador", wealth=0.32, initial=1.0,
                    w={"BTC": 0.0, "NIV": 1.0, "VOL": 0.0,
                       "sNIV": 0.0, "bNIV": 0.0})
    base.update({"margin_debt": 0.0, "deleveraged": True,
                 "liquidations": 1})
    (depois,) = _rodar([base], [100.0])  # r = 0, wealth ~0,32
    c = depois["clients"][0]
    assert c["deleveraged"] is True and c["margin_debt"] == 0.0
    assert c["w"]["NIV"] == 1.0 and not c["bankrupt"]

    restaurado = dict(base, wealth=1.0, pnl=0.0, peak=1.0)
    (depois,) = _rodar([restaurado], [100.0])
    c = depois["clients"][0]
    assert c["deleveraged"] is False
    assert abs(c["margin_debt"] - 0.8) < 1e-12

if __name__ == "__main__":
    import sys
    import traceback

    testes = [(nome, fn) for nome, fn in sorted(globals().items())
              if nome.startswith("test_") and callable(fn)]
    passaram = 0
    for nome, fn in testes:
        try:
            fn()
        except Exception:
            print(f"REPROVOU {nome}")
            traceback.print_exc()
        else:
            passaram += 1
            print(f"PASSOU   {nome}")
    print(f"\n{passaram}/{len(testes)} testes passaram")
    sys.exit(0 if passaram == len(testes) else 1)
