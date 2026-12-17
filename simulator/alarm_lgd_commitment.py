"""BitChem: LGD estrutural do cunhador, alpha descontinuo e K_c de cunhagem.

Buraco nomeado em 2026-12-16 19:43: pi (risco percebido do sistema) e
endogeno e pode saltar no primeiro crash sem historico vivido; alpha(pi)
pode colapsar de forma descontinua e nenhum p razoavel recruta cunhador.
Defesa precisa de LGD estruturalmente baixo + estoque pre-comprometido
no calmo (K_c).

Correcao testada aqui: a rodada anterior cobrou pi*LGD*CR sobre a face,
como se falhar o sistema custasse todo o colateral travado. Quem cunha
E VENDE a NIV ja recebeu ~(1+p)R; se o sistema morre, a divida morre
junto e a perda liquida contra nao cunhar e o equity (CR-1-p)R, nao
CR*R. Cobrar CR superestima o termo de confianca por ~3x a CR=1,5 --
salvo obrigacao legal/social de ressarcir detentores, que e desenho,
nao fisica. A opcao de abandonar (default) capa a perda no equity.

Desenhos de LGD baixo atacados por modo de falha (pi decomposto,
hipoteses declaradas): (a) roubo/captura de custodia, (b) bug que
congela, (c) captura de governanca/mediana (R inflado, liquidacao
injusta), (d) morte de vivacidade (fundos presos p/ sempre).
- timelock de devolucao (dead-man): mata (d) e (b) viram atraso;
- cofre auto-custodiado com liquidacao pre-assinada (covenant/DLC):
  mata (a); (c) fica capado ao bonus b, pois o caminho pre-assinado
  devolve o excedente ao cunhador;
- teto de exposicao por cunhador: nao muda p* linear, muda o premio
  de aversao a risco (perda como fracao do patrimonio);
- seguro mutuo financiado pelo premio: sem almoco gratis no periodo;
  so acumulo calmo pre-financia, e cobertura total = dobrar colateral.
- K_c de cunhagem pre-comprometido no calmo (escrow irrevogavel,
  cunha-e-vende automatico a p>=gatilho): compra o compromisso antes
  de pi saltar; dimensionado p/ alpha->0 (Delta inteiro).

Tudo analitico sobre ancoras declaradas (CR=1,5, base p*=1,84% do
maximalista no crash de 50%, Delta=10% de Q; herdado de 19:13/19:43).
Marco zero: nada disto e evidencia forward; fiat so termometro.
"""
import json
from pathlib import Path

CR = 1.5
BASE = 0.0184          # p* maximalista q=0 crash 50%, sem risco de sistema
DELTA = 0.10           # demanda a atender, fracao de Q
Q = 2142.0             # escala herdada (face), so p/ tamanhos absolutos


def p_star_old(pi, lgd=1.0, cr=CR, base=BASE):
    """Rodada anterior: pi*lgd*cr (perda = colateral inteiro)."""
    return base + pi * lgd * cr


def p_star_equity(pi, lgd=1.0, cr=CR, base=BASE):
    """Correcao: perda liquida = lgd*(cr-1-p); resolve p = base+pi*perda."""
    return (base + pi * lgd * (cr - 1)) / (1 + pi * lgd)


def p_star_modes(modes, cr=CR, base=BASE):
    """modes: lista (pi_modo, perda_por_face). p = base + soma pi*perda,
    com perda ja liquida do produto da venda quando aplicavel."""
    return base + sum(pi * loss for pi, loss in modes)


def crra_premium(pi, frac_wealth_lost, gamma):
    """Premio de certeza equivalente (fracao do patrimonio) p/ loteria
    perder frac_wealth_lost com prob pi, utilidade CRRA gamma.
    CE: (1-ce)^(1-g) = (1-pi) + pi*(1-f)^(1-g). Premio alem da perda
    esperada = ce - pi*f."""
    if gamma == 1:
        ce = 1 - (1 - frac_wealth_lost) ** pi
    else:
        ce = 1 - ((1 - pi) + pi * (1 - frac_wealth_lost) ** (1 - gamma)) ** (1 / (1 - gamma))
    return ce - pi * frac_wealth_lost


def insurance_periods(pi, cover_frac, theta, p, cr=CR):
    """Periodos calmos p/ fundo (theta do premio p sobre Q) acumular
    cover_frac do equity em risco (cr-1)*Q. Cobertura total exige
    (cr-1)/(theta*p) periodos -- e o fundo vira segundo colateral."""
    return cover_frac * (cr - 1) / (theta * p)


def kc_mint_size(delta=DELTA, cr=CR, q=Q):
    """BTC a pre-travar p/ cunhar delta inteiro se alpha->0; e caixa
    equivalente p/ apenas comprar a NIV a premio p."""
    return {"trava_btc_valor": delta * cr * q, "face": delta * q,
            "trava_pct_Q": 100 * delta * cr}


def kc_fee(lam_crash, p_star_crash, p_trigger, delta=DELTA):
    """Taxa justa anual do compromisso (% de Q/ano): com prob lam o
    crash vem, o K_c cunha a p_trigger em vez de p*_crash; a diferenca
    sobre delta e o custo que a taxa pre-paga no calmo."""
    return lam_crash * max(0.0, p_star_crash - p_trigger) * delta


def timelock_delay_cost(mu_annual, delay_days):
    """Custo de capital preso no atraso do dead-man (% do travado)."""
    return mu_annual * delay_days / 365


def main():
    out = {}

    # 1) Correcao equity vs colateral inteiro.
    out["p_star_old_vs_equity_pct"] = {
        f"pi={pi:.1%}": {"antigo_CR": round(100 * p_star_old(pi), 2),
                         "corrigido_equity": round(100 * p_star_equity(pi), 2)}
        for pi in (0.005, 0.01, 0.03, 0.05, 0.10)
    }

    # 2) Modos de falha declarados (pi por periodo de 30d no crash) e
    #    perda por face sob cada desenho. Equity = CR-1 = 0,5.
    eq = CR - 1
    pi_modes = {"a_roubo_custodia": 0.01, "b_bug_congela": 0.01,
                "c_captura_R": 0.01, "d_morte_vivacidade": 0.005}
    designs = {
        # custodia pooled multisig: tudo custa o equity (default capa)
        "pooled_multisig": {m: eq for m in pi_modes},
        # dead-man timelock 90d, mu=5%/ano sobre travado 1,5: atraso
        # custa 1,5*5%*90/365=0,0185/face; roubo com chave nao muda;
        # captura de R liquida injusto: perde equity menos bonus 10%
        "timelock_deadman": {"a_roubo_custodia": eq,
                             "b_bug_congela": timelock_delay_cost(0.05, 90) * CR,
                             "c_captura_R": eq - 0.10,
                             "d_morte_vivacidade": timelock_delay_cost(0.05, 90) * CR},
        # auto-custodia + liquidacao pre-assinada devolvendo excedente:
        # roubo impossivel sem chave do cunhador (perda 0); captura so
        # embolsa o bonus b=10% da face; bug/morte = atraso timelock
        "autocustodia_preassinada": {"a_roubo_custodia": 0.0,
                                     "b_bug_congela": timelock_delay_cost(0.05, 90) * CR,
                                     "c_captura_R": 0.10,
                                     "d_morte_vivacidade": timelock_delay_cost(0.05, 90) * CR},
    }
    out["p_star_por_desenho_pct"] = {
        name: round(100 * p_star_modes([(pi_modes[m], loss[m]) for m in pi_modes]), 2)
        for name, loss in designs.items()
    }
    out["pi_total_declarado_pct"] = 100 * sum(pi_modes.values())

    # 3) Teto de exposicao: premio de aversao (alem da perda esperada),
    #    convertido p/ % da face cunhada. Trava = 1,5*face; se a trava
    #    e f do patrimonio, face = f/1,5 do patrimonio.
    out["aversao_premio_pct_da_face"] = {}
    for f in (0.05, 0.20, 0.50):
        for gamma in (2, 3):
            # perder o equity = perder f*(0,5/1,5)=f/3 do patrimonio
            prem = crra_premium(0.035, f / 3, gamma)
            out["aversao_premio_pct_da_face"][f"trava={f:.0%}_patrimonio,gamma={gamma}"] = \
                round(100 * prem / (f / CR), 2)

    # 4) Seguro mutuo: periodos de 30d p/ acumular cobertura.
    out["seguro_periodos_30d"] = {
        f"theta={th:.0%},p={p:.0%},cobertura={cov:.0%}_equity":
            round(insurance_periods(0.03, cov, th, p), 1)
        for th in (0.25, 0.5) for p in (0.01, 0.03) for cov in (0.25, 1.0)
    }
    # solvencia no periodo: theta*p >= pi*(cr-1) ?
    out["seguro_theta_minimo_periodo"] = {
        f"pi={pi:.0%},p={p:.0%}": round(pi * eq / p, 2)
        for pi in (0.01, 0.03) for p in (0.01, 0.03, 0.09)
    }

    # 5) K_c de cunhagem p/ alpha->0 e taxa do compromisso.
    out["kc_tamanho"] = {f"delta={d:.0%}Q": kc_mint_size(d) for d in (0.05, 0.10, 0.20)}
    out["kc_taxa_pct_Q_ano"] = {
        f"lambda={lam:.0%}/ano,p*_crash={ps:.0%},gatilho={pt:.0%}":
            round(100 * kc_fee(lam, ps, pt), 3)
        for lam in (0.25, 0.5, 1.0) for ps in (0.032, 0.063) for pt in (0.02, 0.03)
    }
    # delta de demurrage equivalente sobre Q p/ pagar a taxa (lambda=0,5)
    out["kc_delta_equiv_pct_Q_ano"] = {
        f"p*_crash={ps:.0%},gatilho={pt:.0%}":
            round(100 * kc_fee(0.5, ps, pt), 3)
        for ps in (0.032, 0.063) for pt in (0.02, 0.03)
    }

    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_lgd_commitment_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
