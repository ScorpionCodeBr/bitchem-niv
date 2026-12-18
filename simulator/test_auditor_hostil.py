"""Auditor do forward com --estado de terceiro, limitado (2026-12-18).

Copias em scratch mostraram estado de 70 MiB lido, auditado e
aprovado 19/19 sem teto, e 20.000 clientes processados inteiros.
Contrato: _carregar_estado() com teto declarado de bytes (stat antes
de ler) e de clientes, aninhamento patologico e constantes nao
finitas viram ValueError, e estado legitimo carrega identico.
Estado sintetico em temporario; o estado real nunca e tocado.
"""
import json
import tempfile
from pathlib import Path

import hard_forward_audit as ha


def _tenta(dados):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "estado.json"
        p.write_bytes(dados if isinstance(dados, bytes) else dados.encode())
        try:
            ha._carregar_estado(p)
        except ValueError:
            return
        raise AssertionError("estado hostil aceito pelo auditor")


def test_tetos_declarados_e_gigante_rejeitado():
    assert ha.ESTADO_TETO_BYTES == 64 * 1024 * 1024
    assert ha.ESTADO_TETO_CLIENTES == 3000
    teto = ha.ESTADO_TETO_BYTES
    ha.ESTADO_TETO_BYTES = 1024
    try:
        _tenta(json.dumps({"clients": [], "lixo": "x" * 5000}))
    finally:
        ha.ESTADO_TETO_BYTES = teto


def test_hostis_rejeitados_e_legitimo_carrega():
    _tenta("[" * 200000 + "]" * 200000)
    _tenta('{"clients": [], "reserve_pool": NaN}')
    _tenta('{"clients": [], "reserve_pool": Infinity}')
    _tenta("[1, 2, 3]")
    _tenta(json.dumps({"clients": [{}] * (ha.ESTADO_TETO_CLIENTES + 1)}))
    _tenta(json.dumps({"clients": "nao-lista"}))
    legitimo = {"clients": [{"kind": "conservador"}], "rounds": 1}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "estado.json"
        p.write_text(json.dumps(legitimo))
        assert ha._carregar_estado(p) == legitimo
