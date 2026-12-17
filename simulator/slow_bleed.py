"""BitChem: sangria lenta x crash rapido -- quem paga o mesmo sinistro (22:43).

Pergunta deixada em 22:13: a put rolada de 30d (strike resetado todo mes)
e barata para d>=40% porque protege so contra crash rapido. Se o BTC cair
devagar ate -50% sem nenhum mes romper d, a put nunca paga e a cobertura
desaba do mesmo jeito. Quem paga a sangria sob degradacao alfa=1 e
renovacao de escrow: detentor via deriva lenta do indice, travador via
reposicao (margin call), ou ninguem porque a unidade absorve deriva lenta?

Contabilidade (a mesma de 21:43/22:13, so a camada de seguro, nao o
balanco inteiro): demanda D=702, escrow E0=D/(1-d) em valor na genese.
Sinistro terminal = max(0, D - E0*p_T), p_T = fator de preco do BTC.
Com p_T=0,5 e d=40%: sinistro = 117 (16,7% da demanda) -- identico no
crash de 1 mes e na sangria de 24 meses, porque o sinistro so depende do
ponto final. A put terminal (strike 1-d) paga o sinistro nos dois
caminhos; a put rolada mensal paga so no crash (na sangria nenhum mes
rompe d, payoff 0 todo mes). A diferenca entre as reguas de 22:13 e
definicao de contrato (reset de strike), nao economia.

Regimes na sangria (queda geometrica declarada ate -50% em T meses):
- sem_reposicao_alfa1: quantidade de BTC travada fixa; cobertura
  c_t=(E0/D)*p_t cruza 1 quando p_t=1-d; depois disso a unidade vale c_t
  (markdown alfa=1) e deriva a taxa mensal da queda. Detentor paga o
  sinistro; travador perde todo o escrow restante.
- reposicao_continua: travadores postam margin call mensal para manter
  o valor do escrow em E0. Fluxo mensal = E0*(1-p_t/p_{t-1}) em valor
  corrente -- constante na queda geometrica. E fluxo de caixa/colateral,
  nao custo: volta se o preco recuperar; vira perda se liquidar no fundo.
  Detentor paga 0; a pergunta vira liquidez do travador, nao preco.
- renovacao_reset: escada de 12m; na renovacao o strike reseta e o novo
  escrow e dimensionado sobre a demanda corrente sem repor o passado --
  equivalente economico a put rolada: o sinistro acumulado ate a
  renovacao fica com o detentor via markdown, e a protecao nova cobre so
  a queda seguinte.

Criterio pre-registrado sob exame: NIV dentro de +-5% em 30 dias reais.
Na sangria a deriva mensal pos-cruzamento e a propria queda mensal do
BTC (2,85%/mes a T=24), dentro de +-5% em toda janela de 30d, mas o
acumulado e -16,7%: o criterio de 30d e cego para sangria. Saida, nao
premissa: horizonte cumulativo precisa entrar na regua.

Marco zero: cenario hipotetico declarado ancorado no BTC real de hoje
(US$ 47.523,84 as 01:41 UTC de 14/12, exchange de referência BTC/USDT via feed de mercado;
fiat so termometro), nao evidencia historica. Nenhuma moeda inventada
tem compradores hoje; demanda e oferta sao hipoteses declaradas.
"""
import json, math
from pathlib import Path

from escrow_offer import DEMAND

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "slow_bleed_2026-12-13.json"
DROPS = (0.30, 0.40, 0.50)
DURATIONS = (12, 24, 36)  # meses ate -50%
P_T = 0.5


def bleed(d, months):
    escrow0 = DEMAND / (1 - d)
    monthly = P_T ** (1 / months) - 1  # queda mensal geometrica
    # mes em que a cobertura cruza 1 (p_t = 1-d); None se nao cruza
    cross = (months * math.log(1 - d) / math.log(P_T)
             if 1 - d > P_T else None)
    claim = max(0.0, DEMAND - escrow0 * P_T)
    # put rolada mensal: payoff so se um mes romper d (nunca na sangria
    # se |monthly| < d); put terminal paga o sinistro inteiro
    rolled_payoff = 0.0 if abs(monthly) < d else claim
    # margin call mensal p/ manter valor do escrow (valor corrente)
    margin_month = escrow0 * abs(monthly)
    return {
        "queda_sobrevivivel_d": d, "meses_ate_menos_50pct": months,
        "escrow_genese": round(escrow0, 1),
        "queda_mensal_btc": round(monthly, 5),
        "mes_cruzamento_cobertura_1": None if cross is None else round(cross, 1),
        "sinistro_terminal": round(claim, 1),
        "sinistro_sobre_demanda": round(claim / DEMAND, 4),
        "put_rolada_paga": round(rolled_payoff, 1),
        "put_terminal_paga": round(claim, 1),
        "sem_reposicao": {
            "unidade_final": round(min(1.0, escrow0 * P_T / DEMAND), 4),
            "deriva_mensal_pos_cruzamento": round(monthly, 5),
            "detentor_paga": round(claim, 1)},
        "reposicao_continua": {
            "margin_call_mensal_valor_corrente": round(margin_month, 1),
            "margin_call_sobre_demanda_mes": round(margin_month / DEMAND, 4),
            "margin_call_total_postado": round(margin_month * months, 1),
            "detentor_paga": 0.0},
        "criterio_30d_5pct": {
            "pior_janela_30d": round(monthly, 5),
            "passa_toda_janela_30d": abs(monthly) <= 0.05,
            "acumulado_final": round(min(1.0, escrow0 * P_T / DEMAND) - 1, 4)},
    }


def main():
    rows = [bleed(d, t) for d in DROPS for t in DURATIONS]
    # crash rapido de referencia: -50% em 1 mes, mesmo ponto final
    crash = {f"d_{int(d*100)}pct": {
        "sinistro_terminal": round(max(0.0, DEMAND - DEMAND / (1 - d) * P_T), 1),
        "put_rolada_paga": round(max(0.0, DEMAND - DEMAND / (1 - d) * P_T), 1)}
        for d in DROPS}
    res = {"demanda": DEMAND, "p_terminal": P_T, "sangria": rows,
           "crash_1_mes_mesmo_ponto_final": crash}
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for r in rows:
        print(f"d={r['queda_sobrevivivel_d']:.0%} T={r['meses_ate_menos_50pct']}m "
              f"queda/mes={r['queda_mensal_btc']:.2%} cruza={r['mes_cruzamento_cobertura_1']} "
              f"sinistro={r['sinistro_terminal']} ({r['sinistro_sobre_demanda']:.1%}) "
              f"unidade_final={r['sem_reposicao']['unidade_final']} "
              f"margin/mes={r['reposicao_continua']['margin_call_mensal_valor_corrente']} "
              f"({r['reposicao_continua']['margin_call_sobre_demanda_mes']:.2%} da demanda) "
              f"passa30d={r['criterio_30d_5pct']['passa_toda_janela_30d']}")
    print("crash", json.dumps(crash))


if __name__ == "__main__":
    main()
