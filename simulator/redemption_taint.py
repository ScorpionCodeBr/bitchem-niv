"""BitChem rodada 2026-12-14 09:13 -03: quem absorve o taint no resgate?

Hipotese declarada sobre o estado de hoje (marco zero respeitado; nada
aqui e evidencia historica). Herdado de 08:13/08:43: teto de arbitragem
0,50%, t = fracao contaminada do estoque, perda = desconto esperado da
nota contaminada (10/20/50%), q = fracao do fluxo que toca fonte
listada por giro, spin = giros/ano, mu = limpeza/ano via resgate.

Pergunta: no resgate, quem paga o taint -- pool de BTC (par sem
triagem), todos os detentores (haircut uniforme), o detentor da nota
contaminada (haircut proporcional) ou o emissor do escrow/VOL?

Identidade central: a perda esperada do estoque, t*perda, ja existe;
o desenho do resgate so escolhe a incidencia e os incentivos.
"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "redemption_taint_2026-12-14.json"

T_GRID = [0.001, 0.005, 0.01, 0.025, 0.05, 0.10]
LOSS_GRID = [0.10, 0.20, 0.50]
SPIN_GRID = {"poupador": 2, "media_estoque": 12, "comerciante_semanal": 52, "comerciante_diario": 365}
Q_GRID = [0.0001, 0.001, 0.01]


def stock_loss(t, loss):
    """Perda esperada embutida no estoque, fracao do estoque."""
    return t * loss


def steady_state_annual_cost(spin, q, loss):
    """Custo/ano de absorver no par a contaminacao nova gerada por ano.

    Novas notas contaminadas/ano ~= spin*q (fracao do estoque, q pequeno);
    cada uma resgatada ao par custa `loss` ao pool. Fracao do estoque/ano.
    """
    return spin * q * loss


def uniform_haircut_breakeven(share_c_in_redemptions, loss):
    """Haircut uniforme h que zera o pool: h = participacao contaminada
    no fluxo de resgate x perda. Limpa paga h; contaminada ganha loss-h."""
    return share_c_in_redemptions * loss


def adverse_selection(t0, loss, g=5.0, periods=24):
    """Resgate com haircut uniforme de equilibrio, selecao adversa.

    Declarado: a cada periodo (mes), a propensao a resgatar da nota
    contaminada e g vezes a da limpa (ganho loss-h > 0 enquanto h<loss);
    o pool fixa h de equilibrio sobre o fluxo realizado; notas limpas
    que resgatam saem e sao reemitidas limpas (estoque constante);
    contaminadas resgatadas sao limpas pela reemissao. Sem geracao nova
    de contaminacao (isola o canal). Retorna a trajetoria de t e h.
    """
    t = t0
    traj = []
    for _ in range(periods):
        share_c = g * t / (g * t + (1 - t)) if t > 0 else 0.0
        h = uniform_haircut_breakeven(share_c, loss)
        traj.append({"t": t, "share_c_fluxo": share_c, "h": h})
        # fracao do estoque resgatada no periodo: declarada 1/3 (tenor ~90d)
        mu_p = 1 / 3
        redeemed_c = min(t, mu_p * share_c)  # nao resgata mais contaminada que o estoque
        traj[-1]["custo_periodo_pct_estoque"] = round(100 * redeemed_c * loss, 4)
        t = max(0.0, t - redeemed_c)  # reemissao nasce limpa
        if t < 1e-9:
            break
    return traj


def proportional_haircut(t, loss, market_observes_taint):
    """Haircut proporcional: contaminada resgata 1-loss, limpa 1.

    Se o mercado observa o taint, o preco secundario ja e 1-loss e o
    resgate apenas confirma: sem subsidio, sem selecao adversa, limpeza
    acontece ao custo do detentor contaminado (racha de preco de 08:13).
    Se o mercado NAO observa (ao portador, preco pooled 1-t*loss), o
    detentor contaminado vende no mercado pooled em vez de resgatar:
    mu efetivo da contaminada -> 0, a limpa resgata ao par, e o taint
    circula para sempre (Gresham). Retorna os precos relevantes.
    """
    return {
        "resgate_contaminada": 1 - loss,
        "resgate_limpa": 1.0,
        "preco_mercado_contaminada": (1 - loss) if market_observes_taint else (1 - t * loss),
        "ganho_vender_vs_resgatar_contaminada": (
            0.0 if market_observes_taint else (1 - t * loss) - (1 - loss)
        ),
        "limpeza_contaminada_acontece": market_observes_taint,
    }


def main():
    res = {
        "stock_loss_pct": {
            f"t={t:.3%} perda={loss:.0%}": round(100 * stock_loss(t, loss), 4)
            for t in T_GRID for loss in LOSS_GRID
        },
        "steady_state_annual_cost_pct_estoque": {
            f"{name} q={q:.2%} perda=20%": round(100 * steady_state_annual_cost(spin, q, 0.20), 4)
            for name, spin in SPIN_GRID.items() for q in Q_GRID
        },
        "uniform_haircut": {
            f"t={t:.3%} g={g} perda=20%": {
                "share_c_fluxo": round(g * t / (g * t + 1 - t), 4),
                "h_pct": round(100 * uniform_haircut_breakeven(g * t / (g * t + 1 - t), 0.20), 4),
            }
            for t in [0.01, 0.025, 0.05] for g in [1, 5, 20]
        },
        "adverse_selection_t2.5_g5": adverse_selection(0.025, 0.20, g=5.0),
        "adverse_selection_t2.5_g20": adverse_selection(0.025, 0.20, g=20.0),
        "proportional": {
            "mercado_observa": proportional_haircut(0.025, 0.20, True),
            "mercado_nao_observa": proportional_haircut(0.025, 0.20, False),
        },
        # ancora real de q (termometro, nao evidencia sobre a NIV):
        # Chainalysis 2025: ilicito US$154bi (<1% do volume atribuido),
        # stablecoins 84% do ilicito; A7A5 (sancionada) ~US$93,3bi disso.
        "q_anchor": {
            "ilicito_total_usd_bi": 154,
            "stable_share_ilicito": 0.84,
            "stable_ilicito_usd_bi": round(154 * 0.84, 1),
            "menos_a7a5_usd_bi": round(154 * 0.84 - 93.3, 1),
            "ilicito_share_volume_total": "<1%",
        },
    }
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
