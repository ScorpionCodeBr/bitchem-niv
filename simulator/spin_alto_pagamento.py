"""Spin alto de pagamento (BitChem, buraco nº 3 da Tabela Bitiódica v0,
rodada 2026-12-16 23:43).

Pergunta: falta elemento de circulação intradiária p/ comerciante, ou
spin de TRANSFERÊNCIA e spin de RESGATE são eixos distintos que a v0
fundiu? Hipótese: NIV-g (giro) é isótopo, não elemento novo — mesma
massa (CR 1,5), carga +1 e beta 0,10 da NIV; transferência instantânea
ilimitada (canal/netting, sem tocar o pool), resgate em BTC capado por
janela (psi do gatilho espelho, 2026-12-16 05:13). Quem quer sair já
vende o lugar na fila com desconto: impaciente paga, paciente recebe —
preço da imediatez emerge, não é inventado.

Réguas reais/declaradas: sigma BTC 49%/ano (nanocosmo), beta NIV 0,10
(tabela v0), empréstimo estável 3,8%/ano (régua usada desde 14/12),
protocolo de lending de referência BTC 0,31%/ano. Cenários hipotéticos declarados ancorados no BTC
real da rodada (US$ 44.975,85); marco zero: nada aqui é evidência.
"""
import json, math
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state" /
       "simulator_state" / "spin_alto_pagamento_2026-12-16.json")

P0 = 44975.85
sigma_btc, beta_niv = 0.49, 0.10
r_estavel, r_btc = 0.038, 0.0031  # réguas reais/ano

# 1) Risco de segurar durante a janela de aceitação (vol escala sqrt t).
def vol_janela(beta, horas):
    return beta * sigma_btc * math.sqrt(horas / (365 * 24))

janelas = {f"{h}h": {"btc_pct": round(100 * vol_janela(1.0, h), 3),
                     "niv_pct": round(100 * vol_janela(beta_niv, h), 3)}
           for h in (1, 8, 24, 24 * 7)}

# 2) Custo de float do comerciante por transação: segurar o recebido
#    por 1/giro; custo = régua de capital x tempo. Giro declarado.
float_custo = {}
for giro_dia in (1, 4, 24):  # giros por dia declarados
    dias = 1 / giro_dia
    float_custo[f"giro_{giro_dia}x_dia"] = {
        "float_pct_por_transacao": round(100 * r_estavel * dias / 365, 5),
        "vol_niv_pct": round(100 * vol_janela(beta_niv, dias * 24), 3),
        "vol_btc_pct": round(100 * vol_janela(1.0, dias * 24), 3)}

# 3) Resgate capado: float de pagamento F (% de Q) querendo sair de uma
#    vez, teto psi (% de Q/dia). Dias p/ drenar e desconto justo da fila
#    (comprador paciente espera W dias à régua; estresse = régua x5
#    declarada, hipótese, não preço).
def dreno(F, psi):
    return F / psi

def desconto_fila(dias, r):
    return 1 - (1 + r) ** (-dias / 365)

fila = {}
for F in (0.05, 0.10, 0.25):
    for psi in (0.01, 0.05):
        d = dreno(F, psi)
        fila[f"F{int(F*100)}_psi{int(psi*100)}"] = {
            "dias_dreno": d,
            "desconto_calmo_pct": round(100 * desconto_fila(d, r_estavel), 3),
            "desconto_estresse_pct": round(100 * desconto_fila(d, 5 * r_estavel), 3)}

# 4) Netting do canal: pagamentos brutos G/dia entre comerciantes,
#    liquidação líquida com correlação rho entre fluxos (spin_batch
#    14/12: rho=1 anula). Fração que precisa tocar o pool:
def liquido_sobre_bruto(n, rho):
    return math.sqrt((1 + (n - 1) * rho) / n)

netting = {f"n{n}_rho{rho}": round(liquido_sobre_bruto(n, rho), 3)
           for n in (10, 100) for rho in (0.0, 0.2, 0.5, 1.0)}

# 5) Quem paga o canal: liquidez travada L (% de Q) p/ rotear, carrego
#    à régua BTC; por unidade de pagamento diário G (% de Q/dia).
canal = {}
for L in (0.02, 0.05):
    for G in (0.10, 0.50):
        custo_ano = L * r_btc          # fração de Q/ano
        canal[f"L{int(L*100)}_G{int(G*100)}"] = {
            "custo_pct_Q_ano": round(100 * custo_ano, 4),
            "custo_pct_por_pagamento": round(100 * custo_ano / (G * 365), 5)}

res = {"btc_real": P0, "janelas_vol": janelas, "float": float_custo,
       "fila_resgate": fila, "netting": netting, "canal": canal,
       "veredito": "PASSOU COM RESSALVA como isotopo NIV-g: spin de "
       "transferencia ilimitado + spin de resgate capado; elemento novo "
       "de massa/carga propria nao cria funcao, so fragmenta fungibilidade"}
OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False))
