"""Serie do indice da VOL no nanocosmo forward (rodada hard 2026-12-17 06:32).

Problema que isto fecha: o criterio forward
(docs/pt-BR/criterios_forward_v1.md) dizia que a absorcao da VOL
era "nao mensuravel" porque o estado nao guardava indice/serie da
VOL, limitando todo horizonte a PASSOU COM RESSALVA. O criterio
permite comecar a serie agora: "a medicao vale do inicio da serie
em diante, declarado; nao se reconstroi a VOL do passado".

O que a serie prova: a variacao acumulada da VOL desde o inicio
declarado, comparavel a variacao da NIV no mesmo trecho (razao de
absorcao desde o inicio da serie). O que ela NAO prova: absorcao
desde a genese do projeto -- para o estado vivo, que nasceu sem a
serie, esse trecho continua nao mensuravel para sempre.

Contrato testado aqui (registro, nao economia -- nenhum numero
existente muda):
- init() nasce com vol_index 1.0 e vol_series_start na rodada 0;
- advance() sobre estado sem vol_index (transicao) declara a base
  1.0 no fim da rodada anterior, NAO aplica o retorno VOL da
  rodada de transicao ao indice (vol_ret None no history) e nao
  muda niv/premium/riqueza em relacao ao mesmo cenario com a serie
  ja existente;
- da rodada seguinte em diante, vol_index compoe exatamente o
  mesmo retorno VOL das carteiras:
  max(piso, beta_vol * r - fee * coef), com fee da regua estavel
  herdada registrada em params_v1.py;
- cada entrada nova do history guarda vol_ret e vol_index;
  entradas antigas nao sao reescritas (sem reconstrucao do passado).

Cenarios hipoteticos declarados (marco zero): precos 100 -> 110
etc. sao retornos hipoteticos de BTC entre rodadas, nao backtest.
Estado 100% sintetico em arquivo temporario: STATE e redirecionado
para tmp em cada teste e restaurado no finally; o estado real em
state/simulator_state/nanocosm_forward.json nunca e lido
nem escrito por este arquivo.
"""

import copy
import json
import tempfile
from pathlib import Path

import nanocosm_forward as nf
from params_v1 import get as _param_get


def _fee_rodada():
    """Fee por rodada da regua, na mesma ordem de conta de advance()."""
    return (_param_get("regua_estavel_herdada") / 100
            / _param_get("controle_dias_por_ano_fee")
            / _param_get("controle_rodadas_por_dia"))


def _vol_ret_esperado(r):
    """Retorno VOL de uma rodada, direto dos parametros registrados."""
    return max(_param_get("vol_piso_retorno_rodada"),
               _param_get("beta_vol") * r
               - _fee_rodada() * _param_get("vol_coef_fee"))


def _cliente(kind="conservador", wealth=1.0, initial=1.0):
    return {
        "kind": kind, "wealth": wealth, "initial": initial,
        "peak": max(wealth, initial), "max_dd": 0.0,
        "pnl": wealth - initial,
        "w": {"BTC": 1.0, "NIV": 0.0, "VOL": 0.0, "sNIV": 0.0, "bNIV": 0.0},
        "bankrupt": False,
    }


def _estado_pre_serie(**extra):
    """Estado sintetico como o vivo pre-serie: sem vol_index.

    rounds=198 e niv_index=1.02 de proposito: distinguem "fim da
    rodada anterior" de genese e da rodada nova.
    """
    estado = {
        "genesis_date": "cenario-hipotetico",
        "genesis_btc_usd": 100.0,
        "last_btc_usd": 100.0,
        "last_update": "2026-12-17T09:00:00+00:00",
        "niv_index": 1.02,
        "premium": 0.0,
        "reserve_pool": 0.0,
        "bad_debt": 0.0,
        "rounds": 198,
        "clients": [_cliente(), _cliente(kind="poupador", wealth=2.0,
                                         initial=2.0)],
    }
    estado.update(extra)
    return estado


def _rodar(estado, precos):
    """Avanca precos hipoteticos em estado temporario; copia por rodada."""
    estado_real = nf.STATE
    with tempfile.TemporaryDirectory() as tmp:
        nf.STATE = Path(tmp) / "nanocosm_forward.json"
        assert nf.STATE != estado_real  # nunca o estado real do forward
        try:
            nf.STATE.write_text(json.dumps(copy.deepcopy(estado)))
            return [copy.deepcopy(nf.advance(p)) for p in precos]
        finally:
            nf.STATE = estado_real


def test_transicao_cria_base_sem_aplicar_retorno_nem_mudar_economia():
    """(1) Transicao: base 1.0 declarada, retorno da rodada fora da
    serie, e niv/premium/clientes identicos ao cenario em que a
    serie ja existia (registro nao e economia)."""
    # r = +10% hipotetico: o retorno VOL seria ~+22%; se ele entrasse
    # no indice na transicao, vol_index iria a ~1.22, nao ficaria 1.0.
    (transicao,) = _rodar(_estado_pre_serie(), [110.0])

    assert transicao["vol_index"] == 1.0
    inicio = transicao["vol_series_start"]
    assert inicio["round"] == 198            # rodada antes do incremento
    assert transicao["rounds"] == 199
    assert inicio["niv_index"] == 1.02       # niv do fim da rodada 198
    assert inicio["btc_usd"] == 100.0        # BTC do fim da rodada 198
    assert inicio["ts_utc"] == "2026-12-17T09:00:00+00:00"
    assert "sem reconstrucao" in inicio["nota"]

    entrada = transicao["history"][-1]
    assert entrada["vol_ret"] is None        # transicao, documentado
    assert entrada["vol_index"] == 1.0

    # Controle: mesmo cenario com a serie ja existente (base 1.0
    # declarada antes). A economia tem de ser bit a bit a mesma; so
    # o indice da VOL difere, porque la o retorno da rodada entra.
    com_serie = _estado_pre_serie(vol_index=1.0, vol_series_start={
        "round": 198, "ts_utc": "2026-12-17T09:00:00+00:00",
        "niv_index": 1.02, "btc_usd": 100.0, "nota": "controle"})
    (controle,) = _rodar(com_serie, [110.0])
    assert controle["vol_index"] > 1.2       # controle nao e vacuo
    for campo in ("niv_index", "premium", "reserve_pool", "bad_debt",
                  "rounds", "last_btc_usd"):
        assert transicao[campo] == controle[campo], campo
    assert transicao["clients"] == controle["clients"]


def test_rodada_seguinte_aplica_exatamente_o_retorno_vol_da_regua():
    """(2) Depois da transicao, vol_index compoe exatamente
    max(-0.9, 2.20*r - fee*4), com fee da regua; inclusive o piso."""
    # Transicao 100 -> 110 (fora da serie), depois 110 -> 99
    # (r = -10%) e 99 -> 118.8 (r = +20%), hipoteticos.
    _, queda, alta = _rodar(_estado_pre_serie(), [110.0, 99.0, 118.8])

    esperado_queda = _vol_ret_esperado(99.0 / 110.0 - 1)
    assert abs(queda["history"][-1]["vol_ret"] - esperado_queda) < 1e-15
    assert abs(queda["vol_index"] - (1.0 + esperado_queda)) < 1e-15

    esperado_alta = _vol_ret_esperado(118.8 / 99.0 - 1)
    assert abs(alta["history"][-1]["vol_ret"] - esperado_alta) < 1e-15
    esperado_indice = (1.0 + esperado_queda) * (1.0 + esperado_alta)
    assert abs(alta["vol_index"] - esperado_indice) < 1e-15

    # Piso: r = -50% daria 2.20 * -0.5 = -1.1 sem piso; com piso o
    # retorno aplicado e exatamente -0.9 (indice 2.0 -> 0.2).
    com_serie = _estado_pre_serie(vol_index=2.0, vol_series_start={
        "round": 198, "ts_utc": "2026-12-17T09:00:00+00:00",
        "niv_index": 1.02, "btc_usd": 100.0, "nota": "controle"})
    (piso,) = _rodar(com_serie, [50.0])
    assert piso["history"][-1]["vol_ret"] == -0.9
    assert abs(piso["vol_index"] - 0.2) < 1e-15


def test_init_nasce_com_vol_index_um_e_sem_transicao():
    """(3) init(): vol_index 1.0, inicio declarado na genese
    (rodada 0), e a primeira rodada ja compoe o retorno VOL."""
    estado_real = nf.STATE
    with tempfile.TemporaryDirectory() as tmp:
        nf.STATE = Path(tmp) / "nanocosm_forward.json"
        assert nf.STATE != estado_real
        try:
            estado = nf.init(100.0)
            assert estado["vol_index"] == 1.0
            inicio = estado["vol_series_start"]
            assert inicio["round"] == 0
            assert inicio["niv_index"] == 1.0
            assert inicio["btc_usd"] == 100.0
            assert "genese" in inicio["nota"]

            depois = nf.advance(110.0)  # r = +10% hipotetico
            esperado = _vol_ret_esperado(110.0 / 100.0 - 1)
            assert depois["history"][-1]["vol_ret"] is not None
            assert abs(depois["vol_index"] - (1.0 + esperado)) < 1e-15
        finally:
            nf.STATE = estado_real


def test_history_registra_vol_index_sem_reescrever_o_passado():
    """(4) Cada entrada nova do history guarda vol_ret e vol_index;
    entrada antiga (pre-serie) fica intocada, sem campo inventado."""
    antiga = {"round": 198, "ts_utc": "2026-12-17T09:00:00+00:00",
              "btc_usd": 100.0, "niv_index": 1.02}
    rodadas = _rodar(_estado_pre_serie(history=[dict(antiga)]),
                     [110.0, 99.0])
    final = rodadas[-1]

    assert final["history"][0] == antiga     # passado nao reconstruido
    assert "vol_index" not in final["history"][0]
    novas = final["history"][1:]
    assert [e["round"] for e in novas] == [199, 200]
    assert novas[0]["vol_ret"] is None and novas[0]["vol_index"] == 1.0
    assert novas[1]["vol_ret"] is not None
    assert novas[1]["vol_index"] == final["vol_index"]
    # A serie e auditavel so pelo history: indice final = base 1.0
    # vezes o produto dos retornos aplicados registrados.
    produto = 1.0
    for e in novas:
        if e["vol_ret"] is not None:
            produto *= 1.0 + e["vol_ret"]
    assert abs(produto - final["vol_index"]) < 1e-15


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
