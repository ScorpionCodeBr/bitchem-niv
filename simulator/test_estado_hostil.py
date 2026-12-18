"""Estado hostil/patologico nao custa sem limite (2026-12-18).

Copias em scratch mostraram estado de 70 MiB aceito e reescrito
(4,1 s), 20.000 clientes aceitos (1,8 s) e JSON aninhado 200 mil
niveis estourando RecursionError. Contrato: advance() carrega o
estado com teto declarado de bytes (stat antes de ler) e de clientes,
aninhamento patologico vira ValueError, tudo rejeitado sem escrever,
e estado legitimo continua avancando identico. Estado sintetico em
temporario; o estado real nunca e lido nem escrito.
"""
import copy
import json
import tempfile
from pathlib import Path

import nanocosm_forward as nf
from test_preco_hostil import _estado


def _tenta(dados, preco=101.0):
    original = nf.STATE
    with tempfile.TemporaryDirectory() as d:
        nf.STATE = Path(d) / "estado.json"
        nf.STATE.write_bytes(dados)
        try:
            try:
                nf.advance(preco)
            except ValueError:
                pass
            else:
                raise AssertionError("estado hostil aceito")
            assert nf.STATE.read_bytes() == dados, "escrito na rejeicao"
        finally:
            nf.STATE = original


def test_tetos_declarados_e_estado_gigante_rejeitado():
    assert nf.ESTADO_TETO_BYTES == 64 * 1024 * 1024
    assert nf.ESTADO_TETO_CLIENTES == 3000
    # Logica do teto testada com teto pequeno (nao gerar 70 MiB na suite).
    teto = nf.ESTADO_TETO_BYTES
    nf.ESTADO_TETO_BYTES = 1024
    try:
        grande = dict(_estado(), lixo="x" * 5000)
        _tenta(json.dumps(grande).encode())
    finally:
        nf.ESTADO_TETO_BYTES = teto


def test_aninhamento_e_clientes_demais_rejeitados():
    _tenta(("[" * 200000 + "]" * 200000).encode())
    _tenta(b'{"clients": [')  # malformado: JSONDecodeError e ValueError
    _tenta(b'[1, 2, 3]')  # topo nao e objeto
    muitos = _estado()
    muitos["clients"] = [copy.deepcopy(muitos["clients"][0])
                         for _ in range(nf.ESTADO_TETO_CLIENTES + 1)]
    _tenta(json.dumps(muitos).encode())


def test_estado_legitimo_continua_avancando():
    original = nf.STATE
    with tempfile.TemporaryDirectory() as d:
        nf.STATE = Path(d) / "estado.json"
        nf.STATE.write_text(json.dumps(_estado()))
        try:
            s = nf.advance(101.0)
            assert s["rounds"] == 2 and len(s["clients"]) == 1
        finally:
            nf.STATE = original
