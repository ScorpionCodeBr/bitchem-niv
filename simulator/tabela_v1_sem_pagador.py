"""Tabela Bitiodica v1 sem pagador externo (BitChem, sintese dos 4 buracos,
rodada 2026-12-17 00:43).

Pergunta: depois de atacar os 4 buracos da v0 (bootstrap, beta negativo,
spin alto, K_c negociavel) e nenhum fechar sem pagador novo/venue externa,
o que a Tabela v1 pode afirmar SO com demanda interna pela estabilidade?
Teste unico: orcamento consolidado (ledger) -- somar TODOS os custos que
as rodadas anteriores precificaram, sem dupla contagem, e resolver quem
paga dentro do sistema: (i) demurrage delta do detentor de NIV, ou
(ii) spread retido da taxa do tomador (tomador paga 3,8%/ano, regua
estavel do nanocosmo; sNIV recebe 0,7*fee na formula do forward, logo
spread retido = 0,3*3,8% sobre o estoque sNIV -- cenario declarado com
share emergente 32,1% do nanocosmo, NAO evidencia de demanda).

Ancoras herdadas (declaradas, nao evidencia forward; marco zero):
- Operadores: custo total M*0,102 = 2,142/horizonte (alarm_operator_
  revenue.py, base r=1%); horizonte ~1 ano declarado p/ comparar taxas
  anuais. Pool P=56,32; Q de referencia 2142 = 38xP (alarm_committed_
  capital.py).
- K_c=50 sobre Q=2142 (2,33% de Q), escala com Q (deficit de fluxo
  proporcional). Taxa justa: 8,9%/ano (30d, bonus 10%) ou 19,3%/ano
  (90d) de kc_elemento_negociavel.py -- NAO os 5%/ano declarados.
- Canal NIV-g: liquidez 2-5% de Q custa 0,006-0,016% de Q/ano
  (spin_alto_pagamento.py); uso 0,011% (meio, declarado).
- INV beta negativo: fora do nucleo (escala exige venue externa,
  inv_beta_negativo.py); VOL/sNIV/bNIV: pagador e o proprio detentor
  (perde primeiro / trava capital), custo de caixa anual zero no ledger,
  mas capital em risco -- registrado, nao somado como caixa.
BTC real da rodada: US$ 45.139,41 (exchange de referência BTC/USDT via feed de mercado,
03:42 UTC 17/12; fiat so termometro).
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state" /
       "simulator_state" / "tabela_v1_sem_pagador_2026-12-17.json")

P, Q_REF = 56.32, 2142.0
OP_TOTAL = 2.142            # unidades/horizonte (~ano declarado)
KC_RATIO = 50.0 / Q_REF     # K_c proporcional a Q
CANAL_PCT_Q = 0.011         # % de Q/ano, meio da faixa 0,006-0,016
FEE_TOMADOR, SHARE_SNIV = 0.038, 0.321
SPREAD_PCT_Q = 100 * 0.3 * FEE_TOMADOR * SHARE_SNIV   # % de Q/ano

ELEMENTOS_V1 = {
    "nucleo_pagador_interno": [
        "BTC (vacuo/lastro)", "Nv/NIV (unidade senior)",
        "VOL (junior, detentor perde primeiro)",
        "sNIV (tomador paga fee)", "bNIV (detentor trava capital)",
        "NIV-g (isotopo pagamento, canal custeado no ledger)",
        "Kc token (compromisso, custeado a taxa JUSTA no ledger)"],
    "termometro_nao_capital": ["preco publico do Kc", "premium NIV"],
    "condicional_externo_fora_do_nucleo": [
        "INV beta negativo (venue perp; cap interno 0,83-1,37/100)"],
    "custo_nao_elemento": ["camada de operadores opcao (a), M=21, k=7"],
}

res = {"elementos_v1": ELEMENTOS_V1,
       "spread_retido_pct_Q_ano_cenario": round(SPREAD_PCT_Q, 3),
       "kc_ratio_pct_Q": round(100 * KC_RATIO, 2), "cenarios": {}}

for tenor, taxa_justa in (("Kc30d", 0.089), ("Kc90d", 0.193)):
    kc_pct = 100 * KC_RATIO * taxa_justa
    piso = kc_pct + CANAL_PCT_Q          # custo %Q quando Q -> infinito
    for qmult in (1, 10, 26, 38, 100, 1000):
        q = qmult * P
        op_pct = 100 * OP_TOTAL / q
        total = op_pct + piso
        res["cenarios"][f"{tenor}_Q{qmult}P"] = {
            "operador_pct_Q": round(op_pct, 3),
            "kc_pct_Q": round(kc_pct, 3), "canal_pct_Q": CANAL_PCT_Q,
            "delta_necessario_pct_Q_ano": round(total, 3),
            "spread_cobre": SPREAD_PCT_Q >= total,
            "residuo_spread_menos_custo_pct_Q": round(SPREAD_PCT_Q - total, 3)}
    # Q minimo p/ spread cobrir tudo: OP/Q = spread - piso
    folga = SPREAD_PCT_Q - piso
    res[f"{tenor}_piso_pct_Q_ano_Q_infinito"] = round(piso, 3)
    res[f"{tenor}_Q_minimo_spread_cobre_xP"] = (
        round(100 * OP_TOTAL / folga / P, 1) if folga > 0 else None)

# Conservacao: fontes = custos + residuo, por construcao do ledger;
# checagem numerica no cenario de referencia Kc30d/Q38P.
c = res["cenarios"]["Kc30d_Q38P"]
assert abs(c["operador_pct_Q"] + c["kc_pct_Q"] + c["canal_pct_Q"]
           - c["delta_necessario_pct_Q_ano"]) < 0.002

# Leitura: (1) operador e custo FIXO -- unico termo com economia de
# escala; Kc e canal sao proporcionais a Q, logo existe PISO de custo
# ~0,22%/ano de Q (Kc30d) que escala nenhuma apaga: alguem interno paga
# sempre. (2) A 5%/ano declarados o Kc escondia subsidio; a taxa justa
# o piso sobe de ~0,13% p/ 0,22%. (3) Spread do tomador (cenario)
# cobre o ledger inteiro a partir de Q~26xP com Kc30d, mas NUNCA com
# Kc90d (piso 0,46% > spread 0,37%): tenor curto e obrigatorio e
# reprecifica no estresse -- risco de rolagem e o preco. (4) Sem
# tomador (share sNIV -> 0), delta do detentor e a unica fonte: a
# Tabela v1 sobrevive, mas como moeda que cobra ~0,32%/ano a Q=38P
# (0,22% no limite) pela propria estabilidade. Demanda por isso segue
# hipotese declarada -- quem compraria, a que preco, e a pergunta que
# so o forward/piloto responde, nao esta sintese.
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))
