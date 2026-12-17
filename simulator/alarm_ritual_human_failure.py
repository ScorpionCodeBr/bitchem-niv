"""Falha humana do ritual (rodada 2026-12-16 21:43 -03).

Buraco nomeado as 21:13: perda de shares/chave fria, nao-recentragem e
cunhador que some no meio do crash. Hipotese declarada, ancoras herdadas:
CR 1,5, bonus de liquidacao 10%, grade 2% (16 txs), custodia limiar 3-de-5
das txs pre-assinadas, p* pre-assinado 2,02%, LGD grief 0,11, equity 0,5.
Periodo declarado desta rodada: 1 ano. p* aditivo: delta = pi * LGD
(mesma convencao das 21:13: pi_grief 5% x LGD 0,11 = +0,55pp).
Probabilidades humanas sao declaradas, nao medidas.
"""
import json, math
from math import comb
from pathlib import Path

CR, BONUS, P_STAR = 1.5, 0.10, 0.0202
EQUITY = CR - 1.0            # 0,5 da face
LGD_GRIEF = 0.11

def tail(n, k_min, p):
    return sum(comb(n, k) * p**k * (1 - p)**(n - k) for k in range(k_min, n + 1))

out = {}

# 1) Perda de shares: 3-de-5 falha se >=3 shares perdidas.
#    Sem heartbeat, perda acumula; com prova de posse anual + re-share,
#    so importa perder 3 no mesmo ano.
share = {}
for q in (0.02, 0.05, 0.10):           # perda declarada/guardiao/ano
    p_year = tail(5, 3, q)
    share[q] = {
        "falha_1_ano_heartbeat": p_year,
        "falha_10_anos_heartbeat": 1 - (1 - p_year)**10,
        "falha_10_anos_sem_heartbeat": tail(5, 3, 1 - (1 - q)**10),
    }
out["perda_shares_3de5"] = share

# 2) Perda da chave fria de assinatura: nao se re-assina nem se paga a
#    divida; a grade liquida sozinha e o dead-man devolve o colateral.
#    Pool protegido (colateral travado >= divida); quem perde e o
#    cunhador: equity 0,5 se o excedente volta para endereco da chave
#    perdida. Endereco de excedente/dead-man separado (multisig de
#    recuperacao 2-de-3) zera esse LGD sem tocar a grade.
key = {}
for pi in (0.005, 0.01, 0.02):         # perda declarada/ano
    key[pi] = {
        "delta_p_star_pp_sem_recuperacao": pi * EQUITY * 100,
        "p_star_sem_recuperacao": P_STAR + pi * EQUITY,
        "delta_p_star_pp_com_recuperacao": 0.0,
        # recuperacao 2-de-3 tambem pode falhar: 2 perdas de 3 a q=5%
        "falha_recuperacao_2de3_q5": tail(3, 2, 0.05),
    }
out["perda_chave_fria"] = key

# 3) Nao-recentragem: a grade e ancorada em R absoluto. Deriva para cima
#    nao ameaca solvencia (gatilhos ficam onde foram desenhados seguros);
#    deriva para baixo executa a grade, que e o desenho. O risco real e
#    o alvo R da divida subir sem reassinatura: buffer ate comer o bonus
#    = 1 - 1,10/1,5; ate a face = 1 - 1/1,5. Passeio aleatorio declarado
#    sigma_R = 1%/dia.
buf_bonus = 1 - (1 + BONUS) / CR
buf_face = 1 - 1 / CR
def phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
stale = {"buffer_bonus": buf_bonus, "buffer_face": buf_face}
for days in (30, 90, 180, 365):
    sd = 0.01 * math.sqrt(days)
    stale[f"p_alvo_sobe_buffer_bonus_{days}d"] = 1 - phi(buf_bonus / sd)
stale["dias_deriva_linear_0.3pct_ate_bonus"] = buf_bonus / 0.003
out["nao_recentragem"] = stale

# 4) Cunhador some no crash: a grade nao precisa dele; precisa de 3 de 5
#    guardioes vivos para reconstruir e transmitir. Indisponibilidade
#    declarada/guardiao no crash u; choque comum correlacionado c
#    (todos fora). Dois conjuntos independentes 3-de-5: vivacidade sobe,
#    superficie de grief dobra (uniao).
live = {}
for u in (0.10, 0.25):
    p_fail = tail(5, 3, u)            # >=3 indisponiveis
    live[u] = {"falha_1_conjunto": p_fail,
               "falha_2_conjuntos_indep": p_fail**2}
for c in (0.01, 0.05):
    live[f"choque_comum_{c}"] = c + (1 - c) * tail(5, 3, 0.10)
# grief com 2 conjuntos, pi vazamento 5%/guardiao (ancora 21:13: 0,12%)
p_grief1 = tail(5, 3, 0.05)
live["grief_1_conjunto_pi5"] = p_grief1
live["grief_2_conjuntos_pi5"] = 1 - (1 - p_grief1)**2
live["delta_p_star_pp_grief_2conj"] = (1 - (1 - p_grief1)**2) * LGD_GRIEF * 100
out["vivacidade_guardioes"] = live

# 5) Orcamento humano total vs p*: soma dos deltas no cenario declarado
#    medio (q=5%, pi_chave=1%, heartbeat anual, recuperacao separada,
#    2 conjuntos) e no cenario descuidado (sem heartbeat 10 anos,
#    sem recuperacao, 1 conjunto).
out["orcamento"] = {
    "p_star_base": P_STAR,
    "delta_pp_medio_com_desenho": live["delta_p_star_pp_grief_2conj"],
    "delta_pp_descuidado_chave": 0.01 * EQUITY * 100,
    "falha_shares_10a_sem_heartbeat_q5": share[0.05]["falha_10_anos_sem_heartbeat"],
    "falha_shares_10a_com_heartbeat_q5": share[0.05]["falha_10_anos_heartbeat"],
}

if __name__ == "__main__":
    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_ritual_human_failure_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
