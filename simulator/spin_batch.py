"""BitChem rodada 2026-12-14 12:43 -03: spin via resgate em lote (netting).

Proximo passo de 12:13. Achado anterior: com q=1%/giro o custo do mix
70/30 e 0,279%/ciclo, acima da tolerancia plausivel do poupador
(0,15%-0,25%); para tolerancia 0,20% com margem de 20% e preciso
q <= 0,57%/ciclo. Pergunta: janela de resgate em lote do segmento de
alto giro reduz q efetivo sem perder o segmento?

Mecanismo declarado (netting de clearinghouse, nao trava de giro):
o comerciante continua girando internamente (spin 52); o que a janela
agrupa e a LIQUIDACAO. Se os fluxos semanais de resgate/emissao forem
independentes, o liquido de N semanas cresce com sqrt(N) enquanto o
bruto cresce com N: exposicao por unidade de tempo cai 1/sqrt(N),
logo q_efetivo = q/sqrt(N). Com correlacao rho entre fluxos semanais,
q_ef = q*sqrt((1+(N-1)*rho)/N); rho=1 (crise, todos resgatam juntos)
anula o netting inteiro. Custo para o comerciante: espera media de
N/2 semanas, precificada pela regua real de 3,8%/ano (emprestimo
estavel), so sobre a fracao liquida que efetivamente liquida.
Modelo de sobrevivencia identico ao de 12:13 (mix 70/30, perda 20%,
choque 7,5 p.p. no ciclo 6, 60 ciclos, bissecao, rampa otima
0,03 p.p./ciclo, reserva 3%), tolerancia verdadeira 0,20%, teto
declarado 0,30%. Hipotese declarada; nao e evidencia (marco zero).
"""
import json, math
from pathlib import Path
from exit_spiral import cost_per_cycle
from ramp_h import simulate
from tolerance_sweep import verdict

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "spin_batch_2026-12-14.json"
Q, TOL, RULER_YR = 0.01, 0.002, 0.038
Q_TARGET = 0.0057  # fronteira de 12:13: tol 0,20% com margem de 20%


def q_eff(n_weeks, rho=0.0):
    return Q * math.sqrt((1 + (n_weeks - 1) * rho) / n_weeks)


def rho_max(n_weeks):
    """Maior correlacao semanal que ainda mantem q_ef <= fronteira."""
    if n_weeks == 1:
        return None
    r = ((Q_TARGET / Q) ** 2 * n_weeks - 1) / (n_weeks - 1)
    return r  # negativo = nem rho=0 basta; >1 = ate rho=1 basta


def wait_cost_pct_per_cycle(n_weeks):
    """Espera media N/2 semanas a 3,8%/ano, sobre a fracao liquida
    (1/sqrt(N) do bruto), expressa em % do estoque do segmento por
    ciclo de 30 dias (52/12 semanas)."""
    frac_liquida = 1 / math.sqrt(n_weeks)
    espera_anos = (n_weeks / 2) / 52
    por_liquidacao = RULER_YR * espera_anos * frac_liquida
    liquidacoes_por_ciclo = (52 / 12) / n_weeks
    return 100 * por_liquidacao * liquidacoes_por_ciclo


def survived(traj):
    return traj[-1].get("evento") != "reserva_ruina" and len(traj) == 60


def main():
    res = {"janela": {}, "correlacao": {}, "quem_paga": {}}
    print(f"q atual {100*Q:.2f}% custo mix {100*cost_per_cycle(0.30, Q):.3f}%/ciclo; "
          f"fronteira q<={100*Q_TARGET:.2f}%")
    for n in (1, 2, 3, 4, 6, 8, 12):
        qe = q_eff(n)
        traj = simulate(qe, tol_true=TOL, cap0=0.003,
                        controller="adapt_bisect", ramp=0.0003, reserve0=0.03)
        res["janela"][f"N{n}_semanas"] = {
            "q_efetivo_pct": round(100 * qe, 4),
            "custo_mix_pct_ciclo": round(100 * cost_per_cycle(0.30, qe), 4),
            "sobrevive": survived(traj), "veredito": verdict(traj),
            "estoque_min": min(t["estoque"] for t in traj),
            "custo_espera_comerciante_pct_ciclo": round(wait_cost_pct_per_cycle(n), 4),
            "rho_max_fronteira": (None if rho_max(n) is None
                                  else round(rho_max(n), 3))}
        print(f"N={n}sem q_ef={100*qe:.3f}% custo={100*cost_per_cycle(0.30, qe):.3f}% "
              f"espera={wait_cost_pct_per_cycle(n):.3f}%/ciclo rho_max={rho_max(n)} "
              f"-> {verdict(traj)}")
    # crise: correlacao dos fluxos sobe; q_ef volta para perto de q
    for n in (3, 4, 8):
        for rho in (0.0, 0.25, 0.5, 0.8, 1.0):
            qe = q_eff(n, rho)
            traj = simulate(qe, tol_true=TOL, cap0=0.003,
                            controller="adapt_bisect", ramp=0.0003, reserve0=0.03)
            res["correlacao"][f"N{n}_rho{rho}"] = {
                "q_efetivo_pct": round(100 * qe, 4),
                "custo_mix_pct_ciclo": round(100 * cost_per_cycle(0.30, qe), 4),
                "sobrevive": survived(traj), "veredito": verdict(traj)}
            print(f"crise N={n} rho={rho} q_ef={100*qe:.3f}% -> {verdict(traj)}")
    # quem paga: h necessario antes/depois vs custo de espera de quem gira
    h_antes = cost_per_cycle(0.30, Q)
    for n in (3, 4, 8):
        h_depois = cost_per_cycle(0.30, q_eff(n))
        res["quem_paga"][f"N{n}"] = {
            "h_necessario_antes_pct": round(100 * h_antes, 4),
            "h_necessario_depois_pct": round(100 * h_depois, 4),
            "economia_h_pp_ciclo_todos": round(100 * (h_antes - h_depois), 4),
            "custo_espera_pct_ciclo_so_alto_giro": round(wait_cost_pct_per_cycle(n), 4),
            "custo_espera_ponderado_estoque_total_pp": round(
                0.30 * wait_cost_pct_per_cycle(n), 4)}
    OUT.write_text(json.dumps(res, indent=1))
    print("salvo", OUT.name)


if __name__ == "__main__":
    main()
