"""BitChem — sintese Tabela Bitiodica v1.1 (2026-12-17 03:13 -03).

Marco nomeado na rodada 02:43: consolidar num ledger so as quatro
correcoes desde a v1 (00:43):
 (1) Kc de quantidade flutuante (01:13): orcamento fixo em % de Q,
     cobertura cai no estresse — nao o custo que explode;
 (2) canal NIV-g bootstrapado cunhando contra BTC proprio do LSP
     (01:43), nao semeadura do protocolo;
 (3) hub nao-custodial, janela off-chain de 1h, roubavel = em-transito
     0,42% de Q, t=2 stakes (02:13);
 (4) semeadura, se existir, e emprestimo precificado — escrow sem
     saque nao existe sem covenant (02:43); ancora on-chain tem
     escala minima em sats: frequencia x taxa vira % de Q/ano.

Reguas herdadas, nada de preco inventado: S'=5,59, P=56,32,
Qref=2142=38xP, spread retido cenario 0,366% de Q/ano, Kc 30d taxa
justa calma 8,9%/ano sobre 2,33% de Q = 0,208% de Q/ano, canal
generico v1 0,011% de Q/ano, genesis 1 NIV=2000 sats.
Cenarios declarados (taxa on-chain, sigma), nao evidencia.
Marco zero: forward; fiat so termometro.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from params_v1 import get  # noqa: E402  (parametros congelados v1)

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "tabela_v1_1_2026-12-17.json")

P_POOL, Q_REF, S_DED = 56.32, 2142.0, 5.59
OP_FIXO_UN_ANO = 2.142            # custo operadores, un/horizonte~ano
SPREAD = 0.366                    # % de Q/ano, cenario sNIV emergente
KC_CALMO = 0.208                  # % de Q/ano, Kc30d taxa justa calma
KC_TAMPAO = get("kc_tampao_90d_sigma100")  # 0,378 % de Q (params_v1)
CANAL_V1 = 0.011                  # % de Q/ano, generico da v1
LSP_LENDING, LSP_ESTAVEL = 0.0093, 0.114   # % de Q/ano, L=3% de Q (01:43)
HUB_CARRY_UN_ANO = 2 * S_DED * 0.01     # t=2 stakes, carrego base 1%
SATS_POR_UN = 2000
BTC_HOJE, BTC_ANT = 45130.12, 45155.96  # exchange de referência BTC/USDT via feed de mercado


def ledger(q_x_p, canal_pct_q):
    """Custo total % de Q/ano: fixos (operador+hub) diluem, resto nao."""
    q = q_x_p * P_POOL
    fixo = 100 * (OP_FIXO_UN_ANO + HUB_CARRY_UN_ANO) / q
    total = fixo + KC_CALMO + canal_pct_q
    return {"fixo_operador_hub_pct_q": round(fixo, 4),
            "kc_pct_q": KC_CALMO, "canal_pct_q": canal_pct_q,
            "total_pct_q_ano": round(total, 4),
            "residuo_spread_pct_q": round(SPREAD - total, 4),
            "spread_cobre": SPREAD >= total}


def ancora(q_x_p, sat_vb, tx_por_ano):
    """Ancora on-chain em % de Q/ano (tx ~150 vB, cenario declarado)."""
    q_sats = q_x_p * P_POOL * SATS_POR_UN
    return round(100 * sat_vb * 150 * tx_por_ano / q_sats, 5)


def main():
    res = {"btc_real": BTC_HOJE, "btc_anterior": BTC_ANT,
           "retorno_rodada_pct": round(100 * (BTC_HOJE / BTC_ANT - 1), 3)}

    # Ledger v1.1 calmo: canal decomposto substitui o generico da v1.
    # Rota limpa = LSP capital proprio; regua do capital decide o sinal.
    res["ledger_calmo"] = {}
    for nome, canal in (("lsp_regua_lending_btc", LSP_LENDING),
                        ("lsp_regua_estavel", LSP_ESTAVEL),
                        ("v1_canal_generico_ref", CANAL_V1)):
        res["ledger_calmo"][nome] = {f"Q={q}xP": ledger(q, canal)
                                     for q in (10, 26, 38, 100, 1000)}
        # piso Q->infinito e Q minimo p/ spread cobrir (fixo dilui)
        piso = KC_CALMO + canal
        res["ledger_calmo"][nome]["piso_pct_q_ano"] = round(piso, 4)
        folga = SPREAD - piso
        res["ledger_calmo"][nome]["q_minimo_spread_cobre_xP"] = (
            round(100 * (OP_FIXO_UN_ANO + HUB_CARRY_UN_ANO)
                  / folga / P_POOL, 1) if folga > 0 else None)

    # Kc quantidade flutuante (01:13): orcamento fixo = custo calmo;
    # cobertura encolhe no estresse. Alternativa quantidade fixa:
    # custo explode (kc_rolagem_estresse). Tampao p/ 90d sigma=100.
    res["kc_quantidade_flutuante"] = {
        "orcamento_fixo_pct_q_ano": KC_CALMO,
        "cobertura_pct_q": {"sigma_49": 2.34, "sigma_65": 0.80,
                            "sigma_80": 0.42, "sigma_100": 0.23},
        "custo_se_quantidade_fixa_pct_q_ano": {
            "sigma_49": 0.208, "sigma_65": 0.606, "sigma_80": 1.152,
            "sigma_100": 2.106},
        "tampao_90d_sigma100_pct_q": KC_TAMPAO}
    # Anos calmos p/ encher o tampao com o residuo a Q=38xP, por rota:
    for nome in ("lsp_regua_lending_btc", "lsp_regua_estavel"):
        residuo = res["ledger_calmo"][nome]["Q=38xP"]["residuo_spread_pct_q"]
        res["kc_quantidade_flutuante"][f"anos_calmos_tampao_{nome}"] = (
            round(KC_TAMPAO / residuo, 2) if residuo > 0 else None)

    # Ancora on-chain: quantas tx/ano cabem num orcamento de ancora,
    # e escala p/ ancora diaria/semanal/mensal custar <=0,01% de Q/ano.
    res["ancora_onchain"] = {}
    for q in (38, 100, 1000, 10000):
        q_sats = q * P_POOL * SATS_POR_UN
        res["ancora_onchain"][f"Q={q}xP"] = {
            "q_sats": int(q_sats),
            "tx_ano_orcamento_0_01pct_5satvB":
                round(0.0001 * q_sats / (5 * 150), 2),
            "custo_1tx_mes_5satvB_pct_q_ano": ancora(q, 5, 12),
            "custo_1tx_semana_5satvB_pct_q_ano": ancora(q, 5, 52),
            "custo_1tx_dia_5satvB_pct_q_ano": ancora(q, 5, 365)}
    for rotulo, tx in (("diaria", 365), ("semanal", 52), ("mensal", 12)):
        # Q (un) tal que ancora = 0,01% de Q/ano a 5 sat/vB
        q_un = 5 * 150 * tx / SATS_POR_UN / 0.0001
        res["ancora_onchain"][f"escala_ancora_{rotulo}_0_01pct"] = {
            "Q_un": round(q_un), "Q_x_P": round(q_un / P_POOL)}

    # Semeadura como emprestimo precificado (nao escrow): L=3% de Q
    # roubavel inteiro; juro recebido nao paga o risco sem stake t>=12.
    res["semeadura_emprestimo"] = {
        "L_pct_q": 3.0, "t_stakes_cobrir": 12,
        "juro_ano_pct_q_regua_estavel": LSP_ESTAVEL,
        "anos_de_juro_p_1_roubo": round(3.0 / LSP_ESTAVEL, 1)}

    res["elementos_v1_1"] = {
        "nucleo_pagador_interno": [
            "BTC (vacuo/lastro)", "Nv/NIV (senior)",
            "VOL (junior, detentor perde primeiro)",
            "sNIV (tomador paga spread)",
            "bNIV (detentor trava capital)",
            "NIV-g (LSP capital proprio cunhando contra BTC; "
            "hub nao-custodial janela 1h)",
            "Kc quantidade flutuante (orcamento fixo, cobertura "
            "encolhe no estresse)"],
        "termometro_nao_capital": ["preco publico do Kc", "premium NIV",
                                   "cobertura Kc vigente"],
        "custo_nao_elemento": ["operadores opcao (a) M=21 k=7",
                               "hub t=2 stakes (fixo, dilui com Q)",
                               "ancora on-chain rara (orcamento proprio)"],
        "fora_do_nucleo": ["INV beta negativo (venue externa)",
                           "escrow sem saque (inexistente sem covenant)",
                           "semeadura custodial (so emprestimo precificado)"]}

    # Conservacao: ledger soma e residuo fecha por construcao.
    for nome, cen in res["ledger_calmo"].items():
        c = cen["Q=38xP"]
        assert abs(c["fixo_operador_hub_pct_q"] + c["kc_pct_q"]
                   + c["canal_pct_q"] - c["total_pct_q_ano"]) < 2e-4, nome
        assert abs(SPREAD - c["total_pct_q_ano"]
                   - c["residuo_spread_pct_q"]) < 2e-4, nome

    res["veredito"] = (
        "PASSOU COM RESSALVA como sintese: v1.1 fecha o ledger calmo "
        "a Q=38xP so na regua barata do capital do LSP (protocolo de lending de referência BTC: "
        "total 0,323% de Q/ano, residuo +0,043%); na regua estavel "
        "(canal 0,114%) o total a 38xP e 0,427% e o spread so cobre "
        "a partir de Q~91xP (piso 0,322%) — quem financia o canal "
        "decide a escala minima, nao so o sinal, "
        "como na v1. Kc flutuante troca explosao de custo por "
        "cobertura que encolhe (2,34%->0,23% de Q a sigma=100): "
        "estabilidade declarada menor no estresse, nao divida oculta. "
        "Ancora on-chain frequente e luxo de escala: a Q=38xP o "
        "orcamento de 0,01% de Q/ano compra <1 tx/ano a 5 sat/vB; "
        "ancora mensal nesse orcamento pede Q~799xP, semanal ~3462xP, diaria ~24303xP. "
        "Abaixo disso, liquidacao off-chain com ancora rara e regra, "
        "nao otimizacao. Ressalvas v1 seguem: piso permanente, demanda "
        "do tomador/detentor nao medida, rolagem Kc no estresse.")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
