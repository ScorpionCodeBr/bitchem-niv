"""BitChem: estoque q~0, custo de oportunidade do maximalista e sinal do premio.

Buraco nomeado em 2026-12-16 19:13: no crash de 50% quem cunha e o
maximalista (q=0, p*=1,84%), mas o modelo nao cobrava (i) o tamanho do
estoque nunca-vende em relacao a Q, (ii) cunhar vs comprar a queda, nem
(iii) premio alto lido como instabilidade pelo poupador.

Correcao de enquadramento testada aqui: cunhar consome BTC travado;
comprar a queda consome caixa em fiat/stable. Sao estoques distintos --
o custo de oportunidade so morde onde o mesmo capital serve aos dois.
O que morde de verdade pode ser o risco percebido do sistema novo
(pi_falha x LGD sobre o colateral travado), correlacionado ao crash.

Tudo analitico sobre ancoras declaradas (herdadas de alarm_mint_stress.py:
Q=2142, CR=1,5, T=30d, p*_max_crash=1,84%). Cenarios de estoque sao
hipoteses declaradas, nao medicoes. Marco zero: nada disto e evidencia
forward; fiat so termometro.
"""
import json
from pathlib import Path

CR = 1.5
P_STAR_MAX = 0.0184          # p* do maximalista q=0 no crash de 50% (19:13)
DELTA = 0.10                 # demanda de estoque a atender, fracao de Q


def alpha_needed(q_over_supply, stock_q0_over_supply, delta=DELTA, cr=CR):
    """Fracao do estoque q~0 que precisa aceitar travar p/ atender delta.

    Travar = delta*CR*Q (em valor BTC). alpha* = trava / estoque_q0.
    """
    return delta * cr * q_over_supply / stock_q0_over_supply


def mint_return_on_equity(p, cr=CR):
    """Ganho p*R sobre equity travado (cr-1)*R, por periodo T."""
    return p / (cr - 1)


def p_star_with_system_risk(pi_fail, lgd=1.0, cr=CR, base=P_STAR_MAX):
    """p* + pi*LGD*CR: falhar o sistema custa o colateral travado.

    Por 1 NIV (face R): trava cr*R; perda esperada pi*lgd*cr*R, que o
    premio p*R precisa cobrir. lgd=1 = perda total do colateral.
    """
    return base + pi_fail * lgd * cr


def dip_return(drop, recovery_frac):
    """Comprar apos queda `drop`, recuperando recovery_frac da queda.

    Preco 1 -> 1-drop -> 1-drop+recovery_frac*drop. Retorno sobre caixa.
    """
    return recovery_frac * drop / (1 - drop)


def saver_entry_loss(p_buy, p_after):
    """Perda de quem compra a premio p_buy se o premio volta a p_after."""
    return 1 - (1 + p_after) / (1 + p_buy)


def premium_decay_days(delta, mint_flow_per_day):
    """Dias p/ cunhagem atender delta (fracao de Q) ao fluxo dado."""
    return delta / mint_flow_per_day


def main():
    out = {}

    # 1) Estoque: alpha* necessario, por tamanho de Q e do estoque q~0.
    out["alpha_needed_pct"] = {
        f"Q={q:.3%} supply, estoque_q0={s:.0%}": round(
            100 * alpha_needed(q, s), 4)
        for q in (0.00001, 0.0001, 0.001, 0.01)
        for s in (0.05, 0.15, 0.30)
    }
    # Q em que alpha*=1% (1 em 100 maximalistas aceita travar), estoque 15%
    out["q_over_supply_at_alpha_1pct_stock15"] = 0.01 * 0.15 / (DELTA * CR)

    # 2) Cunhar vs comprar a queda: retornos sobre capitais distintos.
    out["mint_roe_pct_T30"] = {f"p={p:.0%}": round(100 * mint_return_on_equity(p), 2)
                               for p in (0.01, 0.02, 0.05, 0.09)}
    out["dip_return_pct"] = {
        f"queda={d:.0%},recupera={r:.0%}": round(100 * dip_return(d, r), 1)
        for d in (0.30, 0.50) for r in (0.25, 0.50, 1.00)
    }
    # Cunhar E comprar a queda com o produto da venda (alavancagem):
    # vende 1 NIV a (1+p)R em fiat, compra BTC no fundo; deve R sats.
    # Se BTC recupera g, posicao extra vale (1+p)(1+g)R, divida R sats
    # vale (1+g)R em fiat do fundo -> lucro fiat/R_fundo = p*(1+g).
    out["mint_and_dip_profit_pct_of_R"] = {
        f"p={p:.0%},g={g:.0%}": round(100 * p * (1 + g), 2)
        for p in (0.02, 0.05) for g in (0.0, 0.5, 1.0)
    }

    # 3) Risco de sistema: o termo que domina p* do maximalista.
    out["p_star_system_risk_pct"] = {
        f"pi={pi:.1%},lgd={lgd:.0%}": round(100 * p_star_with_system_risk(pi, lgd), 2)
        for pi in (0.001, 0.005, 0.01, 0.03, 0.05) for lgd in (0.5, 1.0)
    }

    # 4) Sinal ao poupador: perda de entrada no topo do premio e duracao.
    out["saver_entry_loss_pct"] = {
        f"compra_p={p:.0%}->1%": round(100 * saver_entry_loss(p, 0.01), 2)
        for p in (0.02, 0.05, 0.09)
    }
    out["premium_decay_days"] = {
        f"fluxo={f:.1%}Q/dia": round(premium_decay_days(DELTA, f), 1)
        for f in (0.005, 0.01, 0.025, 0.05)
    }

    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_maximalist_stock_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
