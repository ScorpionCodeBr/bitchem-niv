"""t endogeno: a fracao contaminada do estoque como funcao da circulacao.

Rodada 2026-12-14 08:43 -03. Hipotese declarada sobre o estado de hoje;
nao e evidencia sobre a NIV (marco zero: so o nanocosmo forward conta).

Herdado de 08:13: teto de arbitragem do desconto = custo de atestacao
0,50%; equilibrio interior da nao atestada exige t*perda <= 0,50%, logo
t_crit = 0,005/perda (5,0% / 2,5% / 1,0% para perda 10/20/50%).

Pergunta: t e propriedade do historico de circulacao. Como t evolui com
o spin (giros/ano), com a profundidade do lookback da lista negativa e
com a taxa de limpeza (resgate+reemissao, expiracao do lookback)?
Existe spin acima do qual t cruza t_crit sozinho?

Parametros declarados (hipotese, nao medicao):
  q     = fracao do fluxo que toca fonte listada por giro: 0,01/0,1/1%
  spin  = giros/ano da nota media: poupador ~2, media ~12, comerciante 52-365
  W     = janela de lookback da lista: 90 dias ou 1 ano
  mu    = taxa de limpeza/ano (resgate com reemissao fresca + expiracao)
  g     = multiplicador de velocidade da nota contaminada (Gresham)
"""
import json
import math
from pathlib import Path

TETO = 0.005  # custo de atestacao por ciclo (ancora de 07:43/08:13)
PERDAS = [0.10, 0.20, 0.50]
QS = [0.0001, 0.001, 0.01]
SPINS = {"poupador": 2, "media_estoque": 12, "comerciante_semanal": 52,
         "comerciante_diario": 365}
OUT = Path(__file__).resolve().parents[1] / "state/simulator_state/contamination_dynamics_2026-12-14.json"


def t_crit(perda):
    return TETO / perda


def k_crit(q, perda):
    """Giros de lookback (poison taint) ate t atingir t_crit."""
    return math.log(1 - t_crit(perda)) / math.log(1 - q)


def t_poison(q, k):
    return 1 - (1 - q) ** k


def spin_crit(q, perda, janela_anos):
    """Spin (giros/ano) que, dentro da janela W, acumula K_crit giros."""
    return k_crit(q, perda) / janela_anos


def t_steady(spin, q, mu):
    """ODE dt/dt = spin*q*(1-t) - mu*t  ->  equilibrio."""
    return spin * q / (spin * q + mu)


def mu_necessario(spin, q, perda):
    """Limpeza/ano minima para t* <= t_crit."""
    tc = t_crit(perda)
    return spin * q * (1 / tc - 1)


def t_fluxo(t, g):
    """Fracao contaminada no fluxo (receitas) se contaminada gira g x mais."""
    return g * t / (g * t + (1 - t))


def t_pool_apos_saida_limpa(t, a):
    """Fracao a das notas limpas atesta e sai do pool nao atestado."""
    return t / (t + (1 - t) * (1 - a))


def main():
    r = {"teto": TETO, "t_crit": {str(p): t_crit(p) for p in PERDAS}}

    # 1) Poison taint: quantos giros de lookback bastam para cruzar
    r["k_crit_giros"] = {f"q={q}": {f"perda={p}": round(k_crit(q, p), 1)
                                    for p in PERDAS} for q in QS}
    r["t_poison_exemplos"] = {
        f"q={q},K={k}": round(t_poison(q, k), 4)
        for q in QS for k in (5, 25, 100)}

    # 2) Spin critico dada a janela de lookback
    r["spin_crit_por_ano"] = {
        f"q={q},W={w}": {f"perda={p}": round(spin_crit(q, p, w), 1)
                         for p in PERDAS}
        for q in QS for w in (0.25, 1.0)}
    # tempo ate cruzar sem limpeza, por perfil (q=0,1%, perda=20%)
    r["anos_ate_cruzar_q0.1_perda20"] = {
        nome: round(k_crit(0.001, 0.20) / s, 2) for nome, s in SPINS.items()}

    # 3) Limpeza necessaria vs tenor: resgate no vencimento limpa o estoque
    r["mu_necessario_por_ano"] = {
        f"spin={s},q={q}": {f"perda={p}": round(mu_necessario(s, q, p), 3)
                            for p in PERDAS}
        for s in SPINS.values() for q in QS}
    # tenor 30/90 dias => mu = 12,2 / 4,1 por ano se todo o estoque gira no vencimento
    r["mu_tenor"] = {"30d": round(365 / 30, 2), "90d": round(365 / 90, 2),
                     "1ano": 1.0, "perpétua_sem_resgate": 0.0}
    r["t_steady_exemplos"] = {
        f"spin={s},q={q},mu={mu}": round(t_steady(s, q, mu), 4)
        for s, q, mu in [(12, 0.001, 4.1), (12, 0.001, 0.1), (52, 0.001, 4.1),
                         (52, 0.01, 4.1), (365, 0.001, 12.2), (2, 0.001, 0.1)]}

    # 4) Gresham no fluxo: receitas do comerciante cruzam antes do estoque
    r["t_fluxo"] = {f"t={t},g={g}": round(t_fluxo(t, g), 4)
                    for t in (0.01, 0.025) for g in (2, 5, 10)}

    # 5) Saida das limpas concentra o pool (feedback de 08:13)
    r["t_pool"] = {f"t={t},a={a}": round(t_pool_apos_saida_limpa(t, a), 4)
                   for t in (0.01, 0.025) for a in (0.2, 0.61, 0.8)}

    # 6) Haircut taint (proporcional): sem classe binaria, sem desenrolo.
    #    Taint medio do estoque cresce spin*q por ano ate a limpeza;
    #    desconto uniforme = perda * taint_medio; teto exige o mesmo
    #    produto <= 0,50%, mas o desconto e igual para todas as notas.
    r["haircut_anos_ate_teto"] = {
        f"spin={s},q={q},perda={p}": round(TETO / (p * s * q), 2)
        for s in (12, 52) for q in (0.001, 0.01) for p in PERDAS}

    OUT.write_text(json.dumps(r, indent=2, ensure_ascii=False))
    print(json.dumps(r, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
