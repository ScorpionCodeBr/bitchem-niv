"""BitChem: liquidez do margin call na sangria -- quem posta, e a que preco (23:13).

Pergunta deixada em 22:43: na sangria lenta ate -50% (d=40%, T=24m), manter
o escrow em E0 exige margin call de 4,74% da demanda/mes em valor corrente.
Quem trava BTC ocioso por ~0 e justamente quem pode nao ter esse caixa
mensal. Tres rotas de liquidez testadas sobre a mesma contabilidade
(D=702, E0=D/(1-d), sinistro terminal = max(0, D-E0*p_T), p_T=0,5):

1. Fundo pre-financiado em BTC (reserva segregada ao lado do escrow).
   Postar margin call e comprar BTC que continua caindo: a quantidade
   acumulada para manter o valor E0 ate p_T e Q0*(1/p_T-1); a p_T=0,5 isso
   e outro Q0 inteiro -- valor de genese E0, total travado 2*E0. E a
   reserva em BTC dimensionada so para o sinistro terminal (117 de valor
   a p_T=0,5, ou seja 234 de genese) somada ao escrow d=40% da exatamente
   o escrow d=50%: pre-financiar em BTC nao cria funcao nova, e aumentar
   d com outro nome (licao de 21:13: quantidade e o lastro).
2. Fundo pre-financiado em unidade estavel externa (caixa que nao cai).
   Barato: 117 parados cobrem o sinistro inteiro se injetados no fim, e
   6 meses de margin call sao 200 planos. Mas o ativo e promessa de
   terceiro/fiat -- a derivacao que a tese recusa -- ou, se for a propria
   NIV, e circular: claim sobre o mesmo pool nao adiciona ativo.
3. Linha de credito contra o escrow: tomar estavel emprestado todo mes
   para postar. O caixa postado compra BTC em queda, entao o buraco
   terminal cresce: ativos E0=1.170 contra claims D + divida (~800 +
   juros a regua real de estavel emprestado, 3,8%/ano). O shortfall
   terminal e sinistro + destruicao do postado (postado cedo vale
   p_T/p_t no fim) + juros. Prioridade so decide quem reconhece: credor
   senior => detentor recebe menos que sem margin call; detentor senior
   => credor perde e precifica/corta a linha antes (covenant de LTV).
4. Comparador: postar fracao f do margin call e deixar o resto virar
   markdown (alfa repartido). Eficiencia de cada unidade postada no mes
   t e p_T/p_t < 1: postar cedo e a forma cara de cobrir um sinistro
   terminal; injecao terminal cobre 1 por 1.

Custo de travar a reserva: pi* da curva de oferta de 19:43 resolvido para
o alvo escrow+reserva (pool M=5 e M=10), custo = pi* x travado/D contra o
spread liquido real de 1,19%/ano. Marco zero: cenario hipotetico
declarado ancorado no BTC real de hoje (US$ 47.269,26 as 02:11 UTC de
14/12, exchange de referência BTC/USDT via feed de mercado; fiat so termometro), nao evidencia
historica. Nenhuma moeda inventada tem compradores hoje; demanda, oferta
e a linha de credito sao hipoteses declaradas.
"""
import json, math
from pathlib import Path

from escrow_offer import DEMAND, NET_SPREAD, pi_star

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "margin_liquidity_2026-12-13.json"
P_T = 0.5
STABLE_LEND = 0.038  # regua real de hoje: estavel emprestado (nanocosmo)


def bleed(d, months):
    escrow0 = DEMAND / (1 - d)
    monthly = P_T ** (1 / months) - 1
    claim = max(0.0, DEMAND - escrow0 * P_T)
    margin_month = escrow0 * abs(monthly)
    # reserva BTC p/ postar k meses: quantidade Q0*(1/p_k-1), valor genese
    reserve_btc = {f"{k}m": round(escrow0 * (P_T ** (-k / months) - 1), 1)
                   for k in (6, 12, months)}
    # reserva BTC so p/ sinistro terminal: valor a p_T = claim
    reserve_claim_genesis = claim / P_T
    # credito: divida mensal margin_month a STABLE_LEND, escrow mantido E0
    debt, posted = 0.0, 0.0
    for _ in range(months):
        debt = debt * (1 + STABLE_LEND / 12) + margin_month
        posted += margin_month
    shortfall = DEMAND + debt - escrow0
    # fracao f postada, resto markdown
    frac = {}
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        escrow, post_f = escrow0, 0.0
        for _ in range(months):
            escrow *= (1 + monthly)
            top = f * (escrow0 - escrow)
            escrow += top
            post_f += top
        frac[str(f)] = {"postado_total": round(post_f, 1),
                        "escrow_final": round(escrow, 1),
                        "unidade_final": round(min(1.0, escrow / DEMAND), 4),
                        "detentor_perde": round(max(0.0, DEMAND - escrow), 1)}
    # variante eficiente: queimar o buffer primeiro, repor so ate
    # cobertura 1,0 (escrow = demanda). Chamada comeca no cruzamento,
    # fluxo mensal = demanda*|queda mensal|, total perto do sinistro.
    cov1 = {}
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        escrow, post_f, reserve_qty = escrow0, 0.0, 0.0
        for t in range(1, months + 1):
            escrow *= (1 + monthly)
            top = f * max(0.0, DEMAND - escrow)
            escrow += top
            post_f += top
            reserve_qty += top / (P_T ** (t / months))  # em valor de genese
        cov1[str(f)] = {"postado_total": round(post_f, 1),
                        "escrow_final": round(escrow, 1),
                        "unidade_final": round(min(1.0, escrow / DEMAND), 4),
                        "detentor_perde": round(max(0.0, DEMAND - escrow), 1),
                        "reserva_btc_genese_p_prefinanciar": round(reserve_qty, 1)}
    # eficiencia media do postado integral: valor terminal / postado
    eff = (escrow0 - escrow0 * P_T) / posted if posted else None
    return {
        "d": d, "meses": months, "escrow_genese": round(escrow0, 1),
        "sinistro_terminal": round(claim, 1),
        "margin_call_mes": round(margin_month, 1),
        "margin_call_total_postado": round(posted, 1),
        "fundo_btc_reserva_genese": reserve_btc,
        "fundo_btc_total_travado_integral": round(escrow0 + reserve_btc[f"{months}m"], 1),
        "fundo_btc_total_sobre_demanda": round((escrow0 + reserve_btc[f"{months}m"]) / DEMAND, 3),
        "reserva_btc_so_sinistro_genese": round(reserve_claim_genesis, 1),
        "escrow_mais_reserva_sinistro": round(escrow0 + reserve_claim_genesis, 1),
        "fundo_estavel_externo_sinistro": round(claim, 1),
        "fundo_estavel_externo_6m_margin": round(6 * margin_month, 1),
        "credito": {"divida_terminal": round(debt, 1),
                    "juros": round(debt - posted, 1),
                    "ativos_escrow_mantido": round(escrow0, 1),
                    "claims_demanda_mais_divida": round(DEMAND + debt, 1),
                    "shortfall_terminal": round(shortfall, 1),
                    "detentor_se_credor_senior": round(max(0.0, escrow0 - debt), 1),
                    "detentor_sem_margin_call": round(escrow0 * P_T, 1),
                    "credor_perde_se_detentor_senior": round(max(0.0, debt - (escrow0 - DEMAND)), 1),
                    "mes_ltv_50pct": round(0.5 * escrow0 / margin_month, 1)},
        "fracao_postada": frac,
        "reposicao_so_cobertura_1": cov1,
        "fluxo_mensal_cobertura_1": round(DEMAND * abs(monthly), 1),
        "eficiencia_postado_integral": None if eff is None else round(eff, 4),
    }


def main():
    rows = [bleed(d, 24) for d in (0.30, 0.40, 0.50)]
    base = rows[1]
    # identidade: escrow d=40 + reserva BTC do sinistro == escrow d=50
    assert abs(base["escrow_mais_reserva_sinistro"] - rows[2]["escrow_genese"]) < 0.2
    # pi* para travar escrow+reserva integral (d=40) na curva de 19:43
    locked = base["fundo_btc_total_travado_integral"]
    pi_rows = {}
    for m in (5, 10, 20):
        for label, target in (("so_escrow", base["escrow_genese"]),
                              ("escrow_mais_reserva", locked)):
            pi = pi_star(m, target=target)
            pi_rows[f"M{m}_{label}"] = {
                "alvo_travado": target,
                "pi_star_aa": None if pi is None else round(pi, 5),
                "custo_sobre_demanda_aa": None if pi is None else round(pi * target / DEMAND, 5),
                "buraco_aa": None if pi is None else round(pi * target / DEMAND - NET_SPREAD, 5)}
    res = {"demanda": DEMAND, "p_terminal": P_T, "spread_liquido_aa": NET_SPREAD,
           "sangria_24m": rows, "pi_oferta_d40": pi_rows}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for r in rows:
        c = r["credito"]
        print(f"d={r['d']:.0%} sinistro={r['sinistro_terminal']} "
              f"margin/mes={r['margin_call_mes']} postado={r['margin_call_total_postado']} "
              f"reservaBTC6m={r['fundo_btc_reserva_genese']['6m']} "
              f"integral={r['fundo_btc_total_travado_integral']} ({r['fundo_btc_total_sobre_demanda']}xD) "
              f"credito_divida={c['divida_terminal']} shortfall={c['shortfall_terminal']} "
              f"detentor_credor_senior={c['detentor_se_credor_senior']} vs sem_margin={c['detentor_sem_margin_call']} "
              f"eficiencia={r['eficiencia_postado_integral']}")
        print("  fracoes", json.dumps(r["fracao_postada"]))
    print("pi", json.dumps(pi_rows, indent=1))


if __name__ == "__main__":
    main()
