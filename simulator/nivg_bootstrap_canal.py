"""BitChem — bootstrap de canal do NIV-g (2026-12-17 01:43 -03).

Pergunta: quem trava os 2-5% de Q de liquidez de canal antes de haver
volume de pagamento (ultimo item nomeado da Tabela v1, 00:43)?
Regras herdadas: preco nao se inventa; reguas reais ja registradas
(protocolo de lending de referência BTC 0,31%/ano; emprestimo estavel 3,8%/ano; desconto de fila de
resgate do NIV-g 0,02-0,10% calmo / 0,10-0,48% estresse, rodada
2026-12-16 23:43). Cenarios declarados, nao evidencia (marco zero).

Tres pagadores candidatos:
 A) LSP externo (detentor de BTC roteando por taxa);
 B) comerciante autofinancia o proprio canal (outbound proprio,
    inbound do hub de netting);
 C) o proprio protocolo semeia o inventario do hub emitindo NIV-g
    contra o excesso de colateral/reserva — sem capital externo novo,
    ao custo de consumir buffer de solvencia.
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "nivg_bootstrap_canal_2026-12-17.json")

# Reguas reais registradas nas rodadas anteriores (nao inventadas aqui)
R_LENDING_BTC = 0.0031      # rendimento BTC emprestado, %/ano
R_ESTAVEL = 0.038        # regua de emprestimo estavel, %/ano
CR_NIV = 1.5             # massa do NIV-g (rodada 23:43)
FLOAT_Q = 0.10           # float de pagamento, fracao de Q (cenario 23:43)
L_GRID = [0.02, 0.03, 0.05]          # liquidez de canal, fracao de Q
SPIN_GRID = [1, 4, 24]               # giros/dia do float (cenario 23:43)
FEE_CAP_GRID = [0.0002, 0.001, 0.005]  # teto de taxa aceito: 0,02/0,10/0,50%
# desconto de saida da fila (23:43): meio das faixas declaradas
DESC_CALMO, DESC_ESTRESSE = 0.0006, 0.0029


def custo_anual(L, r):
    """Custo de oportunidade de travar L (fracao de Q) a regua r: fracao de Q/ano."""
    return L * r


def volume_anual(spin, theta=1.0):
    """Volume de pagamentos/ano em multiplos de Q."""
    return FLOAT_Q * spin * 365 * theta


def taxa_equilibrio(L, r, spin, theta=1.0):
    """Taxa por pagamento que paga o custo do canal."""
    return custo_anual(L, r) / volume_anual(spin, theta)


def theta_minimo(L, r, spin, fee_cap):
    """Fracao do volume maduro necessaria p/ a taxa teto pagar o canal."""
    return custo_anual(L, r) / (fee_cap * volume_anual(spin))


def cr_apos_semeadura(L, cr=CR_NIV):
    """Protocolo emite L de NIV-g sem colateral novo: CR cai de cr p/ cr/(1+L)."""
    return cr / (1 + L)


def queda_sobrevivivel(cr):
    """Queda do BTC que zera o excesso (CR->1): 1 - 1/cr."""
    return 1 - 1 / cr


def main():
    res = {"reguas": {"lending_btc_ano": R_LENDING_BTC, "estavel_ano": R_ESTAVEL,
                      "cr_niv": CR_NIV, "float_q": FLOAT_Q}}

    # A) LSP externo: taxa de equilibrio no volume maduro e theta minimo
    res["lsp_externo"] = {}
    for L in L_GRID:
        for nome, r in (("lending", R_LENDING_BTC), ("estavel", R_ESTAVEL)):
            res["lsp_externo"][f"L{L}_{nome}"] = {
                "custo_q_ano_pct": round(100 * custo_anual(L, r), 4),
                "taxa_eq_pct_spin1": round(100 * taxa_equilibrio(L, r, 1), 5),
                "taxa_eq_pct_spin24": round(100 * taxa_equilibrio(L, r, 24), 6),
                "theta_min_fee0.10_spin1": round(theta_minimo(L, r, 1, 0.001), 4),
                "theta_min_fee0.02_spin1": round(theta_minimo(L, r, 1, 0.0002), 4),
                "theta_min_fee0.10_spin4": round(theta_minimo(L, r, 4, 0.001), 4),
            }

    # B) Comerciante autofinancia: ele ja segura o float; travar o canal
    #    e o mesmo estoque, custo incremental = desconto de saida esperado
    #    (sair pela fila psi) em vez de rendimento perdido sobre estoque novo.
    #    Cenario declarado: 1 saida completa/ano no calmo, 1 no estresse a
    #    cada 5 anos.
    res["comerciante_auto"] = {
        "custo_saida_esperado_pct_do_float_ano":
            round(100 * (DESC_CALMO + DESC_ESTRESSE / 5), 4),
        "custo_q_ano_pct": round(100 * FLOAT_Q * (DESC_CALMO + DESC_ESTRESSE / 5), 5),
        "nota": "estoque ja existe (float); custo e liquidez de saida, nao capital novo",
    }

    # C) Semeadura pelo protocolo contra excesso de colateral
    res["semeadura_protocolo"] = {}
    for L in L_GRID:
        cr2 = cr_apos_semeadura(L)
        res["semeadura_protocolo"][f"L{L}"] = {
            "cr_antes": CR_NIV, "cr_depois": round(cr2, 4),
            "queda_sobrevivivel_antes_pct": round(100 * queda_sobrevivivel(CR_NIV), 2),
            "queda_sobrevivivel_depois_pct": round(100 * queda_sobrevivivel(cr2), 2),
            "custo_capital_externo": 0.0,
        }
    # Se em vez de emitir descoberto o protocolo usa a reserva (fundo de
    # seguro) p/ comprar/manter o inventario: reserva necessaria = L, e o
    # custo e o rendimento que a reserva deixaria de ganhar (regua protocolo de lending de referência).
    res["semeadura_via_reserva"] = {
        f"L{L}": {"reserva_necessaria_pct_q": 100 * L,
                  "custo_q_ano_pct": round(100 * custo_anual(L, R_LENDING_BTC), 4)}
        for L in L_GRID}

    # Conservacao: receita de taxa no theta minimo == custo (verificacao)
    L, r, spin, fee = 0.03, R_ESTAVEL, 1, 0.001
    th = theta_minimo(L, r, spin, fee)
    assert abs(fee * volume_anual(spin, th) - custo_anual(L, r)) < 1e-12
    # Semeadura: colateral total nao muda, passivo sobe L
    assert abs(cr_apos_semeadura(0.03) * 1.03 - CR_NIV) < 1e-12

    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
