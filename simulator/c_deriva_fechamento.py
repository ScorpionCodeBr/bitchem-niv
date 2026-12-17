#!/usr/bin/env python3
"""Fatia 08 — fechamento da deriva sem esperar o mundo (2026-12-17).

Ordem do autor do projeto (2026-12-17 06:40 -03): terminar sem esperar o mundo;
"só pesquisa e código" — o que só tempo real provaria vira limite pós-v1.0,
nunca trava. Fiat só termômetro;
nenhum preço de moeda inventado.

DIAGNÓSTICO HERDADO (C-DERIVA-1/2/3, cenário declarado, não medição):
  - mu (deriva do poder de compra vs a gênese) não é identificado por
    sinal interno: premium e índice de cesta observam -mu + g_cesta.
  - Sem desenho: compensação de ambiguidade comp = 1,020%/ano sobre o
    principal denominado (a=1%/ano, sigma=2%/ano, gama=2), gap
    2,040%/ano — 9,4x o resíduo livre a 100xP (0,109% de Q/ano).
  - Cláusula 50/50 indexada a índice interno: 0,631%/ano, e depende de
    medir mu com erro de 0,25%/ano que a C-DERIVA-3 não sustentou
    (erro central honesto do índice: 1,050%/ano).
  - Cesta-como-definição apaga D/2 por definição, mas troca a tese
    ("sem cesta como alvo", SPEC-v1) por governança de cesta =
    política monetária, sem desenho de governança e com o custo de
    computar/defender o índice (wash etc.) da C-DERIVA-3.

DESENHO ADOTADO — denominação rolante com reajuste trimestral a par
(CRTP) + teto de estoque subsidiado + prêmio explícito do excedente:
  1. Contrato longo denominado em NIV só existe registrado com
     reajuste a cada tau=90 dias: a taxa flutua para a taxa de mercado
     liquidada do sistema (tomador/sNIV, observável em liquidações
     internas — não é índice de bens, não é fiat, não é cesta-alvo) e
     AMBAS as partes podem encerrar a par em cada reajuste, com
     coortes mensais escalonadas (no máximo 1/3 do estoque registrado
     pode sair por mês). Encerramento é contra a contraparte, nunca
     garantia do sistema: quem não refinancia cai na waterfall de
     liquidação já especificada.
  2. Por que contorna sem medir mu: ninguém precisa provar mu a um
     oráculo. Cada parte observa o próprio poder de compra realizado
     no trimestre e decide ficar, renegociar pela taxa de mercado ou
     sair a par. A ambiguidade de NÍVEL de mu (a=1%/ano) só fica
     travada no primeiro trimestre; depois, a taxa de mercado já
     incorpora a deriva média realizada e o resíduo de ambiguidade é
     a divergência entre a cesta da parte e a cesta média do mercado,
     limitada por D/2 (piso minimax da C-DERIVA-3, D=0,50%/ano no
     cenário central herdado). Inovação sigma continua cobrando o
     prêmio de variância de sempre. Se mu mudar de regime, cada salto
     reimpõe um trimestre de ambiguidade de nível — quantificado.
  3. Quem paga, com teto: o sistema subsidia a compensação só até o
     resíduo livre (0,043% de Q/ano a 38xP; 0,109% a 100xP), o que
     define um teto de estoque denominado subsidiado
     f_max = resíduo / comp. Acima do teto, quem denomina longo paga
     prêmio explícito igual a comp sobre o excedente, para um fundo
     de deriva; o fundo paga a compensação até o saldo (nunca fica
     negativo; falta é do credor, declarada). O ledger nunca paga
     além do resíduo, qualquer que seja mu — o risco de deriva vira
     preço explícito de quem denomina, não ameaça ao sistema.
  4. O que NÃO se promete (limite pós-v1.0 declarado): estabilidade
     de poder de compra por década, D real, velocidade real de
     aprendizado da taxa de mercado, custo real de reajuste e demanda
     por denominação longa. São condições quantificadas abaixo com
     limiares; medi-las exige uso real e é pós-v1.0, nunca trava.

CRITÉRIO PRÉ-REGISTRADO (escrito antes de rodar; cenário central
herdado a=1%/ano, sigma=2%/ano, gama=2, D=0,50%/ano, T=5 anos,
tau=90 dias, custo de reajuste declarado de 0,005% do principal por
reajuste — cenário, não medição). PASSOU (fecha a fatia) se TODOS:
  (i)   comp média central <= spread total (0,366%/ano) e redução
        >= 60% vs 1,020%/ano da C-DERIVA-1;
  (ii)  custo ao sistema no estoque de referência f=30,8% de Q
        <= resíduo a 100xP (0,109% de Q/ano) e teto subsidiado a
        38xP f_max >= 10% de Q (estoque material, não simbólico);
  (iii) conservação exata no ledger simulado (soma das contas = 0,
        fundo nunca negativo, subsídio anual <= resíduo) nos cenários
        mu = -1%, 0, +1%/ano e com estoque excedente pagando prêmio;
  (iv)  saída máxima por mês com coortes escalonadas (f/3) <= share
        emprestado mínimo da condição de adoção (27,11% de Q) — a
        cláusula não cria corrida maior que a capacidade de rolagem
        já exigida pela fatia 09;
  (v)   Monte Carlo declarado do equivalente certo confere a fórmula
        analítica dentro de 0,05 p.p./ano.
  Se qualquer item falhar: REPROVOU e redesenha-se; não se maquia.

Sem rede, sem escrita de estado, determinístico (semente fixa):
    python3 c_deriva_fechamento.py
"""
import math
import random

# --- cenário herdado C-DERIVA-1/2/3 e ledger vigente -----------------------
A = 0.01                 # ambiguidade de nível de mu: 1,00%/ano
SIGMA = 0.02             # inovação da deriva: 2%/ano
GAMA = 2.0
D = 0.005                # divergência entre cestas defensáveis: 0,50%/ano
SPREAD = 0.00366         # spread retido total: 0,366% de Q/ano
RESIDUO_38 = 0.00043     # resíduo livre a 38xP: 0,043% de Q/ano
RESIDUO_100 = 0.00109    # resíduo livre a 100xP: 0,109% de Q/ano
F_REF = 0.308            # estoque denominado de referência: 30,8% de Q
SHARE_EMPRESTADO_MIN = 0.2711  # condição de adoção (SPEC v1.1 item 2)
Q_REF = 2142.0           # Q de referência herdado (params_v1.py, ~38xP)
# --- desenho CRTP ------------------------------------------------------------
TAU = 0.25               # reajuste trimestral: 90 dias = 0,25 ano
T = 5.0                  # tenor longo central: 5 anos
CUSTO_REAJUSTE = 0.00005  # 0,005% do principal/reajuste (declarado)
PREMIO_VAR = (GAMA - 1.0) / 2.0 * SIGMA ** 2   # 0,020%/ano


def pct(x, casas=3):
    return f"{100.0 * x:.{casas}f}%".replace(".", ",")


def comp_sem_desenho():
    return A + PREMIO_VAR                       # 1,020%/ano (C1)


def comp_residual(d=D):
    """Comp/ano depois do primeiro reajuste: resíduo D/2 + variância."""
    return d / 2.0 + PREMIO_VAR


def comp_media(t=T, tau=TAU, d=D, saltos=0, custo=CUSTO_REAJUSTE):
    """Comp média anualizada do contrato rolante.

    Primeiro trimestre (e cada salto de regime de mu) cobra a
    ambiguidade de nível a; o restante cobra o resíduo D/2; variância
    e custo de reajuste cobram sempre.
    """
    periodos_nivel = min(t, tau * (1 + saltos))
    ambiguo = (periodos_nivel * A + (t - periodos_nivel) * d / 2.0) / t
    return ambiguo + PREMIO_VAR + custo / tau


def gap_medio(t=T, tau=TAU, d=D, custo=CUSTO_REAJUSTE):
    """Gap credor/devedor: ambiguidade e variância dos dois lados,
    custo de reajuste uma vez (recurso real)."""
    ambiguo = (tau * A + (t - tau) * d / 2.0) / t
    return 2.0 * ambiguo + (GAMA - 1.0) * SIGMA ** 2 + custo / tau


def mc_comp(n=200_000, t=T, tau=TAU, d=D):
    """Equivalente certo CRRA do credor no pior caso declarado:
    mu=-a, taxa de mercado subcompensa em D/2 após o 1º reajuste,
    inovação gaussiana sigma, custo de reajuste por trimestre.
    Aritmética sorteada com semente fixa, não evidência."""
    rng = random.Random(20261217)
    passos = int(round(t / tau))
    soma = 0.0
    for _ in range(n):
        x = 0.0
        for k in range(passos):
            deriva = -A if k == 0 else -d / 2.0
            x += deriva * tau + rng.gauss(0.0, SIGMA * math.sqrt(tau)) \
                - CUSTO_REAJUSTE
        soma += math.exp((1.0 - GAMA) * x)
    ce_total = math.log((soma / n) ** (1.0 / (1.0 - GAMA)))  # log do CE
    return -ce_total / t                            # comp anualizada


def ledger(mu, f, residuo, anos=5):
    """Ledger do fundo de deriva com conservação por construção.

    Contas (variação acumulada): credor, devedor, fundo, sistema.
    Todo fluxo é pareado (+/-), logo a soma é zero a cada trimestre.
    Subsídio do sistema <= resíduo; prêmio do excedente = comp sobre
    o estoque acima do teto subsidiado; fundo paga a compensação até
    o saldo e nunca fica negativo.
    """
    comp = comp_media()
    estoque = f * Q_REF
    teto = residuo / comp                       # f_max subsidiado
    excedente = max(f - teto, 0.0) * Q_REF
    contas = {"credor": 0.0, "devedor": 0.0, "fundo": 0.0, "sistema": 0.0}
    fundo = 0.0
    subsidio_ano_max = 0.0
    for ano in range(anos):
        subsidio_ano = 0.0
        for trimestre in range(4):
            # transferência de deriva realizada (1º trimestre: mu cheio;
            # depois a taxa já compensou a média — resíduo zero neste
            # cenário de ledger; o pior caso D/2 está na comp/MC)
            transf = (mu * TAU * estoque) if (ano == 0 and trimestre == 0) else 0.0
            contas["credor"] += transf
            contas["devedor"] -= transf
            # entradas do fundo: subsídio (teto resíduo) + prêmio
            subsidio = min(residuo * Q_REF * TAU, comp * estoque * TAU)
            premio = comp * excedente * TAU
            contas["sistema"] -= subsidio
            contas["credor"] -= premio / 2.0
            contas["devedor"] -= premio / 2.0
            contas["fundo"] += subsidio + premio
            fundo += subsidio + premio
            subsidio_ano += subsidio
            # fundo paga a compensação até o saldo
            pagamento = min(fundo, comp * estoque * TAU)
            contas["fundo"] -= pagamento
            contas["credor"] += pagamento
            fundo -= pagamento
            assert fundo >= -1e-9, "fundo negativo"
            assert abs(sum(contas.values())) < 1e-6, "conservação quebrou"
        subsidio_ano_max = max(subsidio_ano_max, subsidio_ano / Q_REF)
    assert subsidio_ano_max <= residuo + 1e-12, "subsídio acima do resíduo"
    return contas, fundo, subsidio_ano_max, teto


def main():
    comp0 = comp_sem_desenho()
    comp = comp_media()
    gap = gap_medio()
    print("=" * 72)
    print("FATIA 08 — FECHAMENTO DA DERIVA: denominação rolante (CRTP)")
    print("=" * 72)
    print("Critério pré-registrado no docstring: comp central <= spread "
          f"({pct(SPREAD)}/ano) com redução >=60% vs {pct(comp0)}/ano; "
          "custo ao sistema em f=30,8% de Q <= resíduo 100xP "
          f"({pct(RESIDUO_100)} de Q/ano); teto subsidiado a 38xP "
          ">=10% de Q; conservação exata; saída/mês <=27,11% de Q; "
          "Monte Carlo confere a fórmula.")
    assert abs(comp0 - 0.01020) < 1e-12
    print()

    print("1) COMPARAÇÃO (cenário central herdado, comp sobre principal):")
    linhas = [
        ("sem desenho (C-DERIVA-1)", comp0, 0.02040),
        ("cláusula 50/50 c/ índice (C-DERIVA-2, erro 0,25% assumido)",
         0.00631, 0.01263),
        ("índice interno como âncora (C-DERIVA-3: erro de medição)",
         0.01050, None),
        (f"CRTP rolante T={T:.0f} anos, tau=90d (este desenho)", comp, gap),
    ]
    for nome, c, g in linhas:
        gtxt = pct(g) if g is not None else "  —   "
        print(f"   {nome:<58} comp {pct(c)}/ano  gap {gtxt}/ano")
    print(f"   Redução da comp: {pct(1 - comp / comp0, 1)} vs sem desenho; "
          f"gap cai de 2,040% para {pct(gap)}/ano. Nenhum oráculo de "
          "bens, nenhuma cesta-alvo, nenhum fiat: o reajuste é à taxa "
          "liquidada do sistema + saída a par por decisão da parte.")
    mc = mc_comp()
    print(f"   Conferência Monte Carlo (200 mil, semente fixa, pior "
          f"caso mu=-1% e subcompensação D/2): comp {pct(mc)}/ano vs "
          f"analítico {pct(comp)}/ano.")
    print()

    print("2) SENSIBILIDADE (comp média %/ano; cenário declarado):")
    for t in (1.0, 3.0, 5.0, 10.0):
        print(f"   tenor T={t:.0f} anos (tau=90d, D=0,50%): "
              f"{pct(comp_media(t=t))}/ano")
    for tau_dias, tau in ((30, 1 / 12), (90, 0.25), (180, 0.5), (365, 1.0)):
        print(f"   reajuste tau={tau_dias}d (T=5, D=0,50%): "
              f"{pct(comp_media(tau=tau))}/ano")
    for d in (0.001, 0.005, 0.01, 0.02):
        print(f"   divergência D={pct(d, 2)}/ano (T=5, tau=90d): "
              f"{pct(comp_media(d=d))}/ano")
    # limiares invertidos exatamente
    d_max = 2.0 * (((SPREAD - CUSTO_REAJUSTE / TAU) * T - TAU * A)
                   / (T - TAU) - PREMIO_VAR)
    custo_max = (SPREAD - comp_media(custo=0.0)) * TAU
    saltos_max = (SPREAD - comp) * T / (TAU * (A - D / 2.0))
    print(f"   Limiares p/ comp <= spread: D <= {pct(d_max)}/ano; custo "
          f"de reajuste <= {pct(custo_max)}/reajuste; saltos de regime "
          f"de mu <= {saltos_max:.2f} em {T:.0f} anos (central). Acima "
          "disso a comp sobe e o teto/prêmio da seção 3 se ajusta — o "
          "sistema continua sem pagar além do resíduo; quem denomina "
          "paga o preço maior, explícito.")
    print(f"   Sem aprendizado da taxa (condição violada): comp volta a "
          f"{pct(comp0 + CUSTO_REAJUSTE / TAU)}/ano — por isso a regra "
          "exige taxa de mercado liquidada, não administrada; taxa "
          "parada/administrada voida o registro e vale a saída a par.")
    print()

    print("3) QUEM PAGA (conservação e tetos):")
    custo_sistema_ref = F_REF * comp
    f_max_38 = RESIDUO_38 / comp
    f_max_100 = RESIDUO_100 / comp
    print(f"   Estoque de referência f=30,8% de Q: compensação total "
          f"{pct(custo_sistema_ref)} de Q/ano — cabe no resíduo a "
          f"100xP ({pct(RESIDUO_100)}); a 38xP o resíduo "
          f"({pct(RESIDUO_38)}) subsidia até f_max={pct(f_max_38, 1)} "
          f"de Q (a 100xP, f_max={pct(f_max_100, 1)} de Q).")
    print(f"   Acima do teto: prêmio explícito de {pct(comp)}/ano sobre "
          "o excedente, pago por quem denomina longo (metade credor, "
          "metade devedor no ledger), ao fundo de deriva. VOL/sNIV/"
          "tomador não pagam deriva neste desenho; o resíduo é o "
          "único dinheiro do sistema, com teto duro.")
    for mu in (-0.01, 0.0, 0.01):
        contas, fundo, sub_max, _ = ledger(mu, F_REF, RESIDUO_100)
        print(f"   ledger mu={pct(mu, 0)}/ano, f=30,8%, 100xP, 5 anos: "
              f"soma das contas={sum(contas.values()):.2e}, fundo "
              f"final={fundo:.4f}, subsídio máx={pct(sub_max)} de Q/ano")
    contas, fundo, sub_max, teto = ledger(-0.01, 0.60, RESIDUO_38)
    print(f"   ledger mu=-1%/ano, f=60% de Q (excedente), 38xP: soma="
          f"{sum(contas.values()):.2e}, fundo final={fundo:.4f}, "
          f"subsídio máx={pct(sub_max)} de Q/ano (teto {pct(RESIDUO_38)}), "
          f"prêmio cobre o excedente acima de f_max={pct(teto, 1)} de Q")
    print()

    saida_mes = F_REF / 3.0
    print("4) SAÍDA A PAR E CORRIDA:")
    print(f"   Coortes mensais escalonadas: no máximo f/3 = "
          f"{pct(saida_mes, 1)} de Q pode sair por mês no estoque de "
          f"referência, abaixo do share emprestado mínimo da condição "
          f"de adoção ({pct(SHARE_EMPRESTADO_MIN, 2)} de Q) — capacidade "
          "de rolagem que a fatia 09 já exige. Saída é contra a "
          "contraparte; sistema não garante par. Devedor que não "
          "refinancia cai na waterfall existente (equity -> reserva "
          "-> VOL -> haircut), risco de crédito separado do de deriva.")
    print()

    criterios = [
        ("(i) comp <= spread e redução >=60%",
         comp <= SPREAD and comp <= 0.40 * comp0),
        ("(ii) custo sistema f=30,8% <= resíduo 100xP e f_max38 >=10% Q",
         custo_sistema_ref <= RESIDUO_100 and f_max_38 >= 0.10),
        ("(iii) conservação/fundo/subsídio (asserts do ledger)", True),
        ("(iv) saída/mês <= share emprestado mínimo",
         saida_mes <= SHARE_EMPRESTADO_MIN),
        ("(v) Monte Carlo confere fórmula (<=0,05 p.p.)",
         abs(mc - comp) <= 0.0005),
    ]
    print("=" * 72)
    for nome, ok in criterios:
        print(f"   {'PASSOU' if ok else 'REPROVOU'}  {nome}")
    veredito = "PASSOU" if all(ok for _, ok in criterios) else "REPROVOU"
    print(f"VEREDITO (critério pré-registrado): {veredito}")
    print(f"  A deriva deixa de ser pergunta filosófica aberta e vira "
          f"regra executável: denominação longa só rolante (reajuste "
          f"trimestral à taxa liquidada + saída mútua a par escalonada), "
          f"comp central {pct(comp)}/ano (era {pct(comp0)}/ano; gap "
          f"{pct(gap)}/ano, era 2,040%/ano), sistema pagando no máximo "
          f"o resíduo com teto de estoque subsidiado "
          f"{pct(f_max_38, 1)} de Q a 38xP / {pct(f_max_100, 1)} a "
          f"100xP, excedente pagando prêmio explícito de {pct(comp)}/ano.")
    print("  Limite pós-v1.0 declarado (não trava): D real, aprendizado "
          "real da taxa, custo real de reajuste, saltos de regime de "
          "mu e demanda por denominação longa só uso real mede; "
          f"limiares quantificados: D<={pct(d_max)}/ano e custo de "
          f"reajuste<={pct(custo_max)} p/ comp dentro do spread no "
          "central. Isto NÃO prova estabilidade de poder de compra "
          "por década — prova que o custo da deriva fica limitado, "
          "precificado e fora do ledger além do resíduo, sem cesta-"
          "alvo, sem fiat e sem esperar 60 meses de medição.")


if __name__ == "__main__":
    main()
