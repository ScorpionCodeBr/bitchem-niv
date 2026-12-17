"""BitChem: entrada de tomador novo pos-crash como reposicao de cobertura.

Hipotese declarada, ancorada no BTC real de hoje; nao e evidencia historica.
Por 1 NIV senior existente, pool inicial 4,0 (CR 400%). Apos queda d, o pool
vale C0 = 4*(1-d). Tomador novo cunha x (em fracao do passivo existente)
travando 4x ao preco pos-queda. Cobertura resultante: (C0+4x)/(1+x).
x para meta T: (T-C0)/(4-T), valido para T<4.

Incentivo: cunhar ao par e vender a mercado com desconto delta rende
(1-delta) por unidade e a divida repaga ao par; o tomador so entra se o
premio de mercado cobrir spread + risco de subsidiar o passivo velho.
Subsidio: se o BTC cair mais 30% depois da entrada, no pool comum o
colateral novo cobre parte do buraco velho; isolado (covered bond
segregado), nao cobre. Comparamos o equity do tomador novo nos dois mundos.
"""
import json
from pathlib import Path

OUT = (Path(__file__).resolve().parents[1] / "state"
       / "simulator_state" / "new_borrower_2026-12-13.json")

# Reguas reais de hoje (rodadas anteriores de 2026-12-13)
SPREAD = 0.0119        # spread de mercado USDC borrow-supply, a.a.
USDC_BORROW = 0.0446   # teto do que tomador paga hoje, a.a.


def mint_needed(c0, target):
    if c0 >= target:
        return 0.0
    return (target - c0) / (4.0 - target)


def subsidy(drop, target, further=0.30):
    """Equity do tomador novo apos nova queda de 30%: pool comum vs segregado.

    Equity isolado: max(4x*(1-further) - x, 0) (divida ao par, sem bad debt
    proprio se positivo). No pool comum, o senior total (1+x) e pago do pool
    total; o que sobra e do conjunto de tomadores, e a fatia do novo e
    proporcional ao colateral travado. Se o pool < passivo, equity = 0 e o
    haircut e do senior.
    """
    c0 = 4.0 * (1 - drop)
    x = mint_needed(c0, target)
    if x == 0:
        return x, None
    pool_after = (c0 + 4 * x) * (1 - further)
    senior = 1 + x
    equity_total = max(pool_after - senior, 0.0)
    share_new = 4 * x / (c0 + 4 * x)
    equity_pooled = equity_total * share_new
    equity_isolated = max(4 * x * (1 - further) - x, 0.0)
    return x, {
        "x_fracao_passivo": round(x, 4),
        "equity_novo_pool_comum": round(equity_pooled, 4),
        "equity_novo_segregado": round(equity_isolated, 4),
        "subsidio_ao_velho": round(equity_isolated - equity_pooled, 4),
        "subsidio_pct_do_travado": round(
            (equity_isolated - equity_pooled) / (4 * x) * 100, 2),
        "haircut_senior_pool_comum_pct": round(
            max(0.0, 1 - pool_after / senior) * 100, 2),
    }


def main():
    rows = {}
    for drop in (0.30, 0.50, 0.65, 0.75):
        c0 = 4.0 * (1 - drop)
        rows[f"queda_{int(drop*100)}pct"] = {
            "cobertura_pos_queda_pct": round(c0 * 100, 1),
            "cunhagem_nova_pct_do_passivo": {
                f"meta_{int(t*100)}pct": round(mint_needed(c0, t) * 100, 1)
                for t in (2.5, 3.0, 3.5)},
            "subsidio_se_cair_mais_30pct": {
                f"meta_{int(t*100)}pct": subsidy(drop, t)[1]
                for t in (2.5, 3.0)},
        }
    # Breakeven de preco: cunhar 1, vender a (1+premio), repagar 1 em 1 ano
    # pagando spread; premio minimo = spread (sem contar subsidio/risco).
    # Com desconto delta, perda imediata delta + spread; para compensar via
    # alavancagem (comprar BTC com o caixa), o BTC precisa subir g tal que
    # (1-delta)*g = delta + spread.
    breakeven = {}
    for delta in (0.0, 0.02, 0.05, 0.10):
        breakeven[f"desconto_{int(delta*100)}pct"] = {
            "perda_1ano_pct_da_cunhagem": round((delta + SPREAD) * 100, 2),
            "alta_btc_necessaria_pct": round(
                (delta + SPREAD) / (1 - delta) * 100, 2),
        }
    result = {
        "hipotese_declarada": True,
        "reguas_reais_hoje": {"spread_aa": SPREAD, "usdc_borrow_aa": USDC_BORROW,
                              "funding_perp": "~0%/8h"},
        "premissas": "CR novo 400% ao preco pos-queda; pool comum; divida ao par",
        "cenarios": rows,
        "breakeven_tomador_novo": breakeven,
        "premio_minimo_1ano_pct": round(SPREAD * 100, 2),
    }
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
