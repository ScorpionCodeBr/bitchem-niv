"""BitChem — primitiva de escrow sem covenant para a semeadura do NIV-g
(2026-12-17 02:43 -03).

Pergunta (ressalva nomeada na rodada 02:13): o hub nao-custodial passou
supondo semeadura do protocolo em "escrow sem saque do hub, saque so
contra prova de liquidacao ou de volta ao protocolo", com q~1 porque a
saida indevida seria observavel na cadeia. A primitiva BTC de hoje (sem
covenant ativado: nada de CTV/APO em mainnet) sustenta isso?

Quatro rotas reais de script, sem inventar preco — so contagem,
conservacao e cenarios declarados:
 (A) multisig t-de-21 dos operadores: prevencao = custo de conluio.
 (B) canal Lightning semeado: push = saldo do LSP; fechar e ficar com
     ele e legitimo no protocolo do canal (justice pune estado velho,
     nao saque do saldo proprio). Semeadura vira emprestimo sem garantia
     on-chain.
 (C) escada de denominacoes pre-assinada: UTXOs em denominacoes binarias,
     cada um com tx pre-assinada (SIGHASH_ALL compromete saidas) para
     liquidacao e refund com timelock. Covenant por pre-assinatura so
     enumera estados: granularidade g custa log2(L/g) UTXOs e 2 tx/UTXO;
     pagamento continuo vira troco que precisa de nova pre-assinatura —
     ou seja, co-assinante do protocolo online a cada rebalanceamento.
 (D) co-assinante do protocolo 2-de-2 (hub+protocolo): hub sozinho nao
     rouba, mas protocolo vira SPOF de liveness e sua chave comprometida
     = roubo inteiro; q~1 vira deteccao pos-fato, nao prevencao.

Reguas herdadas: S'=5,59, P=56,32, Q=2142=38xP, L=3% de Q=64,26,
float 10% de Q spin 1 (214,2 un/dia), genesis 1 NIV=2000 sats,
desconto de fila estresse 0,10% (23:43), piso Tabela v1 0,22% de Q/ano.
Taxa on-chain: cenarios declarados 1/5/20 sat/vB, tx ~150 vB — cenario,
nao preco inventado do ativo. Marco zero: cenarios, nao evidencia.
"""
import json
import math
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "escrow_primitiva_2026-12-17.json")

S_DED, P_POOL, Q_REF = 5.59, 56.32, 2142.0
L_FRAC = 0.03
L = L_FRAC * Q_REF                      # 64,26 unidades semeadas
FLOAT_DIA = 0.10 * Q_REF                # 214,2 un/dia, spin 1
SATS_POR_UN = 2000                      # genese NIV
BTC_HOJE, BTC_ANT = 45155.96, 44993.71  # exchange de referência BTC/USDT via feed de mercado


def escada(granularidade_frac_q):
    """Denominacoes binarias de g ate L: UTXOs, erro maximo, tx pre-assinadas."""
    g = granularidade_frac_q * Q_REF
    n = math.ceil(math.log2(L / g)) + 1
    return {"g_un": round(g, 4), "utxos": n, "tx_preassinadas": 2 * n,
            "erro_max_un": round(g / 2, 4),
            "erro_max_pct_q": round(100 * g / 2 / Q_REF, 5)}


def custo_onchain(sat_vb, tx_por_dia):
    """Taxa de liquidacao/rebalanceamento on-chain em % de Q/ano."""
    sats_ano = sat_vb * 150 * tx_por_dia * 365
    un_ano = sats_ano / SATS_POR_UN
    return round(100 * un_ano / Q_REF, 5)


def main():
    res = {"btc_real": BTC_HOJE, "btc_anterior": BTC_ANT,
           "retorno_rodada_pct": round(100 * (BTC_HOJE / BTC_ANT - 1), 3),
           "L_un": round(L, 2)}

    # (A) multisig: t para cobrir L inteiro e por tranche de 1 stake
    res["A_multisig"] = {
        "t_L_inteiro": math.ceil(L / S_DED),
        "tranches_de_1_stake": math.ceil(L / S_DED),
        "nota": "prevencao=conluio t; q~1 so detecta/corta depois"}

    # (B) canal semeado: roubavel = push inteiro, sem stake que cubra
    res["B_canal_semeado"] = {
        "roubavel_un": round(L, 2), "roubavel_pct_q": 3.0,
        "t_stakes_para_cobrir": math.ceil(L / S_DED),
        "nota": "push e saldo legitimo do LSP; justice nao pune saque"}

    # (C) escada de denominacoes: granularidade x UTXOs x rebalanceamento.
    # Troco abaixo de g nao liquida da semeadura: volta a fila (desconto
    # estresse 0,10% sobre o float que espera) ou exige co-assinatura nova.
    res["C_escada"] = {f"g={g*100:g}%Q": escada(g)
                       for g in (0.001, 0.0001, 0.00001)}
    # Rebalanceamentos/dia se cada tranche media (L/n) gira com o float:
    # volume diario / tranche media = esgotamentos por dia (ordem de grandeza)
    for rotulo, e in res["C_escada"].items():
        tranche_media = L / e["utxos"]
        e["rebalanceamentos_dia"] = round(FLOAT_DIA / tranche_media, 1)

    # Custo on-chain: liquidar janela horaria on-chain vs so rebalancear
    res["custo_onchain_pct_q_ano"] = {
        f"{s}sat_vB": {"janela_1h_24tx_dia": custo_onchain(s, 24),
                       "rebalanceamento_1tx_dia": custo_onchain(s, 1),
                       "rebalanceamento_10tx_dia": custo_onchain(s, 10)}
        for s in (1, 5, 20)}

    # (D) co-assinante: indisponibilidade d -> float espera na fila;
    # custo = desconto estresse sobre o volume atrasado (cenario declarado)
    res["D_coassinante"] = {}
    for d in (0.001, 0.01, 0.05):
        atrasado_ano = FLOAT_DIA * 365 * d          # un/ano atrasadas
        custo = atrasado_ano * 0.001                # desconto 0,10%
        res["D_coassinante"][f"downtime={d:.1%}"] = {
            "custo_fila_pct_q_ano": round(100 * custo / Q_REF, 5)}
    res["D_coassinante"]["chave_comprometida_roubavel_pct_q"] = 3.0

    # Escala em que 1 tx/dia a 5 sat/vB custa 0,01% de Q/ano:
    un_ano_5 = 5 * 150 * 365 / SATS_POR_UN
    res["escala_1tx_dia_5satvB_0_01pct"] = {
        "Q_un": round(un_ano_5 / 0.0001), "Q_x_P": round(un_ano_5 / 0.0001 / P_POOL)}
    # Conservacao: nenhuma rota cria pagador; o custo migra entre
    # stake travado (A), risco de credito (B), taxas+online (C/D).
    res["veredito"] = (
        "REPROVOU escrow sem saque so com script de hoje: sem covenant, "
        "restricao de destino so existe enumerada (pre-assinatura) ou "
        "assinada na hora (co-assinante/multisig). PASSOU COM RESSALVA "
        "escada pre-assinada grossa (g=0,1% de Q, ~6 UTXOs) + refund "
        "timelock para semeadura pequena e lenta, com co-assinante do "
        "protocolo apenas no rebalanceamento — mas a escala de "
        "referencia (Q=38xP=4,28M sats) taxa on-chain domina: 1 tx/dia "
        "a 5 sat/vB = 6,39% de Q/ano, e so cai a 0,01% com Q~24300xP; "
        "e reintroduz chave do "
        "protocolo como ativo roubavel e SPOF declarado; a rota limpa "
        "segue LSP com capital proprio (02:13), semeadura so como "
        "emprestimo precificado, nunca como escrow magico.")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
