"""Forward emulado de 30 dias do NIV/BitChem (fatia 06, 2026-12-17).

Substitui, por ordem do autor do projeto (2026-12-17 06:40 -03, "só pesquisa e
código"), o portão de calendário de 30 dias reais (vencimento
2027-01-12) no denominador da v1.0. O forward real continua como
observação pós-v1.0; isto aqui é emulação rotulada, não evidência do
mundo. Critérios pré-registrados ANTES de rodar em
docs/pt-BR/forward-emulado-fechamento.md (seção 2);
os portões abaixo são cópia fiel deles.

Como funciona:
- Motor principal: as equações de nanocosm_forward.advance() rodadas em
  memória (vetorizadas com numpy), constantes importadas do próprio
  módulo vivo — nenhum parâmetro novo, nenhum toque no estado do
  forward real. Equivalência provada contra advance() real (STATE
  redirecionado para temporário) em verificar_equivalencia().
- Choques: bootstrap em blocos de 5 dias dos retornos log diários reais
  de BTC do cache do projeto (agregador público de preços, via real_data_backtest.py,
  2025-12-14 a 2026-12-13). Passado anterior ao marco zero
  (2026-12-13) NÃO é evidência do desenho: é só distribuição de
  choques. Mais cenários adversariais declarados (crash -30/-50/-75%,
  lateral, alta +50/+100%).
- Conferência cruzada: simulator.py (tracking) nos mesmos retornos
  diários, parâmetros de real_data_backtest.py.
- Fiat só termômetro; nenhum preço de moeda é inventado — o índice NIV
  emerge do motor, o BTC real é a entrada.

Uso: python3 forward_emulado.py [--bootstrap N] [--iid N] [--seeds N]
Saída: resumo em português + JSON em
state/simulator_state/forward_emulado_2026-12-17_margin-stop.json
Determinístico: seeds fixas declaradas abaixo.

Correção 2026-12-17 (margin stop, após REPROVOU A1/A4 na primeira
execução): o motor vivo ganhou dívida de margem fixa com liquidação
total a CR=1,5 (fatia 12) e esta réplica espelha a regra nova, com
equivalência provada contra advance(). Mesmo protocolo, mesmas
seeds e mesmos portões da primeira execução; a saída vai para
arquivo novo para o antes/depois ficar visível (o JSON da primeira
execução não é sobrescrito).
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nanocosm_forward as nf
from nanocosm import ASSETS, PERSONALITIES, make_clients
from simulator import Params, initial_state, step

BASE = Path(__file__).resolve().parents[1]
_CACHE_LOCAL = Path(__file__).resolve().parent / "btc_real_365d.json"
CACHE_BTC = (_CACHE_LOCAL if _CACHE_LOCAL.exists()
             else BASE / "state" / "simulator_state" / "btc_real_365d.json")
SAIDA_JSON = (BASE / "state" / "simulator_state"
              / "forward_emulado_2026-12-17_margin-stop.json")

DIAS = 30
RODADAS = DIAS * nf.RODADAS_POR_DIA          # 1.440 rodadas de 30 min
SEED_MESTRA = 20261217
BLOCO_DIAS = 5
FEE_RODADA = nf.FEE_ANUAL / nf.DIAS_POR_ANO_FEE / nf.RODADAS_POR_DIA

# Portões pré-registrados (forward-emulado-fechamento.md, seção 2.3).
CRITERIOS = {
    "B1_frac_banda_5pct_min": 0.90,
    "B2_bad_debt_max": 1e-9,
    "B3_conservacao_rel_max": 1e-6,
    "B4_pior_caso_abs_max": 0.15,
    "B5_vol_razao_mediana_min": 3.0,
    "B5_vol_frac_razao3_min": 0.90,
    "B6_falencias_mediana_max": 15,
    "B6_falencias_p95_max": 30,
    "B7_sim_bad_debt_zero_frac_min": 0.99,
    "B7_sim_conservacao_rel_max": 1e-6,
    "A2_crash_mediana_min": -0.15,
    "A2_lateral_abs_mediana_max": 0.05,
    "A2_alta_mediana_max": 0.15,
    "A3_vol_razao_mediana_min": 3.0,
    "A4_falencias_mediana_max": 30,
    "A4_falencias_crash75_inst_max": 150,
}


# ---------------------------------------------------------------- motor
def _utilidade_base(clientes):
    """Utilidade determinística por cliente/ativo, fórmula de advance()."""
    base = np.zeros((len(clientes), len(ASSETS)))
    for i, c in enumerate(clientes):
        ra, sp, yh, _mo, lq = PERSONALITIES[c["kind"]]
        for j, a in enumerate(ASSETS):
            pv = nf.VOL_PERCEBIDA[a]
            base[i, j] = (yh * nf.RETORNO_ESPERADO[a]
                          * nf.UTIL_COEF_RETORNO_ESPERADO
                          - ra * pv ** 2 * nf.UTIL_COEF_VARIANCIA_PERCEBIDA
                          + sp * (nf.UTIL_CENTRO_VOL_PERCEBIDA - pv)
                          - lq * (nf.UTIL_PENALIDADE_ILIQUIDEZ
                                  if a in ("sNIV", "bNIV") else 0.0))
    return base


_CLIENTES = make_clients(nf.NANOCOSMO_CLIENTES,
                         seed=nf.NANOCOSMO_SEED_CLIENTES)
_BASE_UTIL = _utilidade_base(_CLIENTES)
_INICIAL = np.array([c["initial"] for c in _CLIENTES])
_VELOCIDADE = np.array([
    nf.VELOCIDADE_REBALANCEAMENTO_ARBITRADOR if c["kind"] == "arbitrador"
    else nf.VELOCIDADE_REBALANCEAMENTO_PADRAO for c in _CLIENTES])
_ALAVANCAGEM = np.array([
    nf.ALAVANCAGEM.get(c["kind"], nf.ALAVANCAGEM_PADRAO)
    for c in _CLIENTES])
_IDX = {a: j for j, a in enumerate(ASSETS)}


def rodar_nanocosmo_lote(retornos_lote, seed_lote):
    """Replica vetorizada de advance() para varios caminhos de uma vez.

    retornos_lote: array (caminhos, rodadas) de retornos simples do BTC
    por rodada de 30 min. Mesmas equacoes e constantes do modulo vivo;
    ruido gaussiano com a mesma distribuicao declarada, gerado por um
    unico RNG semeado com seed_lote e consumido rodada a rodada na
    ordem fixa dos caminhos (deterministico para a mesma chamada).
    Devolve uma lista de metricas por caminho, incluindo o indice da
    VOL acumulado (mensuravel aqui; no forward real a serie nao existe).
    """
    retornos = np.asarray(retornos_lote, dtype=float)
    n_caminhos, n_rodadas = retornos.shape
    n = nf.NANOCOSMO_CLIENTES
    rng = np.random.default_rng(seed_lote)
    riqueza = np.tile(_INICIAL, (n_caminhos, 1))
    pesos = np.zeros((n_caminhos, n, len(ASSETS)))
    pesos[:, :, _IDX["BTC"]] = 1.0
    vivo = np.ones((n_caminhos, n), dtype=bool)
    # Margin stop (correcao 2026-12-17): divida de margem fixa por
    # cliente, espelho exato de nanocosm_forward.advance().
    divida = np.tile((_ALAVANCAGEM - 1.0) * _INICIAL, (n_caminhos, 1))
    desalavancado = np.zeros((n_caminhos, n), dtype=bool)
    liquidacoes = np.zeros(n_caminhos, dtype=int)
    indice_niv = np.ones(n_caminhos)
    indice_vol = np.ones(n_caminhos)
    premium = np.zeros(n_caminhos)
    reserva = np.zeros(n_caminhos)
    bad_debt = np.zeros(n_caminhos)
    ganhos_acum = np.zeros(n_caminhos)
    min_indice = np.ones(n_caminhos)
    for t in range(n_rodadas):
        # Reentrada (margem restaurada) e realavancagem de lucros;
        # a divida nunca desce sozinha na queda.
        reentra = vivo & desalavancado & (
            riqueza >= nf.MARGIN_STOP_REENTRADA * _INICIAL[None, :])
        if reentra.any():
            desalavancado[reentra] = False
            divida[reentra] = (_ALAVANCAGEM[None, :] - 1.0)[reentra] \
                * riqueza[reentra]
        ratchet = vivo & ~desalavancado & (_ALAVANCAGEM[None, :] > 1.0)
        divida = np.where(
            ratchet,
            np.maximum(divida,
                       (_ALAVANCAGEM[None, :] - 1.0) * riqueza),
            divida)
        r = retornos[:, t]
        niv_ret = (nf.BETA_NIV * r
                   - nf.CONTROLADOR_GANHO_LN_INDICE * np.log(indice_niv)
                   / nf.RODADAS_POR_DIA
                   - nf.CONTROLADOR_GANHO_PREMIUM * premium
                   / nf.RODADAS_POR_DIA)
        vol_ret = np.maximum(nf.VOL_PISO_RETORNO_RODADA,
                             nf.BETA_VOL * r
                             - FEE_RODADA * nf.VOL_COEF_FEE)
        ret_ativos = np.column_stack([
            r, niv_ret, vol_ret,
            nf.COEF_SNIV_SOBRE_NIV * niv_ret
            + FEE_RODADA * nf.SNIV_COEF_FEE,
            nf.COEF_BNIV_SOBRE_NIV * niv_ret
            - FEE_RODADA * nf.BNIV_COEF_FEE])
        util = _BASE_UTIL[None, :, :] + rng.standard_normal(
            (n_caminhos, n, len(ASSETS))) \
            * nf.UTIL_RUIDO_GAUSSIANO_SIGMA
        util[:, :, _IDX["NIV"]] -= premium[:, None] \
            * nf.UTIL_COEF_PREMIUM_NIV
        util[:, :, _IDX["bNIV"]] -= np.where(
            premium > nf.UTIL_LIMIAR_PREMIUM_BNIV,
            nf.UTIL_PENALIDADE_BNIV_SEM_DESCONTO, 0.0)[:, None]
        exps = np.exp((util - util.max(axis=2, keepdims=True))
                      * nf.UTIL_COEF_SOFTMAX)
        alvo = exps / exps.sum(axis=2, keepdims=True)
        if desalavancado.any():
            # Conta liquidada fica no senior (NIV) ate reentrar.
            alvo[desalavancado] = 0.0
            alvo[desalavancado, _IDX["NIV"]] = 1.0
        delta = (alvo - pesos) * _VELOCIDADE[None, :, None]
        fluxo = np.where(vivo, riqueza * (delta[:, :, _IDX["NIV"]]
                                          + delta[:, :, _IDX["sNIV"]]),
                         0.0).sum(axis=1)
        pesos[vivo] += delta[vivo]
        port_ret = np.einsum("pnj,pj->pn", pesos, ret_ativos)
        exposicao = riqueza + divida
        fator_gatilho = np.where(
            (divida > 0) & (exposicao > 0),
            nf.CR_LIQUIDACAO * divida / np.maximum(exposicao, 1e-300),
            np.inf)
        liquida = vivo & (divida > 0) & (1.0 + port_ret
                                         < fator_gatilho)
        equity_pre = np.where(fator_gatilho >= 1.0, riqueza,
                              (nf.CR_LIQUIDACAO - 1.0) * divida)
        bonus = np.minimum(nf.BONUS_LIQUIDACAO * divida,
                           np.maximum(equity_pre, 0.0))
        ganho = np.where(
            vivo,
            np.where(liquida, equity_pre - riqueza,
                     exposicao * port_ret),
            0.0)
        if liquida.any():
            reserva += np.where(liquida, bonus, 0.0).sum(axis=1)
            liquidacoes += liquida.sum(axis=1)
        riqueza = np.where(liquida, equity_pre - bonus,
                           riqueza + ganho)
        ganhos_acum += ganho.sum(axis=1)
        if liquida.any():
            pesos[liquida] = 0.0
            pesos[liquida, _IDX["NIV"]] = 1.0
            divida[liquida] = 0.0
            desalavancado[liquida] = True
        novos_falidos = vivo & (riqueza
                                < nf.LIMIAR_FALENCIA_FRACAO_INICIAL
                                * _INICIAL[None, :])
        if novos_falidos.any():
            reserva += np.where(novos_falidos & (riqueza >= 0),
                                riqueza, 0.0).sum(axis=1)
            bad_debt += np.where(novos_falidos & (riqueza < 0),
                                 -riqueza, 0.0).sum(axis=1)
            riqueza[novos_falidos] = 0.0
            pesos[novos_falidos] = 0.0
            divida[novos_falidos] = 0.0
            vivo[novos_falidos] = False
        total = riqueza.sum(axis=1)
        premium = np.clip(
            premium + nf.PREMIUM_GANHO_FLUXO * fluxo
            / np.maximum(total, 1e-9)
            - nf.PREMIUM_DECAIMENTO_RODADA * premium,
            -nf.PREMIUM_TETO_ABSOLUTO, nf.PREMIUM_TETO_ABSOLUTO)
        indice_niv *= (1.0 + niv_ret)
        indice_vol *= (1.0 + vol_ret)
        min_indice = np.minimum(min_indice, indice_niv)
    inicial_total = float(_INICIAL.sum())
    residuo = ((riqueza.sum(axis=1) + reserva - bad_debt)
               - (inicial_total + ganhos_acum))
    desvio_pesos = np.where(
        vivo, np.abs(pesos.sum(axis=2) - 1.0), 0.0).max(axis=1)
    return [{
        "delta_niv": float(indice_niv[i] - 1.0),
        "delta_vol": float(indice_vol[i] - 1.0),
        "min_indice_niv": float(min_indice[i]),
        "premium_final": float(premium[i]),
        "falencias": int(n - vivo[i].sum()),
        "liquidacoes": int(liquidacoes[i]),
        "bad_debt": float(bad_debt[i]),
        "reserva": float(reserva[i]),
        "conservacao_residuo_rel": float(abs(residuo[i])
                                         / inicial_total),
        "pesos_desvio_max": float(desvio_pesos[i]),
        "riqueza_final_rel": float(riqueza[i].sum() / inicial_total),
    } for i in range(n_caminhos)]


def rodar_nanocosmo(retornos_rodada, seed_ruido):
    """Um caminho so (lote de 1); ver rodar_nanocosmo_lote."""
    return rodar_nanocosmo_lote(
        np.asarray(retornos_rodada, dtype=float)[None, :], seed_ruido)[0]


def verificar_equivalencia(rodadas=96, retornos=None):
    """Réplica escalar idêntica a advance() real, rodada a rodada.

    Usa os dois primeiros retornos diários reais do cache divididos em
    subpassos (só harness de equivalência, não é pontuação) e o mesmo
    esquema de seed de advance() (Random(rounds + offset)). Compara
    índice, premium, riqueza total, reserva e bad debt; devolve as
    diferenças absolutas. Com `retornos` declarado (ex.: crash
    instantâneo), prova a equivalência também no caminho da
    liquidação do margin stop. O STATE vivo nunca é tocado.
    """
    if retornos is not None:
        rets = list(retornos)
    else:
        diarios = retornos_diarios_reais()[:2]
        rets = [math.expm1(lr / nf.RODADAS_POR_DIA) for lr in diarios
                for _ in range(nf.RODADAS_POR_DIA)][:rodadas]
    preco = 100.0
    with tempfile.TemporaryDirectory() as tmp:
        estado_original = nf.STATE
        nf.STATE = Path(tmp) / "estado_teste.json"
        try:
            nf.init(preco)
            estado = None
            for r in rets:
                preco *= (1.0 + r)
                estado = nf.advance(preco)
        finally:
            nf.STATE = estado_original
    # Réplica escalar com a mesma sequência de ruído de advance().
    clientes = [{**c, "bankrupt": False,
                 "margin_debt": (nf.ALAVANCAGEM.get(
                     c["kind"], nf.ALAVANCAGEM_PADRAO) - 1.0)
                 * c["wealth"],
                 "deleveraged": False, "liquidations": 0}
                for c in make_clients(nf.NANOCOSMO_CLIENTES,
                                      seed=nf.NANOCOSMO_SEED_CLIENTES)]
    indice, premium, reserva, bad_debt = 1.0, 0.0, 0.0, 0.0
    for rodada, r in enumerate(rets):
        rng = random.Random(rodada + nf.NANOCOSMO_SEED_RUIDO_OFFSET)
        niv_ret = (nf.BETA_NIV * r
                   - nf.CONTROLADOR_GANHO_LN_INDICE * math.log(indice)
                   / nf.RODADAS_POR_DIA
                   - nf.CONTROLADOR_GANHO_PREMIUM * premium
                   / nf.RODADAS_POR_DIA)
        ret_ativos = {
            "BTC": r, "NIV": niv_ret,
            "VOL": max(nf.VOL_PISO_RETORNO_RODADA,
                       nf.BETA_VOL * r - FEE_RODADA * nf.VOL_COEF_FEE),
            "sNIV": nf.COEF_SNIV_SOBRE_NIV * niv_ret
                    + FEE_RODADA * nf.SNIV_COEF_FEE,
            "bNIV": nf.COEF_BNIV_SOBRE_NIV * niv_ret
                    - FEE_RODADA * nf.BNIV_COEF_FEE}
        fluxo = 0.0
        for c in clientes:
            if c["bankrupt"]:
                continue
            lev = nf.ALAVANCAGEM.get(c["kind"],
                                     nf.ALAVANCAGEM_PADRAO)
            if c["deleveraged"] and c["wealth"] >= \
                    nf.MARGIN_STOP_REENTRADA * c["initial"]:
                c["deleveraged"] = False
                c["margin_debt"] = (lev - 1.0) * c["wealth"]
            if not c["deleveraged"] and lev > 1.0:
                c["margin_debt"] = max(c["margin_debt"],
                                       (lev - 1.0) * c["wealth"])
            ra, sp, yh, _mo, lq = PERSONALITIES[c["kind"]]
            util = {}
            for a in ASSETS:
                pv = nf.VOL_PERCEBIDA[a]
                u = (yh * nf.RETORNO_ESPERADO[a]
                     * nf.UTIL_COEF_RETORNO_ESPERADO
                     - ra * pv ** 2 * nf.UTIL_COEF_VARIANCIA_PERCEBIDA
                     + sp * (nf.UTIL_CENTRO_VOL_PERCEBIDA - pv)
                     - lq * (nf.UTIL_PENALIDADE_ILIQUIDEZ
                             if a in ("sNIV", "bNIV") else 0.0)
                     + rng.gauss(0, nf.UTIL_RUIDO_GAUSSIANO_SIGMA))
                if a == "NIV":
                    u -= premium * nf.UTIL_COEF_PREMIUM_NIV
                if a == "bNIV" and premium > nf.UTIL_LIMIAR_PREMIUM_BNIV:
                    u -= nf.UTIL_PENALIDADE_BNIV_SEM_DESCONTO
                util[a] = u
            mx = max(util.values())
            exps = {a: math.exp((util[a] - mx) * nf.UTIL_COEF_SOFTMAX)
                    for a in ASSETS}
            tot = sum(exps.values())
            alvo = {a: exps[a] / tot for a in ASSETS}
            if c["deleveraged"]:
                alvo = {a: (1.0 if a == "NIV" else 0.0)
                        for a in ASSETS}
            velocidade = (nf.VELOCIDADE_REBALANCEAMENTO_ARBITRADOR
                          if c["kind"] == "arbitrador"
                          else nf.VELOCIDADE_REBALANCEAMENTO_PADRAO)
            fluxo += c["wealth"] * (alvo["NIV"] + alvo["sNIV"]
                                    - c["w"]["NIV"] - c["w"]["sNIV"]) \
                * velocidade
            for a in ASSETS:
                c["w"][a] += (alvo[a] - c["w"][a]) * velocidade
            port_ret = sum(c["w"][a] * ret_ativos[a] for a in ASSETS)
            divida = c["margin_debt"]
            exposicao = c["wealth"] + divida
            fator_gatilho = (nf.CR_LIQUIDACAO * divida / exposicao
                             if divida > 0 and exposicao > 0
                             else None)
            if fator_gatilho is not None \
                    and 1.0 + port_ret < fator_gatilho:
                equity_pre = (c["wealth"] if fator_gatilho >= 1.0
                              else (nf.CR_LIQUIDACAO - 1.0) * divida)
                bonus = min(nf.BONUS_LIQUIDACAO * divida,
                            max(equity_pre, 0.0))
                reserva += bonus
                c["wealth"] = equity_pre - bonus
                c["margin_debt"] = 0.0
                c["deleveraged"] = True
                c["liquidations"] += 1
                c["w"] = {a: (1.0 if a == "NIV" else 0.0)
                          for a in ASSETS}
            else:
                c["wealth"] += exposicao * port_ret
            if c["wealth"] < nf.LIMIAR_FALENCIA_FRACAO_INICIAL \
                    * c["initial"]:
                c["bankrupt"] = True
                if c["wealth"] >= 0:
                    reserva += c["wealth"]
                else:
                    bad_debt += -c["wealth"]
                c["wealth"] = 0.0
                c["margin_debt"] = 0.0
                c["w"] = {a: 0.0 for a in ASSETS}
        total = sum(c["wealth"] for c in clientes)
        premium = max(-nf.PREMIUM_TETO_ABSOLUTO, min(
            nf.PREMIUM_TETO_ABSOLUTO,
            premium + nf.PREMIUM_GANHO_FLUXO * fluxo / max(total, 1e-9)
            - nf.PREMIUM_DECAIMENTO_RODADA * premium))
        indice *= (1.0 + niv_ret)
    diferencas = {
        "indice_niv": abs(indice - estado["niv_index"]),
        "premium": abs(premium - estado["premium"]),
        "riqueza_total": abs(total - sum(c["wealth"]
                                         for c in estado["clients"])),
        "reserva": abs(reserva - estado["reserve_pool"]),
        "bad_debt": abs(bad_debt - estado.get("bad_debt", 0.0)),
        "liquidacoes": abs(
            sum(c["liquidations"] for c in clientes)
            - sum(c.get("liquidations", 0)
                  for c in estado["clients"])),
    }
    return diferencas


def rodar_simulador_conferencia(retornos_log_diarios, seed):
    """simulator.py tracking, parâmetros de real_data_backtest.py."""
    p = Params(variant="tracking", collateral_ratio=4.0,
               reserve_ratio=0.25, days=len(retornos_log_diarios),
               seed=seed, demand_elasticity=2.0, redemption_gain=0.30,
               redemption_cap_daily=0.01,
               external_btc_returns=tuple(retornos_log_diarios))
    rng = random.Random(seed)
    s = initial_state(p)
    oferta_inicial = s.supply
    for _ in range(len(retornos_log_diarios)):
        step(s, p, rng)
    residuo_oferta = s.supply - (oferta_inicial + s.minted_coins
                                 - s.redeemed_coins - s.liquidated_coins)
    return {
        "delta_preco": s.price - 1.0,
        "bad_debt": s.bad_debt,
        "cobertura_final": s.coverage,
        "cobertura_minima": s.min_coverage,
        "conservacao_oferta_rel": abs(residuo_oferta) / oferta_inicial,
    }


# ---------------------------------------------------------------- choques
def retornos_diarios_reais():
    serie = json.loads(CACHE_BTC.read_text())
    precos = [float(px) for _ts, px in serie]
    return [math.log(precos[i] / precos[i - 1])
            for i in range(1, len(precos))]


def caminho_bootstrap_blocos(diarios, rng, dias=DIAS, bloco=BLOCO_DIAS):
    caminho = []
    while len(caminho) < dias:
        inicio = rng.randrange(len(diarios))
        for k in range(bloco):
            caminho.append(diarios[(inicio + k) % len(diarios)])
    return caminho[:dias]


def caminho_bootstrap_iid(diarios, rng, dias=DIAS):
    return [diarios[rng.randrange(len(diarios))] for _ in range(dias)]


def diarios_para_rodadas(diarios):
    return np.array([math.expm1(lr / nf.RODADAS_POR_DIA)
                     for lr in diarios
                     for _ in range(nf.RODADAS_POR_DIA)])


def cenarios_adversariais():
    """(nome, retornos_log_diarios, retornos_rodada, tipo) declarados."""
    cenarios = []
    for rotulo, choque in (("crash30", -0.30), ("crash50", -0.50),
                           ("crash75", -0.75)):
        total_log = math.log1p(choque)
        # instantâneo no dia 15, após 14 dias planos de equilibração
        rodadas = np.zeros(RODADAS)
        rodadas[14 * nf.RODADAS_POR_DIA] = choque
        diarios = [0.0] * DIAS
        diarios[14] = total_log
        cenarios.append((f"{rotulo}_instantaneo_dia15", diarios,
                         rodadas, "crash"))
        for dias_rampa in (3, 30):
            diarios = [total_log / dias_rampa] * dias_rampa \
                + [0.0] * (DIAS - dias_rampa)
            cenarios.append((f"{rotulo}_rampa{dias_rampa}d", diarios,
                             diarios_para_rodadas(diarios), "crash"))
    cenarios.append(("lateral_plano", [0.0] * DIAS,
                     np.zeros(RODADAS), "lateral"))
    diarios = [math.log1p(0.10) / 15] * 15 \
        + [-math.log1p(0.10) / 15] * 15
    cenarios.append(("lateral_ida_volta_10pct", diarios,
                     diarios_para_rodadas(diarios), "lateral"))
    for rotulo, choque in (("alta50", 0.50), ("alta100", 1.00)):
        rodadas = np.zeros(RODADAS)
        rodadas[14 * nf.RODADAS_POR_DIA] = choque
        diarios = [0.0] * DIAS
        diarios[14] = math.log1p(choque)
        cenarios.append((f"{rotulo}_instantaneo_dia15", diarios,
                         rodadas, "alta"))
        diarios = [math.log1p(choque) / DIAS] * DIAS
        cenarios.append((f"{rotulo}_rampa30d", diarios,
                         diarios_para_rodadas(diarios), "alta"))
    return cenarios


def cenario_diagnostico_genese():
    """Crash -75% instantâneo na primeira rodada (sem portão)."""
    rodadas = np.zeros(RODADAS)
    rodadas[0] = -0.75
    diarios = [math.log1p(-0.75)] + [0.0] * (DIAS - 1)
    return ("crash75_instantaneo_genese_DIAGNOSTICO", diarios, rodadas,
            "diagnostico")


# ---------------------------------------------------------------- análise
def _pct(valores, q):
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1,
                         max(0, int(q * len(ordenados))))]


def _razao_vol(linha):
    if abs(linha["delta_niv"]) < 0.001:
        return None
    return abs(linha["delta_vol"]) / abs(linha["delta_niv"])


def resumir_caminhos(linhas):
    deltas = [l["delta_niv"] for l in linhas]
    razoes = [r for r in (_razao_vol(l) for l in linhas) if r is not None]
    falencias = [l["falencias"] for l in linhas]
    estresse = [l for l in linhas if l["delta_btc"] <= -0.30]
    return {
        "n": len(linhas),
        "delta_btc_mediana": statistics.median(
            [l["delta_btc"] for l in linhas]),
        "delta_btc_pior": min(l["delta_btc"] for l in linhas),
        "delta_btc_melhor": max(l["delta_btc"] for l in linhas),
        "delta_niv_mediana": statistics.median(deltas),
        "delta_niv_p5": _pct(deltas, 0.05),
        "delta_niv_p95": _pct(deltas, 0.95),
        "delta_niv_pior": min(deltas),
        "delta_niv_melhor": max(deltas),
        "frac_banda_5pct": sum(abs(d) <= 0.05 for d in deltas)
        / len(deltas),
        "n_btc_abaixo_menos30": len(estresse),
        "pior_delta_niv_com_btc_abaixo_menos30":
            min((l["delta_niv"] for l in estresse), default=None),
        "bad_debt_max": max(l["bad_debt"] for l in linhas),
        "caminhos_com_bad_debt": sum(
            l["bad_debt"] > CRITERIOS["B2_bad_debt_max"] for l in linhas),
        "conservacao_rel_max": max(l["conservacao_residuo_rel"]
                                   for l in linhas),
        "pesos_desvio_max": max(l["pesos_desvio_max"] for l in linhas),
        "falencias_mediana": statistics.median(falencias),
        "falencias_p95": _pct(falencias, 0.95),
        "falencias_max": max(falencias),
        "liquidacoes_mediana": statistics.median(
            [l.get("liquidacoes", 0) for l in linhas]),
        "liquidacoes_max": max(l.get("liquidacoes", 0)
                               for l in linhas),
        "vol_razao_mediana": statistics.median(razoes) if razoes else None,
        "vol_frac_razao_maior3": (sum(r >= 3 for r in razoes)
                                  / len(razoes)) if razoes else None,
        "vol_n_decidivel": len(razoes),
        "delta_vol_mediana": statistics.median(
            [l["delta_vol"] for l in linhas]),
    }


def avaliar_portoes(boot, sim_linhas, adv_resumo):
    c = CRITERIOS
    sim_zero = sum(l["bad_debt"] <= 0 for l in sim_linhas) \
        / len(sim_linhas)
    portoes = {}
    portoes["B1"] = boot["frac_banda_5pct"] >= c["B1_frac_banda_5pct_min"]
    portoes["B2"] = boot["bad_debt_max"] <= c["B2_bad_debt_max"]
    portoes["B3"] = boot["conservacao_rel_max"] \
        <= c["B3_conservacao_rel_max"]
    portoes["B4"] = (
        abs(boot["delta_niv_pior"]) <= c["B4_pior_caso_abs_max"]
        and abs(boot["delta_niv_melhor"]) <= c["B4_pior_caso_abs_max"]
        and (boot["pior_delta_niv_com_btc_abaixo_menos30"] is None
             or boot["pior_delta_niv_com_btc_abaixo_menos30"]
             > -c["B4_pior_caso_abs_max"]))
    portoes["B5"] = (boot["vol_razao_mediana"] is not None
                     and boot["vol_razao_mediana"]
                     >= c["B5_vol_razao_mediana_min"]
                     and boot["vol_frac_razao_maior3"]
                     >= c["B5_vol_frac_razao3_min"])
    portoes["B6"] = (boot["falencias_mediana"]
                     <= c["B6_falencias_mediana_max"]
                     and boot["falencias_p95"]
                     <= c["B6_falencias_p95_max"])
    portoes["B7"] = (sim_zero >= c["B7_sim_bad_debt_zero_frac_min"]
                     and max(l["conservacao_oferta_rel"]
                             for l in sim_linhas)
                     <= c["B7_sim_conservacao_rel_max"])
    portoes["A1"] = all(
        a["bad_debt_max"] <= c["B2_bad_debt_max"]
        and a["conservacao_rel_max"] <= c["B3_conservacao_rel_max"]
        for a in adv_resumo.values())
    a2 = True
    for nome, a in adv_resumo.items():
        if a["tipo"] == "crash":
            a2 &= a["delta_niv_mediana"] > c["A2_crash_mediana_min"]
        elif a["tipo"] == "lateral":
            a2 &= abs(a["delta_niv_mediana"]) \
                <= c["A2_lateral_abs_mediana_max"]
        elif a["tipo"] == "alta":
            a2 &= a["delta_niv_mediana"] <= c["A2_alta_mediana_max"]
    portoes["A2"] = bool(a2)
    portoes["A3"] = all(
        a["vol_razao_mediana"] is None
        or a["vol_razao_mediana"] >= c["A3_vol_razao_mediana_min"]
        for a in adv_resumo.values() if a["tipo"] != "lateral")
    portoes["A4"] = all(
        a["falencias_mediana"] <= (
            c["A4_falencias_crash75_inst_max"]
            if nome == "crash75_instantaneo_dia15"
            else c["A4_falencias_mediana_max"])
        for nome, a in adv_resumo.items())
    if all(portoes.values()):
        veredito = "PASSOU"
    elif all(portoes[k] for k in ("B1", "B2", "B3", "B4", "A1", "A2")):
        veredito = "PASSOU COM RESSALVA"
    else:
        veredito = "REPROVOU"
    return portoes, veredito, sim_zero


def _resumir_cenario(linhas_c, sim_c, tipo):
    resumo = resumir_caminhos(linhas_c)
    resumo["tipo"] = tipo
    resumo["sim_bad_debt_caminhos"] = sum(
        l["bad_debt"] > 0 for l in sim_c)
    resumo["sim_cobertura_minima_mediana"] = statistics.median(
        [l["cobertura_minima"] for l in sim_c])
    return resumo


def _imprimir_e_salvar(linhas, sim_linhas, linhas_iid, adv_resumo,
                       equiv, duracao):
    boot = resumir_caminhos(linhas)
    print(f"\nBootstrap em blocos ({boot['n']} caminhos de 30 dias):")
    print(f"  BTC 30d: mediana {boot['delta_btc_mediana']:+.2%} | pior "
          f"{boot['delta_btc_pior']:+.2%} | melhor "
          f"{boot['delta_btc_melhor']:+.2%} | caminhos BTC<=-30%: "
          f"{boot['n_btc_abaixo_menos30']}")
    print(f"  NIV 30d: mediana {boot['delta_niv_mediana']:+.2%} | p5 "
          f"{boot['delta_niv_p5']:+.2%} | p95 {boot['delta_niv_p95']:+.2%}"
          f" | pior {boot['delta_niv_pior']:+.2%} | melhor "
          f"{boot['delta_niv_melhor']:+.2%}")
    print(f"  dentro de \u00b15%: {boot['frac_banda_5pct']:.1%} | pior NIV "
          f"com BTC<=-30%: "
          f"{boot['pior_delta_niv_com_btc_abaixo_menos30']}")
    print(f"  bad debt m\u00e1x {boot['bad_debt_max']:.3e} | conserva\u00e7\u00e3o "
          f"rel. m\u00e1x {boot['conservacao_rel_max']:.3e} | fal\u00eancias "
          f"mediana {boot['falencias_mediana']} p95 "
          f"{boot['falencias_p95']} m\u00e1x {boot['falencias_max']}")
    print(f"  VOL: \u0394 mediana {boot['delta_vol_mediana']:+.2%} | raz\u00e3o "
          f"|\u0394VOL|/|\u0394NIV| mediana {boot['vol_razao_mediana']:.2f} | "
          f"fra\u00e7\u00e3o raz\u00e3o>=3 {boot['vol_frac_razao_maior3']:.1%} "
          f"(decid\u00edveis {boot['vol_n_decidivel']})")
    sim_bad = [l for l in sim_linhas if l["bad_debt"] > 0]
    print(f"  confer\u00eancia simulator.py: bad debt em {len(sim_bad)}/"
          f"{len(sim_linhas)} | cobertura m\u00ednima mediana "
          f"{statistics.median([l['cobertura_minima'] for l in sim_linhas]):.2f}"
          f" | pior {min(l['cobertura_minima'] for l in sim_linhas):.2f}"
          f" | \u0394pre\u00e7o mediana "
          f"{statistics.median([l['delta_preco'] for l in sim_linhas]):+.2%}")
    iid = resumir_caminhos(linhas_iid)
    print(f"\nSensibilidade iid ({iid['n']} caminhos, sem port\u00e3o): "
          f"NIV mediana {iid['delta_niv_mediana']:+.2%}, banda \u00b15% "
          f"{iid['frac_banda_5pct']:.1%}, pior {iid['delta_niv_pior']:+.2%}"
          f", bad debt m\u00e1x {iid['bad_debt_max']:.3e}, fal\u00eancias mediana "
          f"{iid['falencias_mediana']}")
    print("\nAdversariais:")
    for nome, resumo in adv_resumo.items():
        razao = resumo["vol_razao_mediana"]
        print(f"  {nome:38s} BTC {resumo['delta_btc_mediana']:+7.1%} | "
              f"NIV med {resumo['delta_niv_mediana']:+7.2%} pior "
              f"{resumo['delta_niv_pior']:+7.2%} | VOL med "
              f"{resumo['delta_vol_mediana']:+8.1%} raz\u00e3o "
              f"{razao if razao is None else round(razao, 2)} | "
              f"fal\u00eancias med {resumo['falencias_mediana']} m\u00e1x "
              f"{resumo['falencias_max']} | bad debt m\u00e1x "
              f"{resumo['bad_debt_max']:.2e} | sim bad debt "
              f"{resumo['sim_bad_debt_caminhos']} cob.min "
              f"{resumo['sim_cobertura_minima_mediana']:.2f}")
    adv_portao = {k: v for k, v in adv_resumo.items()
                  if v["tipo"] != "diagnostico"}
    portoes, veredito, sim_zero = avaliar_portoes(boot, sim_linhas,
                                                  adv_portao)
    print("\nPort\u00f5es pr\u00e9-registrados:")
    for nome, ok in portoes.items():
        print(f"  {nome}: {'PASSOU' if ok else 'REPROVOU'}")
    print(f"VEREDITO: {veredito}")
    piores = sorted(linhas, key=lambda l: l["delta_niv"])[:10]
    saida = {
        "data": "2026-12-17",
        "correcao_margin_stop": "divida de margem fixa, liquidacao "
                                "total a CR=1,5 com bonus de 10% da "
                                "divida para a reserva, desalavancado "
                                "em NIV ate wealth>=initial; mesmo "
                                "protocolo/seeds/portoes da primeira "
                                "execucao (REPROVOU A1/A4)",
        "seed_mestra": SEED_MESTRA,
        "fonte_choques": "cache do agregador público de preços BTC/USD di\u00e1rio "
                         "2025-12-14 a 2026-12-13 (365 retornos log); "
                         "passado anterior ao marco zero, s\u00f3 "
                         "distribui\u00e7\u00e3o de choques",
        "criterios_preregistrados": CRITERIOS,
        "equivalencia_replica_advance": equiv,
        "bootstrap_blocos": boot,
        "bootstrap_iid_sensibilidade": iid,
        "simulador_conferencia": {
            "frac_bad_debt_zero": sim_zero,
            "cobertura_minima_mediana": statistics.median(
                [l["cobertura_minima"] for l in sim_linhas]),
            "cobertura_minima_pior": min(
                l["cobertura_minima"] for l in sim_linhas),
            "delta_preco_mediana": statistics.median(
                [l["delta_preco"] for l in sim_linhas]),
            "conservacao_oferta_rel_max": max(
                l["conservacao_oferta_rel"] for l in sim_linhas),
        },
        "adversariais": adv_resumo,
        "piores_10_caminhos_bootstrap": [
            {k: l[k] for k in ("delta_btc", "delta_niv", "delta_vol",
                                "falencias", "bad_debt")}
            for l in piores],
        "portoes": portoes,
        "veredito": veredito,
        "duracao_segundos": round(duracao, 1),
    }
    SAIDA_JSON.parent.mkdir(parents=True, exist_ok=True)
    SAIDA_JSON.write_text(json.dumps(saida, indent=1, ensure_ascii=False))
    print(f"\nSa\u00edda registrada em {SAIDA_JSON} "
          f"({saida['duracao_segundos']}s)")
    return 0 if veredito != "REPROVOU" else 1


def _gerar_caminhos(diarios, n_bootstrap, n_iid):
    rng_mestre = random.Random(SEED_MESTRA)
    caminhos = [caminho_bootstrap_blocos(diarios, rng_mestre)
                for _ in range(n_bootstrap)]
    caminhos_iid = [caminho_bootstrap_iid(diarios, rng_mestre)
                    for _ in range(n_iid)]
    return caminhos, caminhos_iid


def _rodar_faixa(caminhos, inicio, fim, seed_base):
    """Caminhos [inicio:fim] em lotes de 100 alinhados (mesmas seeds
    e mesma ordem de ru\u00eddo da execu\u00e7\u00e3o completa)."""
    assert inicio % 100 == 0, "faixa deve comecar em multiplo de 100"
    linhas = []
    for ini in range(inicio, fim, 100):
        lote = caminhos[ini:min(ini + 100, fim)]
        linhas += rodar_nanocosmo_lote(
            np.array([diarios_para_rodadas(c) for c in lote]),
            seed_lote=seed_base + ini)
    for linha, caminho in zip(linhas, caminhos[inicio:fim], strict=True):
        linha["delta_btc"] = math.expm1(sum(caminho))
    sim = [rodar_simulador_conferencia(c, seed=seed_base + i)
           for i, c in enumerate(caminhos[inicio:fim], start=inicio)]
    return linhas, sim


PARCIAIS = (BASE / "state" / "simulator_state"
            / "forward_emulado_parciais_margin_stop")


def _salvar_parcial(nome, dados):
    PARCIAIS.mkdir(parents=True, exist_ok=True)
    caminho = PARCIAIS / f"{nome}.json"
    caminho.write_text(json.dumps(dados, ensure_ascii=False))
    print(f"parcial salvo: {caminho}")


def _ler_parcial(nome):
    return json.loads((PARCIAIS / f"{nome}.json").read_text())


# Tetos declarados das contagens da CLI (2026-12-18): padroes e uso
# registrado sao 1.000 bootstrap / 500 iid / 20 seeds, em faixas de
# 200; teto = 10x cada padrao, ainda limitado e fatiavel pelas
# mesmas faixas. Zero/negativo gerava conjunto vazio e so quebrava
# (ou passava vazio) depois do trabalho; faixa fora do total
# fatiava vazio em silencio, inicio negativo multiplo de 100
# passava no assert de alinhamento, e cenario adversarial fora da
# lista so estourava IndexError depois de gerar todos os caminhos.
TETOS_CLI = {"bootstrap": 10000, "iid": 5000, "seeds": 200}


def _validar_contagem(nome, valor):
    teto = TETOS_CLI[nome]
    if isinstance(valor, bool) or not isinstance(valor, int) \
            or not 1 <= valor <= teto:
        raise ValueError(
            f"--{nome} deve ser inteiro entre 1 e {teto}; "
            f"recebido {valor!r}")
    return valor


def _validar_contagens(n_bootstrap, n_iid, seeds=20):
    _validar_contagem("bootstrap", n_bootstrap)
    _validar_contagem("iid", n_iid)
    _validar_contagem("seeds", seeds)


def _validar_faixa(parte, inicio, fim, n_bootstrap, n_iid):
    if parte not in ("bootstrap", "iid", "adversarial"):
        raise ValueError(f"parte desconhecida: {parte!r}")
    total = {"bootstrap": n_bootstrap, "iid": n_iid}.get(parte)
    if total is None:  # adversarial: cenarios declarados + diagnostico
        total = len(cenarios_adversariais()) + 1
    for nome, valor in (("inicio", inicio), ("fim", fim)):
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ValueError(f"--{nome} deve ser inteiro; recebido {valor!r}")
    if not 0 <= inicio < fim <= total:
        raise ValueError(
            f"faixa {parte} deve satisfazer 0 <= inicio < fim <= {total}; "
            f"recebido inicio={inicio}, fim={fim}")
    if parte in ("bootstrap", "iid") and inicio % 100 != 0:
        raise ValueError(
            "faixa de caminhos deve comecar em multiplo de 100 "
            f"(lotes alinhados); recebido inicio={inicio}")


def executar_parte(parte, inicio, fim, n_bootstrap, n_iid, seeds):
    """Executa um peda\u00e7o e salva parcial (checkpoint). Mesmas seeds,
    lotes e crit\u00e9rios da execu\u00e7\u00e3o completa; existe porque a
    execu\u00e7\u00e3o longa foi morta pelo ambiente em 2026-12-17."""
    _validar_contagens(n_bootstrap, n_iid, seeds)
    _validar_faixa(parte, inicio, fim, n_bootstrap, n_iid)
    diarios = retornos_diarios_reais()
    caminhos, caminhos_iid = _gerar_caminhos(diarios, n_bootstrap, n_iid)
    if parte == "bootstrap":
        linhas, sim = _rodar_faixa(caminhos, inicio, fim, 1_000_000)
        _salvar_parcial(f"bootstrap_{inicio}_{fim}",
                        {"linhas": linhas, "sim": sim})
    elif parte == "iid":
        linhas, _sim = _rodar_faixa(caminhos_iid, inicio, fim, 2_000_000)
        _salvar_parcial(f"iid_{inicio}_{fim}", {"linhas": linhas})
    elif parte == "adversarial":
        todos = cenarios_adversariais() + [cenario_diagnostico_genese()]
        for idx in range(inicio, fim):
            nome, diarios_c, rodadas_c, tipo = todos[idx]
            linhas_c = rodar_nanocosmo_lote(
                np.tile(rodadas_c, (seeds, 1)),
                seed_lote=3_000_000 + idx * 100)
            for linha in linhas_c:
                linha["delta_btc"] = math.expm1(sum(diarios_c))
            sim_c = [rodar_simulador_conferencia(
                diarios_c, seed=3_000_000 + idx * 100 + s)
                for s in range(seeds)]
            _salvar_parcial(f"adv_{idx}",
                            {"nome": nome, "tipo": tipo,
                             "linhas": linhas_c, "sim": sim_c})
            print(f"  {nome} ok")
    return 0


def agregar_parciais(n_bootstrap, n_iid):
    _validar_contagens(n_bootstrap, n_iid)
    inicio_t = time.time()
    equiv = verificar_equivalencia()
    print(f"Equival\u00eancia r\u00e9plica x advance() real (96 rodadas): "
          f"maior diferen\u00e7a {max(equiv.values()):.3e}")
    assert max(equiv.values()) < 1e-9
    linhas, sim_linhas, linhas_iid = [], [], []
    # Parciais podem cobrir faixas maiores que um lote (ex.: 0_300);
    # a ordem e pelo inicio da faixa, sem sobreposicao (conferido
    # pela contagem final).
    for prefixo, destino, destino_sim in (
            ("bootstrap", linhas, sim_linhas),
            ("iid", linhas_iid, None)):
        arquivos = sorted(
            PARCIAIS.glob(f"{prefixo}_*.json"),
            key=lambda a: int(a.stem.split("_")[1]))
        for arquivo in arquivos:
            dados = json.loads(arquivo.read_text())
            destino += dados["linhas"]
            if destino_sim is not None:
                destino_sim += dados["sim"]
    adv_resumo = {}
    todos = cenarios_adversariais() + [cenario_diagnostico_genese()]
    for idx in range(len(todos)):
        dados = _ler_parcial(f"adv_{idx}")
        adv_resumo[dados["nome"]] = _resumir_cenario(
            dados["linhas"], dados["sim"], dados["tipo"])
    assert len(linhas) == n_bootstrap and len(linhas_iid) == n_iid
    return _imprimir_e_salvar(linhas, sim_linhas, linhas_iid,
                              adv_resumo, equiv,
                              time.time() - inicio_t)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bootstrap", type=int, default=1000)
    ap.add_argument("--iid", type=int, default=500)
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--parte", choices=["bootstrap", "iid",
                                        "adversarial"],
                    help="executa so um pedaco e salva parcial")
    ap.add_argument("--inicio", type=int, default=0)
    ap.add_argument("--fim", type=int, default=None)
    ap.add_argument("--agregar", action="store_true",
                    help="agrega os parciais e pontua os portoes")
    args = ap.parse_args()
    try:
        _validar_contagens(args.bootstrap, args.iid, args.seeds)
        if not args.parte and (args.inicio != 0 or args.fim is not None):
            raise ValueError("--inicio/--fim so valem com --parte")
        if args.parte:
            fim = args.fim
            if fim is None:
                fim = {"bootstrap": args.bootstrap, "iid": args.iid,
                       "adversarial": len(cenarios_adversariais()) + 1}[args.parte]
            _validar_faixa(args.parte, args.inicio, fim,
                           args.bootstrap, args.iid)
            args.fim = fim
    except ValueError as erro:
        ap.error(str(erro))
    if args.agregar:
        return agregar_parciais(args.bootstrap, args.iid)
    if args.parte:
        return executar_parte(args.parte, args.inicio, args.fim,
                              args.bootstrap, args.iid, args.seeds)
    inicio_t = time.time()
    equiv = verificar_equivalencia()
    print(f"Equival\u00eancia r\u00e9plica x advance() real (96 rodadas): "
          f"maior diferen\u00e7a {max(equiv.values()):.3e} ({equiv})")
    assert max(equiv.values()) < 1e-9, "replica diverge do motor vivo"
    diarios = retornos_diarios_reais()
    print(f"Choques: {len(diarios)} retornos log di\u00e1rios reais de BTC "
          f"(cache do agregador público de preços 2025-12-14 a 2026-12-13; passado anterior "
          f"ao marco zero = distribui\u00e7\u00e3o de choques, n\u00e3o evid\u00eancia)")
    caminhos, caminhos_iid = _gerar_caminhos(diarios, args.bootstrap,
                                             args.iid)
    linhas, sim_linhas = _rodar_faixa(caminhos, 0, len(caminhos),
                                      1_000_000)
    linhas_iid, _ = _rodar_faixa(caminhos_iid, 0, len(caminhos_iid),
                                 2_000_000)
    adv_resumo = {}
    todos = cenarios_adversariais() + [cenario_diagnostico_genese()]
    for idx, (nome, diarios_c, rodadas_c, tipo) in enumerate(todos):
        linhas_c = rodar_nanocosmo_lote(
            np.tile(rodadas_c, (args.seeds, 1)),
            seed_lote=3_000_000 + idx * 100)
        for linha in linhas_c:
            linha["delta_btc"] = math.expm1(sum(diarios_c))
        sim_c = [rodar_simulador_conferencia(
            diarios_c, seed=3_000_000 + idx * 100 + s)
            for s in range(args.seeds)]
        adv_resumo[nome] = _resumir_cenario(linhas_c, sim_c, tipo)
    return _imprimir_e_salvar(linhas, sim_linhas, linhas_iid,
                              adv_resumo, equiv,
                              time.time() - inicio_t)


if __name__ == "__main__":
    sys.exit(main())
