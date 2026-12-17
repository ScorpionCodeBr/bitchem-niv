"""BitChem — custodia e operacao do hub de netting do NIV-g (2026-12-17 02:13 -03).

Pergunta (buraco nomeado na rodada 01:43): o bootstrap de canal fecha em
dinheiro, mas quem opera o hub, com que stake, e o que acontece se ele
roubar/fugir com o inventario semeado (L=2-5% de Q)?

Distincao que organiza tudo: inventario do hub tem tres donos possiveis e
so dois sao roubaveis —
 (i)   capital proprio do LSP: roubar de si mesmo nao e roubo; o risco
       para terceiros e so o pagamento em transito (janela de liquidacao);
 (ii)  inventario semeado pelo protocolo (rodada 01:43, rota C): roubavel
       por inteiro se o hub tiver chave de saque;
 (iii) recebivel do comerciante (inbound): roubavel na janela ate o saque.
E a prova difere da camada de alarme: controle comum de identidades exige
prova externa (q_ext=0,1 cenario); inventario saindo de um escrow sem
liquidacao correspondente e observavel na cadeia — prova autoautenticavel,
q~1 para ESTE ato (se as regras do escrow forem verificaveis por terceiros;
cenario declarado, nao fato medido).

Reguas herdadas, nao inventadas aqui: S'=5,59 (stake do operador com
franquia, 16/12 00:13), pool de corte P=56,32=11*5,12, Q de referencia
2142=38xP (tabela v1, 17/12 00:43), L=3% de Q, float 10% de Q girando
spin>=1/dia (16/12 23:43), carrego r=1%/horizonte base e reguas reais
protocolo de lending de referência BTC 0,31%/ano / estavel 3,8%/ano (01:43), CR do NIV-g 1,50.
Marco zero: cenarios declarados, nao evidencia.
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "nivg_hub_custodia_2026-12-17.json")

S_DED = 5.59            # stake por operador (com franquia)
P_POOL = 56.32          # pool de corte k=11
Q_REF = 2142.0          # 38 x P, escala minima da Tabela v1
L = 0.03                # inventario de canal, fracao de Q
FLOAT_Q, SPIN = 0.10, 1
R_CARRY, R_LENDING, R_ESTAVEL = 0.01, 0.0031, 0.038
CR = 1.50
BTC_HOJE, BTC_ANT = 44993.71, 45152.66   # exchange de referência BTC/USDT via feed de mercado


def t_minimo(roubavel, q=1.0, s=S_DED):
    """Operadores em conluio cujos stakes cortaveis cobrem o roubo: t*q*S>=R."""
    import math
    return math.ceil(roubavel / (q * s))


def q_maximo(t, l=L, q=1.0, s=S_DED):
    """Maior Q em que t stakes fixos ainda cobrem inventario l*Q."""
    return t * q * s / l


def em_transito(q_stock, janela_horas, spin=SPIN):
    """Volume em transito numa janela de liquidacao: float*spin*Q por dia."""
    return FLOAT_Q * spin * q_stock * janela_horas / 24.0


def main():
    res = {"btc_real": BTC_HOJE, "btc_anterior": BTC_ANT,
           "reguas": {"s_ded": S_DED, "pool_p": P_POOL, "q_ref": Q_REF,
                      "l": L, "float_q": FLOAT_Q}}

    # 1) Hub custodial unico com inventario semeado: roubo vs stake
    roubavel = L * Q_REF
    res["hub_custodial_unico"] = {
        "inventario_unidades": round(roubavel, 2),
        "inventario_x_pool_p": round(roubavel / P_POOL, 3),
        "inventario_x_stake_individual": round(roubavel / S_DED, 2),
        "t_minimo_q1": t_minimo(roubavel, q=1.0),
        "t_minimo_q0.1": t_minimo(roubavel, q=0.1),
        "q_maximo_xP_por_t": {str(t): round(q_maximo(t) / P_POOL, 1)
                              for t in (2, 3, 7, 11, 14, 21)},
    }

    # 2) Stake que escala com Q: carrego vira custo proporcional a Q
    #    stake total = L*Q (q=1); custo = L*r fracao de Q/ano, por regua.
    res["stake_escalando"] = {
        nome: {"custo_pct_q_ano": round(100 * L * r, 4)}
        for nome, r in (("lending_btc", R_LENDING), ("carry_base_1pct", R_CARRY),
                        ("estavel", R_ESTAVEL))}
    # stake em BTC contra inventario estavel: queda do BTC corroi a cobertura
    res["stake_escalando"]["cobertura_apos_queda_btc"] = {
        f"queda_{int(d*100)}pct": round(1 - d, 3) for d in (0.20, 1 - 1 / CR)}
    res["stake_escalando"]["sobrecolateral_p_stake_btc"] = CR

    # 3) Fragmentar em H hubs: cada um guarda L*Q/H; stake total p/ cobrir
    #    todos nao cai (soma = L*Q), mas o roubo maximo por evento cai 1/H
    #    e o netting perde: fluxo dividido em H, liquido bruto ~sqrt(H)
    #    maior p/ mesmo volume (cenario iid declarado, spin 16/12 23:43).
    res["fragmentacao"] = {}
    for h in (1, 3, 7, 14):
        res["fragmentacao"][f"H{h}"] = {
            "roubo_max_pct_q": round(100 * L / h, 3),
            "t_minimo_por_hub_q1": t_minimo(roubavel / h, q=1.0),
            "penalidade_netting_sqrt_h": round(h ** 0.5, 2),
            "stake_total_unidades": round(roubavel, 2)}  # conservacao

    # 4) Rota nao-custodial: LSP com capital proprio + liquidacao em janela;
    #    roubavel = so o em-transito da janela, nao o estoque L*Q.
    res["nao_custodial"] = {}
    for janela in (24, 1, 1 / 60):
        tr = em_transito(Q_REF, janela)
        res["nao_custodial"][f"janela_{janela}h"] = {
            "em_transito_unidades": round(tr, 3),
            "em_transito_pct_q": round(100 * tr / Q_REF, 4),
            "t_minimo_q1": t_minimo(tr, q=1.0),
            "coberto_por_1_stake": tr <= S_DED}
    # janela maxima que 1 stake cobre a Q_REF e como ela encolhe com Q
    res["nao_custodial"]["janela_max_1_stake_horas_q_ref"] = round(
        24 * S_DED / (FLOAT_Q * SPIN * Q_REF), 3)
    res["nao_custodial"]["janela_max_1_stake_horas_q_10x"] = round(
        24 * S_DED / (FLOAT_Q * SPIN * Q_REF * 10), 3)

    # 5) Quem paga o carrego do stake do hub, no ledger da v1 (piso 0,22%
    #    de Q/ano; canal ja custeado a 0,011%): custodial escalando soma
    #    L*r; nao-custodial com t=2 stakes fixos soma 2*r*S'/Q -> some c/ Q.
    res["ledger"] = {
        "piso_v1_pct_q_ano": 0.22,
        "canal_ja_no_ledger_pct_q_ano": 0.011,
        "custodial_escalando_lending_pct_q_ano": round(100 * L * R_LENDING, 4),
        "custodial_escalando_estavel_pct_q_ano": round(100 * L * R_ESTAVEL, 4),
        "nao_custodial_t2_carry_base_pct_q_ano_q_ref": round(
            100 * 2 * R_CARRY * S_DED / Q_REF, 4),
        "nao_custodial_t2_carry_base_pct_q_ano_q_10x": round(
            100 * 2 * R_CARRY * S_DED / (Q_REF * 10), 5)}

    # checagens: conservacao e identidades
    assert abs(roubavel - 64.26) < 0.01
    assert res["hub_custodial_unico"]["t_minimo_q1"] == 12
    assert abs(q_maximo(11) / P_POOL - 36.4) < 0.1   # t=11 mal cobre Q=38P
    assert abs(em_transito(Q_REF, 24) - FLOAT_Q * Q_REF) < 1e-9
    # identidade: colateralizar o roubo por inteiro = travar outro L
    assert abs(L * R_ESTAVEL - 0.00114) < 1e-9       # = custo canal 01:43

    res["veredito"] = (
        "REPROVOU hub custodial unico com inventario semeado e stake fixo: "
        "L*Q=64,26 un. = 1,14x o pool de corte inteiro e 11,5x um stake; "
        "mesmo com q~1 (prova autoautenticavel) exige t>=12 de 21 em "
        "multisig, e stake fixo nao escala (t=11 cobre so ate Q~36P, abaixo "
        "da escala minima 38P). PASSOU COM RESSALVA a rota nao-custodial: "
        "LSP com capital proprio (cunhando contra BTC, 01:43) + hub que so "
        "casa/assina liquidacao em janela — roubavel cai do estoque (3% de "
        "Q) p/ o em-transito (0,42% de Q em janela de 1h a spin 1; 0,007% "
        "em 1 min), coberto por t=2 stakes a Q=38P e carrego ~0,005% de "
        "Q/ano caindo com Q, dentro do canal ja custeado no ledger. "
        "Semeadura do protocolo so em escrow sem chave de saque do hub "
        "(saque so contra prova de liquidacao ou de volta ao protocolo); "
        "se a primitiva BTC nao suportar isso sem covenant, semeadura "
        "custodial volta a exigir stake escalando (0,0093-0,114% de Q/ano "
        "conforme a regua, stake em BTC sobrecolateralizado x1,5). "
        "Ressalvas: q~1 supoe escrow verificavel por terceiros; censura/"
        "griefing do hub nao e roubo e fica p/ reputacao+reroteamento "
        "(custo limitado ao desconto de fila); janela encolhe com Q se o "
        "stake nao escalar.")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
