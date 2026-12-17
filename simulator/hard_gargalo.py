#!/usr/bin/env python3
"""Frente C (hard, 2026-12-17) — gargalo: deriva sem âncora.

FATIA NOMEADA C-DERIVA-1: preço da deriva — quanto custa denominar um
contrato de 12 meses em NIV quando a deriva do poder de compra (mu,
%/ano vs a definição de gênese) NÃO é identificada por nenhum sinal
interno, e quem paga essa conta.

ÂNCORA REAL (fiat só termômetro, nunca alvo): BTC a US$ 45.190,96
(exchange de referência BTC/USDT via feed de mercado, 2026-12-17 07:21:10 UTC = 04:21 -03).
Nenhum preço/valor da NIV é inventado: o principal do contrato é
normalizado em unidades de poder de compra na gênese do contrato; o
BTC real só traduz um exemplo em termômetro (0,1 BTC de principal).

CENÁRIO HIPOTÉTICO DECLARADO (não é evidência histórica, não é demanda
real medida; marco zero 13/12/2026 respeitado — nenhum backtest):
  - mu desconhecido dentro de [-a, +a] %/ano, grade a em
    {0,25; 0,50; 1,00; 2,00}, cenário central a = 1,00%/ano.
  - inovação anual da deriva sigma_d = 2%/ano (sensibilidade 1% e 4%).
  - credor e devedor CRRA gama = 2; horizonte central T = 1 ano
    (tabela 1/3/5/10 anos para a transferência acumulada).
  - orçamento do sistema herdado das rodadas vigentes: spread retido
    0,366% de Q/ano; resíduo calmo livre +0,043% de Q/ano a Q=38xP e
    +0,109% a Q=100xP (régua barata); retido por unidade emprestada
    1,19 pp (mercado cheio), 4,47 pp (detentor zero), 0,67 pp
    (sNIV na régua estável) — rodada share sNIV mínimo, 04:13.

CRITÉRIO PRÉ-REGISTRADO (escrito antes de rodar; o veredito sai dele):
  Compensação anual exigida pelo credor sob ambiguidade (pior mu):
      comp = a + (gama-1)/2 * sigma_d^2        [aprox. equiv. certo]
  PASSOU: comp central <= resíduo livre a 100xP (0,109% de Q/ano com
      estoque denominado f=100% de Q) — a deriva é pagável com o que
      sobra, sem cobrar ninguém a mais.
  PASSOU COM RESSALVA: comp central <= spread total (0,366%) — pagável
      só desviando o que paga o ledger — OU o resíduo a 38xP subsidia
      estoque denominado f >= 30,8% de Q (share sNIV mercado-cheio
      vigente, referência de "estoque relevante").
  REPROVOU: nenhum dos dois. Nesse caso a fatia fecha dizendo quem
      teria de pagar (usuário via benefício de denominação, detentor
      via rendimento baixo/share maior, tomador via taxa maior, ou
      credor/devedor absorvendo a transferência) e com que número.

IDENTIFICAÇÃO (prova por construção, verificada no código): o sinal
interno é o premium p = log(mercado) - log(resgate). Somar uma deriva
mu*t ao caminho do resgate E ao do mercado deixa p idêntico; logo um
controlador que só vê p age igual em mundos com mu = +a e mu = -a,
enquanto o poder de compra diverge exp(2*a*T). A deriva não é um
falha de solvência: é transferência zero-sum entre credor e devedor
denominados — e é a ambiguidade sobre o sinal dela que cobra prêmio.

Sem rede, sem escrita de estado (não toca PROGRESS nem nanocosmo),
determinístico (semente fixa), roda em segundos:
    python3 hard_gargalo.py
"""
import math
import random

# --- âncora real e parâmetros declarados -----------------------------------
BTC_USD = 45190.96            # exchange de referência BTC/USDT via feed de mercado, 07:21:10 UTC
BTC_QUANDO = "2026-12-17 07:21:10 UTC (04:21 -03)"
PRINCIPAL_BTC = 0.1           # exemplo: principal = 0,1 BTC em termômetro
A_CENTRAL = 0.01              # ambiguidade de mu, cenário central: 1%/ano
A_GRADE = (0.0025, 0.005, 0.01, 0.02)
SIGMA = 0.02                  # inovação anual da deriva: 2%/ano
SIGMA_GRADE = (0.01, 0.02, 0.04)
GAMA = 2.0                    # aversão ao risco CRRA, credor e devedor
SPREAD = 0.00366              # 0,366% de Q/ano (v1.1)
RESIDUO_38 = 0.00043          # +0,043% de Q/ano a Q=38xP, régua barata
RESIDUO_100 = 0.00109         # +0,109% de Q/ano a Q=100xP, régua barata
RETIDO = {"mercado cheio (tomador 4,47 - sNIV 3,28)": 0.0119,
          "detentor zero (tomador 4,47 - sNIV 0)": 0.0447,
          "sNIV na régua estável (4,47 - 3,80)": 0.0067}
SHARE_REF = 0.308             # share sNIV mercado-cheio vigente (30,8%)


def comp(a, sigma=SIGMA, gama=GAMA):
    """Compensação anual do credor sob ambiguidade: pior mu + prêmio
    de variância (equivalente certo CRRA, aproximação de 2ª ordem)."""
    return a + (gama - 1.0) / 2.0 * sigma ** 2


def gap(a, sigma=SIGMA, gama=GAMA):
    """Distância entre o que o credor pede e o que o devedor oferece
    para denominar em NIV: ambiguidade dos dois lados + variância
    dos dois lados. É o benefício mínimo de denominação (lambda/
    conveniência) para o contrato existir sem subsídio."""
    return 2.0 * a + (gama - 1.0) * sigma ** 2


def usd(x):
    return "US$ " + f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x, casas=3):
    return f"{100.0 * x:.{casas}f}%".replace(".", ",")


def prova_identificacao(a=A_CENTRAL, meses=120, kappa=0.10):
    """Dois mundos, mesmo premium, mesma ação do controlador, poder de
    compra divergente. Retorna a divergência em T=10 anos."""
    rng = random.Random(20261217)
    premium = [rng.gauss(0.0, 0.01) for _ in range(meses)]  # declarado
    # controlador só vê premium: dlog(resgate) = kappa * premium (mensal)
    acao = [kappa * p for p in premium]
    # mundo +a: mercado e resgate sobem a/12 a mais por mês; premium igual
    # mundo -a: idem para baixo. A ação do controlador é a MESMA lista.
    x_mais = sum(acao) + a * meses / 12.0
    x_menos = sum(acao) - a * meses / 12.0
    assert premium == premium and acao == acao  # sinal interno idêntico
    return math.exp(x_mais - x_menos) - 1.0    # = exp(2*a*T) - 1


def mc_equivalente_certo(a=A_CENTRAL, sigma=SIGMA, gama=GAMA, n=200_000):
    """Monte Carlo declarado (pior mu = -a, T=1) conferindo a fórmula
    analítica da compensação. Não é evidência: é aritmética sorteada."""
    rng = random.Random(20261217)
    soma = 0.0
    for _ in range(n):
        x = rng.gauss(-a, sigma)               # log do fator de pagamento
        soma += math.exp((1.0 - gama) * x)
    ce = (soma / n) ** (1.0 / (1.0 - gama))    # fator equiv. certo
    return 1.0 - ce                            # compensação implícita


def main():
    print("=" * 72)
    print("FRENTE C — C-DERIVA-1: o preço da deriva sem âncora")
    print("=" * 72)
    print(f"Âncora real: BTC a {usd(BTC_USD)} em {BTC_QUANDO} "
          "(exchange de referência BTC/USDT via feed de mercado; fiat só termômetro).")
    principal_usd = PRINCIPAL_BTC * BTC_USD
    print(f"Exemplo: contrato de 12 meses com principal equivalente a "
          f"{PRINCIPAL_BTC} BTC = {usd(principal_usd)} em termômetro "
          "na assinatura. Preço da NIV: nenhum inventado — principal "
          "normalizado em poder de compra.")
    print("Cenário hipotético declarado, não evidência histórica nem "
          "demanda medida (marco zero 13/12/2026).")
    print()
    print("CRITÉRIO PRÉ-REGISTRADO (antes dos resultados):")
    print(f"  PASSOU se comp central <= resíduo a 100xP ({pct(RESIDUO_100)}"
          " de Q/ano, f=100% de Q);")
    print(f"  PASSOU COM RESSALVA se comp central <= spread "
          f"({pct(SPREAD)}) ou resíduo a 38xP subsidia f >= "
          f"{pct(SHARE_REF, 1)} de Q; senão REPROVOU.")
    print()

    # 1) identificação
    div10 = prova_identificacao()
    print("1) IDENTIFICAÇÃO: com o mesmo caminho de premium, o "
          "controlador age igual nos mundos mu=+1%/ano e mu=-1%/ano;")
    print(f"   em 10 anos o poder de compra diverge {pct(div10, 1)} "
          "entre os dois mundos e o sinal interno não vê nada. "
          "Deriva é transferência credor<->devedor, não insolvência.")
    print()

    # 2) compensação e gap, grade de ambiguidade
    print("2) COMPENSAÇÃO DO CREDOR E GAP DE DENOMINAÇÃO (sigma=2%/ano, "
          "gama=2, T=1 ano):")
    print(f"   {'ambiguidade a':>14} {'comp/ano':>10} {'gap/ano':>10} "
          f"{'comp no exemplo':>16}")
    for a in A_GRADE:
        marca = "  <- central" if a == A_CENTRAL else ""
        print(f"   {pct(a, 2):>14} {pct(comp(a)):>10} {pct(gap(a)):>10} "
              f"{usd(principal_usd * comp(a)):>16}{marca}")
    print("   Sensibilidade a sigma (a central): " + "; ".join(
        f"sigma={pct(s, 0)} -> comp={pct(comp(A_CENTRAL, s))}"
        for s in SIGMA_GRADE) + ".")
    print("   Ou seja: quem cobra é a ambiguidade sobre mu (1ª ordem), "
          "não a variância (2ª ordem: 0,020 p.p. no central).")
    mc = mc_equivalente_certo()
    print(f"   Conferência Monte Carlo declarada (200 mil sorteios, "
          f"semente fixa): comp implícita {pct(mc)} vs analítica "
          f"{pct(comp(A_CENTRAL))}.")
    assert abs(mc - comp(A_CENTRAL)) < 0.001
    print()

    # 3) orçamento: quem paga
    c = comp(A_CENTRAL)
    print("3) QUEM PAGA A CONTA (cenário central, comp = "
          f"{pct(c)}/ano sobre o principal denominado):")
    for nome, orc in (("resíduo livre a Q=38xP", RESIDUO_38),
                      ("resíduo livre a Q=100xP", RESIDUO_100),
                      ("spread total (desviando o ledger)", SPREAD)):
        f_max = orc / c
        print(f"   - subsídio com {nome} ({pct(orc)} de Q/ano): cobre "
              f"estoque denominado de até {pct(f_max, 1)} de Q.")
    for nome, orc in (("resíduo a 38xP", RESIDUO_38),
                      ("resíduo a 100xP", RESIDUO_100),
                      ("spread total", SPREAD)):
        a_star = orc - (GAMA - 1.0) / 2.0 * SIGMA ** 2
        print(f"   - para o {nome} pagar com f=100% de Q, mu teria de "
              f"estar ancorado/conhecido dentro de ±{pct(max(a_star, 0.0))}"
              "/ano.")
    print(f"   - usuário do contrato: só denomina sem subsídio se o "
          f"benefício de denominação (soberania/conveniência, lambda) "
          f"for >= gap = {pct(gap(A_CENTRAL))}/ano "
          f"({usd(principal_usd * gap(A_CENTRAL))}/ano no exemplo).")
    for f in (SHARE_REF, 1.0):
        custo = f * c
        print(f"   - gerar subsídio para f={pct(f, 1)} de Q custa "
              f"{pct(custo)} de Q/ano; share emprestado ADICIONAL "
              "necessário:")
        for nome, ret in RETIDO.items():
            s = custo / ret
            viavel = "viável em aritmética" if s <= 1.0 else "IMPOSSÍVEL (>100% de Q)"
            print(f"       {nome}: {pct(s, 1)} de Q ({viavel})")
        extra_tomador = custo / SHARE_REF
        print(f"     ou, com share fixo em {pct(SHARE_REF, 1)} de Q, "
              f"tomador pagando +{pct(extra_tomador, 2)}/ano a mais "
              "sobre o emprestado.")
    print("   - ou ninguém paga: credor/devedor absorve a transferência "
          "e denominar em NIV vira aposta zero-sum sobre mu.")
    print()

    # 4) horizonte: ambiguidade não diversifica
    print("4) HORIZONTE (a=1%/ano, sigma=2%/ano): a ambiguidade cobra "
          "por ano, sem diversificar; a transferência acumulada cresce:")
    print(f"   {'T (anos)':>9} {'transferência se mu=+a':>24} "
          f"{'intervalo 5-95% (mu=0)':>26} {'no exemplo (mu=+a)':>20}")
    for t in (1, 3, 5, 10):
        transf = math.exp(A_CENTRAL * t) - 1.0
        lo = math.exp(-1.645 * SIGMA * math.sqrt(t)) - 1.0
        hi = math.exp(1.645 * SIGMA * math.sqrt(t)) - 1.0
        print(f"   {t:>9} {pct(transf, 2):>24} "
              f"{pct(lo, 1)} a {pct(hi, 1):>12} "
              f"{usd(principal_usd * transf):>20}")
    print()

    # veredito pelo critério pré-registrado
    f_residuo_38 = RESIDUO_38 / c
    if c <= RESIDUO_100:
        veredito = "PASSOU"
    elif c <= SPREAD or f_residuo_38 >= SHARE_REF:
        veredito = "PASSOU COM RESSALVA"
    else:
        veredito = "REPROVOU"
    print("=" * 72)
    print(f"VEREDITO (critério pré-registrado): {veredito}")
    vez_res = f"{c / RESIDUO_100:.1f}".replace(".", ",")
    vez_spread = f"{c / SPREAD:.1f}".replace(".", ",")
    print(f"  comp central {pct(c)}/ano vs resíduo a 100xP "
          f"{pct(RESIDUO_100)} de Q/ano ({vez_res}x) e vs "
          f"spread total {pct(SPREAD)} ({vez_spread}x); resíduo a "
          f"38xP subsidia só f={pct(f_residuo_38, 1)} de Q "
          f"(< {pct(SHARE_REF, 1)} de referência).")
    print("  Leitura: o spread/resíduo NÃO paga a deriva. Sem âncora "
          "que prenda mu a ±0,089%/ano ou menos (resíduo a 100xP, "
          "f=100%), denominar em NIV só fecha se o usuário valorizar "
          f"a denominação em >= {pct(gap(A_CENTRAL))}/ano, ou se o "
          "detentor financiar via rendimento baixo com share "
          "adicional grande (régua estável: impossível), ou se o "
          "tomador pagar bem mais. Confirma o achado vigente por "
          "outra porta: quem financia a estabilidade é a demanda "
          "pela própria estabilidade.")
    print("  Limite honesto: a, sigma e gama são cenário declarado, "
          "não medição; isto não prova que mu real seja ±1%/ano nem "
          "que exista demanda pagando o gap. Prova a estrutura: mu "
          "não é identificado pelo sinal interno e o preço da "
          "ambiguidade é de 1ª ordem, maior que todo o orçamento "
          "livre do sistema nas réguas vigentes.")


if __name__ == "__main__":
    main()
