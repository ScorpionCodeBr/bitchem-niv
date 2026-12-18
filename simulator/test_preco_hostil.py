"""Preco hostil de terceiro nao corrompe o estado (2026-12-18).

Copias do estado real em /tmp mostraram que NaN, infinito, zero e
negativo eram aceitos e escritos. Contrato: init()/advance() so
aceitam preco finito e positivo, rejeitam antes de escrever, e um
preco valido (inclusive crash grande) continua aceito. Estado
sintetico em temporario; o estado real nunca e lido nem escrito.
"""
import json
import math
import tempfile
from pathlib import Path

import nanocosm_forward as nf


def _estado():
    return {
        "genesis_date": "cenario-hipotetico", "genesis_btc_usd": 100.0,
        "last_btc_usd": 100.0, "last_update": "2026-12-18T00:00:00+00:00",
        "niv_index": 1.0, "vol_index": 1.0, "premium": 0.0,
        "reserve_pool": 0.0, "bad_debt": 0.0, "rounds": 1, "history": [],
        "clients": [{"kind": "conservador", "wealth": 1.0, "initial": 1.0,
                     "peak": 1.0, "max_dd": 0.0, "pnl": 0.0,
                     "w": {"BTC": 1.0, "NIV": 0.0, "VOL": 0.0,
                           "sNIV": 0.0, "bNIV": 0.0},
                     "bankrupt": False, "margin_debt": 0.0,
                     "deleveraged": False, "liquidations": 0}],
    }


def _com_estado(fn):
    original = nf.STATE
    with tempfile.TemporaryDirectory() as d:
        nf.STATE = Path(d) / "estado.json"
        nf.STATE.write_text(json.dumps(_estado()))
        try:
            return fn(nf.STATE)
        finally:
            nf.STATE = original


def test_preco_invalido_rejeitado_sem_escrever():
    for preco in (math.nan, math.inf, -math.inf, 0.0, -100.0, True, "100"):
        def tenta(p, preco=preco):
            antes = p.read_bytes()
            try:
                nf.advance(preco)
            except ValueError:
                pass
            else:
                raise AssertionError(f"aceitou preco invalido {preco!r}")
            assert p.read_bytes() == antes, "estado escrito na rejeicao"
        _com_estado(tenta)


def test_init_invalido_rejeitado_e_crash_valido_aceito():
    original = nf.STATE
    with tempfile.TemporaryDirectory() as d:
        nf.STATE = Path(d) / "estado.json"
        try:
            try:
                nf.init(math.nan)
            except ValueError:
                pass
            else:
                raise AssertionError("init aceitou NaN")
            assert not nf.STATE.exists()
        finally:
            nf.STATE = original

    def crash(p):
        s = nf.advance(10.0)  # -90% hipotetico: valido, sem banda inventada
        assert s["rounds"] == 2 and math.isfinite(s["niv_index"])
    _com_estado(crash)


def test_salto_implausivel_rejeitado_sem_confirmacao():
    for preco in (1e308, 1e-308, 1001.0, 9.0):  # fora de [1/10,10]x 100
        def tenta(p, preco=preco):
            antes = p.read_bytes()
            try:
                nf.advance(preco)
            except ValueError:
                pass
            else:
                raise AssertionError(f"aceitou salto {preco!r} em silencio")
            assert p.read_bytes() == antes
        _com_estado(tenta)

    def confirmado(p):
        # Movimento real verificado continua possivel, nunca silencioso.
        s = nf.advance(2000.0, confirmar_extremo=True)
        assert s["rounds"] == 2
    _com_estado(confirmado)
