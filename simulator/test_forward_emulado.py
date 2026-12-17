"""Testes do forward emulado (fatia 06): equivalência com o motor vivo,
conservação num caminho plano e construção dos cenários adversariais.
Não roda a massa de 1.000 caminhos (isso é forward_emulado.py)."""
import math

import numpy as np

import forward_emulado as fe


def test_replica_equivale_ao_advance_real():
    diferencas = fe.verificar_equivalencia(rodadas=96)
    assert max(diferencas.values()) < 1e-9, diferencas


def test_caminho_plano_conserva_e_sem_bad_debt():
    linha = fe.rodar_nanocosmo(np.zeros(fe.RODADAS), seed_ruido=42)
    assert linha["bad_debt"] == 0.0
    assert linha["conservacao_residuo_rel"] < 1e-9
    assert linha["falencias"] == 0
    assert abs(linha["delta_niv"]) < 0.05


def test_cenarios_adversariais_somam_o_choque_declarado():
    esperado = {"crash30": -0.30, "crash50": -0.50, "crash75": -0.75,
                "alta50": 0.50, "alta100": 1.00}
    for nome, diarios, rodadas, _tipo in fe.cenarios_adversariais():
        total_btc = math.expm1(sum(diarios))
        for rotulo, choque in esperado.items():
            if nome.startswith(rotulo):
                assert abs(total_btc - choque) < 1e-9, (nome, total_btc)
        assert len(rodadas) == fe.RODADAS
        assert len(diarios) == fe.DIAS


def test_equivalencia_com_liquidacao_no_crash():
    """Equivalência réplica x advance() também quando o margin
    stop dispara: 48 rodadas planas, crash instantâneo de -75%
    numa rodada, 47 planas. As diferenças incluem o total de
    liquidações (diferença zero com liquidações > 0 nos dois)."""
    rets = [0.0] * 48 + [-0.75] + [0.0] * 47
    diferencas = fe.verificar_equivalencia(retornos=rets)
    assert max(diferencas.values()) < 1e-9, diferencas


def test_margin_stop_crash75_sem_bad_debt_nem_falencia_em_massa():
    """Regressão A1/A4 (2026-12-17): nos cenários que reprovaram
    (crash -75% instantâneo dia 15 e rampa de 30 dias), o margin
    stop zera o bad debt e as falências ficam dentro do guardrail
    de 30 -- os 37 especuladores liquidam e sobrevivem
    desalavancados em NIV, em vez de falirem."""
    cenarios = {nome: rodadas for nome, _d, rodadas, _t
                in fe.cenarios_adversariais()}
    for nome in ("crash75_instantaneo_dia15", "crash75_rampa30d",
                 "crash75_rampa3d"):
        linha = fe.rodar_nanocosmo(cenarios[nome], seed_ruido=42)
        assert linha["bad_debt"] == 0.0, (nome, linha)
        assert linha["falencias"] <= 30, (nome, linha)
        assert linha["liquidacoes"] >= 37, (nome, linha)
        assert linha["conservacao_residuo_rel"] < 1e-9, (nome, linha)
