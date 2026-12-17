"""K_c como elemento negociavel (BitChem, buraco no 4 da Tabela v0,
rodada 2026-12-17 00:13).

Pergunta: transformar o compromisso pre-crash K_c (escrow bilateral,
alarm_committed_capital.py 16/12 15:43) em token transferivel com
preco publico cria funcao nova, ou so precifica o buraco?
Desenho testado: vendedor trava BTC (colateral NAO sai na
transferencia), recebe token Kc padronizado (prazo T, bonus b da
fila, teto de perda cap); token carrega JUNTOS o direito a taxa de
compromisso e a obrigacao de absorver lote. Separar direito de
obrigacao = venda de identidade fraca antes do crash (reprovado em
alarm_identity_sale.py); por isso transferencia e do pacote inteiro,
colateral fica.

Preco nao inventado: valor do token = VP(taxas) - E[perda da
obrigacao], perda pela formula ja registrada (preco da fila no R
corrente com bonus b, lote 1,1x): perda/K = max(0, 1/(1-x) -
1,1/(1-b)) * (1-b) ... forma equivalente usada abaixo em S=1-x
(preco relativo do BTC): max(0, (1-b)/S - 1,1)/(1-b) truncada no cap.
x sob lognormal declarada (sigma BTC 49%/ano do nanocosmo, deriva 0:
hipotese, nao evidencia; marco zero). Desconto a regua estavel
3,8%/ano. Taxa de compromisso de referencia: 5%/ano declarada em
15:43 (delta=0,117%/ano sobre Q p/ K_c=50). BTC real da rodada:
US$ 44.978,94 (fiat so termometro).
"""
import json, math, random
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state" /
       "simulator_state" / "kc_elemento_negociavel_2026-12-17.json")
sigma, r_desc = 0.49, 0.038
rng = random.Random(17)
N = 200_000
# choques comuns p/ comparar desenhos no mesmo cenario (sem cherry-pick)
Z = [rng.gauss(0, 1) for _ in range(N)]

def perda_esperada(T_dias, b, cap):
    T = T_dias / 365
    tot = 0.0
    for z in Z:
        S = math.exp(-0.5 * sigma**2 * T + sigma * math.sqrt(T) * z)
        perda = max(0.0, (1 - b) / S - 1.1) / (1 - b)
        tot += min(perda, cap) if cap else perda
    return tot / N * math.exp(-r_desc * T)

res = {}
for T in (30, 90):
    for b in (0.0, 0.10, 0.20):
        for cap in (None, 0.20, 0.44):
            pe = perda_esperada(T, b, cap)
            # taxa anual que zera o token: taxa*T = perda esperada
            taxa_justa = pe / (T / 365)
            res[f"T{T}d_b{int(b*100)}_cap{cap}"] = {
                "perda_esperada_pct_K": round(100 * pe, 2),
                "taxa_justa_pct_ano": round(100 * taxa_justa, 2),
                "valor_token_a_taxa_5pct_pct_K": round(
                    100 * (0.05 * T / 365 - pe), 2)}
# Leitura esperada: sem cap, payoff inverso (1/S) tem cauda pesada:
# taxa justa >> 5%/ano => token nasce com valor negativo, ninguem
# assume a obrigacao de graca; preco publico REVELA o subsidio que o
# escrow bilateral escondia. Cap de 20% (perda maxima = penalidade
# credivel ate x=20% de 15:43) barateia, mas acima do cap quem paga
# volta a ser reserva/VOL: token capado e seguro parcial rotulado.

# Fragmentacao por padronizacao: fungibilidade exige baldes
# (prazo x bonus x cap). Liquidez por balde se K total se divide:
frag = {}
for baldes in (1, 4, 12, 36):
    frag[f"baldes_{baldes}"] = {
        "K_por_balde_se_Ktotal_50": round(50 / baldes, 2),
        "nota": "preco publico fino vira ruido; balde unico exige "
                "prazo/bonus/cap unicos impostos pelo protocolo"}
res["fragmentacao"] = frag

# Quem compraria o token (a preco justo, nao inventado):
# - maximalista: ja quer sats; obrigacao paga em sats, taxa e bonus;
#   mas e o vendedor natural, nao comprador adicional (estoque finito,
#   19:43). Transferencia move obrigacao entre maximalistas, nao cria
#   estoque novo.
# - fundo/yield: compra se taxa > perda esperada + premio de cauda;
#   a 5%/ano com valor negativo, nao compra: exige taxa justa da tabela.
# - especulador: compra token barato no estresse apostando em
#   recuperacao = vende seguro no crash, capital que some na cauda
#   (obrigacao segue colateralizada, sistema nao depende do preco).
# Sistema: preco do token e termometro publico do custo da protecao;
# solvencia nao pode depender dele (colateral travado e o que conta).

OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
for k, v in res.items():
    print(k, v)
