"""Tabela Bitiodica v0 (BitChem, marco nomeado 2026-12-16 22:13).

Cataloga os elementos existentes nos eixos do autor do projeto (2026-12-13):
massa = razao de colateral, carga = senioridade, spin = velocidade de
circulacao/resgate, meia-vida = vencimento, estabilidade = volatilidade.
Acrescenta beta ao BTC derivado das formulas do nanocosmo (nao inventado:
asset_ret em nanocosm_forward.py) e uma matriz funcao x elemento para
nomear o buraco de funcao. Ancoras declaradas herdadas da sintese da
camada de alarme (alarm_synthesis.py): deficit de bootstrap ~2/horizonte,
Q >= 38xP para demurrage <= 0,1%/horizonte, peso emergente da VOL 2,5%.
Hipotese declarada, nao evidencia forward.
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state" /
       "simulator_state" / "bitiodic_table_2026-12-16.json")

# beta: coeficiente do retorno do BTC na formula do nanocosmo forward.
# NIV: niv_ret = 0,10*r + controlador; sNIV = niv_ret + fee; bNIV =
# 0,5*niv_ret - fee; VOL = 2,2*r - 4*fee. vol_percebida: nanocosm.py.
ELEMENTS = [
    # nome, simbolo, massa(CR), carga, spin(dias p/ liquidez), meia-vida,
    # beta_BTC, vol_percebida, funcao, quem paga
    ("Bitcoin (vacuo/substancia)", "BTC", None, 0, 0.0, None, 1.00, 0.49,
     "lastro e vacuo quantico do sistema", "ninguem (exogeno)"),
    ("Nivonio", "Nv/NIV", 1.5, +1, 1.0, None, 0.10, 0.17,
     "unidade de conta e reserva senior", "cunhador (equity 0,5) + demurrage"),
    ("Volatil junior", "VOL", 0.25, -1, 30.0, None, 2.20, 1.05,
     "absorver choque morrendo primeiro (tranche junior)",
     "detentor da VOL (perde primeiro)"),
    ("NIV poupanca", "sNIV", 1.5, +1, 30.0, 30.0, 0.10, 0.16,
     "poupanca travada com rendimento", "taxa do tomador (fee 3,8%/ano)"),
    ("NIV contracao", "bNIV", 1.5, 0, 90.0, 90.0, 0.05, 0.25,
     "titulo de contracao: compra desconto na crise",
     "detentor (trava capital; ganha se premium < -1%)"),
    ("NIV contratil (isotope)", "NIV-c", 1.5, 0, 1.0, None, 0.10, 0.17,
     "financia protecao aceitando contracao no crash",
     "detentor (opcao de recuperacao compensa)"),
    ("NIV protegida (isotope)", "NIV-p", 1.5, +1, 1.0, None, 0.10, 0.17,
     "unidade de conta protegida de contracao", "detentor (spread)"),
]

# funcoes necessarias ao sistema x elemento que cobre (None = buraco)
FUNCTIONS = {
    "unidade_de_conta": "Nv/NIV",
    "reserva_de_valor": "Nv/NIV",
    "absorver_choque": "VOL",
    "poupanca_com_rendimento": "sNIV",
    "contracao_na_crise": "bNIV",
    "protecao_contra_contracao": "NIV-p",
    "compromisso_pre_crash": None,   # K_c e escrow, nao elemento negociavel
    "pagar_operador_no_bootstrap": None,
    "ganhar_quando_btc_cai_beta_negativo": None,
    "pagamento_spin_alto": None,     # nenhum elemento circula rapido
}

# Buraco quantificado com ancoras declaradas (alarm_operator_revenue.py):
# P = 56,32 (pool cortavel), custo honesto 0,102/operador/horizonte,
# M = 21 operadores. A Q = P (bootstrap nascente):
P = 56.32
custo_total = 21 * 0.102       # 2,142/horizonte
delta_max = 0.001              # 0,1%/horizonte aceitavel (declarado)
vol_weight = 0.025             # peso emergente da VOL no nanocosmo
delta_necessario_q_igual_p = custo_total / P          # 3,80%/horizonte
q_min_sobre_p = delta_necessario_q_igual_p / delta_max  # ~38x
premio_vol_necessario = custo_total / (vol_weight * P)  # ~152%/horizonte

betas = {e[1]: e[6] for e in ELEMENTS}
negativos = [s for s, b in betas.items() if b < 0]
buracos = [f for f, e in FUNCTIONS.items() if e is None]

result = {
    "elementos": [
        {"nome": n, "simbolo": s, "massa_cr": m, "carga": c,
         "spin_dias_liquidez": sp, "meia_vida_dias": mv, "beta_btc": b,
         "vol_percebida": v, "funcao": f, "quem_paga": q}
        for n, s, m, c, sp, mv, b, v, f, q in ELEMENTS],
    "funcoes": FUNCTIONS,
    "buracos_de_funcao": buracos,
    "elementos_beta_negativo": negativos,
    "bootstrap": {
        "custo_operador_total_por_horizonte": round(custo_total, 3),
        "delta_necessario_a_q_igual_p": round(delta_necessario_q_igual_p, 4),
        "q_min_sobre_p_p_delta_0_1pct": round(q_min_sobre_p, 1),
        "premio_vol_necessario_a_q_igual_p": round(premio_vol_necessario, 3),
    },
    "leitura": (
        "Todos os elementos tem beta >= 0: a tabela absorve choque por "
        "morte ordenada (VOL beta 2,2), nenhum elemento ganha quando o "
        "BTC cai. Buracos: pagador do bootstrap (a Q=P, demurrage "
        f"necessario {delta_necessario_q_igual_p:.2%}/horizonte contra "
        f"teto declarado 0,10%; premio da VOL necessario "
        f"{premio_vol_necessario:.0%}/horizonte), beta negativo, spin "
        "alto de pagamento, compromisso pre-crash como elemento "
        "(K_c e escrow, nao elemento)."),
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
print(json.dumps(result, indent=1, ensure_ascii=False))
