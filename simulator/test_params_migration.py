"""Testes anti-divergencia da migracao para params_v1.py (fatia 19).

A migracao de 2026-12-17 trocou literais do nucleo (simulator.py,
nanocosm_forward.py, alarm_option_a.py) por leitura de params_v1.py.
Estes testes provam duas coisas, sem rede e sem tocar o estado real
do forward:
  1. cada constante do nucleo e igual ao valor congelado em
     params_v1.py E ao literal que existia antes da migracao;
  2. um avanco deterministico curto do nanocosmo produz exatamente os
     mesmos numeros de antes da migracao (valores dourados capturados
     do codigo pre-migracao, em estado temporario descartavel).

Se um parametro congelado mudar de proposito (nova versao de
params_v1.py + SPEC), estes testes devem ser atualizados junto, com
changelog -- nunca afrouxados para "passar".

Rodada hard 2026-12-17 06:02: os 40 coeficientes de controle
registrados em params_v1.py na rodada 05:52 (perceived_vol, exp_ret,
leverage, utilidade, velocidades, premium, falencia, piso da VOL,
multiplicadores de fee, ganhos do controlador, 365/48, populacao e
sementes) passaram a ser lidos de la por nanocosm_forward.py. Os
testes abaixo provam, valor a valor, que cada constante lida e igual
ao parametro registrado E ao literal antigo, e que um passo de
advance() em estado temporario reproduz o snapshot dourado capturado
do codigo imediatamente anterior a esta migracao.
"""

import json
import math
import tempfile
from decimal import Decimal
from pathlib import Path

import alarm_option_a
import nanocosm_forward
import params_v1
from simulator import Params


def test_simulator_liquidation_ratio_vem_de_params_v1():
    assert Params().liquidation_ratio == params_v1.get("cr_liquidacao")
    # Literal pre-migracao: a migracao nao pode ter mudado o numero.
    assert Params().liquidation_ratio == 1.5


def test_nanocosm_betas_e_fee_vem_de_params_v1():
    nf = nanocosm_forward
    assert nf.BETA_NIV == params_v1.get("beta_niv") == 0.10
    assert nf.BETA_VOL == params_v1.get("beta_vol") == 2.20
    assert nf.BETA_SNIV == params_v1.get("beta_sniv") == 0.10
    assert nf.BETA_BNIV == params_v1.get("beta_bniv") == 0.05
    # Fee: regua estavel herdada em %/ano -> fracao/ano.
    assert nf.FEE_ANUAL == params_v1.get("regua_estavel_herdada") / 100
    assert nf.FEE_ANUAL == 0.038
    # Coeficientes sobre niv_ret: sNIV herda inteiro, bNIV metade.
    assert nf.COEF_SNIV_SOBRE_NIV == 1.0
    assert nf.COEF_BNIV_SOBRE_NIV == 0.5


def test_nanocosm_formulas_identicas_as_pre_migracao():
    """Compara, numero a numero (== exato), a formula nova com a
    formula literal antiga para varios retornos/estados."""
    nf = nanocosm_forward
    for r, niv_index, premium in [
        (0.0, 1.0, 0.0),
        (0.01, 1.0, 0.0),
        (-0.02, 0.998, 0.08),
        (0.10, 1.05, -0.05),
        (-0.50, 0.90, 0.03),   # VOL bate no piso de -0.9
        (0.25, 1.20, -0.08),
    ]:
        fee_antigo = 0.038 / 365 / 48
        niv_antigo = (0.10 * r - 0.03 * math.log(niv_index) / 48
                      - 0.10 * premium / 48)
        antigo = {"BTC": r, "NIV": niv_antigo,
                  "VOL": max(-0.9, 2.2 * r - fee_antigo * 4),
                  "sNIV": niv_antigo + fee_antigo * 0.7,
                  "bNIV": niv_antigo * 0.5 - fee_antigo}

        fee_novo = nf.FEE_ANUAL / nf.DIAS_POR_ANO_FEE / nf.RODADAS_POR_DIA
        niv_novo = (nf.BETA_NIV * r
                    - nf.CONTROLADOR_GANHO_LN_INDICE
                    * math.log(niv_index) / nf.RODADAS_POR_DIA
                    - nf.CONTROLADOR_GANHO_PREMIUM * premium
                    / nf.RODADAS_POR_DIA)
        novo = {"BTC": r, "NIV": niv_novo,
                "VOL": max(nf.VOL_PISO_RETORNO_RODADA,
                           nf.BETA_VOL * r - fee_novo * nf.VOL_COEF_FEE),
                "sNIV": (nf.COEF_SNIV_SOBRE_NIV * niv_novo
                         + fee_novo * nf.SNIV_COEF_FEE),
                "bNIV": (nf.COEF_BNIV_SOBRE_NIV * niv_novo
                         - fee_novo * nf.BNIV_COEF_FEE)}

        assert novo == antigo, (r, niv_index, premium, novo, antigo)


def test_alarm_constantes_vem_de_params_v1():
    a = alarm_option_a
    assert a.S_PRIME == Decimal(str(params_v1.get("stake_operador_s_linha")))
    assert a.S_PRIME == Decimal("5.59")          # literal pre-migracao
    assert a.CAP_K == params_v1.get("teto_grupo_k") == 7
    assert a.PANEL_M == params_v1.get("operadores_m") == 21
    assert a.BOUNTY_B == Decimal(str(params_v1.get("recompensa_delator_b")))
    assert a.BOUNTY_B == Decimal("0.25")         # literal pre-migracao
    assert isinstance(a.CAP_K, int) and isinstance(a.PANEL_M, int)
    # Auditoria de fechamento 2026-12-17: S e N tambem vem de params.
    assert a.S_BASE == Decimal(str(params_v1.get("stake_base_s")))
    assert a.S_BASE == Decimal("5.12")            # literal pre-migracao
    assert a.FRANCHISE_X == a.S_BASE
    assert a.ACCUSER_BOND_C == a.S_BASE
    assert a.APPEAL_JURY_N == params_v1.get("apelacao_jurados_n") == 45
    # P=11xS; corte liquido de 11 provados e outro numero (56,37).
    assert params_v1.get("pool_cortavel_p") == 11 * 5.12
    assert 11 * a.S_PRIME - a.FRANCHISE_X == Decimal("56.37")


def test_avanco_deterministico_curto_nao_muda():
    """Genesis descartavel + 2 avancos; numeros dourados capturados
    do codigo ANTES da migracao (2026-12-17). O estado real do
    forward nao e tocado: STATE aponta para arquivo temporario."""
    nf = nanocosm_forward
    state_real = nf.STATE
    with tempfile.TemporaryDirectory() as tmp:
        nf.STATE = Path(tmp) / "nanocosm_forward.json"
        try:
            nf.init(100000.0)
            s1 = nf.advance(101000.0)     # BTC +1%
            assert s1["niv_index"] == 1.001
            assert s1["premium"] == 0.08
            assert sum(c["wealth"] for c in s1["clients"]) == 902.0212850246794
            assert s1["reserve_pool"] == 0.0
            assert sum(1 for c in s1["clients"] if not c["bankrupt"]) == 300

            s2 = nf.advance(99000.0)      # BTC -1,98% na rodada
            assert s2["niv_index"] == 0.9988503631364488
            assert s2["premium"] == 0.08
            assert sum(c["wealth"] for c in s2["clients"]) == 885.8921399315792
            assert s2["reserve_pool"] == 0.0
            assert sum(1 for c in s2["clients"] if not c["bankrupt"]) == 300
            assert [h["niv_ret"] for h in s2["history"]] == [
                0.0010000000000000009, -0.0021474893741768256]
        finally:
            nf.STATE = state_real


def test_controle_forward_40_coeficientes_sem_divergencia():
    """Cada um dos 40 coeficientes de controle: valor lido por
    nanocosm_forward == parametro em params_v1.py == literal antigo
    (valor dourado), inclusive o tipo (int nao vira float nem o
    contrario, para a aritmetica continuar bit a bit a mesma)."""
    nf = nanocosm_forward
    # (valor lido, nome em params_v1.py, literal pre-migracao)
    escalares = [
        (nf.RODADAS_POR_DIA, "controle_rodadas_por_dia", 48),
        (nf.DIAS_POR_ANO_FEE, "controle_dias_por_ano_fee", 365),
        (nf.CONTROLADOR_GANHO_LN_INDICE, "controlador_ganho_ln_indice", 0.03),
        (nf.CONTROLADOR_GANHO_PREMIUM, "controlador_ganho_premium", 0.10),
        (nf.VOL_PISO_RETORNO_RODADA, "vol_piso_retorno_rodada", -0.9),
        (nf.VOL_COEF_FEE, "vol_coef_fee", 4),
        (nf.SNIV_COEF_FEE, "sniv_coef_fee", 0.7),
        (nf.BNIV_COEF_FEE, "bniv_coef_fee", 1.0),
        (nf.ALAVANCAGEM_PADRAO, "alavancagem_padrao", 1.0),
        (nf.UTIL_COEF_RETORNO_ESPERADO, "util_coef_retorno_esperado", 4),
        (nf.UTIL_COEF_VARIANCIA_PERCEBIDA,
         "util_coef_variancia_percebida", 2),
        (nf.UTIL_CENTRO_VOL_PERCEBIDA, "util_centro_vol_percebida", 0.5),
        (nf.UTIL_PENALIDADE_ILIQUIDEZ,
         "util_penalidade_iliquidez_sniv_bniv", 0.3),
        (nf.UTIL_RUIDO_GAUSSIANO_SIGMA, "util_ruido_gaussiano_sigma", 0.05),
        (nf.UTIL_COEF_PREMIUM_NIV, "util_coef_premium_niv", 6),
        (nf.UTIL_PENALIDADE_BNIV_SEM_DESCONTO,
         "util_penalidade_bniv_sem_desconto", 1.0),
        (nf.UTIL_LIMIAR_PREMIUM_BNIV, "util_limiar_premium_bniv", -0.01),
        (nf.UTIL_COEF_SOFTMAX, "util_coef_softmax", 2.2),
        (nf.VELOCIDADE_REBALANCEAMENTO_ARBITRADOR,
         "velocidade_rebalanceamento_arbitrador", 0.5),
        (nf.VELOCIDADE_REBALANCEAMENTO_PADRAO,
         "velocidade_rebalanceamento_padrao", 0.15),
        (nf.LIMIAR_FALENCIA_FRACAO_INICIAL,
         "limiar_falencia_fracao_inicial", 0.15),
        (nf.PREMIUM_TETO_ABSOLUTO, "premium_teto_absoluto", 0.08),
        (nf.PREMIUM_GANHO_FLUXO, "premium_ganho_fluxo", 0.6),
        (nf.PREMIUM_DECAIMENTO_RODADA, "premium_decaimento_rodada", 0.05),
        (nf.NANOCOSMO_CLIENTES, "nanocosmo_clientes", 300),
        (nf.NANOCOSMO_SEED_CLIENTES, "nanocosmo_seed_clientes", 7),
        (nf.NANOCOSMO_SEED_RUIDO_OFFSET, "nanocosmo_seed_ruido_offset", 99),
    ]
    # Dicts de advance(): perceived_vol, exp_ret e leverage antigos.
    dicts = [
        (nf.VOL_PERCEBIDA, "vol_percebida",
         {"BTC": 0.49, "NIV": 0.17, "VOL": 1.05, "sNIV": 0.16,
          "bNIV": 0.25}),
        (nf.RETORNO_ESPERADO, "exp_ret",
         {"BTC": 0.10, "NIV": 0.0, "VOL": 0.05, "sNIV": 0.027,
          "bNIV": 0.01}),
        (nf.ALAVANCAGEM, "alavancagem",
         {"especulador": 1.8, "tomador": 1.4, "maximalista": 1.2}),
    ]
    total = len(escalares)
    for lido, nome, dourado in escalares:
        assert lido == params_v1.get(nome) == dourado, nome
        assert type(lido) is type(dourado), nome
    for lido_dict, prefixo, dourado_dict in dicts:
        assert lido_dict == dourado_dict, prefixo
        for chave, dourado in dourado_dict.items():
            nome = f"{prefixo}_{chave.lower()}"
            assert lido_dict[chave] == params_v1.get(nome) == dourado, nome
            assert type(lido_dict[chave]) is type(dourado), nome
            total += 1
    # 27 escalares + 5 + 5 + 3 = os 40 coeficientes registrados.
    assert total == 40


def test_snapshot_dourado_um_passo_advance_estado_temporario():
    """Um passo de advance() em copia temporaria, numeros dourados
    capturados do codigo IMEDIATAMENTE anterior a migracao dos 40
    coeficientes (2026-12-17 06:02). O estado real nao e tocado.

    Cenario A (4 clientes montados a mao, BTC -30%): exercita
    velocidade do arbitrador x padrao, as tres alavancagens,
    penalidade do bNIV (premium 0,02 > -0,01), falencia com residuo
    positivo indo a reserva, e premium NAO saturado (ganho de fluxo
    e decaimento aparecem no numero final).
    Cenario B (genesis de 300, premium -0,05 sem penalidade do bNIV,
    indice 1,2, BTC -50%): exercita piso da VOL, ganhos do
    controlador e 37 falencias de uma vez.

    Changelog 2026-12-17 (margin stop, correcao apos A1/A4 do
    forward emulado): os numeros dourados abaixo foram RECUPTURADOS
    do motor corrigido, porque a mudanca de desenho e intencional
    -- divida de margem fixa com liquidacao a CR=1,5. No cenario A
    o especulador liquida (pnl -0,096 em vez de -0,156; bonus +
    residuo 0,064 a reserva, que vai a 0,564) e ainda fali pelo
    limiar de 15% do initial; os demais clientes sao identicos ao
    snapshot anterior. No cenario B os 37 especuladores LIQUIDAM e
    sobrevivem (300 vivos, reserva 6,2786 de bonus) em vez de
    falirem. Indice, premium e cliente 0 nao mudaram.
    """
    nf = nanocosm_forward
    state_real = nf.STATE

    def cli(kind, wealth, initial, w):
        return {"kind": kind, "wealth": wealth, "initial": initial,
                "peak": max(wealth, initial), "max_dd": 0.0, "pnl": 0.0,
                "w": w, "bankrupt": False}

    with tempfile.TemporaryDirectory() as tmp:
        nf.STATE = Path(tmp) / "nanocosm_forward.json"
        try:
            # --- Cenario A ---
            nf.init(100000.0)
            st = json.loads(nf.STATE.read_text())
            st.update({
                "premium": 0.02, "niv_index": 0.95, "rounds": 5,
                "reserve_pool": 0.5, "bad_debt": 0.25,
                "clients": [
                    cli("arbitrador", 10.0, 10.0,
                        {"BTC": 0.4, "NIV": 0.3, "VOL": 0.0,
                         "sNIV": 0.3, "bNIV": 0.0}),
                    cli("especulador", 0.16, 1.0,
                        {"BTC": 0.2, "NIV": 0, "VOL": 0.8,
                         "sNIV": 0, "bNIV": 0}),
                    cli("tomador", 2.0, 2.0,
                        {"BTC": 0.2, "NIV": 0.3, "VOL": 0.1,
                         "sNIV": 0.3, "bNIV": 0.1}),
                    cli("maximalista", 1.0, 1.0,
                        {"BTC": 0.6, "NIV": 0.2, "VOL": 0.05,
                         "sNIV": 0.15, "bNIV": 0.0}),
                ]})
            nf.STATE.write_text(json.dumps(st))
            s = nf.advance(70000.0)
            assert s["rounds"] == 6
            assert s["niv_index"] == 0.9214908720602093
            assert s["premium"] == 0.016582137242471328
            assert s["reserve_pool"] == 0.5640000000000001
            assert s["bad_debt"] == 0.25
            assert sum(c["wealth"] for c in s["clients"]) == 10.958491887791245
            assert s["history"][-1]["niv_ret"] == -0.030009608357674453
            esperado_a = [
                ("arbitrador", 8.603873670443603, -1.3961263295563975, False,
                 {"BTC": 0.40343124045231227, "NIV": 0.32788436985697267,
                  "VOL": 0.0012710356094983377, "sNIV": 0.2594219986931411,
                  "bNIV": 0.007991355388075574}),
                ("especulador", 0.0, -0.096, True,
                 {"BTC": 0.0, "NIV": 0.0, "VOL": 0.0, "sNIV": 0.0,
                  "bNIV": 0.0}),
                ("tomador", 1.621092703359614, -0.378907296640386, False,
                 {"BTC": 0.19638955288027543, "NIV": 0.321183494322415,
                  "VOL": 0.08511440816887668, "sNIV": 0.3086351021697796,
                  "bNIV": 0.08867744245865333}),
                ("maximalista", 0.7335255139880283, -0.2664744860119717,
                 False,
                 {"BTC": 0.5655205580097443, "NIV": 0.20231424737602025,
                  "VOL": 0.06260482549537758, "sNIV": 0.16466887591090273,
                  "bNIV": 0.004891493207955062}),
            ]
            for c, (kind, wealth, pnl, bankrupt, w) in zip(
                    s["clients"], esperado_a, strict=True):
                assert c["kind"] == kind
                assert c["wealth"] == wealth, kind
                assert c["pnl"] == pnl, kind
                assert c["bankrupt"] is bankrupt, kind
                assert c["w"] == w, kind

            # --- Cenario B ---
            nf.init(100000.0)
            st = json.loads(nf.STATE.read_text())
            st["premium"] = -0.05
            st["niv_index"] = 1.2
            nf.STATE.write_text(json.dumps(st))
            s = nf.advance(50000.0)
            assert s["niv_index"] == 1.1399882588324046
            assert s["premium"] == 0.08
            assert sum(c["wealth"] for c in s["clients"]) == 473.9628851481592
            assert s["reserve_pool"] == 6.278588999698967
            assert s["bad_debt"] == 0.0
            assert sum(1 for c in s["clients"] if not c["bankrupt"]) == 300
            assert s["history"][-1]["liquidations_round"] == 37
            assert s["history"][-1]["niv_ret"] == -0.050009784306329554
            c0 = s["clients"][0]
            assert c0["kind"] == "conservador"
            assert c0["wealth"] == 0.3768993487724582
            assert c0["w"] == {"BTC": 0.8505981134471078,
                               "NIV": 0.09295287837237057,
                               "VOL": 3.0190050307717104e-10,
                               "sNIV": 0.042316771604921345,
                               "bNIV": 0.014132236273699757}
        finally:
            nf.STATE = state_real
