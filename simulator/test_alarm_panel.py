"""Testes do painel M=21 com alarme opção A (alarm_panel.py).

Funções test_* simples, stdlib puro — mesmo estilo que run_tests.py
coleta (o runner inclui este módulo na lista dele).
Rodar direto também funciona: python3 test_alarm_panel.py

Cobre a fatia 07 (frente A): painel cheio de 21 com stake travado,
mediana honesta dos reports, corte de grupo de 11 com prova externa
verificada restando 10 honestos com a mediana deles, falsa acusação
não cortando honesto, e grupo <= k não cortando. Reports de R nos
testes são cenário declarado (unidades arbitrárias), não preço.
"""
import sys
from decimal import Decimal

from alarm_option_a import (ACCUSER_BOND_C, BOUNTY_B, FRANCHISE_X,
                            AccusationState, ExternalProof, OperatorState)
from alarm_panel import AlarmPanel
from params_v1 import get


def make_panel():
    """Painel cheio: M operadores financiados exatamente com S'."""
    panel = AlarmPanel()
    ids = [f"op{i}" for i in range(panel.m)]
    panel.register_panel(ids, funding_each=panel.stake)
    return panel, ids


def report_all(panel, ids, r):
    for op_id in ids:
        panel.report_price(op_id, r)


def test_painel_cheio_21_com_stake_travado():
    panel, ids = make_panel()
    # M, k e S' vêm de params_v1, não de constante copiada no painel.
    assert panel.m == int(get("operadores_m")) == 21
    assert panel.k == int(get("teto_grupo_k")) == 7
    assert panel.stake == Decimal(str(get("stake_operador_s_linha")))
    assert panel.active_count() == 21
    assert set(panel.active_ids()) == set(ids)
    for op_id in ids:
        op = panel.alarm.operators[op_id]
        assert op.state is OperatorState.ACTIVE
        assert op.locked_stake == panel.stake
        assert panel.alarm.balance(op_id) == 0  # tudo travado
    panel.assert_conservation()


def test_painel_recusa_tamanho_errado_e_duplicado():
    panel = AlarmPanel()
    try:
        panel.register_panel([f"op{i}" for i in range(panel.m - 1)],
                             funding_each=panel.stake)
        raise AssertionError("painel com M-1 deveria recusar")
    except ValueError:
        pass
    try:
        panel.register_panel(["op0"] * panel.m, funding_each=panel.stake)
        raise AssertionError("painel com duplicados deveria recusar")
    except ValueError:
        pass
    assert panel.active_count() == 0
    panel.assert_conservation()


def test_mediana_honesta_dos_reports():
    panel, ids = make_panel()
    # Reports declarados 1..21 embaralhados: mediana simples = 11.
    valores = [21, 1, 20, 2, 19, 3, 18, 4, 17, 5, 16,
               6, 15, 7, 14, 8, 13, 9, 12, 10, 11]
    for op_id, r in zip(ids, valores, strict=True):
        panel.report_price(op_id, r)
    assert panel.median_r() == Decimal(11)
    # Report novo substitui o antigo do mesmo operador.
    panel.report_price(ids[0], 11)
    assert panel.median_r() == Decimal(11)
    panel.assert_conservation()


def test_corte_de_11_com_prova_resta_10_honestos_e_mediana_deles():
    panel, ids = make_panel()
    grupo, honestos = ids[:11], ids[11:]
    assert len(honestos) == 10
    report_all(panel, honestos, 100)   # R honesto (cenário declarado)
    report_all(panel, grupo, 200)      # grupo reporta o dobro
    # 11 de 21: antes do corte a mediana está capturada pelo grupo.
    assert panel.median_r() == Decimal(200)

    panel.fund_account("delator", ACCUSER_BOND_C)
    acc = panel.accuse_and_slash(
        "delator", grupo, ExternalProof("prova-externa-1", True))

    assert acc.state is AccusationState.FINAL_SLASHED
    assert acc.slash_pool == 11 * panel.stake - FRANCHISE_X
    for op_id in grupo:
        assert panel.operator_state(op_id) is OperatorState.EXPELLED
        assert panel.alarm.operators[op_id].locked_stake == 0
    # Restam exatamente os 10 honestos, ativos e com stake travado.
    assert panel.active_count() == 10
    assert set(panel.active_ids()) == set(honestos)
    for op_id in honestos:
        assert panel.alarm.operators[op_id].locked_stake == panel.stake
    # Reports dos expulsos não contam: mediana volta a ser a honesta.
    assert set(panel.active_reports()) == set(honestos)
    assert panel.median_r() == Decimal(100)
    # Delator: caução de volta + recompensa b sobre o pool.
    assert panel.alarm.balance("delator") == (
        ACCUSER_BOND_C + BOUNTY_B * acc.slash_pool)
    assert panel.alarm.reserve == (1 - BOUNTY_B) * acc.slash_pool
    panel.assert_conservation()


def test_falsa_acusacao_nao_corta_honesto():
    panel, ids = make_panel()
    report_all(panel, ids, 100)
    assert panel.median_r() == Decimal(100)
    grupo = ids[:11]
    panel.fund_account("acusador", ACCUSER_BOND_C)
    acc = panel.accuse_and_slash(
        "acusador", grupo,
        ExternalProof("prova-forjada", verified=False))
    assert acc.state is AccusationState.DISMISSED_NO_PROOF
    assert acc.slash_pool == 0
    # Ninguém cortado: 21 ativos, stakes intactos, mediana igual.
    assert panel.active_count() == 21
    for op_id in ids:
        assert panel.operator_state(op_id) is OperatorState.ACTIVE
        assert panel.alarm.operators[op_id].locked_stake == panel.stake
    assert panel.median_r() == Decimal(100)
    # A falsa acusação custa ao acusador: caução compensou os acusados.
    assert panel.alarm.balance("acusador") == 0
    assert all(panel.alarm.balance(op_id) > 0 for op_id in grupo)
    assert panel.alarm.reserve == 0
    panel.assert_conservation()


def test_grupo_ate_k_com_prova_nao_corta():
    panel, ids = make_panel()
    report_all(panel, ids, 100)
    grupo = ids[:panel.k]  # 7 = teto: controle comum permitido
    assert len(grupo) == 7
    panel.fund_account("delator", ACCUSER_BOND_C)
    acc = panel.accuse_and_slash(
        "delator", grupo, ExternalProof("prova-externa-2", True))
    assert acc.state is AccusationState.DISMISSED_NO_VIOLATION
    assert acc.slash_pool == 0
    assert panel.active_count() == 21
    for op_id in ids:
        assert panel.operator_state(op_id) is OperatorState.ACTIVE
        assert panel.alarm.operators[op_id].locked_stake == panel.stake
    assert panel.median_r() == Decimal(100)
    assert panel.alarm.reserve == 0
    panel.assert_conservation()


def test_quem_saiu_nao_conta_na_mediana():
    panel, ids = make_panel()
    report_all(panel, ids[:10], 100)
    report_all(panel, ids[10:20], 102)
    panel.report_price(ids[20], 10000)  # report extremo de quem vai sair
    assert panel.median_r() == Decimal(102)
    panel.exit_operator(ids[20])
    assert panel.operator_state(ids[20]) is OperatorState.EXITED
    assert panel.active_count() == 20
    # 20 reports restantes: média dos dois centrais (100 e 102).
    assert panel.median_r() == Decimal(101)
    assert ids[20] not in panel.active_reports()
    # Aposentado não reporta mais nem reentra com o mesmo id.
    try:
        panel.report_price(ids[20], 100)
        raise AssertionError("aposentado não deveria reportar")
    except ValueError:
        pass
    panel.assert_conservation()


def test_sem_report_mediana_indefinida():
    panel, ids = make_panel()
    try:
        panel.median_r()
        raise AssertionError("sem reports, mediana deveria falhar")
    except ValueError:
        pass
    panel.assert_conservation()


if __name__ == "__main__":
    testes = [(nome, fn) for nome, fn in sorted(globals().items())
              if nome.startswith("test_") and callable(fn)]
    falhas = 0
    for nome, fn in testes:
        try:
            fn()
        except Exception:
            falhas += 1
            print(f"REPROVOU {nome}")
            import traceback
            traceback.print_exc()
        else:
            print(f"PASSOU   {nome}")
    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram")
    sys.exit(1 if falhas or not testes else 0)
