#!/usr/bin/env python3
"""Frente C (hard, 2026-12-17) — fatia 08, C-DERIVA-2: cláusula de
deriva compartilhada.

Pergunta: um contrato denominado em NIV com cláusula que reparte a
deriva de longo prazo de R (mu, %/ano vs a definição de gênese) entre
credor e devedor — e, no resíduo, entre reserva, VOL, sNIV e tomador —
traz a compensação da C-DERIVA-1 (1,020%/ano = 9,4x o resíduo livre a
100xP) para dentro do orçamento do sistema?

DESENHO TESTADO (parâmetros e tese inventados; nenhum preço de moeda
inventado — preços emergem; fiat só termômetro, nunca alvo/lastro):
  - Cláusula: no reajuste anual, o principal em NIV é ajustado em log
    por -theta * sinal(mu_hat) * max(|mu_hat| - b, 0), onde b é a
    banda (deriva pequena não reajusta) e theta a fração compartilhada.
    Se a NIV aprecia (mu>0, credor ganha/devedor perde), o principal
    devido cai theta da deriva excedente; se deprecia, sobe. Credor e
    devedor ficam expostos a (1-theta) da deriva: repartem, não some.
  - mu_hat NÃO pode vir de cesta fiat (isso faria do fiat termostato/
    alvo, proibido). Hipótese declarada: índice interno de preços de
    uso do próprio sistema (preços denominados em NIV dentro dele),
    com ambiguidade de medição a_m e ruído sigma_m — cenário, não
    medição. Sem medição alguma, a cláusula é inexequível: a C-DERIVA-1
    provou que o premium interno não identifica mu.
  - Camadas pagadoras do resíduo, com gatilho e teto:
      L1 credor/devedor: absorvem (1-theta) via a própria cláusula.
      L2 reserva: paga a compensação restante até o teto do resíduo
         livre (0,043% de Q/ano a 38xP; 0,109% a 100xP); gatilho:
         contrato registrado com cláusula theta>=0,5.
      L3 VOL (tranche júnior): paga o excedente até o teto declarado
         de 2%/ano sobre uma espessura declarada de 10% de Q
         (= 0,20% de Q/ano); gatilho: reserva esgotada. É custo sobre
         o capital da VOL — quem detém VOL precifica isso, não é grátis.
      L4 sNIV (rendimento menor / share emprestado maior) ou tomador
         (taxa maior): paga o que restar, sem teto aritmético além de
         100% de Q de share.
  - Desenho "honesto" central: theta=0,5 (compartilhar de verdade;
    theta perto de 1 é indexação disfarçada ao índice, a denominação
    em NIV vira casca), b=0 (melhor caso p/ a compensação; banda só
    piora, ver tabela), a_m=0,25%/ano (otimista declarado: NÃO se
    assume a âncora de +-0,089%/ano que a C-DERIVA-1 mostrou ser o
    que falta provar), sigma_m=1%/ano.

CENÁRIO HERDADO DA C-DERIVA-1 (declarado, marco zero 13/12/2026, sem
backtest histórico como evidência): a=1,00%/ano de ambiguidade de mu,
sigma=2%/ano, gama=2; spread retido 0,366% de Q/ano; resíduo livre
0,043% (38xP) e 0,109% (100xP); retido por unidade emprestada 1,19pp
(mercado cheio) e 0,67pp (régua estável); share de referência 30,8%.
Âncora real só como termômetro: BTC a US$ 45.190,96 em 2026-12-17
04:21 -03 (exchange de referência BTC/USDT via feed de mercado, registrada na C-DERIVA-1);
exemplo de principal 0,1 BTC = US$ 4.519,10 em termômetro.

MODELO (equivalente certo CRRA, aproximação de 2ª ordem, como na C1):
  payoff log do credor = (1-theta)*(mu+eps) - theta*(e+eps_m),
  mu em [-a,+a] ambíguo, e em [-a_m,+a_m] ambíguo (viés do índice),
  eps~N(0,sigma), eps_m~N(0,sigma_m) independentes.
  ambiguidade efetiva a_ef = (1-theta)*a + theta*a_m
  variância efetiva  v_ef = (1-theta)^2*sigma^2 + theta^2*sigma_m^2
  comp = a_ef + (gama-1)/2 * v_ef ;  gap = 2*a_ef + (gama-1)*v_ef
  Conferência por Monte Carlo declarado (semente fixa) no desenho
  central. Banda b>0 (medição perfeita, limite superior): pior
  exposição = a - theta*(a-b) — banda preserva denominação em deriva
  pequena ao preço de menos seguro.

CRITÉRIO PRÉ-REGISTRADO (mesma régua da C-DERIVA-1, escrito antes de
rodar; o veredito sai dele, sobre o desenho honesto central):
  PASSOU: comp <= resíduo a 100xP (0,109% de Q/ano, f=100% de Q).
  PASSOU COM RESSALVA: comp <= spread total (0,366%), ou o resíduo a
      38xP subsidia f >= 30,8% de Q.
  REPROVOU: nenhum dos dois — e a fatia fecha nomeando o próximo
      desenho com o número que ele teria de atingir.

Sem rede, sem escrita de estado, determinístico:
    python3 c_deriva2.py
"""
import math
import random

# --- cenário herdado da C-DERIVA-1 -----------------------------------------
BTC_USD = 45190.96
PRINCIPAL_BTC = 0.1
A = 0.01                 # ambiguidade de mu: 1,00%/ano (central C1)
SIGMA = 0.02             # inovação da deriva: 2%/ano
GAMA = 2.0
SPREAD = 0.00366         # 0,366% de Q/ano
RESIDUO_38 = 0.00043     # 0,043% de Q/ano
RESIDUO_100 = 0.00109    # 0,109% de Q/ano
RETIDO = {"mercado cheio (1,19pp)": 0.0119, "régua estável (0,67pp)": 0.0067}
SHARE_REF = 0.308        # 30,8% de Q
# --- desenho C-DERIVA-2 -----------------------------------------------------
THETA_HONESTO = 0.5
A_M_CENTRAL = 0.0025     # ambiguidade do índice interno: 0,25%/ano (otimista)
SIGMA_M = 0.01           # ruído do índice interno: 1%/ano
VOL_ESPESSURA = 0.10     # espessura declarada da VOL: 10% de Q
VOL_TETO_TAXA = 0.02     # teto L3: 2%/ano sobre o capital da VOL
VOL_TETO_Q = VOL_ESPESSURA * VOL_TETO_TAXA   # 0,20% de Q/ano


def a_ef(theta, a_m=A_M_CENTRAL):
    return (1.0 - theta) * A + theta * a_m


def v_ef(theta, sigma_m=SIGMA_M):
    return (1.0 - theta) ** 2 * SIGMA ** 2 + theta ** 2 * sigma_m ** 2


def comp(theta, a_m=A_M_CENTRAL, sigma_m=SIGMA_M):
    return a_ef(theta, a_m) + (GAMA - 1.0) / 2.0 * v_ef(theta, sigma_m)


def gap(theta, a_m=A_M_CENTRAL, sigma_m=SIGMA_M):
    return 2.0 * a_ef(theta, a_m) + (GAMA - 1.0) * v_ef(theta, sigma_m)


def theta_para(orcamento, a_m):
    """Menor theta em [0,1] com comp(theta) <= orçamento; None se nem
    theta=1 (indexação total ao índice) alcança."""
    if comp(1.0, a_m) > orcamento:
        return None
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if comp(mid, a_m) <= orcamento:
            hi = mid
        else:
            lo = mid
    return hi


def mc_comp(theta=THETA_HONESTO, a_m=A_M_CENTRAL, n=200_000):
    """Monte Carlo declarado conferindo a fórmula: pior mu=-a, pior
    viés do índice e=+a_m. Aritmética sorteada, não evidência."""
    rng = random.Random(20261217)
    soma = 0.0
    for _ in range(n):
        x = (1.0 - theta) * (-A + rng.gauss(0.0, SIGMA)) \
            - theta * (a_m + rng.gauss(0.0, SIGMA_M))
        soma += math.exp((1.0 - GAMA) * x)
    return 1.0 - (soma / n) ** (1.0 / (1.0 - GAMA))


def usd(x):
    return "US$ " + f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x, casas=3):
    return f"{100.0 * x:.{casas}f}%".replace(".", ",")


def main():
    principal = PRINCIPAL_BTC * BTC_USD
    print("=" * 72)
    print("FRENTE C — C-DERIVA-2 (fatia 08): cláusula de deriva compartilhada")
    print("=" * 72)
    print(f"Termômetro: BTC a {usd(BTC_USD)} (2026-12-17 04:21 -03, C1); "
          f"exemplo principal 0,1 BTC = {usd(principal)}. Nenhum preço "
          "de NIV inventado; fiat nunca alvo — mu_hat viria de índice "
          "interno de preços de uso (hipótese declarada).")
    print("Critério pré-registrado (desenho honesto theta=0,5, b=0, "
          "a_m=0,25%/ano): PASSOU se comp <= resíduo 100xP "
          f"({pct(RESIDUO_100)}); RESSALVA se comp <= spread "
          f"({pct(SPREAD)}) ou resíduo 38xP cobre f>=30,8% de Q; "
          "senão REPROVOU.")
    print()

    # sanidade: theta=0 reproduz a C-DERIVA-1
    assert abs(comp(0.0) - 0.01020) < 1e-9 and abs(gap(0.0) - 0.02040) < 1e-9

    print("1) QUANTO A CLÁUSULA CORTA (a=1%/ano, sigma=2%/ano, gama=2):")
    print(f"   {'desenho':<46} {'comp/ano':>10} {'gap/ano':>10}")
    linhas = [
        ("sem cláusula (theta=0, C-DERIVA-1)", 0.0, A_M_CENTRAL, SIGMA_M),
        ("50/50, medição PERFEITA (limite superior)", 0.5, 0.0, 0.0),
        ("50/50 honesto, a_m=0,25%/ano (central)", 0.5, A_M_CENTRAL, SIGMA_M),
        ("75/25, a_m=0,25%/ano", 0.75, A_M_CENTRAL, SIGMA_M),
        ("85/15, a_m=0,25%/ano", 0.85, A_M_CENTRAL, SIGMA_M),
        ("indexação total theta=1, a_m=0,25%/ano", 1.0, A_M_CENTRAL, SIGMA_M),
        ("indexação total theta=1, a_m=0,10%/ano", 1.0, 0.0010, SIGMA_M),
    ]
    for nome, th, am, sm in linhas:
        print(f"   {nome:<46} {pct(comp(th, am, sm)):>10} "
              f"{pct(gap(th, am, sm)):>10}")
    mc = mc_comp()
    print(f"   Conferência Monte Carlo (200 mil, semente fixa) do "
          f"central: {pct(mc)} vs analítico {pct(comp(THETA_HONESTO))}.")
    assert abs(mc - comp(THETA_HONESTO)) < 0.001
    print("   Leitura: compartilhar 50/50 no máximo divide a conta por "
          "~2 (o erro de medição come parte); não cria recurso — "
          "redistribui a transferência entre credor e devedor.")
    print()

    print("2) BANDA b (medição perfeita, limite superior; pior exposição "
          "de ambiguidade, sem o termo de variância <=0,020 p.p.):")
    for th in (0.5, 1.0):
        celulas = []
        for b in (0.0, 0.0025, 0.005):
            pior = A - th * (A - b)
            celulas.append(f"b={pct(b, 2)} -> {pct(pior, 3)}")
        print(f"   theta={str(th).replace('.', ',')}: " + "; ".join(celulas))
    print("   Banda só piora a compensação (menos seguro); com theta=1 "
          "ela vira o próprio teto: caber no resíduo 100xP exige "
          "b<=0,089%/ano e no spread b<=0,346%/ano — os mesmos números "
          "de âncora da C1. Banda não cria orçamento.")
    print()

    print("3) O QUE TERIA DE SER VERDADE (theta mínimo por orçamento):")
    for am in (0.0, 0.0010, A_M_CENTRAL):
        partes = []
        for nome, orc in (("resíduo 100xP", RESIDUO_100),
                          ("spread", SPREAD)):
            th = theta_para(orc, am)
            partes.append(f"{nome}: " + ("impossível nem com theta=1"
                          if th is None else
                          f"theta>={f'{th:.3f}'.replace('.', ',')}"))
        print(f"   a_m={pct(am, 2)}/ano -> " + "; ".join(partes))
    print("   Ou seja: com a_m=0,25%/ano, caber no spread já exige "
          "theta~0,85 (indexação quase total, denominação em NIV "
          "residual de ~15%) e caber no resíduo é impossível — o erro "
          "do índice sozinho (0,255%/ano em theta=1) passa do resíduo. "
          "Com theta=0,5 honesto, nem medição perfeita cabe no spread "
          "(0,505% > 0,366%).")
    print()

    c = comp(THETA_HONESTO)
    print(f"4) QUEM PAGA O RESÍDUO DO DESENHO HONESTO (comp={pct(c)}/ano "
          f"sobre o principal denominado; {usd(principal * c)}/ano no "
          "exemplo):")
    for nome, orc in (("L2 reserva 38xP", RESIDUO_38),
                      ("L2 reserva 100xP", RESIDUO_100),
                      ("L2+L3 reserva100+VOL(teto)", RESIDUO_100 + VOL_TETO_Q),
                      ("spread total (desviando o ledger)", SPREAD)):
        print(f"   - {nome} ({pct(orc)} de Q/ano): cobre estoque "
              f"denominado f até {pct(orc / c, 1)} de Q.")
    for f in (SHARE_REF, 1.0):
        custo = f * c
        apos_reserva = max(custo - RESIDUO_100, 0.0)
        apos_vol = max(apos_reserva - VOL_TETO_Q, 0.0)
        print(f"   - f={pct(f, 1)} de Q: custo {pct(custo)} de Q/ano; "
              f"L2 reserva100 paga {pct(min(custo, RESIDUO_100))}, "
              f"restam {pct(apos_reserva)}; L3 VOL paga até "
              f"{pct(min(apos_reserva, VOL_TETO_Q))} "
              f"({pct(min(apos_reserva, VOL_TETO_Q) / VOL_ESPESSURA, 2)}"
              "/ano sobre o capital da VOL), restam "
              f"{pct(apos_vol)} de Q/ano para L4:")
        for nome, ret in RETIDO.items():
            s = apos_vol / ret
            print(f"       sNIV share adicional ({nome}): {pct(s, 1)} "
                  f"de Q" + (" — IMPOSSÍVEL (>100%)" if s > 1 else ""))
        print(f"       ou tomador: +{pct(apos_vol / SHARE_REF, 2)}/ano "
              f"sobre o emprestado (share fixo {pct(SHARE_REF, 1)}).")
    print("   L3/L4 não são dinheiro novo: VOL/sNIV/tomador precificam "
          "o arrasto; a cláusula só decide QUEM paga, não SE paga.")
    print()

    div_sem = math.exp(2 * A * 10) - 1
    div_com = math.exp(2 * a_ef(THETA_HONESTO) * 10) - 1
    print(f"5) HORIZONTE 10 ANOS: divergência de poder de compra entre "
          f"mundos mu=+-1%/ano cai de {pct(div_sem, 1)} (sem cláusula) "
          f"para {pct(div_com, 1)} (50/50 honesto) — metade do risco, "
          "ainda assim transferência de dois dígitos sem âncora.")
    print()

    f_res38 = RESIDUO_38 / c
    if c <= RESIDUO_100:
        veredito = "PASSOU"
    elif c <= SPREAD or f_res38 >= SHARE_REF:
        veredito = "PASSOU COM RESSALVA"
    else:
        veredito = "REPROVOU"
    print("=" * 72)
    print(f"VEREDITO (critério pré-registrado): {veredito}")
    print(f"  Desenho honesto 50/50: comp {pct(c)}/ano (era 1,020% sem "
          f"cláusula; gap {pct(gap(THETA_HONESTO))}/ano, era 2,040%) — "
          f"ainda {f'{c / RESIDUO_100:.1f}'.replace('.', ',')}x o "
          f"resíduo a 100xP e {f'{c / SPREAD:.1f}'.replace('.', ',')}x "
          f"o spread; resíduo 38xP cobre só f={pct(f_res38, 1)} de Q "
          "(< 30,8%). A cláusula reparte e corta ~38% da conta, mas "
          "não fecha: compartilhar não cria o recurso que falta, e "
          "theta alto o bastante p/ caber é indexação ao índice "
          "interno — cuja precisão (a_m) é exatamente o não provado.")
    print("  Próximo desenho nomeado — C-DERIVA-3: âncora de mu sem "
          "fiat-alvo, isto é, provar (forward, marco zero) que um "
          "índice interno de preços de uso mede a deriva com "
          "a_m<=0,089%/ano (caber no resíduo com theta~1) ou ao menos "
          "a_m<=0,346%/ano (caber no spread); sem isso, denominar em "
          "NIV segue exigindo usuário que valorize a denominação em "
          f">= {pct(gap(THETA_HONESTO))}/ano mesmo com a cláusula.")
    print("  Limite honesto: a, a_m, sigma, sigma_m, gama, espessura/"
          "teto da VOL são cenário declarado, não medição; nada aqui "
          "prova que exista índice interno com a_m=0,25%/ano, nem "
          "demanda pagando o gap restante. Prova a estrutura: o teto "
          "do compartilhamento é dividir a transferência; o gargalo "
          "segue sendo medir/ancorar mu sem fiat-alvo.")


if __name__ == "__main__":
    main()
