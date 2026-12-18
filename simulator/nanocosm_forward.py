"""BitChem nanocosm, forward only (autor do projeto, 2026-12-13).

The project starts today; Bitcoin's past does not matter. Genesis state is
frozen at today's real BTC price; each round advances the 300 clients by the
real BTC return since the last round. No backtest is evidence here.
"""
import json, math, random
from datetime import datetime, timezone
from pathlib import Path
from nanocosm import PERSONALITIES, ASSETS, make_clients
from params_v1 import get as _param_get

STATE = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "nanocosm_forward.json"

# Fatia 19 (2026-12-17): betas e fee vem de params_v1.py (arquivo unico
# de parametros), SEM mudar comportamento numerico. Conferido antes da
# migracao: beta_niv=0.10, beta_vol=2.20, beta_sniv=0.10, beta_bniv=0.05
# e regua_estavel_herdada=3.8 (%/ano) -> 0.038, identicos aos literais
# que estavam em advance().
BETA_NIV = _param_get("beta_niv")
BETA_VOL = _param_get("beta_vol")
BETA_SNIV = _param_get("beta_sniv")
BETA_BNIV = _param_get("beta_bniv")
# Fee anual herdada de 2026-12-13, NAO REMEDIDA (ver params_v1.py):
# regua estavel em %/ano -> fracao/ano (3.8/100 = 0.038).
FEE_ANUAL = _param_get("regua_estavel_herdada") / 100
# sNIV/bNIV nao tem termo proprio em r: herdam niv_ret. O coeficiente
# sobre niv_ret e a razao de betas (sNIV: 0.10/0.10 = 1.0, ou seja
# niv_ret inteiro; bNIV: 0.05/0.10 = 0.5), exatamente como antes.
COEF_SNIV_SOBRE_NIV = BETA_SNIV / BETA_NIV   # = 1.0
COEF_BNIV_SOBRE_NIV = BETA_BNIV / BETA_NIV   # = 0.5

# Rodada hard 2026-12-17 06:02: os 40 coeficientes de controle
# registrados em params_v1.py (rodada 05:52, ataques A4/A5) passam a
# ser lidos de la, SEM mudar comportamento numerico: cada valor e
# identico ao literal que estava em advance()/init() (teste
# anti-divergencia em test_params_migration.py, com valores dourados
# e snapshot de um passo capturado antes desta migracao). Sao
# coeficientes assumidos do modelo, nao derivados nem medidos.
RODADAS_POR_DIA = _param_get("controle_rodadas_por_dia")        # 48
DIAS_POR_ANO_FEE = _param_get("controle_dias_por_ano_fee")      # 365
CONTROLADOR_GANHO_LN_INDICE = _param_get("controlador_ganho_ln_indice")
CONTROLADOR_GANHO_PREMIUM = _param_get("controlador_ganho_premium")
VOL_PISO_RETORNO_RODADA = _param_get("vol_piso_retorno_rodada")  # -0.9
VOL_COEF_FEE = _param_get("vol_coef_fee")                        # 4
SNIV_COEF_FEE = _param_get("sniv_coef_fee")                      # 0.7
BNIV_COEF_FEE = _param_get("bniv_coef_fee")                      # 1.0
# Volatilidade percebida e retorno esperado dos clientes: unidade e
# horizonte nao declarados no codigo original (ver params_v1.py);
# comportamento assumido que move a adocao simulada, nao preco.
VOL_PERCEBIDA = {"BTC": _param_get("vol_percebida_btc"),
                 "NIV": _param_get("vol_percebida_niv"),
                 "VOL": _param_get("vol_percebida_vol"),
                 "sNIV": _param_get("vol_percebida_sniv"),
                 "bNIV": _param_get("vol_percebida_bniv")}
RETORNO_ESPERADO = {"BTC": _param_get("exp_ret_btc"),
                    "NIV": _param_get("exp_ret_niv"),
                    "VOL": _param_get("exp_ret_vol"),
                    "sNIV": _param_get("exp_ret_sniv"),
                    "bNIV": _param_get("exp_ret_bniv")}
ALAVANCAGEM = {"especulador": _param_get("alavancagem_especulador"),
               "tomador": _param_get("alavancagem_tomador"),
               "maximalista": _param_get("alavancagem_maximalista")}
ALAVANCAGEM_PADRAO = _param_get("alavancagem_padrao")            # 1.0
UTIL_COEF_RETORNO_ESPERADO = _param_get("util_coef_retorno_esperado")
UTIL_COEF_VARIANCIA_PERCEBIDA = _param_get("util_coef_variancia_percebida")
UTIL_CENTRO_VOL_PERCEBIDA = _param_get("util_centro_vol_percebida")
UTIL_PENALIDADE_ILIQUIDEZ = _param_get("util_penalidade_iliquidez_sniv_bniv")
UTIL_RUIDO_GAUSSIANO_SIGMA = _param_get("util_ruido_gaussiano_sigma")
UTIL_COEF_PREMIUM_NIV = _param_get("util_coef_premium_niv")
UTIL_PENALIDADE_BNIV_SEM_DESCONTO = _param_get(
    "util_penalidade_bniv_sem_desconto")
UTIL_LIMIAR_PREMIUM_BNIV = _param_get("util_limiar_premium_bniv")
UTIL_COEF_SOFTMAX = _param_get("util_coef_softmax")
VELOCIDADE_REBALANCEAMENTO_ARBITRADOR = _param_get(
    "velocidade_rebalanceamento_arbitrador")
VELOCIDADE_REBALANCEAMENTO_PADRAO = _param_get(
    "velocidade_rebalanceamento_padrao")
LIMIAR_FALENCIA_FRACAO_INICIAL = _param_get("limiar_falencia_fracao_inicial")
PREMIUM_TETO_ABSOLUTO = _param_get("premium_teto_absoluto")      # 0.08
PREMIUM_GANHO_FLUXO = _param_get("premium_ganho_fluxo")
PREMIUM_DECAIMENTO_RODADA = _param_get("premium_decaimento_rodada")
NANOCOSMO_CLIENTES = _param_get("nanocosmo_clientes")            # 300
NANOCOSMO_SEED_CLIENTES = _param_get("nanocosmo_seed_clientes")  # 7
NANOCOSMO_SEED_RUIDO_OFFSET = _param_get("nanocosmo_seed_ruido_offset")
# Margin stop (correcao 2026-12-17, apos A1/A4 do forward emulado):
# gatilho e bonus sao os da fatia 12 (CR de liquidacao e bonus sobre
# a face/divida), reusados sem numero novo; reentrada e o unico
# parametro novo (params_v1.py, mesma data).
CR_LIQUIDACAO = _param_get("cr_liquidacao")              # 1.5
BONUS_LIQUIDACAO = _param_get("bonus_liquidacao")        # 0.10 da divida
MARGIN_STOP_REENTRADA = _param_get(
    "margin_stop_reentrada_fracao_inicial")              # 1.0 x initial


def _validar_preco(btc_price):
    """Preco de terceiro so entra finito e positivo.

    Achado hostil 2026-12-18 (copias em /tmp, estado real intacto):
    NaN, infinito, zero e negativo eram ACEITOS e escritos no estado
    (NaN/infinitos no JSON; zero quebra a rodada seguinte por divisao).
    Sem banda de preco inventada: um crash real grande continua
    aceito dentro de uma ordem de grandeza por passo; salto maior
    (ver advance) exige confirmacao explicita apos conferir a fonte.
    """
    if not isinstance(btc_price, (int, float)) or isinstance(btc_price, bool) \
            or not math.isfinite(btc_price) or btc_price <= 0:
        raise ValueError(f"preco BTC invalido (finito e positivo): {btc_price!r}")
    return btc_price


# Teto declarado da carga do estado (2026-12-18, rapidez e qualidade):
# copias hostis em scratch mostraram estado de 70 MiB ACEITO e reescrito
# (4,1 s) e 20.000 clientes ACEITOS (1,8 s, custo cresce sem limite), e
# JSON aninhado 200 mil niveis estourando RecursionError sem tratamento.
# O estado legitimo tem ~153 KB, 300 clientes fixos e historico que
# cresce ~6 MB/ano a 48 rodadas/dia; 64 MiB da cerca de uma decada de
# observacao antes de exigir rotacao do historico -- e rejeitar alto e
# claro nesse ponto e melhor que degradar em silencio. Clientes: 10x os
# 300 declarados. Escopo: o caminho principal (advance); scripts de
# pesquisa que leem o JSON local direto continuam fora deste teto.
ESTADO_TETO_BYTES = 64 * 1024 * 1024
ESTADO_TETO_CLIENTES = 3000


def _carregar_estado():
    """Le o estado com custo limitado; rejeita sem escrever.

    Tamanho conferido por stat antes de ler, aninhamento patologico
    vira ValueError (nao RecursionError), topo tem de ser dict e
    clients tem de ser lista dentro do teto.
    """
    tamanho = STATE.stat().st_size
    if tamanho > ESTADO_TETO_BYTES:
        raise ValueError(
            f"estado acima do teto declarado ({tamanho} > "
            f"{ESTADO_TETO_BYTES} bytes); rotacione o historico ou "
            "investigue corrupcao; estado nao lido nem escrito")
    try:
        state = json.loads(STATE.read_text())
    except RecursionError:
        raise ValueError(
            "estado com aninhamento patologico; rejeitado sem escrever"
        ) from None
    if not isinstance(state, dict):
        raise ValueError("estado nao e um objeto JSON; rejeitado")
    clients = state.get("clients")
    if not isinstance(clients, list) or len(clients) > ESTADO_TETO_CLIENTES:
        raise ValueError(
            f"clients invalido ou acima do teto ({ESTADO_TETO_CLIENTES}); "
            "rejeitado sem escrever")
    return state


def init(btc_price):
    btc_price = _validar_preco(btc_price)
    clients = make_clients(NANOCOSMO_CLIENTES, seed=NANOCOSMO_SEED_CLIENTES)
    ts = datetime.now(timezone.utc).isoformat()
    state = {"genesis_date": ts,
             "genesis_btc_usd": btc_price, "last_btc_usd": btc_price,
             "last_update": ts,
             "niv_index": 1.0, "premium": 0.0, "reserve_pool": 0.0, "bad_debt": 0.0,
             # Serie do indice da VOL (rodada hard 2026-12-17 06:32):
             # comeca em 1.0 na genese, igual ao niv_index. O que ela
             # prova: quanto a VOL variou DESDE o inicio declarado da
             # serie, para medir a absorcao (variacao da VOL dividida
             # pela variacao da NIV no mesmo trecho). O que ela NAO
             # prova: absorcao desde a genese do projeto quando a
             # serie comeca depois dela -- o passado da VOL nao se
             # reconstroi (ver advance()).
             "vol_index": 1.0,
             "vol_series_start": {
                 "round": 0, "ts_utc": ts, "declarado_em_utc": ts,
                 "niv_index": 1.0, "btc_usd": btc_price,
                 "nota": "inicio declarado da serie do indice da VOL "
                         "na genese (rodada 0), base 1.0"},
             "rounds": 0,
             "margin_stop": {"adopted_at_round": 0,
                             "regra": "divida de margem fixa, "
                                      "liquidacao total a CR=1,5 "
                                      "com bonus de 10% da divida "
                                      "para a reserva; desalavancado "
                                      "em NIV ate wealth>=initial"},
             "clients": [{**c, "bankrupt": False,
                          "margin_debt": (ALAVANCAGEM.get(
                              c["kind"], ALAVANCAGEM_PADRAO) - 1.0)
                          * c["wealth"],
                          "deleveraged": False, "liquidations": 0}
                         for c in clients]}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state))
    return state


def advance(btc_price, confirmar_extremo=False):
    btc_price = _validar_preco(btc_price)
    state = _carregar_estado()
    # Serie do indice da VOL (rodada hard 2026-12-17 06:32): estado
    # vivo anterior a serie nao tem vol_index. Na rodada de transicao
    # a base 1.0 e declarada no FIM da rodada anterior (round, niv e
    # BTC daquele momento; ts_utc e o last_update daquele fim, e
    # declarado_em_utc e agora) e o retorno VOL desta rodada NAO e
    # aplicado ao indice -- ele ja entra nas carteiras como sempre,
    # so nao entra na serie, porque a base e posterior a ele. Da
    # rodada seguinte em diante o indice compoe o mesmo retorno VOL
    # das carteiras. Nada aqui muda clientes, NIV, premium ou
    # riqueza: e registro, nao economia. A razao de absorcao desde a
    # genese continua nao mensuravel; so desde este inicio declarado.
    transicao_serie_vol = "vol_index" not in state
    if transicao_serie_vol:
        state["vol_index"] = 1.0
        state["vol_series_start"] = {
            "round": state["rounds"],
            "ts_utc": state["last_update"],
            "declarado_em_utc": datetime.now(timezone.utc).isoformat(),
            "niv_index": state["niv_index"],
            "btc_usd": state["last_btc_usd"],
            "nota": "inicio declarado da serie do indice da VOL no "
                    "fim da rodada indicada, base 1.0; sem "
                    "reconstrucao do passado da VOL, absorcao so e "
                    "mensuravel daqui em diante"}
    r = btc_price / state["last_btc_usd"] - 1
    if not math.isfinite(r):
        raise ValueError("retorno BTC nao finito; estado nao escrito")
    # Guarda contra erro de cotacao/escala (2026-12-18): um passo de
    # 30 min nao move o BTC uma ordem de grandeza sem que isso seja
    # noticia verificavel. Fora de [1/10, 10]x o preco anterior,
    # rejeita sem escrever; um movimento real dessa magnitude entra
    # com confirmar_extremo=True (CLI: confirmar-extremo) depois de
    # conferir a fonte -- nunca em silencio, nunca impossivel.
    razao = btc_price / state["last_btc_usd"]
    if not confirmar_extremo and not (0.1 <= razao <= 10.0):
        raise ValueError(
            f"salto de preco implausivel num passo ({razao:.3g}x); "
            "confira a cotacao e use confirmar-extremo se real; "
            "estado nao escrito")
    rng = random.Random(state["rounds"] + NANOCOSMO_SEED_RUIDO_OFFSET)
    # Fee por rodada de 30 min, regua estavel herdada (ver params_v1).
    fee = FEE_ANUAL / DIAS_POR_ANO_FEE / RODADAS_POR_DIA
    niv_ret = (BETA_NIV * r
               - CONTROLADOR_GANHO_LN_INDICE * math.log(state["niv_index"])
               / RODADAS_POR_DIA
               - CONTROLADOR_GANHO_PREMIUM * state["premium"]
               / RODADAS_POR_DIA)
    # Formulas identicas as de antes da migracao (fatia 19): sNIV =
    # niv_ret + fee*0.7 (coef. 1.0 sobre niv_ret) e bNIV =
    # niv_ret*0.5 - fee. Nao "corrigir" o 0.7 para fee inteiro: a
    # origem de beta_sniv em params_v1 diz "niv_ret + fee", mas o
    # codigo vivo sempre foi fee*0.7 e e ele que o forward viveu.
    # bNIV: era "- fee" (coeficiente 1.0 implicito); "- fee * 1.0" e
    # numericamente identico, so explicita o parametro registrado.
    asset_ret = {"BTC": r, "NIV": niv_ret,
                 "VOL": max(VOL_PISO_RETORNO_RODADA,
                            BETA_VOL * r - fee * VOL_COEF_FEE),
                 "sNIV": COEF_SNIV_SOBRE_NIV * niv_ret + fee * SNIV_COEF_FEE,
                 "bNIV": COEF_BNIV_SOBRE_NIV * niv_ret - fee * BNIV_COEF_FEE}
    # Retorno que entra no indice da VOL nesta rodada: o mesmo
    # asset_ret["VOL"] das carteiras, exceto na transicao, em que
    # nenhum retorno entra (None explicito no history, para nao
    # confundir com entrada antiga sem o campo).
    vol_ret_aplicado = None if transicao_serie_vol else asset_ret["VOL"]
    # Copias por rodada: os dicts de modulo nunca sao mutados aqui.
    perceived_vol = dict(VOL_PERCEBIDA)
    exp_ret = dict(RETORNO_ESPERADO)
    leverage = dict(ALAVANCAGEM)
    # Margin stop (correcao 2026-12-17, apos A1/A4 do forward
    # emulado): antes, a alavancagem era um multiplicador sobre o
    # wealth corrente a cada rodada -- sem divida, sem liquidacao --
    # e um crash instantaneo cruzava o wealth negativo (bad debt).
    # Agora a posicao alavancada tem divida de margem nominal fixa
    # (margin_debt): exposicao = wealth + margin_debt. A divida so
    # sobe (realavanca lucros ate o multiplo da personalidade) e
    # nunca desce sozinha na queda -- e ai que o CR
    # (exposicao/divida) cai. Abaixo de CR = 1,5 (fatia 12), a
    # posicao fecha inteira ao longo do caminho da rodada, no
    # ponto em que o CR toca 1,5: equity pre-bonus = (CR-1)*divida
    # = 0,5*divida, bonus de 10% da divida vai a reserva, e o
    # cliente fica desalavancado em NIV ate wealth >= initial
    # (margem restaurada), quando pode realavancar. Liquidacao
    # gradual mantendo CR=1,5 foi rejeitada: alavancagem efetiva 3x
    # no gatilho e o equity morre como f^3 na rampa -- protege o
    # senior do cofre (fatia 12), nao a conta de margem. Limite
    # declarado: a execucao supoe caminho continuo dentro da
    # rodada (grade pre-assinada da fatia 12); um gap sem liquidez
    # atraves do gatilho ainda geraria bad debt, e ele continua
    # registrado explicitamente abaixo, nunca apagado.
    # Adocao em estado vivo anterior a regra: divida inicial =
    # (alavancagem-1)*wealth corrente, marcada com a rodada -- o
    # passado nao e reconstruido nem repontuado.
    for c in state["clients"]:
        lev_c = ALAVANCAGEM.get(c["kind"], ALAVANCAGEM_PADRAO)
        c.setdefault("margin_debt",
                     0.0 if c["bankrupt"]
                     else (lev_c - 1.0) * max(c["wealth"], 0.0))
        c.setdefault("deleveraged", False)
        c.setdefault("liquidations", 0)
    if "margin_stop" not in state:
        state["margin_stop"] = {
            "adopted_at_round": state["rounds"],
            "regra": "divida de margem fixa, liquidacao total a "
                     "CR=1,5 com bonus de 10% da divida para a "
                     "reserva; desalavancado em NIV ate "
                     "wealth>=initial",
            "nota": "desenho anterior pontuado ate esta rodada; "
                    "contagem do desenho novo daqui em diante, "
                    "sem reconstruir o passado"}
    flow = 0.0
    liquidacoes_rodada = 0
    for c in state["clients"]:
        if c["bankrupt"]:
            continue
        lev = leverage.get(c["kind"], ALAVANCAGEM_PADRAO)
        # Reentrada: margem inicial restaurada, pode realavancar.
        if c["deleveraged"] and c["wealth"] >= \
                MARGIN_STOP_REENTRADA * c["initial"]:
            c["deleveraged"] = False
            c["margin_debt"] = (lev - 1.0) * c["wealth"]
        # Realavanca lucros ate o multiplo da personalidade; a
        # divida nunca desce sozinha (so liquidacao a zera).
        if not c["deleveraged"] and lev > 1.0:
            c["margin_debt"] = max(c["margin_debt"],
                                   (lev - 1.0) * c["wealth"])
        ra, sp, yh, mo, lq = PERSONALITIES[c["kind"]]
        util = {}
        for a in ASSETS:
            u = (yh * exp_ret[a] * UTIL_COEF_RETORNO_ESPERADO
                 - ra * perceived_vol[a] ** 2
                 * UTIL_COEF_VARIANCIA_PERCEBIDA
                 + sp * (UTIL_CENTRO_VOL_PERCEBIDA - perceived_vol[a])
                 - lq * (UTIL_PENALIDADE_ILIQUIDEZ
                         if a in ("sNIV", "bNIV") else 0)
                 + rng.gauss(0, UTIL_RUIDO_GAUSSIANO_SIGMA))
            if a == "NIV":
                u -= state["premium"] * UTIL_COEF_PREMIUM_NIV
            if a == "bNIV" and state["premium"] > UTIL_LIMIAR_PREMIUM_BNIV:
                u -= UTIL_PENALIDADE_BNIV_SEM_DESCONTO
            util[a] = u
        mx = max(util.values())
        exps = {a: math.exp((util[a] - mx) * UTIL_COEF_SOFTMAX)
                for a in ASSETS}
        tot = sum(exps.values())
        target = {a: exps[a] / tot for a in ASSETS}
        if c["deleveraged"]:
            # Conta liquidada: posicao fechada no senior (NIV) ate
            # a margem ser restaurada; o ruido de utilidade acima
            # continua sorteado (sequencia do RNG inalterada).
            target = {a: (1.0 if a == "NIV" else 0.0) for a in ASSETS}
        speed = (VELOCIDADE_REBALANCEAMENTO_ARBITRADOR
                 if c["kind"] == "arbitrador"
                 else VELOCIDADE_REBALANCEAMENTO_PADRAO)
        flow += c["wealth"] * (target["NIV"] + target["sNIV"] - c["w"]["NIV"] - c["w"]["sNIV"]) * speed
        for a in ASSETS:
            c["w"][a] += (target[a] - c["w"][a]) * speed
        # Retorno da carteira SEM alavancagem; quem alavanca e a
        # exposicao (wealth + divida de margem).
        port_ret = sum(c["w"][a] * asset_ret[a] for a in ASSETS)
        divida = c["margin_debt"]
        exposicao = c["wealth"] + divida
        # Fator da exposicao em que o CR toca o gatilho:
        # exposicao*fator/divida = CR_LIQUIDACAO.
        fator_gatilho = (CR_LIQUIDACAO * divida / exposicao
                         if divida > 0 and exposicao > 0 else None)
        if fator_gatilho is not None and 1.0 + port_ret < fator_gatilho:
            # Liquidacao total intradiaria (margin stop). Se o CR
            # ja nasceu abaixo do gatilho nesta rodada
            # (fator_gatilho >= 1), fecha no inicio, sem ganho de
            # mercado inventado; senao fecha no toque do gatilho,
            # equity pre-bonus = (CR-1)*divida.
            equity_pre = (c["wealth"] if fator_gatilho >= 1.0
                          else (CR_LIQUIDACAO - 1.0) * divida)
            gain = equity_pre - c["wealth"]
            bonus = min(BONUS_LIQUIDACAO * divida,
                        max(equity_pre, 0.0))
            state["reserve_pool"] += bonus
            c["wealth"] = equity_pre - bonus
            c["margin_debt"] = 0.0
            c["deleveraged"] = True
            c["liquidations"] += 1
            liquidacoes_rodada += 1
            c["w"] = {a: (1.0 if a == "NIV" else 0.0) for a in ASSETS}
        else:
            gain = exposicao * port_ret
            c["wealth"] += gain
        c["pnl"] += gain
        c["peak"] = max(c["peak"], c["wealth"])
        c["max_dd"] = min(c["max_dd"], c["wealth"] / c["peak"] - 1)
        assert abs(sum(c["w"].values()) - 1.0) < 1e-6
        if c["wealth"] < LIMIAR_FALENCIA_FRACAO_INICIAL * c["initial"]:
            c["bankrupt"] = True
            # Conservacao (correcao 2026-12-17, teste de falencia):
            # residuo positivo vai a reserva; wealth negativo e bad
            # debt explicito, nunca apagado -- dinheiro nao surge do
            # nada e o criterio do projeto e zero bad debt medido.
            if c["wealth"] >= 0:
                state["reserve_pool"] += c["wealth"]
            else:
                state["bad_debt"] = state.get("bad_debt", 0.0) - c["wealth"]
            c["wealth"] = 0.0
            c["margin_debt"] = 0.0
            c["w"] = {a: 0.0 for a in ASSETS}
    total = sum(c["wealth"] for c in state["clients"])
    state["premium"] = max(
        -PREMIUM_TETO_ABSOLUTO,
        min(PREMIUM_TETO_ABSOLUTO,
            state["premium"]
            + PREMIUM_GANHO_FLUXO * flow / max(total, 1e-9)
            - PREMIUM_DECAIMENTO_RODADA * state["premium"]))
    state["niv_index"] *= (1 + niv_ret)
    if vol_ret_aplicado is not None:
        state["vol_index"] *= (1 + vol_ret_aplicado)
    state["last_btc_usd"] = btc_price
    state["last_update"] = datetime.now(timezone.utc).isoformat()
    state["rounds"] += 1
    # Histórico por rodada (auditoria forward, fatia 18): só daqui em
    # diante — rodadas anteriores a 2026-12-17 não têm entrada e isso
    # não se reconstrói retroativamente.
    state.setdefault("history", []).append({
        "round": state["rounds"], "ts_utc": state["last_update"],
        "btc_usd": btc_price, "btc_ret": r, "niv_ret": niv_ret,
        "niv_index": state["niv_index"], "premium": state["premium"],
        # vol_ret None = rodada de transicao da serie (base declarada
        # no fim da rodada anterior, retorno nao aplicado ao indice).
        "vol_ret": vol_ret_aplicado, "vol_index": state["vol_index"],
        "alive": sum(1 for c in state["clients"] if not c["bankrupt"]),
        "bad_debt": state.get("bad_debt", 0.0),
        "liquidations_round": liquidacoes_rodada,
        "liquidations_total": sum(c.get("liquidations", 0)
                                  for c in state["clients"]),
        "total_wealth": total, "reserve_pool": state["reserve_pool"]})
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state))
    return state


USO_CLI = ("uso: nanocosm_forward.py init <preco> [substituir-estado] | "
           "advance <preco> [confirmar-extremo]")


def _validar_cli(argv, estado=None):
    """Verbo exato e nenhum lixo (2026-12-18): antes, qualquer verbo
    que nao fosse 'init' AVANCAVA o forward real ('status 45500'
    virou rodada), 'init' por cima apagava todo o historico em
    silencio, argumento extra qualquer era aceito e a falta de
    argumentos estourava IndexError. Substituir estado existente
    continua possivel, mas so com o token explicito
    'substituir-estado' -- nunca em silencio, nunca impossivel.
    Devolve (verbo, preco, confirmar_extremo); nao escreve nada."""
    estado = STATE if estado is None else estado
    if len(argv) not in (2, 3) or argv[0] not in ("init", "advance"):
        raise ValueError(USO_CLI)
    verbo, extras = argv[0], argv[2:]
    permitido = ("substituir-estado" if verbo == "init"
                 else "confirmar-extremo")
    if extras and extras != [permitido]:
        raise ValueError(USO_CLI)
    try:
        preco = float(argv[1])
    except ValueError:
        raise ValueError(USO_CLI) from None
    if verbo == "init" and estado.exists() and not extras:
        raise ValueError(
            "estado do forward ja existe; init apagaria todo o "
            "historico. Para substituir de proposito, repita com "
            "'substituir-estado'")
    return verbo, preco, extras == ["confirmar-extremo"]


if __name__ == "__main__":
    import sys
    try:
        verbo, price, confirmar = _validar_cli(sys.argv[1:])
    except ValueError as e:
        print(e, file=sys.stderr)
        raise SystemExit(2) from None
    state = (init(price) if verbo == "init"
             else advance(price, confirmar_extremo=confirmar))
    alive = [c for c in state["clients"] if not c["bankrupt"]]
    print(json.dumps({"rounds": state["rounds"], "btc": state["last_btc_usd"],
                      "niv_index": round(state["niv_index"], 4),
                      "vol_index": round(state["vol_index"], 4),
                      "alive": len(alive),
                      "bankrupt": NANOCOSMO_CLIENTES - len(alive),
                      "total_wealth": round(sum(c["wealth"] for c in alive), 2)}))
