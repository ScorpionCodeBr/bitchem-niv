#!/usr/bin/env python3
"""Frente A (hard, 2026-12-17) — fatia 08, C-DERIVA-3: índice interno
de preços de uso como âncora da deriva mu, sem fiat-alvo.

PERGUNTA (nomeada pela C-DERIVA-2): um índice interno de preços de
uso — cesta de bens/serviços cotados em NIV dentro do próprio
sistema, fiat só termômetro, nunca alvo/lastro/resgate — consegue
medir a deriva mu (poder de compra da NIV vs a definição de gênese)
com ambiguidade de medição a_m <= 0,089%/ano (caber no resíduo livre
a 100xP com theta~1) ou ao menos a_m <= 0,346%/ano (caber no spread
total)? Os dois tetos vêm da C-DERIVA-1/2: orçamento menos o prêmio
de variância herdado (0,020 p.p.: resíduo 0,109-0,020=0,089; spread
0,366-0,020=0,346). Nenhum preço de moeda é inventado aqui: preços
emergiriam de uso real; isto é cenário hipotético declarado sobre o
ERRO de medição, ancorado só nos números já registrados.

O QUE O ÍNDICE MEDE, E O QUE NÃO MEDE (estrutura, antes dos números):
  variação log do preço do item i em NIV = -mu + g_i + ruído_i,
  onde g_i é a variação REAL daquele bem (escassez, produtividade,
  qualidade, composição). O índice observa -mu + g_cesta. Separar mu
  de g_cesta exige saber quanto a cesta encareceu "de verdade" —
  e isso não está dentro do sistema: é a mesma não-identificação da
  C-DERIVA-1, deslocada do premium para a cesta. Duas cestas internas
  igualmente defensáveis cuja leitura diverge D%/ano implicam, por
  minimax, a_m >= D/2 para pelo menos uma delas vs a gênese: nenhum
  n de cotações reduz esse piso. Usar o índice como âncora, portanto,
  ou (a) mede mu com o erro abaixo, ou (b) REDEFINE a unidade como
  "unidade-cesta" — aí o erro definicional some por definição, mas a
  unidade já não é a da gênese, e a escolha/governança da cesta vira
  a política monetária. (b) é direção filosófica: material de decisão
  para o autor do projeto, não decisão deste script.

MODELO DE ERRO (parâmetros declarados, grade e cenário central
honesto; nada disto é medição — não há preços internos reais ainda):
  a_m_bound = b_viés + b_wash + 1,96 * EP_amostragem
  - EP = s * sqrt(rho + (1-rho)/n_ef): s = dispersão da variação log
    anual por item; rho = correlação entre itens (choque real comum
    à cesta é indistinguível de mu — piso s*sqrt(rho) com n infinito);
    n_ef = células item-comerciante EFETIVAS (não cotações brutas:
    repetir o mesmo item não cria independência; concentração de
    peso capa n_ef <= 1/HHI).
  - b_viés = max(D/2, c*d + b_qualidade, (1-lambda)*a): três canais
    alternativos tomados pelo MÁXIMO, não pela soma — generoso com o
    índice, para não contar o mesmo viés três vezes. D = divergência
    entre cestas defensáveis; c = fração da cesta substituída/ano,
    d = diferencial de tendência entrantes vs saintes (seleção/
    sobrevivência); b_qualidade = erro hedônico/substituição;
    lambda = fração dos preços reajustada no ano (preço aderente em
    NIV atrasa a leitura; pior caso |mu|=a=1%/ano da C-DERIVA-1).
    Canal extra declarado no texto: comerciante que converte preço
    fiat pela taxa do dia faz o índice medir a cesta fiat por trás —
    fiat-alvo disfarçado, proibido; o índice honesto exige preço
    genuinamente denominado em NIV, que é o caso aderente acima.
  - b_wash = w * delta: w = fração do peso do índice sob cotações/
    transações wash (auto-negociação), delta = deslocamento log/ano
    que o atacante sustenta nessas cotações. Economia do atacante na
    seção 5: ganho = f*Q*B (f = estoque denominado do atacante,
    B = viés induzido) vs custo = taxa * volume wash.
  - 1,96*EP trata a_m como meia-largura de intervalo ~95%, mesma
    leitura de intervalo da ambiguidade a da C-DERIVA-1. Viés entra
    como limite (pior caso), não como desvio: ambiguidade não
    diversifica.

CRITÉRIO PRÉ-REGISTRADO (escrito antes de rodar; veredito sobre o
cenário central honesto: s=10%/ano, rho=0,001, n_ef=10.000,
D=0,50%/ano, c=10%, d=2%/ano, b_qualidade=0,10%/ano, lambda=0,75,
w=1%, delta=10%/ano):
  PASSOU: a_m_bound central <= 0,089%/ano.
  PASSOU COM RESSALVA: a_m_bound central <= 0,346%/ano.
  REPROVOU: nenhum dos dois — e a fatia fecha nomeando o próximo
      desenho e os números que ele teria de atingir.

Sem rede, sem escrita de estado (mesmo padrão da C-DERIVA-2),
determinístico (semente fixa na conferência Monte Carlo):
    python3 c_deriva3.py
"""
import math
import random

# --- herdado da C-DERIVA-1/2 e da régua vigente ---------------------------
A = 0.01                 # ambiguidade de mu sem âncora: 1,00%/ano (C1)
PREMIO_VAR = 0.00020     # (gama-1)/2 * sigma^2 = 0,020 p.p. (C1)
RESIDUO_100 = 0.00109    # resíduo livre a 100xP: 0,109% de Q/ano
SPREAD = 0.00366         # spread retido total: 0,366% de Q/ano
ALVO_RESIDUO = RESIDUO_100 - PREMIO_VAR   # 0,089%/ano
ALVO_SPREAD = SPREAD - PREMIO_VAR         # 0,346%/ano
SHARE_REF = 0.308        # estoque denominado de referência: 30,8% de Q
Q_REF = 2142.0           # Q de referência herdado (params_v1.py, 38xP)
Z = 1.96                 # meia-largura ~95%, leitura de intervalo da C1


def pct(x, casas=3):
    return f"{100.0 * x:.{casas}f}%".replace(".", ",")


def num(x, casas=1):
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",") \
        .replace("X", ".")


# --- modelo de erro ---------------------------------------------------------
def ep_amostragem(s, rho, n_ef):
    """Erro-padrão da média da variação anual da cesta, com correlação
    rho entre itens. n_ef infinito -> piso s*sqrt(rho)."""
    return s * math.sqrt(rho + (1.0 - rho) / n_ef)


def b_vies(D, c, d, b_qualidade, lam):
    """Viés de definição/composição/aderência: máximo dos canais
    (generoso; somar seria pior para o índice)."""
    return max(D / 2.0, c * d + b_qualidade, (1.0 - lam) * A)


def a_m_bound(s, rho, n_ef, D, c, d, b_qualidade, lam, w, delta):
    return (b_vies(D, c, d, b_qualidade, lam) + w * delta
            + Z * ep_amostragem(s, rho, n_ef))


def n_necessario(alvo, vies_total, s, rho):
    """n_ef mínimo p/ a_m_bound <= alvo dado o viés+wash já gasto.
    None se o viés sozinho estoura o alvo ou se o piso de correlação
    (1,96*s*sqrt(rho)) já consome o restante: n nenhum resolve."""
    resto = alvo - vies_total
    if resto <= 0:
        return None
    teto_var = (resto / (Z * s)) ** 2      # rho + (1-rho)/n <= teto_var
    if teto_var <= rho:
        return None
    return math.ceil((1.0 - rho) / (teto_var - rho))


def rho_teto(alvo, vies_total, s):
    """Correlação máxima tolerável com n infinito."""
    resto = alvo - vies_total
    if resto <= 0:
        return None
    return (resto / (Z * s)) ** 2


CENARIOS = {
    # nome: (s, rho, n_ef, D, c, d, b_qualidade, lambda, w, delta)
    "central honesto": (0.10, 0.001, 10_000, 0.005, 0.10, 0.02,
                        0.001, 0.75, 0.01, 0.10),
    "maduro generoso": (0.10, 0.0001, 100_000, 0.0025, 0.05, 0.02,
                        0.0005, 0.90, 0.005, 0.10),
    "otimista declarado": (0.05, 0.0, 100_000, 0.001, 0.02, 0.01,
                           0.0002, 0.98, 0.001, 0.05),
}


def mc_ep(s=0.10, rho=0.001, n=200, reps=20_000):
    """Conferência Monte Carlo declarada da fórmula do EP: modelo de
    fator x_i = s*(sqrt(rho)*Z0 + sqrt(1-rho)*Z_i). Aritmética
    sorteada com semente fixa, não evidência."""
    rng = random.Random(20261217)
    medias = []
    for _ in range(reps):
        z0 = rng.gauss(0.0, 1.0)
        soma = 0.0
        for _ in range(n):
            soma += s * (math.sqrt(rho) * z0
                         + math.sqrt(1.0 - rho) * rng.gauss(0.0, 1.0))
        medias.append(soma / n)
    m = sum(medias) / reps
    return math.sqrt(sum((x - m) ** 2 for x in medias) / reps)


def main():
    print("=" * 72)
    print("FRENTE A — C-DERIVA-3 (fatia 08): índice interno de preços "
          "de uso")
    print("=" * 72)
    print("Pergunta: medir mu sem fiat-alvo com a_m <= "
          f"{pct(ALVO_RESIDUO)}/ano (resíduo 100xP) ou <= "
          f"{pct(ALVO_SPREAD)}/ano (spread)? Cenário hipotético "
          "declarado sobre o erro de medição; nenhum preço de NIV "
          "inventado, fiat nunca alvo.")
    print("Critério pré-registrado (cenário central honesto): PASSOU "
          f"se a_m <= {pct(ALVO_RESIDUO)}; RESSALVA se <= "
          f"{pct(ALVO_SPREAD)}; senão REPROVOU.")
    assert abs(ALVO_RESIDUO - 0.00089) < 1e-12
    assert abs(ALVO_SPREAD - 0.00346) < 1e-12
    print()

    s, rho, n_ef, D, c, d, bq, lam, w, delta = CENARIOS["central honesto"]
    print("1) CADA CANAL SOZINHO JÁ CONTRA OS TETOS (central honesto; "
          "condição necessária: cada um teria de caber sozinho):")
    canais = [
        ("amostragem 1,96*EP (s=10%, rho=0,001, n_ef=10 mil)",
         Z * ep_amostragem(s, rho, n_ef)),
        ("divergência entre cestas D/2 (D=0,50%/ano)", D / 2.0),
        ("seleção/composição c*d (c=10%, d=2%/ano)", c * d),
        ("qualidade/substituição b_q", bq),
        ("aderência (1-lambda)*a (lambda=0,75)", (1.0 - lam) * A),
        ("wash w*delta (w=1%, delta=10%/ano)", w * delta),
    ]
    for nome, v in canais:
        marca = ("estoura os DOIS tetos" if v > ALVO_SPREAD else
                 "estoura o resíduo" if v > ALVO_RESIDUO else "cabe")
        print(f"   {nome:<52} {pct(v):>8}/ano  ({marca})")
    print("   Leitura: no central, nenhum canal cabe no teto do "
          "resíduo sozinho, e a amostragem sozinha estoura até o "
          "spread. Concentração capa n_ef: 10 comerciantes com 5% de "
          "peso cada => n_ef <= 1/(10*0,05^2) = 40, haja quantas "
          "cotações houver; correlação capa n_ef <= 1/rho = 1.000 "
          "no central.")
    mc = mc_ep()
    formula = ep_amostragem(0.10, 0.001, 200)
    print(f"   Conferência Monte Carlo do EP (n=200, 20 mil reps, "
          f"semente fixa): {pct(mc)} vs fórmula {pct(formula)}.")
    assert abs(mc - formula) < 0.0005
    print()

    print("2) n_ef NECESSÁRIO SÓ PARA A AMOSTRAGEM (viés+wash = 0, "
          "rho=0; células item-comerciante independentes por ano):")
    for s_g in (0.05, 0.10, 0.20):
        partes = []
        for nome, alvo in (("resíduo", ALVO_RESIDUO),
                           ("spread", ALVO_SPREAD)):
            n = n_necessario(alvo, 0.0, s_g, 0.0)
            partes.append(f"{nome}: n_ef >= {num(n, 0)}")
        print(f"   s={pct(s_g, 0)}/ano -> " + "; ".join(partes))
    print("   Com viés+wash gastando parte do teto (s=10%, rho=0):")
    for gasto in (0.0005, 0.001, 0.002):
        partes = []
        for nome, alvo in (("resíduo", ALVO_RESIDUO),
                           ("spread", ALVO_SPREAD)):
            n = n_necessario(alvo, gasto, 0.10, 0.0)
            partes.append(f"{nome}: " + ("IMPOSSÍVEL (viés >= teto)"
                                         if n is None else
                                         f"n_ef >= {num(n, 0)}"))
        print(f"   viés+wash={pct(gasto)}/ano -> " + "; ".join(partes))
    print()

    print("3) CORRELAÇÃO: O PISO QUE n NENHUM VENCE (viés+wash=0):")
    for s_g in (0.05, 0.10, 0.20):
        partes = []
        for nome, alvo in (("resíduo", ALVO_RESIDUO),
                           ("spread", ALVO_SPREAD)):
            partes.append(f"{nome}: rho <= "
                          f"{rho_teto(alvo, 0.0, s_g):.2e}"
                          .replace(".", ","))
        print(f"   s={pct(s_g, 0)}/ano -> " + "; ".join(partes))
    print(f"   No central (rho=0,001, s=10%) o piso com n infinito é "
          f"1,96*s*sqrt(rho) = {pct(Z * 0.10 * math.sqrt(0.001))}/ano "
          "— acima do teto do spread antes de qualquer viés. Choque "
          "real comum à cesta (energia, insumo, taxa de plataforma) "
          "é, para o índice, indistinguível de deriva da moeda.")
    print()

    print("4) CENÁRIOS COMPLETOS: a_m_bound = b_viés + b_wash + "
          "1,96*EP")
    resultados = {}
    for nome, p in CENARIOS.items():
        s_, rho_, n_, D_, c_, d_, bq_, lam_, w_, dl_ = p
        bv = b_vies(D_, c_, d_, bq_, lam_)
        bw = w_ * dl_
        am = a_m_bound(*p)
        resultados[nome] = am
        print(f"   {nome:<22} b_viés={pct(bv)}  wash={pct(bw)}  "
              f"1,96EP={pct(Z * ep_amostragem(s_, rho_, n_))}  "
              f"a_m={pct(am)}/ano")
    print("   O otimista declarado (s=5%, rho=0 exato, n_ef=100 mil, "
          "D=0,10%/ano, lambda=0,98, wash quase zero) é o único "
          "canto que cabe — e exige correlação literalmente zero e "
          "cestas que divergem só 0,10%/ano, ou seja, assume quase "
          "tudo que faltava provar. Suavizar por T anos divide a "
          "amostragem por sqrt(T), mas não toca viés/wash: no "
          "central o piso viés+wash já é "
          f"{pct(b_vies(D, c, d, bq, lam) + w * delta)}/ano > teto "
          "do spread, logo horizonte nenhum salva o central.")
    print()

    print("5) WASH: QUANTO CUSTA MENTIR PARA O ÍNDICE")
    for nome, alvo in (("resíduo", ALVO_RESIDUO),
                       ("spread", ALVO_SPREAD)):
        w_need = alvo / 0.10
        ganho = SHARE_REF * Q_REF * alvo
        print(f"   Viés B={pct(alvo)}/ano com delta capado em "
              f"10%/ano exige w={pct(w_need, 2)} do peso; ganho do "
              f"atacante com f=30,8% de Q: f*Q*B = {num(ganho, 2)} "
              f"unidades/ano (Q={num(Q_REF, 0)}).")
    print("   Razão ganho/custo do wash = f*delta/(v*tau), com v = "
          "volume anual do índice em múltiplos de Q e tau = taxa por "
          "transação wash (declarados):")
    for f_atk in (0.01, 0.10, SHARE_REF):
        for dl_cap in (0.02, 0.10):
            tau_star = f_atk * dl_cap / 1.0     # v=1
            print(f"   f={pct(f_atk, 1)} de Q, delta<={pct(dl_cap, 0)}"
                  f"/ano, v=1: wash lucra se tau < {pct(tau_star, 3)}"
                  " por transação.")
    print("   Cotação sem liquidação tem tau~0: mentir é grátis. Com "
          "liquidação e tau=0,10% declarado, o atacante grande "
          "(f=30,8%, delta=10%) lucra 30,8x o custo. Estimador "
          "robusto (mediana) não salva: contaminação w desloca a "
          "mediana de ~1,253*w*s (w=1%, s=10% -> 0,125%/ano) e ainda "
          "infla a variância por pi/2. Fechar wash exige stake "
          "cortável do cotador com corte esperado > ganho — e o "
          "corte exige provar que o preço era falso, que é o "
          "problema do operador (opção A) outra vez, agora sobre "
          "preços de bens, onde 'falso' é ainda menos provável.")
    print()

    print("6) O QUE TERIA DE SER VERDADE (orçamento em terços iguais: "
          "amostragem / viés / wash, s=10%):")
    for nome, alvo in (("resíduo", ALVO_RESIDUO),
                       ("spread", ALVO_SPREAD)):
        terco = alvo / 3.0
        n = n_necessario(alvo, 2.0 * terco, 0.10, 0.0)
        rho_txt = f"{rho_teto(alvo, 2.0 * terco, 0.10):.2e}" \
            .replace(".", ",")
        print(f"   {nome}: cada canal <= {pct(terco)}/ano => "
              f"D <= {pct(2.0 * terco)}, w*delta <= {pct(terco)}, "
              f"n_ef >= {num(n, 0)} com rho=0, ou rho <= {rho_txt} "
              "com n infinito.")
    print()

    am_central = resultados["central honesto"]
    if am_central <= ALVO_RESIDUO:
        veredito = "PASSOU"
    elif am_central <= ALVO_SPREAD:
        veredito = "PASSOU COM RESSALVA"
    else:
        veredito = "REPROVOU"
    print("=" * 72)
    print(f"VEREDITO (critério pré-registrado): {veredito}")
    print(f"  Central honesto: a_m = {pct(am_central)}/ano — "
          f"{num(am_central / ALVO_RESIDUO)}x o teto do resíduo e "
          f"{num(am_central / ALVO_SPREAD)}x o teto do spread; nem o "
          f"maduro generoso ({pct(resultados['maduro generoso'])}/ano"
          ") cabe no spread. Só o canto otimista declarado "
          f"({pct(resultados['otimista declarado'])}/ano) cabe no "
          "resíduo, assumindo rho=0, n_ef=100 mil e D=0,10%/ano. "
          "O gargalo não é n: é que g_cesta (variação real da cesta) "
          "e mu são o mesmo número para o índice — amostragem "
          "encolhe, definição/composição/aderência/wash não.")
    print("  Próximo desenho nomeado — C-DERIVA-4, duas pernas: "
          "(i) material de decisão p/ o autor do projeto: aceitar a unidade-"
          "cesta como definição declarada (a_m definicional some, "
          "governança da cesta vira política monetária) vs manter a "
          "gênese e pagar o gap de denominação da C-DERIVA-1/2; "
          "(ii) protocolo forward pré-registrado p/ medir, quando "
          "houver preços internos reais, D entre cestas, rho, s, "
          "churn, lambda e custo de wash — com os tetos da seção 6 "
          "como critério. Sem (i) ou sem essas medições, índice "
          "interno não ancora mu dentro do orçamento.")
    print("  Limite honesto: s, rho, D, c, d, lambda, w, delta, v e "
          "tau são cenário declarado, não medição — não existe "
          "ainda preço interno real em NIV para medir. Isto não "
          "prova que D real seja 0,50%/ano; prova a estrutura e os "
          "tetos: quem defender o índice tem de defender números "
          "dentro da seção 6, e a divergência entre cestas "
          "defensáveis é um piso que n nenhum reduz.")


if __name__ == "__main__":
    main()
