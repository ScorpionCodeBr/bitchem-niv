"""BitChem/NIV — adoção (fatia 09) + quem paga (fatia 10), consolidação v1.

Em linguagem simples: este script junta, num lugar só e executável, as
duas perguntas que a régua v1.0 deixou parciais.

  09 Adoção: que condições precisam valer AO MESMO TEMPO para o sistema
     se sustentar — detentor de BTC aceitando travar e receber pouco,
     tomador pagando spread, comerciante/LSP mantendo o float de
     pagamento NIV-g — e em que escala Q (múltiplo do pool cortável P)?
  10 Quem paga: o ledger anual completo, linha a linha, com pagador
     nomeado em cada linha (nenhuma linha "alguém paga"), piso
     permanente quando Q cresce sem limite, e conservação conferida
     por assert (fontes = usos + resíduo).

O que este script NÃO faz, declarado: não prova adoção. Nenhuma moeda
inventada tem compradores hoje; demanda é hipótese declarada, nunca
previsão. As taxas de mercado são HERDADAS de 2026-12-13 e NÃO foram
remedidas (params_v1.py rotula cada uma): tomador 4,47%/ano, sNIV
3,28%/ano no mercado-cheio, régua estável 3,8%/ano, régua protocolo de lending de referência BTC
0,31%/ano. A sensibilidade abaixo mostra quanto a condição se move se
essas taxas herdadas estiverem erradas — aritmética de cenário, não
medição nova. Fiat é só termômetro; nenhum preço é inventado (gênese
1 NIV = 2.000 sats); marco zero forward desde 2026-12-13.

Fontes consolidadas: SPEC-v1.md e params_v1.py (congelados
2026-12-17), tabela_v1_1.py (ledger, 2026-12-17 03:13),
share_sniv_minimo.py (share sNIV, 2026-12-17 04:13), régua fatias
09/10 em docs/pt-BR/A-regua-v1.md. alfa_demand.py
(preço da cauda descoberta pelo lado da demanda) NÃO entra nos
números: um desconto de cauda exigido pelo detentor elevaria o
rendimento aceito necessário — limite declarado no veredito.

Uso: python3 adocao_pagador_v1.py   (stdlib, sem rede)
Saída: resumo em português + JSON em state/simulator_state/.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params_v1 import get  # noqa: E402  (parâmetros congelados v1)

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "adocao_pagador_v1_2026-12-17.json")

# --- Parâmetros congelados (params_v1.py) ---
P_POOL = get("pool_cortavel_p")                 # 56,32 unidades
S_LINHA = get("stake_operador_s_linha")         # 5,59 unidades
SPREAD_ALVO = get("spread_retido")              # 0,366 % de Q/ano
KC_ORCAMENTO = get("kc_orcamento_fixo")         # 0,208 % de Q/ano
CANAL = {"rota_barata_lending": get("canal_lsp_regua_lending"),      # 0,0093
         "regua_estavel": get("canal_lsp_regua_estavel")}      # 0,114
SATS_POR_NIV = get("genesis_sats_por_niv")      # 2.000
CR = get("cr_liquidacao")                       # 1,5
DELTA_MAX_PCT = 100 * get("delta_max")          # 0,1 %/horizonte
ESCALA_MIN_XP = get("escala_minima_q_sobre_p")  # 38

# --- Taxas herdadas de 2026-12-13, NÃO remedidas (params_v1.py) ---
TAXA_TOMADOR = get("taxa_tomador_herdada")          # 4,47 %/ano
TAXA_SNV_CHEIO = get("taxa_sniv_mercado_cheio_herdada")  # 3,28 %/ano
REGUA_ESTAVEL = get("regua_estavel_herdada")        # 3,8 %/ano
REGUA_LENDING = get("regua_lending_btc_herdada")          # 0,31 %/ano

# --- Constantes do ledger v1.1 ainda fora de params_v1.py ---
# tabela_v1_1.py (2026-12-17 03:13): operadores M=21 x 0,102 un/ano;
# hub t=2 stakes com carrego base de 1%/ano sobre o stake travado.
OP_FIXO_UN_ANO = 2.142
HUB_CARRY_UN_ANO = 2 * S_LINHA * 0.01
FIXO_UN_ANO = OP_FIXO_UN_ANO + HUB_CARRY_UN_ANO
# Canal NIV-g: float L = 3% de Q cunhado pelo LSP contra BTC próprio
# (nivg_bootstrap_canal.py, 2026-12-17 01:43, via SPEC-v1.md).
FLOAT_NIVG_PCT_Q = 3.0
# Âncora on-chain: cenário declarado da v1.1 (tx ~150 vB a 5 sat/vB).
# A SPEC-v1.md deixa a âncora FORA do total do ledger, com orçamento
# próprio; aqui ela entra como linha nomeada para o ledger ser completo.
ANCORA_SATS_POR_TX = 5 * 150
# Cobertura do Kc a orçamento fixo (SPEC-v1.md; quantidade flutuante).
KC_COBERTURA_PCT_Q = {"sigma_49": 2.34, "sigma_65": 0.80,
                      "sigma_80": 0.42, "sigma_100": 0.23}
# Utilização dos depósitos sNIV: fração depositada que está emprestada.
# Cenário declarado (share_sniv_minimo.py usa 50%), NÃO medido.
UTILIZACAO_CENARIO = 0.50


def custo_base_pct_q(q_x_p, rota):
    """Ledger da SPEC (sem âncora), % de Q/ano: fixos diluem com Q."""
    q_un = q_x_p * P_POOL
    fixo = 100 * FIXO_UN_ANO / q_un
    return {"fixo_operadores_hub": fixo, "kc": KC_ORCAMENTO,
            "canal_nivg": CANAL[rota],
            "total_sem_ancora": fixo + KC_ORCAMENTO + CANAL[rota]}


def ancora_pct_q(q_x_p, tx_por_ano):
    """Âncora on-chain em % de Q/ano (custo fixo em sats, dilui com Q)."""
    q_sats = q_x_p * P_POOL * SATS_POR_NIV
    return 100 * ANCORA_SATS_POR_TX * tx_por_ano / q_sats


def piso_permanente_pct_q(rota):
    """Q -> infinito: só sobra o que é % de Q (Kc + canal). Âncora e
    fixos diluem a zero; o piso NÃO dilui — é o custo permanente."""
    return KC_ORCAMENTO + CANAL[rota]


def q_minimo_spread_cobre_xp(rota, tx_ancora_ano=0):
    """Menor Q (xP) em que o spread-alvo cobre o custo, resolvido da
    fórmula (fixos+âncora)/Q + piso = spread. None se o piso já passa
    do spread (escala nenhuma resolve)."""
    folga = SPREAD_ALVO - piso_permanente_pct_q(rota)
    if folga <= 0:
        return None
    fixo_un = FIXO_UN_ANO + tx_ancora_ano * ANCORA_SATS_POR_TX / SATS_POR_NIV
    return 100 * fixo_un / folga / P_POOL


def condicao_adocao(q_x_p, rota, taxa_tomador, rendimento_sniv,
                    utilizacao=UTILIZACAO_CENARIO, tx_ancora_ano=0):
    """Condição simultânea detentor + tomador + comerciante/NIV-g.

    Devolve os shares mínimos que precisam coexistir, em % de Q:
    - tomador: share emprestado l tal que l*(tomador - sNIV) cobre o
      custo (e, separadamente, gera o spread-alvo de 0,366);
    - detentor/poupador: depósito sNIV d = l/utilização, recebendo
      rendimento_sniv (o rendimento aceito é parte da condição);
    - comerciante/NIV-g: float de pagamento de 3% de Q mantido pelo
      LSP com capital próprio (spin de transferência; subconjunto de
      Q disjunto do sNIV travado por 30 dias — partição declarada);
    - partição: d + float <= 100% de Q é condição necessária;
    - colateral do tomador: CR x l (CR=1,5 da spec; variante CR=2 da
      referência de share_sniv_minimo.py), bruto, sem compensar com o
      BTC que lastreia a emissão (1,5 x Q, cunhador) — somar os dois
      sem declarar seria dupla contagem, por isso vão separados.
    Retido <= 0 (sNIV exige >= tomador) = condição impossível.
    """
    custo = custo_base_pct_q(q_x_p, rota)["total_sem_ancora"] \
        + ancora_pct_q(q_x_p, tx_ancora_ano)
    retido_pp = taxa_tomador - rendimento_sniv
    base = {"q_x_p": q_x_p, "rota": rota,
            "taxa_tomador_pct_ano": taxa_tomador,
            "rendimento_sniv_aceito_pct_ano": rendimento_sniv,
            "utilizacao_cenario": utilizacao,
            "tx_ancora_ano": tx_ancora_ano,
            "custo_total_pct_q_ano": round(custo, 4),
            "retido_pp": round(retido_pp, 4)}
    if retido_pp <= 0:
        return {**base, "viavel": False,
                "motivo": "retido <= 0: sNIV exige tanto quanto o "
                          "tomador paga; spread não existe"}
    l_custo = custo / retido_pp            # fração de Q emprestada
    l_spread = SPREAD_ALVO / retido_pp
    d_custo = l_custo / utilizacao         # depósito sNIV, fração de Q
    particao = d_custo + FLOAT_NIVG_PCT_Q / 100
    return {**base,
            "share_emprestado_min_pct_q": round(100 * l_custo, 2),
            "share_emprestado_p_spread_alvo_pct_q": round(100 * l_spread, 2),
            "deposito_sniv_min_pct_q": round(100 * d_custo, 2),
            "float_nivg_comerciante_pct_q": FLOAT_NIVG_PCT_Q,
            "particao_deposito_mais_float_pct_q": round(100 * particao, 2),
            "colateral_tomador_pct_q_cr1_5": round(100 * CR * l_custo, 2),
            "colateral_tomador_pct_q_cr2_ref": round(200 * l_custo, 2),
            "lastro_emissao_btc_pct_q_cr1_5": 100 * CR,
            "viavel_particao": particao <= 1.0,
            "viavel": particao <= 1.0}


def ledger_completo(q_x_p, rota, taxa_tomador, rendimento_sniv,
                    tx_ancora_ano):
    """Ledger anual em % de Q com pagador nomeado por linha.

    Fontes (quem paga, em caixa): tomador paga bruto l*taxa_tomador;
    o resíduo, se negativo, é demurrage do detentor de NIV (linha
    explícita, nunca "alguém"). Usos: rendimento do sNIV, operadores,
    hub, Kc, canal, âncora, resíduo para reserva. l é o share que gera
    exatamente o spread-alvo retido (cenário congelado da SPEC).
    Linhas contingentes/não-caixa (VOL, bNIV, equity do cunhador) vão
    nomeadas à parte, fora do total, com o motivo — custo de
    oportunidade não é despesa de caixa e somá-lo seria dupla contagem
    (o equity mantém a exposição ao BTC).
    """
    retido_pp = taxa_tomador - rendimento_sniv
    assert retido_pp > 0
    l = SPREAD_ALVO / retido_pp
    q_un = q_x_p * P_POOL
    linhas_uso = [
        {"linha": "rendimento sNIV (poupador travado 30d)",
         "pct_q_ano": l * rendimento_sniv,
         "pagador": "tomador (parte bruta do spread)",
         "recebedor": "detentor de sNIV"},
        {"linha": "operadores opção A (M=21, k=7)",
         "pct_q_ano": 100 * OP_FIXO_UN_ANO / q_un,
         "pagador": "spread retido do tomador",
         "recebedor": "operadores (custo honesto 0,102 un/ano cada)"},
        {"linha": "hub não-custodial NIV-g (t=2 stakes, carrego 1%)",
         "pct_q_ano": 100 * HUB_CARRY_UN_ANO / q_un,
         "pagador": "spread retido do tomador",
         "recebedor": "detentores do stake do hub"},
        {"linha": "Kc quantidade flutuante (orçamento fixo)",
         "pct_q_ano": KC_ORCAMENTO,
         "pagador": "spread retido do tomador",
         "recebedor": "vendedores de Kc (cobertura encolhe no estresse: "
                      + ", ".join(f"{k} {v}% de Q"
                                  for k, v in KC_COBERTURA_PCT_Q.items())
                      + ")"},
        {"linha": f"canal NIV-g (float {FLOAT_NIVG_PCT_Q:g}% de Q, "
                  f"capital próprio do LSP)",
         "pct_q_ano": CANAL[rota],
         "pagador": "spread retido do tomador",
         "recebedor": "LSP/comerciante que cunha contra BTC próprio"},
        {"linha": f"âncora on-chain ({tx_ancora_ano} tx/ano, cenário "
                  f"5 sat/vB x 150 vB)",
         "pct_q_ano": ancora_pct_q(q_x_p, tx_ancora_ano),
         "pagador": "resíduo do spread; o que passar dele é demurrage "
                    "do detentor de NIV (linha abaixo)",
         "recebedor": "mineradores (taxa on-chain)"},
    ]
    usos_sem_residuo = sum(x["pct_q_ano"] for x in linhas_uso)
    fonte_tomador_bruta = l * taxa_tomador
    residuo = fonte_tomador_bruta - usos_sem_residuo
    demurrage_detentor = max(0.0, -residuo)
    linhas_uso.append(
        {"linha": "resíduo para reserva (se positivo) / rombo (se negativo)",
         "pct_q_ano": residuo,
         "pagador": "—" if residuo >= 0 else
                    "detentor de NIV, via demurrage explícito",
         "recebedor": "reserva do sistema" if residuo >= 0 else "—"})
    # Conservação: fontes = usos, por construção e por assert.
    fontes = fonte_tomador_bruta + demurrage_detentor
    usos = usos_sem_residuo + max(residuo, 0.0)
    assert abs(fontes - usos) < 1e-9, (fontes, usos)
    assert abs(l * retido_pp - SPREAD_ALVO) < 1e-9
    return {
        "q_x_p": q_x_p, "rota": rota, "tx_ancora_ano": tx_ancora_ano,
        "share_emprestado_pct_q": round(100 * l, 2),
        "fonte_tomador_bruta_pct_q_ano": round(fonte_tomador_bruta, 4),
        "demurrage_detentor_pct_q_ano": round(demurrage_detentor, 4),
        "demurrage_dentro_do_teto_0_1pct": demurrage_detentor <= DELTA_MAX_PCT,
        "linhas": [{**x, "pct_q_ano": round(x["pct_q_ano"], 4)}
                   for x in linhas_uso],
        "total_usos_sem_residuo_pct_q_ano": round(usos_sem_residuo, 4),
        "residuo_pct_q_ano": round(residuo, 4),
        "piso_permanente_pct_q_ano": round(piso_permanente_pct_q(rota), 4),
        "conservacao_fontes_igual_usos": True,
        "linhas_contingentes_fora_do_total": [
            {"linha": "VOL (tranche júnior, morte ordenada)",
             "pagador": "detentor da VOL (perde primeiro no choque)",
             "por_que_fora": "contingente, não custo anual em calma; "
                             "crise integrada é a fatia 11"},
            {"linha": "bNIV (título de contração 90d)",
             "pagador": "detentor do bNIV (trava capital; ganha o "
                        "desconto se o premium cair)",
             "por_que_fora": "contingente; sem comprador na crise é "
                             "limite declarado da v1"},
            {"linha": "equity do cunhador (BTC travado 1,5 x Q)",
             "pagador": "cunhador/detentor de BTC (primeira perda do cofre)",
             "por_que_fora": "custo de oportunidade não é caixa; equity "
                             "mantém exposição ao BTC. À régua protocolo de lending de referência BTC "
                             f"herdada ({REGUA_LENDING}%/ano) o carrego bruto "
                             f"seria {round(1.5 * REGUA_LENDING, 4)}% de Q/ano "
                             "antes de qualquer upside — não somado"},
            {"linha": "haircut do sênior (último da waterfall)",
             "pagador": "detentor de NIV/sNIV, só depois de equity, "
                        "reserva e VOL",
             "por_que_fora": "contingente extremo; zero bad debt é "
                             "critério do forward, não fato provado"},
        ],
    }


def subsidio_implicito(q_x_p, rota, taxa_tomador, rendimento_sniv,
                       utilizacao=UTILIZACAO_CENARIO):
    """Quem paga escondido: rendimento que o detentor perdoa vs régua
    estável herdada, e que o LSP perdoa na rota barata. Não é caixa do
    ledger; é a medida de quanto a condição depende de aceitar pouco."""
    cond = condicao_adocao(q_x_p, rota, taxa_tomador, rendimento_sniv,
                           utilizacao)
    if not cond.get("viavel") and "deposito_sniv_min_pct_q" not in cond:
        return cond
    d = cond["deposito_sniv_min_pct_q"] / 100
    return {
        "deposito_sniv_pct_q": cond["deposito_sniv_min_pct_q"],
        "rendimento_perdoado_detentor_pct_q_ano":
            round(d * max(0.0, REGUA_ESTAVEL - rendimento_sniv), 4),
        "leitura": "vs régua estável herdada de 3,8%/ano (não remedida); "
                   "se o detentor exigir a régua, este é o subsídio que "
                   "some e o share exigido explode (ver condição)",
        "rendimento_perdoado_lsp_rota_barata_pct_q_ano":
            round(FLOAT_NIVG_PCT_Q / 100 * (REGUA_ESTAVEL - REGUA_LENDING), 4),
    }


def main():
    res = {
        "data": "2026-12-17",
        "fatias": "09 adoção + 10 quem paga (consolidação v1)",
        "taxas_herdadas_nao_remedidas": {
            "tomador_pct_ano": TAXA_TOMADOR,
            "sniv_mercado_cheio_pct_ano": TAXA_SNV_CHEIO,
            "regua_estavel_pct_ano": REGUA_ESTAVEL,
            "regua_lending_btc_pct_ano": REGUA_LENDING,
            "origem": "2026-12-13, rotuladas em params_v1.py; cenários "
                      "declarados, não evidência nem demanda medida"},
        "demanda": "hipótese declarada — nenhuma moeda inventada tem "
                   "compradores hoje; isto é condição, não previsão",
    }

    # --- 10: ledger completo nas duas rotas, escala mínima e acima ---
    res["ledger"] = {}
    for rota in CANAL:
        res["ledger"][rota] = {
            f"Q={q}xP_ancora_rara_2tx":
                ledger_completo(q, rota, TAXA_TOMADOR, TAXA_SNV_CHEIO, 2)
            for q in (38, 91, 100, 1000)}
        res["ledger"][rota]["Q=38xP_ancora_mensal_12tx"] = ledger_completo(
            38, rota, TAXA_TOMADOR, TAXA_SNV_CHEIO, 12)
        res["ledger"][rota]["piso_permanente_pct_q_ano"] = round(
            piso_permanente_pct_q(rota), 4)
        res["ledger"][rota]["q_minimo_spread_cobre_xP"] = {
            "sem_ancora": round(q_minimo_spread_cobre_xp(rota, 0), 1),
            "ancora_mensal_12tx": round(q_minimo_spread_cobre_xp(rota, 12), 1),
            "escala_minima_vigente_xP": max(
                ESCALA_MIN_XP, round(q_minimo_spread_cobre_xp(rota, 0), 1)),
            "nota": "38xP é o piso de demurrage (delta<=0,1%/horizonte) "
                    "da SPEC; âncora mensal empurra a escala muito além"}
    # Âncora rara máxima dentro do resíduo, rota barata a Q=38xP:
    residuo38 = res["ledger"]["rota_barata_lending"]["Q=38xP_ancora_rara_2tx"][
        "residuo_pct_q_ano"] + ancora_pct_q(38, 2)
    res["ancora"] = {
        "custo_1tx_pct_q_a_38xP": round(ancora_pct_q(38, 1), 4),
        "custo_mensal_12tx_pct_q_a_38xP": round(ancora_pct_q(38, 12), 4),
        "residuo_spread_sem_ancora_pct_q_a_38xP_rota_barata":
            round(residuo38, 4),
        "tx_por_ano_que_cabem_no_residuo_a_38xP":
            round(residuo38 / ancora_pct_q(38, 1), 2),
        "leitura": "a SPEC deixa a âncora fora do total; consolidado, "
                   "âncora mensal a Q=38xP não cabe no resíduo — ou "
                   "âncora rara (poucas tx/ano), ou escala maior, ou "
                   "demurrage explícito do detentor acima do teto"}

    # --- 09: condição simultânea por cenário de rendimento aceito ---
    cenarios = {
        "mercado_cheio_sniv_3.28": TAXA_SNV_CHEIO,
        "detentor_zero_sniv_0": 0.0,
        "sniv_regua_lending_0.31": REGUA_LENDING,
        "sniv_regua_estavel_3.8": REGUA_ESTAVEL,
    }
    res["condicao_simultanea"] = {}
    for nome, ys in cenarios.items():
        res["condicao_simultanea"][nome] = {
            f"{rota}_Q={q}xP": condicao_adocao(q, rota, TAXA_TOMADOR, ys)
            for rota in CANAL for q in (38, 100, 1000)}
    # Rendimento máximo aceitável se o share emprestado bater no teto da
    # partição (depósito 97% de Q + float 3%, utilização do cenário):
    l_teto = UTILIZACAO_CENARIO * (1 - FLOAT_NIVG_PCT_Q / 100)
    res["rendimento_maximo_no_teto_da_particao"] = {
        f"{rota}_Q={q}xP": round(
            TAXA_TOMADOR - custo_base_pct_q(q, rota)["total_sem_ancora"]
            / l_teto, 3)
        for rota in CANAL for q in (38, 100, 1000)}
    res["rendimento_maximo_no_teto_da_particao"]["leitura"] = (
        f"share emprestado no teto de {100 * l_teto:.1f}% de Q "
        f"(utilização {UTILIZACAO_CENARIO:.0%} declarada); acima deste "
        "rendimento o sNIV exigido não cabe na partição de Q")
    # Taxa mínima do tomador se o sNIV exigir a régua estável e o share
    # ficar no teto da partição:
    res["taxa_tomador_minima_se_sniv_regua_estavel"] = {
        f"{rota}_Q={q}xP": round(
            REGUA_ESTAVEL + custo_base_pct_q(q, rota)["total_sem_ancora"]
            / l_teto, 3)
        for rota in CANAL for q in (38, 100, 1000)}

    # --- Subsídio implícito (quem paga escondido) ---
    res["subsidio_implicito_Q38"] = {
        nome: subsidio_implicito(38, "rota_barata_lending", TAXA_TOMADOR, ys)
        for nome, ys in cenarios.items()}

    # --- Sensibilidade às taxas herdadas (cenário, não remedição) ---
    res["sensibilidade_taxas_herdadas"] = {
        "nota": "variação aritmética declarada sobre taxas de 13/12 não "
                "remedidas; mostra fragilidade da condição, não mede "
                "mercado",
        "share_emprestado_min_pct_q_Q38_rota_barata": {
            f"tomador_{rb}_sniv_{ys}": condicao_adocao(
                38, "rota_barata_lending", rb, ys).get(
                    "share_emprestado_min_pct_q")
            for rb in (2.0, 3.0, TAXA_TOMADOR, 6.0)
            for ys in (0.0, TAXA_SNV_CHEIO, REGUA_ESTAVEL)},
        "utilizacao_share_deposito_pct_q_mercado_cheio_Q38": {
            f"u_{u}": condicao_adocao(
                38, "rota_barata_lending", TAXA_TOMADOR, TAXA_SNV_CHEIO,
                utilizacao=u)["deposito_sniv_min_pct_q"]
            for u in (0.25, 0.50, 0.75, 1.0)},
        "canal_se_regua_do_lsp_dobrar": {
            "canal_pct_q": round(2 * CANAL["regua_estavel"], 4),
            "piso_pct_q": round(KC_ORCAMENTO + 2 * CANAL["regua_estavel"], 4),
            "spread_cobre_piso": SPREAD_ALVO
            >= KC_ORCAMENTO + 2 * CANAL["regua_estavel"]},
    }

    # --- Conferências cruzadas com a SPEC/share (não circular: os
    # números da SPEC vêm de params_v1.py, os daqui da fórmula) ---
    c38 = custo_base_pct_q(38, "rota_barata_lending")["total_sem_ancora"]
    assert abs(c38 - get("ledger_total_q38_rota_barata")) < 0.001, c38
    assert abs(piso_permanente_pct_q("rota_barata_lending")
               - get("ledger_piso_rota_barata")) < 0.001
    assert abs(piso_permanente_pct_q("regua_estavel") - 0.322) < 0.001
    mc = res["condicao_simultanea"]["mercado_cheio_sniv_3.28"][
        "rota_barata_lending_Q=38xP"]
    assert abs(mc["share_emprestado_p_spread_alvo_pct_q"] - 30.8) < 0.1
    est = res["condicao_simultanea"]["sniv_regua_estavel_3.8"][
        "regua_estavel_Q=38xP"]
    assert not est["viavel"]  # régua estável + rota estável: não cabe
    # Bootstrap abaixo da escala: demurrage necessário a Q=P sem spread.
    res["bootstrap_abaixo_da_escala"] = {
        "demurrage_necessario_pct_q_a_Q_igual_P_rota_barata": round(
            custo_base_pct_q(1, "rota_barata_lending")["total_sem_ancora"], 3),
        "teto_delta_pct": DELTA_MAX_PCT,
        "leitura": "abaixo de Q=38xP o custo fixo não dilui; pagador do "
                   "bootstrap é limite declarado da v1, não linha oculta"}

    led38 = res["ledger"]["rota_barata_lending"]["Q=38xP_ancora_rara_2tx"]
    led38m = res["ledger"]["rota_barata_lending"]["Q=38xP_ancora_mensal_12tx"]
    res["veredito"] = (
        "FECHA 09 e 10 como condição + limite declarado (critério da "
        "régua), não como prova de adoção. "
        f"10 Quem paga: ledger completo com pagador nomeado por linha e "
        f"conservação por assert; a Q=38xP na rota barata o custo sem "
        f"âncora é {c38:.3f}% de Q/ano contra spread retido de "
        f"{SPREAD_ALVO}% (resíduo "
        f"{res['ancora']['residuo_spread_sem_ancora_pct_q_a_38xP_rota_barata']:+.3f}%), "
        f"piso permanente {piso_permanente_pct_q('rota_barata_lending'):.3f}% "
        f"(barata) / {piso_permanente_pct_q('regua_estavel'):.3f}% "
        f"(régua estável, escala mínima "
        f"{res['ledger']['regua_estavel']['q_minimo_spread_cobre_xP']['sem_ancora']}xP). "
        f"Achado da consolidação: a âncora, fora do total da SPEC, custa "
        f"{res['ancora']['custo_mensal_12tx_pct_q_a_38xP']:.3f}% de Q/ano "
        f"se mensal a Q=38xP — não cabe no resíduo (cabem "
        f"{res['ancora']['tx_por_ano_que_cabem_no_residuo_a_38xP']} tx/ano); "
        f"âncora mensal pede Q>="
        f"{res['ledger']['rota_barata_lending']['q_minimo_spread_cobre_xP']['ancora_mensal_12tx']}xP "
        f"na rota barata ou demurrage do detentor de "
        f"{led38m['demurrage_detentor_pct_q_ano']:.3f}% de Q/ano, acima do "
        f"teto de {DELTA_MAX_PCT}%. Âncora rara dentro do resíduo fecha; "
        f"mensal a 38xP, não. "
        f"09 Adoção: condição simultânea quantificada — a Q=38xP, "
        f"mercado-cheio (tomador {TAXA_TOMADOR}%, sNIV aceita "
        f"{TAXA_SNV_CHEIO}%, utilização {UTILIZACAO_CENARIO:.0%} declarada): "
        f"share emprestado >= {mc['share_emprestado_min_pct_q']}% de Q "
        f"para o custo ({mc['share_emprestado_p_spread_alvo_pct_q']}% para "
        f"o spread-alvo), depósito sNIV >= "
        f"{mc['deposito_sniv_min_pct_q']}% de Q, float NIV-g de "
        f"{FLOAT_NIVG_PCT_Q:g}% de Q do LSP, partição "
        f"{mc['particao_deposito_mais_float_pct_q']}% de Q. Se o sNIV "
        f"exigir a régua estável de {REGUA_ESTAVEL}% com canal também na "
        f"régua estável, a partição estoura "
        f"({est['particao_deposito_mais_float_pct_q']}% de Q): impossível "
        f"nesta utilização em escala nenhuma próxima. Quem financia é a "
        f"demanda pela própria estabilidade: tomador pagando spread e "
        f"detentor aceitando rendimento abaixo da régua (subsídio "
        f"implícito quantificado), não a VOL nem rendimento de colateral. "
        f"Limites que seguem abertos, exatos: (1) taxas herdadas de "
        f"13/12 não remedidas — sensibilidade mostra a condição "
        f"virando com elas; (2) demanda e utilização reais não medidas "
        f"(pós-v1.0 por desenho); (3) desconto de cauda do alfa_demand "
        f"não incorporado ao rendimento aceito; (4) âncora mensal exige "
        f"escala ou demurrage acima do teto, como acima.")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))

    print("BitChem/NIV — fatias 09 (adoção) + 10 (quem paga), v1")
    print("Demanda é hipótese declarada; taxas herdadas de 13/12, "
          "não remedidas.")
    print(f"\nLedger Q=38xP, rota barata, âncora rara (2 tx/ano), "
          f"% de Q/ano:")
    for x in led38["linhas"]:
        print(f"  {x['linha']:58s} {x['pct_q_ano']:+.4f}  "
              f"paga: {x['pagador']}")
    print(f"  fonte tomador bruta {led38['fonte_tomador_bruta_pct_q_ano']:.4f} "
          f"| piso permanente {led38['piso_permanente_pct_q_ano']:.4f} "
          f"| conservação OK (assert)")
    print(f"\nCondição simultânea Q=38xP mercado-cheio: emprestado "
          f">={mc['share_emprestado_min_pct_q']}% de Q, depósito sNIV "
          f">={mc['deposito_sniv_min_pct_q']}%, float NIV-g "
          f"{FLOAT_NIVG_PCT_Q:g}%, partição "
          f"{mc['particao_deposito_mais_float_pct_q']}% de Q.")
    print(f"Âncora: mensal a 38xP custa "
          f"{res['ancora']['custo_mensal_12tx_pct_q_a_38xP']:.4f}% de Q/ano; "
          f"no resíduo cabem "
          f"{res['ancora']['tx_por_ano_que_cabem_no_residuo_a_38xP']} tx/ano.")
    print(f"\nVeredito: {res['veredito']}")
    print(f"\nJSON: {OUT}")


if __name__ == "__main__":
    main()
