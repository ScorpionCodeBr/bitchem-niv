"""Rolagem do Kc de 30 dias no estresse (BitChem, rodada 2026-12-17 01:13).

Pergunta (ressalva 3 da Tabela v1, 00:43): tenor curto e obrigatorio
(Kc90d nunca fecha no spread do tomador), mas Kc30d reprecifica a cada
30 dias -- exatamente no estresse, quando a protecao vale mais. Quanto
sobe a taxa justa quando a volatilidade sobe, quando ela estoura o
orcamento do ledger, e qual desenho de rolagem sobrevive sem pagador
novo: (a) vencimento unico, (b) escada de vencimentos (tranches
semanais defasadas, cada uma 30d), (c) escada + reserva-tampao para
pagar o pico, (d) opcao de extensao pre-paga a taxa teto.

Preco nao inventado: mesma formula de perda de kc_elemento_negociavel.py
(bonus b=10%, lote 1,1x, desconto 3,8%/ano), so muda sigma -- cenarios
DECLARADOS de estresse (sigma 49% = regua do nanocosmo; 80/100/130% =
hipotese, nao evidencia; marco zero). Orcamento herdado da Tabela v1:
spread do tomador 0,37% de Q/ano (cenario share sNIV 32,1%), operador
0,10% de Q a Q=38xP, canal 0,011%; Kc = 2,33% de Q. Logo o teto da
taxa do Kc que o ledger paga sem delta e (0,37-0,10-0,011)/2,33.
BTC real da rodada: US$ 45.012,84 (exchange de referência BTC/USDT via feed de mercado,
04:12 UTC 17/12; fiat so termometro).
"""
import json, math, random
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state" /
       "simulator_state" / "kc_rolagem_estresse_2026-12-17.json")
r_desc, b = 0.038, 0.10
rng = random.Random(17)
N = 200_000
Z = [rng.gauss(0, 1) for _ in range(N)]  # choques comuns, sem cherry-pick


def taxa_justa(sigma, T_dias):
    T = T_dias / 365
    tot = 0.0
    for z in Z:
        S = math.exp(-0.5 * sigma**2 * T + sigma * math.sqrt(T) * z)
        tot += max(0.0, (1 - b) / S - 1.1) / (1 - b)
    pe = tot / N * math.exp(-r_desc * T)
    return pe / T  # taxa anual que zera o token


KC_RATIO = 50.0 / 2142.0            # Kc/Q (Tabela v1)
ORC_KC_PCT_Q = 0.37 - 0.10 - 0.011  # % de Q/ano disponivel p/ Kc a Q=38xP
TETO_TAXA = ORC_KC_PCT_Q / 100 / KC_RATIO

res = {"teto_taxa_kc_pct_ano_sem_delta": round(100 * TETO_TAXA, 2),
       "kc_ratio_pct_Q": round(100 * KC_RATIO, 2), "taxa_justa_30d": {}}
for sigma in (0.49, 0.65, 0.80, 1.00, 1.30):
    t = taxa_justa(sigma, 30)
    res["taxa_justa_30d"][f"sigma_{int(sigma*100)}"] = {
        "taxa_justa_pct_ano": round(100 * t, 2),
        "custo_pct_Q_ano": round(100 * KC_RATIO * t, 3),
        "estoura_orcamento": t > TETO_TAXA}

# sigma critico em que a taxa justa cruza o teto (bisseccao)
lo, hi = 0.49, 1.30
for _ in range(24):
    mid = (lo + hi) / 2
    if taxa_justa(mid, 30) > TETO_TAXA:
        hi = mid
    else:
        lo = mid
res["sigma_critico_pct"] = round(100 * (lo + hi) / 2, 1)

# Escada: 6 tranches semanais de 30d. Estresse declarado: sigma salta
# p/ 100% e fica 90 dias. Vencimento unico: tudo reprecifica no dia 0
# do estresse (pior caso) e a cada 30d. Escada: 1/6 por semana; taxa
# media paga sobe em rampa e so chega ao pico apos 30 dias -- mas se o
# estresse dura >30d, a escada converge p/ o mesmo pico: ela compra
# TEMPO (30d de rampa), nao desconto permanente. Custo extra em calmaria:
# construir a escada exige vender prazos de 30-65d uma vez; em regime,
# cada tranche nova e 30d a taxa corrente -- custo de regime igual.
t_calmo, t_estresse = taxa_justa(0.49, 30), taxa_justa(1.00, 30)
def custo_90d_escada(tranches):
    # semanas 0..12; fracao reprecificada ao estresse cresce 1/tranches
    # por semana ate 1; taxa media ponderada no trimestre
    semanas = 13
    taxas = []
    for s in range(semanas):
        frac = min(1.0, (s + 1) / tranches)
        taxas.append(frac * t_estresse + (1 - frac) * t_calmo)
    return sum(taxas) / semanas

res["estresse_sigma100_90d"] = {
    "taxa_calma_pct_ano": round(100 * t_calmo, 2),
    "taxa_estresse_pct_ano": round(100 * t_estresse, 2)}
for tr in (1, 2, 4, 6):
    media = custo_90d_escada(tr)
    res["estresse_sigma100_90d"][f"escada_{tr}_tranches"] = {
        "taxa_media_trimestre_pct_ano": round(100 * media, 2),
        "excesso_sobre_teto_pct_Q_no_trimestre": round(
            100 * KC_RATIO * max(0.0, media - TETO_TAXA) * 90 / 365, 4)}

# Reserva-tampao: quanto guardar em calmaria p/ pagar o excesso de um
# trimestre de estresse sigma=100 sem delta emergencial, com escada de 6.
excesso = KC_RATIO * max(0.0, custo_90d_escada(6) - TETO_TAXA) * 90 / 365
res["reserva_tampao_pct_Q"] = round(100 * excesso, 4)
# ...e quanto tempo de folga calma (spread - ledger calmo) a enche:
ledger_calmo = 0.10 + 0.011 + 100 * KC_RATIO * t_calmo  # % Q/ano
folga = 0.37 - ledger_calmo
res["ledger_calmo_pct_Q_ano"] = round(ledger_calmo, 3)
res["folga_calma_pct_Q_ano"] = round(folga, 3)
res["anos_calmos_p_encher_tampao"] = round(100 * excesso / folga, 2) if folga > 0 else None

# Opcao de extensao: direito de rolar +30d a taxa teto, comprado em
# calmaria. Valor = E[max(0, taxa_justa(sigma_futuro)-teto)]*Kc*30/365,
# sigma_futuro em mistura declarada: 80% calmo 49%, 20% estresse 100%
# (hipotese declarada, nao probabilidade medida).
valor_opcao = 0.20 * max(0.0, t_estresse - TETO_TAXA) * KC_RATIO * 30 / 365
res["opcao_extensao_mistura_80_20"] = {
    "premio_pct_Q_por_rolagem": round(100 * valor_opcao, 4),
    "premio_pct_Q_ano_se_renovada_mensal": round(100 * valor_opcao * 12, 3),
    "nota": "premio consome a folga calma; so vale se estresse for "
            "frequente o bastante -- mistura declarada decide"}

# Conservacao: todo excesso pago sai de tampao, delta ou spread maior;
# nenhum desenho cria pagador. Escada+ tampao apenas movem o pagamento
# no tempo (de calmaria p/ estresse).
assert excesso >= 0 and folga > 0
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))

# Adendo da mesma rodada: teto de perda (cap), bonus maior e mistura
# 30/90d salvam a rolagem? (mesmos choques comuns)
def taxa_justa_cap(sigma, cap, bonus=0.10):
    T = 30 / 365
    tot = 0.0
    for z in Z:
        S = math.exp(-0.5 * sigma**2 * T + sigma * math.sqrt(T) * z)
        p = max(0.0, (1 - bonus) / S - 1.1) / (1 - bonus)
        tot += min(p, cap) if cap else p
    return tot / N * math.exp(-r_desc * T) / T

res["cap_e_bonus_taxa_justa_pct_ano"] = {
    f"cap{cap}_b{int(bonus*100)}": {
        f"sigma_{int(s*100)}": round(100 * taxa_justa_cap(s, cap, bonus), 2)
        for s in (0.49, 0.80, 1.00)}
    for cap, bonus in ((0.44, 0.10), (0.20, 0.10), (None, 0.20))}
# Mistura 30/90: fracao maxima em 90d (taxa justa calma 19,3%/ano da
# rodada 00:13) que ainda cabe no teto em calmaria:
f90 = (TETO_TAXA - t_calmo) / (0.193 - t_calmo)
res["mistura_30_90"] = {
    "fracao_max_90d_em_calmaria": round(f90, 3),
    "nota": "essa fracao fica travada 90d e nao reprecifica no 1o "
            "trimestre de estresse; o resto segue exposto"}
# Desenho que sobrevive: orcamento fixo (% de Q), quantidade flutuante.
# Cobertura Kc/Q cai inversamente a taxa justa:
res["orcamento_fixo_quantidade_flutuante"] = {
    f"sigma_{int(s*100)}": {
        "kc_cobertura_pct_Q": round(100 * ORC_KC_PCT_Q / 100 /
                                    taxa_justa(s, 30), 2)}
    for s in (0.49, 0.65, 0.80, 1.00)}
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps({k: res[k] for k in
      ("cap_e_bonus_taxa_justa_pct_ano", "mistura_30_90",
       "orcamento_fixo_quantidade_flutuante")}, indent=1, ensure_ascii=False))
