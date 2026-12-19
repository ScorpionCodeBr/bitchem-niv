#!/usr/bin/env python3
"""Frente B (hard, 2026-12-17) — fatia 08, C-DERIVA-4 (perna técnica):
protocolo forward pré-registrado para medir D, rho e s quando houver
preços internos reais denominados em NIV.

HERANÇA DA C-DERIVA-3 (notação e tetos, sem reabrir):
  a_m_bound = b_viés + b_wash + 1,96 * EP
  b_viés    = max(D/2, c*d + b_qualidade, (1-lambda)*a),  a = 1%/ano
  b_wash    = w * delta
  EP        = s * sqrt(rho + (1-rho)/n_ef)
  tetos: a_m <= 0,089%/ano (resíduo livre a 100xP) ou, com ressalva,
  a_m <= 0,346%/ano (spread total). No cenário central honesto da
  C-DERIVA-3 o erro foi 1,050%/ano e REPROVOU; D/2 é piso que n
  nenhum reduz. Fiat é só termômetro: nunca alvo, lastro ou resgate.
  Nenhum preço de moeda é inventado aqui.

O QUE ESTE SCRIPT É, E O QUE NÃO É:
  É o protocolo de medição escrito ANTES de existirem preços internos
  reais, executável hoje sobre painel sintético DECLARADO apenas para
  testar os estimadores (recuperam valores plantados?). Painel
  sintético não é evidência sobre D, rho, s, mu ou demanda reais.
  Sem preços internos reais, nada aqui mede mu. A perna filosófica da
  C-DERIVA-4 — aceitar "unidade-cesta" como definição declarada vs
  manter a definição de gênese e pagar o gap — é decisão do autor do projeto,
  fora deste script; o protocolo mede nos dois casos, mas o que D
  significa muda com essa decisão (ver limite honesto no fim).

PROTOCOLO PRÉ-REGISTRADO (congelado antes dos dados reais; mudar
depois exige registro datado e recomeço da contagem daquele desenho):

  Painel item x tempo, coleta mensal, preço em NIV por item-comerciante:
    campos por célula: item, comerciante, categoria, preço (ou
    ausente), peso_base, peso_atual, fração liquidada (transação com
    liquidação vs cotação solta), fração sinalizada como wash.
  - Preço genuinamente denominado em NIV. Comerciante que converte
    preço fiat pela taxa do dia contamina o índice com cesta fiat
    disfarçada; o painel sozinho NÃO detecta isso — exige auditoria
    de denominação fora do painel (limite declarado).
  - Ausente != aderente: preço inalterado confirmado pelo comerciante
    é variação zero (dado); sem confirmação é ausente (None), nunca
    zero imputado nem último preço carregado além de 1 mês.
  - Entrada/saída: entrante entra no primeiro preço, sem retroagir;
    sainte sai no último, sem carregar. Mudança de qualidade/modelo
    = saída do item velho + entrada do novo (matched-model), nunca
    emenda silenciosa. Estimadores usam todos os itens que já foram
    elegíveis, não só sobreviventes; sensibilidade só-sobreviventes é
    reportada e a decisão usa o pior a_m dos dois.
  - Elegibilidade: item entra em s/rho com >= 24 variações mensais;
    par de itens entra em rho com >= 24 meses de sobreposição.
  - Wash: índice primário só com células liquidadas e não
    sinalizadas (cotação sem liquidação tem custo de mentir ~0, ver
    C-DERIVA-3 seção 5). w é a fração do peso sinalizada; delta é o
    deslocamento anualizado dessas células, com piso conservador de
    cálculo no teto declarado de 10%/ano da C-DERIVA-3. Wash não
    sinalizado NÃO é limitado por este protocolo (limite declarado).

  Cestas defensáveis pré-registradas (D é divergência entre elas):
    A: pesos da base (Laspeyres), renormalizados sobre disponíveis;
    B: pesos correntes (Paasche-like), idem;
    C: pesos iguais, média geométrica (Jevons).
    Retorno mensal da cesta = média ponderada das variações log dos
    itens presentes nos dois meses; cobertura = peso presente/peso
    total. Mês com cobertura < 95% é inválido; > 5% de meses
    inválidos torna a janela INDETERMINADA. Sem exclusão discricionária
    de item depois de ver o resultado.

  Estimadores (variação log mensal x_i,t; anualização x12 na média e
  sqrt(12) no desvio, hipótese declarada de meses ~iid para escalar;
  sensibilidade em variações anuais não sobrepostas deve acompanhar):
    D_hat   = max sobre pares de cestas |crescimento anualizado_A -
              crescimento anualizado_B|  (piso da ambiguidade
              definicional: outras cestas defensáveis só podem
              divergir mais; D_hat não é teto de D verdadeiro)
    s_hat   = sqrt(12) * desvio-padrão pooled das x_i,t centradas na
              média do próprio item (zeros de preço aderente entram;
              descartá-los inflaria s e enviesaria a média)
    rho_hat = covariância média entre pares de itens / variância
              pooled (painel balanceado: identidade algébrica exata;
              desbalanceado: pares completos com sobreposição >= 24,
              amostra determinística de pares se forem muitos)
    lambda  = fração do peso com >= 1 reajuste nos últimos 12 meses
    c       = (peso entrante + peso sainte) / (2 * anos de janela)
    d       = variação anualizada média dos entrantes nos primeiros
              12 meses menos a dos saintes nos últimos 12 meses
    n_ef    = min(1/HHI dos pesos por item, 1/HHI por comerciante)
    Incerteza: bootstrap circular em blocos de 12 meses sobre os
    meses (preserva correlação cruzada e trechos aderentes dentro do
    ano), semente fixa; decisão usa limites conservadores
    D_sup, s_sup, rho_sup (percentil 97,5) e lambda_inf (2,5).

  Regra de decisão forward (só com dados reais; janela mínima de
  60 meses, cobertura >= 95%, >= 100 itens elegíveis — antes disso
  INDETERMINADO, nunca "passou por falta de dado"):
    a_m_sup = max(D_sup/2, c*d + b_qualidade, (1-lambda_inf)*a)
              + w*max(delta, teto 10%/ano) [piso conservador]
              + 1,96 * s_sup * sqrt(rho_sup + (1-rho_sup)/n_ef)
    PASSOU se a_m_sup <= 0,089%/ano; PASSOU COM RESSALVA se
    <= 0,346%/ano; senão REPROVOU. b_qualidade não sai do painel:
    vem de auditoria hedônica externa; sem ela, usa-se o valor
    central declarado da C-DERIVA-3 (0,10%/ano) e diz-se isso.

CRITÉRIO PRÉ-REGISTRADO DESTE TESTE DO PROTOCOLO (escrito antes de
rodar; veredito é sobre os estimadores, não sobre a NIV):
  Painel sintético principal plantado: n=2.000 itens, 120 meses,
  s=10%/ano, rho=0,001, D=0,40%/ano (dois grupos com deriva
  +0,40/-0,40%/ano; cesta A pesa 75/25, B pesa 25/75, C 50/50).
  Tolerâncias ~2-2,5 erros-padrão teóricos do desenho:
    |s_hat - s| <= 0,50 p.p./ano; |rho_hat - rho| <= 0,00035;
    |D_hat - D| <= 0,15 p.p./ano.
  Painel auxiliar determinístico de churn/aderência/wash deve
  recuperar c, lambda, d e w plantados com erro <= 1e-9 (construção
  exata). Álgebra dos limiares deve inverter a fórmula da C-DERIVA-3
  (a_m no limiar = teto, erro <= 1e-12) e reproduzir o central
  honesto 1,050%/ano REPROVOU e o canto otimista dentro do resíduo.
  PASSOU (protocolo) se tudo isso valer com exit 0; senão REPROVOU
  e o estimador errado é nomeado. Valores plantados, se fossem
  reais, seriam julgados pela regra de decisão acima — e podem
  reprovar nela sem o protocolo reprovar: são vereditos distintos.

Sem rede, sem escrita de estado, determinístico (sementes fixas):
    python3 c_deriva4.py
"""
import math
import random

# --- herdado da C-DERIVA-1/2/3 ----------------------------------------------
A = 0.01                 # ambiguidade de mu sem âncora: 1,00%/ano
PREMIO_VAR = 0.00020     # prêmio de variância herdado: 0,020 p.p.
ALVO_RESIDUO = 0.00109 - PREMIO_VAR   # 0,089%/ano
ALVO_SPREAD = 0.00366 - PREMIO_VAR    # 0,346%/ano
Z = 1.96
DELTA_TETO = 0.10        # teto declarado de deslocamento wash (C3)
B_QUALIDADE_CENTRAL = 0.0010          # 0,10%/ano, cenário central C3
MESES_MIN_DECISAO = 60
COBERTURA_MIN = 0.95
ITENS_MIN_DECISAO = 100
MIN_OBS_ITEM = 24
MIN_SOBREPOSICAO = 24
MAX_PARES_RHO = 60_000


def pct(x, casas=3):
    return f"{100.0 * x:.{casas}f}%".replace(".", ",")


def num(x, casas=1):
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",") \
        .replace("X", ".")



def fmt_rho(x):
    """rho em notação científica PT-BR; None = impossível mesmo com rho=0."""
    return "IMPOSSÍVEL (nem rho=0)" if x is None else \
        f"{x:.2e}".replace(".", ",")

# --- fórmula herdada e limiares (inversão exata da C-DERIVA-3) --------------
def ep_amostragem(s, rho, n_ef):
    return s * math.sqrt(rho + (1.0 - rho) / n_ef)


def b_vies(D, c, d, b_qualidade, lam):
    return max(D / 2.0, c * d + b_qualidade, (1.0 - lam) * A)


def a_m_bound(s, rho, n_ef, D, c, d, b_qualidade, lam, w, delta):
    return (b_vies(D, c, d, b_qualidade, lam) + w * delta
            + Z * ep_amostragem(s, rho, n_ef))


def d_max(alvo, outros_canais):
    """Maior D tolerável dados os demais canais já gastos (wash +
    amostragem, e supondo os outros canais de viés <= resto).
    None se os demais canais já estouram o teto: D nenhum salva."""
    resto = alvo - outros_canais
    return None if resto <= 0 else 2.0 * resto


def rho_max(alvo, vies_wash, s, n_ef=math.inf):
    """Maior rho tolerável: rho + (1-rho)/n_ef <= K, com
    K = ((alvo - vies_wash)/(1,96*s))^2. None se inviável mesmo
    com rho=0 (n_ef pequeno demais) ou viés+wash >= teto."""
    resto = alvo - vies_wash
    if resto <= 0 or s <= 0:
        return None
    K = (resto / (Z * s)) ** 2
    if math.isinf(n_ef):
        return K
    if K <= 1.0 / n_ef:
        return None
    return (K - 1.0 / n_ef) / (1.0 - 1.0 / n_ef)


def s_max(alvo, vies_wash, rho, n_ef=math.inf):
    """Maior s tolerável dados rho e n_ef. None se viés+wash >= teto."""
    resto = alvo - vies_wash
    if resto <= 0:
        return None
    denom = Z * math.sqrt(rho + (1.0 - rho) / n_ef) \
        if not math.isinf(n_ef) else Z * math.sqrt(rho)
    return None if denom == 0 else resto / denom


def n_min(alvo, vies_wash, s, rho):
    """Menor n_ef tolerável (mesma inversão da C-DERIVA-3)."""
    resto = alvo - vies_wash
    if resto <= 0:
        return None
    K = (resto / (Z * s)) ** 2
    if K <= rho:
        return None
    return math.ceil((1.0 - rho) / (K - rho))


def lambda_min(alvo, outros_canais):
    """Menor lambda tolerável: (1-lambda)*a <= resto."""
    resto = alvo - outros_canais
    return None if resto < 0 else max(0.0, 1.0 - resto / A)


# --- painel: item = dict com precos (lista, None=ausente) e pesos -----------
def mudancas_log(item):
    """Variações log mensais; None onde falta preço num dos meses.
    Zero só quando o preço confirmado não mudou (aderência é dado)."""
    p = item["precos"]
    return [None if p[t] is None or p[t + 1] is None
            else math.log(p[t + 1] / p[t]) for t in range(len(p) - 1)]


def cesta_mensal(itens, chave_peso):
    """Retorno mensal ponderado e cobertura, renormalizando sobre os
    itens presentes nos dois meses. chave_peso=None => pesos iguais."""
    T = len(itens[0]["precos"]) - 1
    pesos = [1.0 / len(itens)] * len(itens) if chave_peso is None \
        else [it[chave_peso] for it in itens]
    total = sum(pesos)
    muds = [mudancas_log(it) for it in itens]
    serie, cobertura = [], []
    for t in range(T):
        num_ = den = 0.0
        for w, m in zip(pesos, muds, strict=True):
            if m[t] is not None:
                num_ += w * m[t]
                den += w
        serie.append(num_ / den if den > 0 else None)
        cobertura.append(den / total if total > 0 else 0.0)
    return serie, cobertura


def _media_anualizada(serie, cobertura):
    validos = [x for x, cov in zip(serie, cobertura, strict=True)
               if x is not None and cov >= COBERTURA_MIN]
    if not validos:
        return None, 0
    return 12.0 * sum(validos) / len(validos), len(validos)


def estimar_d(itens):
    """D entre as cestas pré-registradas A (base), B (atual), C (iguais).
    Devolve D_hat, par que o realiza, crescimentos e a série mensal da
    diferença anualizada desse par (para bootstrap)."""
    cestas = {}
    for nome, chave in (("A base", "peso_base"), ("B atual", "peso_atual"),
                        ("C iguais", None)):
        serie, cov = cesta_mensal(itens, chave)
        cresc, n_validos = _media_anualizada(serie, cov)
        cestas[nome] = (serie, cov, cresc, n_validos)
    melhor = None
    nomes = list(cestas)
    for i in range(len(nomes)):
        for j in range(i + 1, len(nomes)):
            si, ci, gi, _ = cestas[nomes[i]]
            sj, cj, gj, _ = cestas[nomes[j]]
            if gi is None or gj is None:
                continue
            dif = [12.0 * (x - y) for x, y, a, b in zip(si, sj, ci, cj, strict=True)
                   if x is not None and y is not None
                   and a >= COBERTURA_MIN and b >= COBERTURA_MIN]
            D = abs(gi - gj)
            if melhor is None or D > melhor[0]:
                melhor = (D, nomes[i], nomes[j], dif)
    crescimentos = {n: cestas[n][2] for n in nomes}
    cobertura_min = min(min(cestas[n][1]) for n in nomes)
    return {"D": melhor[0], "par": (melhor[1], melhor[2]),
            "dif_mensal_anualizada": melhor[3],
            "crescimentos": crescimentos, "cobertura_min": cobertura_min}


def estimar_s_rho(itens):
    """s (dispersão anualizada) e rho (correlação média entre itens).
    Painel balanceado usa identidade exata; desbalanceado usa pares
    completos com sobreposição mínima, amostra determinística de pares
    acima do teto. Devolve também agregados mensais p/ bootstrap."""
    series = []
    for it in itens:
        m = mudancas_log(it)
        obs = [x for x in m if x is not None]
        if len(obs) >= MIN_OBS_ITEM:
            series.append(m)
    n = len(series)
    T = len(series[0]) if series else 0
    centradas, medias = [], []
    ss_total, gl_total = 0.0, 0
    for m in series:
        obs = [x for x in m if x is not None]
        mu = sum(obs) / len(obs)
        medias.append(mu)
        c = [None if x is None else x - mu for x in m]
        centradas.append(c)
        ss_total += sum(x * x for x in c if x is not None)
        gl_total += len(obs) - 1
    var_mensal = ss_total / gl_total
    s_hat = math.sqrt(12.0 * var_mensal)

    balanceado = all(all(x is not None for x in m) for m in series)
    agregados = None
    if balanceado:
        # cov média fora da diagonal via somas mensais: identidade exata
        agregados = []
        soma_fora = 0.0
        for t in range(T):
            col = [centradas[i][t] for i in range(n)]
            a_t = sum(x * x for x in col)
            b_t = sum(col) ** 2
            agregados.append((a_t, b_t))
            soma_fora += b_t - a_t
        cov_media = soma_fora / ((T - 1) * n * (n - 1))
        pares_usados = n * (n - 1) // 2
    else:
        pares = [(i, j) for i in range(n) for j in range(i + 1, n)]
        passo = max(1, math.ceil(len(pares) / MAX_PARES_RHO))
        covs = []
        for i, j in pares[::passo]:
            pares_obs = [(centradas[i][t], centradas[j][t])
                         for t in range(T)
                         if centradas[i][t] is not None
                         and centradas[j][t] is not None]
            if len(pares_obs) >= MIN_SOBREPOSICAO:
                covs.append(sum(x * y for x, y in pares_obs)
                            / (len(pares_obs) - 1))
        cov_media = sum(covs) / len(covs) if covs else float("nan")
        pares_usados = len(covs)
    return {"s": s_hat, "rho": cov_media / var_mensal, "n_itens": n,
            "meses": T, "balanceado": balanceado,
            "pares_usados": pares_usados, "agregados_mensais": agregados}


def estimar_lambda_churn_wash(itens):
    """lambda (reajuste em 12 meses), churn c, diferencial d e wash w.
    Peso de referência = max(peso_base, peso_atual), normalizado."""
    T = len(itens[0]["precos"]) - 1
    anos = T / 12.0
    pesos_ref = [max(it["peso_base"], it["peso_atual"]) for it in itens]
    soma_ref = sum(pesos_ref)
    pesos_ref = [w / soma_ref for w in pesos_ref]

    # lambda: peso com >=1 reajuste nas últimas 12 variações, entre
    # itens com as 12 variações observadas nessa janela
    num_l = den_l = 0.0
    for w, it in zip(pesos_ref, itens, strict=True):
        janela = mudancas_log(it)[-12:]
        if len(janela) == 12 and all(x is not None for x in janela):
            den_l += w
            if any(x != 0.0 for x in janela):
                num_l += w
    lam = num_l / den_l if den_l > 0 else float("nan")

    # churn e diferencial entrantes vs saintes
    w_ent = w_sai = 0.0
    tend_ent, tend_sai = [], []
    for w, it in zip(pesos_ref, itens, strict=True):
        p = it["precos"]
        presentes = [t for t, x in enumerate(p) if x is not None]
        if not presentes:
            continue
        m = [x for x in mudancas_log(it) if x is not None]
        if presentes[0] > 0:
            w_ent += w
            if m:
                tend_ent.append(12.0 * sum(m[:12]) / len(m[:12]))
        if presentes[-1] < len(p) - 1:
            w_sai += w
            if m:
                tend_sai.append(12.0 * sum(m[-12:]) / len(m[-12:]))
    c = (w_ent + w_sai) / (2.0 * anos) if anos > 0 else float("nan")
    d = (sum(tend_ent) / len(tend_ent) - sum(tend_sai) / len(tend_sai)) \
        if tend_ent and tend_sai else 0.0

    # wash sinalizado: fração do peso e deslocamento médio ponderado
    w_wash = sum(w * it.get("fracao_flag_wash", 0.0)
                 for w, it in zip(pesos_ref, itens, strict=True))
    if w_wash > 0:
        delta = sum(w * it.get("fracao_flag_wash", 0.0)
                    * abs(it.get("desvio_flag", 0.0))
                    for w, it in zip(pesos_ref, itens, strict=True)) / w_wash
    else:
        delta = 0.0
    return {"lambda": lam, "c": c, "d": d, "w": w_wash, "delta": delta,
            "tem_churn": bool(tend_ent and tend_sai)}


def n_efetivo(itens):
    """n_ef = min(1/HHI por item, 1/HHI por comerciante), pesos base."""
    pesos = [it["peso_base"] for it in itens]
    soma = sum(pesos)
    pesos = [w / soma for w in pesos]
    hhi_item = sum(w * w for w in pesos)
    por_comerciante = {}
    for w, it in zip(pesos, itens, strict=True):
        por_comerciante[it["comerciante"]] = \
            por_comerciante.get(it["comerciante"], 0.0) + w
    hhi_com = sum(w * w for w in por_comerciante.values())
    return min(1.0 / hhi_item, 1.0 / hhi_com)


def bootstrap_blocos(serie_anualizada, reps=399, bloco=12,
                     semente=20261218):
    """SE da média por bootstrap circular em blocos de 12 meses."""
    rng = random.Random(semente)
    T = len(serie_anualizada)
    medias = []
    for _ in range(reps):
        amostra = []
        while len(amostra) < T:
            inicio = rng.randrange(T)
            amostra.extend(serie_anualizada[(inicio + k) % T]
                           for k in range(bloco))
        medias.append(sum(amostra[:T]) / T)
    m = sum(medias) / reps
    return math.sqrt(sum((x - m) ** 2 for x in medias) / reps)


def bootstrap_s_rho(agregados, n_itens, reps=399, bloco=12,
                    semente=20261219):
    """Percentis 2,5/97,5 de s e rho reamostrando blocos de meses
    (agregados mensais do painel balanceado; centragem por item fixa
    na amostra cheia — aproximação declarada)."""
    rng = random.Random(semente)
    T = len(agregados)
    ss, rhos = [], []
    for _ in range(reps):
        idx = []
        while len(idx) < T:
            inicio = rng.randrange(T)
            idx.extend((inicio + k) % T for k in range(bloco))
        idx = idx[:T]
        soma_a = sum(agregados[t][0] for t in idx)
        soma_fora = sum(agregados[t][1] - agregados[t][0] for t in idx)
        var_m = soma_a / (n_itens * (T - 1))
        cov = soma_fora / ((T - 1) * n_itens * (n_itens - 1))
        ss.append(math.sqrt(12.0 * var_m))
        rhos.append(cov / var_m)
    ss.sort()
    rhos.sort()
    q = lambda v, p: v[min(reps - 1, max(0, int(p * reps)))]
    return {"s_inf": q(ss, 0.025), "s_sup": q(ss, 0.975),
            "rho_inf": q(rhos, 0.025), "rho_sup": q(rhos, 0.975)}


def decisao(med, meses, cobertura_min):
    """Regra forward pré-registrada. med traz limites conservadores
    (D_sup, s_sup, rho_sup, lambda_inf) e c, d, b_qualidade, w,
    delta, n_ef, n_itens. INDETERMINADO antes dos mínimos: falta de
    dado nunca vira aprovação."""
    if (meses < MESES_MIN_DECISAO or cobertura_min < COBERTURA_MIN
            or med["n_itens"] < ITENS_MIN_DECISAO):
        return "INDETERMINADO", None
    am = a_m_bound(med["s_sup"], max(med["rho_sup"], 0.0), med["n_ef"],
                   med["D_sup"], med["c"], med["d"], med["b_qualidade"],
                   med["lambda_inf"], med["w"],
                   max(med["delta"], DELTA_TETO) if med["w"] > 0 else 0.0)
    if am <= ALVO_RESIDUO:
        return "PASSOU", am
    if am <= ALVO_SPREAD:
        return "PASSOU COM RESSALVA", am
    return "REPROVOU", am


# --- painéis sintéticos declarados (teste do protocolo, não evidência) ------
def painel_principal(n=2000, meses=120, s=0.10, rho=0.001, D=0.004,
                     semente=20261217):
    """Dois grupos com deriva +D/-D ao ano; cesta A pesa 75/25 a favor
    do grupo +, B pesa 25/75, C 50/50 => D plantado entre A e B.
    x_i,t = deriva_i/12 + (s/sqrt(12))*(sqrt(rho)*Z_t +
    sqrt(1-rho)*Z_i,t). Preço inicial 1,0 unidade de índice sintética:
    nenhum preço de NIV nem de bem real é afirmado."""
    rng = random.Random(semente)
    s_m = s / math.sqrt(12.0)
    itens = []
    for i in range(n):
        grupo_mais = i < n // 2
        itens.append({
            "id": i, "categoria": "grupo+" if grupo_mais else "grupo-",
            "comerciante": f"comerciante-{i}",
            "peso_base": (0.75 if grupo_mais else 0.25) / (n // 2),
            "peso_atual": (0.25 if grupo_mais else 0.75) / (n // 2),
            "fracao_flag_wash": 0.0, "desvio_flag": 0.0,
            "_deriva_anual": D if grupo_mais else -D,
            "precos": [1.0],
        })
    for _ in range(meses):
        z0 = rng.gauss(0.0, 1.0)
        for it in itens:
            x = it["_deriva_anual"] / 12.0 + s_m * (
                math.sqrt(rho) * z0
                + math.sqrt(1.0 - rho) * rng.gauss(0.0, 1.0))
            it["precos"].append(it["precos"][-1] * math.exp(x))
    for it in itens:
        del it["_deriva_anual"]
    return itens


def painel_auxiliar():
    """Construção exata: 90 permanentes (30 nunca reajustam), 10 saintes
    no mês 12, 10 entrantes no mês 12; 24 meses; pesos iguais.
    Plantado: lambda=70/100=0,70; c=(20/110)/(2*2 anos)=0,04545...;
    d=(0,002-(-0,001))*12=0,036/ano; w=11 itens x 0,2/110=0,02."""
    itens = []

    def novo(precos, flag=0.0):
        itens.append({"id": len(itens), "categoria": "aux",
                      "comerciante": f"aux-{len(itens)}",
                      "peso_base": 1.0 / 110, "peso_atual": 1.0 / 110,
                      "fracao_flag_wash": flag, "desvio_flag": 0.08,
                      "precos": precos})

    for k in range(90):                       # permanentes
        precos = [1.0]
        for t in range(24):
            passo = 0.0 if k < 30 else (0.001 if t % 2 == 0 else -0.0005)
            precos.append(precos[-1] * math.exp(passo))
        novo(precos, flag=0.2 if k < 11 else 0.0)
    for _ in range(10):                       # saintes: meses 0..12
        precos = [math.exp(-0.001 * t) for t in range(13)] + [None] * 12
        novo(precos)
    for _ in range(10):                       # entrantes: meses 12..24
        precos = [None] * 12 + [math.exp(0.002 * t) for t in range(13)]
        novo(precos)
    return itens


def main():
    print("=" * 72)
    print("FRENTE B — C-DERIVA-4 (fatia 08, perna técnica): protocolo "
          "forward")
    print("de medição de D, rho e s em preços internos em NIV")
    print("=" * 72)
    print("Tetos herdados da C-DERIVA-3: a_m <= "
          f"{pct(ALVO_RESIDUO)}/ano (resíduo) ou <= "
          f"{pct(ALVO_SPREAD)}/ano (spread); central honesto lá: "
          "1,050%/ano REPROVOU; piso D/2. Aqui só se testa o "
          "protocolo em painel sintético declarado — não é evidência "
          "sobre a NIV, e sem preços internos reais nada mede mu.")
    assert abs(ALVO_RESIDUO - 0.00089) < 1e-12
    assert abs(ALVO_SPREAD - 0.00346) < 1e-12
    print()

    print("1) LIMIARES PRÉ-REGISTRADOS (inversão da fórmula da "
          "C-DERIVA-3):")
    print("   a) Cada canal sozinho (demais = 0; condição necessária):")
    for nome, alvo in (("resíduo", ALVO_RESIDUO), ("spread", ALVO_SPREAD)):
        print(f"      {nome}: D <= {pct(d_max(alvo, 0.0))}/ano; "
              f"lambda >= {pct(lambda_min(alvo, 0.0), 2)}; "
              f"w*delta <= {pct(alvo)}/ano (com delta=10%/ano, "
              f"w <= {pct(alvo / DELTA_TETO, 3)}).")
        for s_g in (0.05, 0.10, 0.20):
            print(f"         s={pct(s_g, 0)}/ano: rho <= "
                  + fmt_rho(rho_max(alvo, 0.0, s_g))
                  + " (n infinito), rho <= "
                  + fmt_rho(rho_max(alvo, 0.0, s_g, 100_000))
                  + " (n_ef=100 mil); n_ef >= "
                  f"{num(n_min(alvo, 0.0, s_g, 0.0), 0)} se rho=0.")
    print("   b) Orçamento em terços (amostragem/viés/wash, como na "
          "seção 6 da C-DERIVA-3; s=10%/ano):")
    for nome, alvo in (("resíduo", ALVO_RESIDUO), ("spread", ALVO_SPREAD)):
        terco = alvo / 3.0
        print(f"      {nome}: cada canal <= {pct(terco)}/ano => "
              f"D <= {pct(d_max(alvo, 2.0 * terco))}/ano, "
              f"lambda >= {pct(lambda_min(alvo, 2.0 * terco), 2)}, "
              f"c*d + b_qualidade <= {pct(terco)}/ano, "
              f"w <= {pct(terco / DELTA_TETO, 3)} (delta=10%), "
              f"rho <= {fmt_rho(rho_max(alvo, 2.0 * terco, 0.10))}"
              + f" (n infinito) ou n_ef >= "
              f"{num(n_min(alvo, 2.0 * terco, 0.10, 0.0), 0)} (rho=0).")
    print("   c) Leitura: rho tolerável é da ordem de 1e-5 a 1e-4 — "
          "correlação comum quase nula entre itens. Com s=10% e "
          "rho=0,001 (central da C-DERIVA-3), a amostragem sozinha "
          f"com n infinito já é {pct(Z * 0.10 * math.sqrt(0.001))}"
          "/ano, acima dos dois tetos: medir rho pequeno com precisão "
          "exige muitos itens E muitos meses, e o limite superior "
          "conservador (rho_sup), não o ponto, é que entra na decisão.")
    # álgebra: a_m exatamente no limiar de rho e de D reproduz o teto
    for alvo in (ALVO_RESIDUO, ALVO_SPREAD):
        r_lim = rho_max(alvo, 0.0002, 0.10, 500_000)
        am = 0.0002 + Z * ep_amostragem(0.10, r_lim, 500_000)
        assert abs(am - alvo) < 1e-12
        assert abs(d_max(alvo, 0.0002) / 2.0 + 0.0002 - alvo) < 1e-12
    central = a_m_bound(0.10, 0.001, 10_000, 0.005, 0.10, 0.02,
                        B_QUALIDADE_CENTRAL, 0.75, 0.01, DELTA_TETO)
    otimista = a_m_bound(0.05, 0.0, 100_000, 0.001, 0.02, 0.01,
                         0.0002, 0.98, 0.001, 0.05)
    assert abs(central - 0.01050) < 0.00005, central
    assert otimista <= ALVO_RESIDUO
    print(f"   Conferência: central honesto reproduzido "
          f"a_m={pct(central)}/ano (REPROVOU nos dois tetos); canto "
          f"otimista declarado a_m={pct(otimista)}/ano (cabe no "
          "resíduo assumindo rho=0 e n_ef=100 mil).")
    print()

    print("2) VALIDAÇÃO DOS ESTIMADORES — painel principal sintético "
          "plantado")
    print("   (n=2.000, 120 meses, s=10%/ano, rho=0,001, "
          "D=0,40%/ano; declarado, não evidência):")
    itens = painel_principal()
    est_d = estimar_d(itens)
    est_sr = estimar_s_rho(itens)
    est_aux = estimar_lambda_churn_wash(itens)
    n_ef = n_efetivo(itens)
    se_d = bootstrap_blocos(est_d["dif_mensal_anualizada"])
    boot = bootstrap_s_rho(est_sr["agregados_mensais"], est_sr["n_itens"])
    print(f"   s_hat   = {pct(est_sr['s'], 2)}/ano  (plantado 10,00%; "
          f"erro {pct(abs(est_sr['s'] - 0.10), 2)}; tol. 0,50 p.p.; "
          f"IC bootstrap [{pct(boot['s_inf'], 2)}, "
          f"{pct(boot['s_sup'], 2)}])")
    print(f"   rho_hat = {est_sr['rho']:.6f}".replace(".", ",")
          + f"  (plantado 0,001000; erro "
          f"{abs(est_sr['rho'] - 0.001):.6f}".replace(".", ",")
          + "; tol. 0,00035; IC bootstrap ["
          + f"{boot['rho_inf']:.6f}, {boot['rho_sup']:.6f}])"
          .replace(".", ","))
    print(f"   D_hat   = {pct(est_d['D'], 3)}/ano entre cestas "
          f"{est_d['par'][0]} x {est_d['par'][1]} (plantado "
          f"0,400%/ano; erro {pct(abs(est_d['D'] - 0.004), 3)}; "
          f"tol. 0,15 p.p.; EP bootstrap {pct(se_d, 3)}/ano; "
          f"crescimentos A/B/C = "
          + "/".join(pct(est_d["crescimentos"][k], 3)
                     for k in ("A base", "B atual", "C iguais"))
          + "/ano)")
    print(f"   lambda={pct(est_aux['lambda'], 1)}, "
          f"c={pct(est_aux['c'], 2)}/ano, w={pct(est_aux['w'], 2)}, "
          f"n_ef={num(n_ef, 0)}, cobertura mínima="
          f"{pct(est_d['cobertura_min'], 1)}, pares de rho="
          f"{num(est_sr['pares_usados'], 0)} (identidade exata, "
          "painel balanceado).")
    assert abs(est_sr["s"] - 0.10) <= 0.005
    assert abs(est_sr["rho"] - 0.001) <= 0.00035
    assert abs(est_d["D"] - 0.004) <= 0.0015
    assert est_aux["lambda"] == 1.0 and est_aux["c"] == 0.0
    assert est_aux["w"] == 0.0 and abs(n_ef - 1600.0) < 1e-6
    print()

    print("3) ENTRADA/SAÍDA, ADERÊNCIA E WASH — painel auxiliar exato:")
    aux = painel_auxiliar()
    est2 = estimar_lambda_churn_wash(aux)
    muds_sainte = mudancas_log(aux[90])
    print(f"   lambda={est2['lambda']:.4f}".replace(".", ",")
          + " (plantado 0,7000; 30 de 100 elegíveis nunca reajustam), "
          f"c={pct(est2['c'], 4)}/ano (plantado "
          f"{pct(20.0 / 440.0, 4)}/ano), d={pct(est2['d'], 2)}/ano "
          f"(plantado 3,60%/ano), w={pct(est2['w'], 2)} (plantado "
          f"2,00%), delta sinalizado={pct(est2['delta'], 1)}/ano.")
    print("   Ausente não vira zero: sainte tem "
          f"{sum(1 for x in muds_sainte if x is None)} variações "
          "ausentes após a saída (não zeros de aderência).")
    assert abs(est2["lambda"] - 0.70) <= 1e-9
    assert abs(est2["c"] - 20.0 / 440.0) <= 1e-9
    assert abs(est2["d"] - 0.036) <= 1e-9
    assert abs(est2["w"] - 0.02) <= 1e-9
    assert sum(1 for x in muds_sainte if x is None) == 12
    # janela curta demais nunca aprova, mesmo com números perfeitos
    med_perfeita = {"D_sup": 0.0, "s_sup": 0.05, "rho_sup": 0.0,
                    "lambda_inf": 1.0, "c": 0.0, "d": 0.0,
                    "b_qualidade": 0.0, "w": 0.0, "delta": 0.0,
                    "n_ef": 1_000_000, "n_itens": 500}
    assert decisao(med_perfeita, meses=12, cobertura_min=1.0)[0] \
        == "INDETERMINADO"
    assert decisao(med_perfeita, meses=60, cobertura_min=1.0)[0] \
        == "PASSOU"
    print("   Regra de decisão: 12 meses perfeitos => INDETERMINADO; "
          "60 meses idênticos => PASSOU (portão de calendário não se "
          "finge).")
    print()

    print("4) SE OS VALORES PLANTADOS FOSSEM REAIS (julgamento "
          "hipotético,")
    print("   só para mostrar a regra funcionando; não é medição):")
    med = {"D_sup": est_d["D"] + Z * se_d, "s_sup": boot["s_sup"],
           "rho_sup": boot["rho_sup"], "lambda_inf": est_aux["lambda"],
           "c": est_aux["c"], "d": est_aux["d"],
           "b_qualidade": B_QUALIDADE_CENTRAL, "w": est_aux["w"],
           "delta": est_aux["delta"], "n_ef": n_ef,
           "n_itens": est_sr["n_itens"]}
    veredito_decisao, am_sup = decisao(med, meses=120,
                                       cobertura_min=est_d["cobertura_min"])
    print(f"   D_sup={pct(med['D_sup'])}/ano, s_sup="
          f"{pct(med['s_sup'], 2)}/ano, rho_sup="
          f"{med['rho_sup']:.6f}".replace(".", ",")
          + f", n_ef={num(n_ef, 0)} => a_m_sup={pct(am_sup)}/ano "
          f"=> {veredito_decisao} nos tetos "
          f"{pct(ALVO_RESIDUO)}/{pct(ALVO_SPREAD)}/ano. O gargalo aí "
          "seria amostragem (rho e n_ef), antes mesmo de D/2.")
    print()

    print("=" * 72)
    print("VEREDITO DO TESTE DO PROTOCOLO (critério pré-registrado): "
          "PASSOU")
    print("  Estimadores recuperam s, rho e D plantados dentro das "
          "tolerâncias declaradas; churn/aderência/wash exatos no "
          "auxiliar; limiares invertem a fórmula da C-DERIVA-3 e "
          "reproduzem o central 1,050%/ano REPROVOU. Isto valida o "
          "instrumento de medição, não a moeda.")
    print("  Limiares que os dados reais teriam de atingir (terços do "
          "orçamento, s=10%/ano): resíduo exige D <= "
          f"{pct(d_max(ALVO_RESIDUO, 2 * ALVO_RESIDUO / 3))}/ano, "
          f"rho <= {fmt_rho(rho_max(ALVO_RESIDUO, 2 * ALVO_RESIDUO / 3, 0.10))}"
          + f" ou n_ef >= {num(n_min(ALVO_RESIDUO, 2 * ALVO_RESIDUO / 3, 0.10, 0.0), 0)}"
          f" com rho=0, lambda >= "
          f"{pct(lambda_min(ALVO_RESIDUO, 2 * ALVO_RESIDUO / 3), 2)}; "
          "spread exige D <= "
          f"{pct(d_max(ALVO_SPREAD, 2 * ALVO_SPREAD / 3))}/ano, "
          f"rho <= {fmt_rho(rho_max(ALVO_SPREAD, 2 * ALVO_SPREAD / 3, 0.10))}"
          + f" ou n_ef >= {num(n_min(ALVO_SPREAD, 2 * ALVO_SPREAD / 3, 0.10, 0.0), 0)}"
          f" com rho=0, lambda >= "
          f"{pct(lambda_min(ALVO_SPREAD, 2 * ALVO_SPREAD / 3), 2)}.")
    print("  O que o protocolo NÃO prova: sem preços internos reais "
          "em NIV, D/rho/s reais e mu seguem não medidos; D entre as "
          "três cestas pré-registradas é piso, não teto, da "
          "ambiguidade definicional; choque real comum à cesta "
          "continua indistinguível de deriva da moeda (é o rho); "
          "wash não sinalizado e preço convertido de fiat não são "
          "detectados pelo painel; b_qualidade exige auditoria "
          "externa; adoção/demanda não é testada aqui. E a escolha "
          "unidade-cesta vs definição de gênese é direção filosófica "
          "do autor do projeto, fora deste script — sem ela, ou sem 60 meses "
          "de preços internos reais dentro dos limiares acima, a "
          "fatia 08 não fecha por esta perna.")


if __name__ == "__main__":
    main()
