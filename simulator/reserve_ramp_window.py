"""BitChem rodada 2026-12-14 12:13 -03: janela (reserva inicial, rampa).

Proximo passo de 11:43. Achado anterior: rampa lenta + bissecao salva so na
regiao viavel (tolerancia > custo do mix com margem) e a reserva
pre-financia a subida de h; rampa lenta demais mata pela reserva com
estoque intacto, rapida demais ioniza antes de aprender. Perguntas:
 1) No desenho viavel de margem fina (q=1%, custo 0,279%/ciclo,
    tolerancia verdadeira 0,35%, teto declarado 0,45%), para quais pares
    (reserva inicial, rampa) o sistema sobrevive 60 ciclos com o choque
    de 7,5 p.p. no ciclo 6? Qual a reserva minima por rampa?
 2) Quanto q precisa cair para a tolerancia plausivel (0,15%-0,25%)
    entrar na regiao viavel com margem (custo <= 80% da tolerancia)?
    Traduzido: giro maximo sustentavel por segmento.
 3) Quem paga o pre-financiamento: reserva extra acima do alvo de 3%
    como % do estoque e sobretaxa de h equivalente amortizada.
Modelo identico a ramp_h (mix 70/30, perda 20%, choque ciclo 6, 60
ciclos, bissecao), com reserve0 explicito. Hipotese declarada sobre o
estado de hoje; nao e evidencia historica (marco zero).
"""
import json
from pathlib import Path
from exit_spiral import cost_per_cycle
from ramp_h import simulate
from tolerance_sweep import verdict

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "reserve_ramp_window_2026-12-14.json"


def survived(traj):
    return traj[-1].get("evento") != "reserva_ruina" and len(traj) == 60


def q_for_cost(target_cost, share_high=0.30):
    lo, hi = 0.0, 0.10
    for _ in range(80):
        mid = (lo + hi) / 2
        if cost_per_cycle(share_high, mid) < target_cost:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def main():
    res = {"janela_margem_fina": {}, "fronteira_q": {}, "quem_paga": {}}
    # 1) janela (reserva inicial x rampa), margem fina, bissecao
    ramps = (0.00005, 0.0001, 0.0002, 0.0003, 0.0005, 0.0008, 0.001)
    reserves = (0.01, 0.015, 0.02, 0.025, 0.03, 0.04, 0.05, 0.06, 0.08)
    for ramp in ramps:
        row = {}
        min_res = None
        for r0 in reserves:
            traj = simulate(0.01, tol_true=0.0035, cap0=0.0045,
                            controller="adapt_bisect", ramp=ramp, reserve0=r0)
            ok = survived(traj)
            if ok and min_res is None:
                min_res = r0
            row[f"reserva{100*r0:.1f}pct"] = {
                "sobrevive": ok, "veredito": verdict(traj),
                "estoque_min": min(t["estoque"] for t in traj),
                "reserva_min_pct": min(t["reserva_pct"] for t in traj)}
        res["janela_margem_fina"][f"rampa{100*ramp:.3f}pp"] = {
            "reserva_minima_sobrevivencia_pct": None if min_res is None else 100 * min_res,
            "casos": row}
        print(f"rampa {100*ramp:.3f}pp reserva_min",
              None if min_res is None else f"{100*min_res:.1f}%")
    # controle: sem choque, rampa lenta, reserva-alvo
    traj = simulate(0.01, tol_true=0.0035, cap0=0.0045,
                    controller="adapt_bisect", ramp=0.0001, reserve0=0.03,
                    shock_delta_t=0.0)
    res["janela_margem_fina"]["controle_sem_choque_rampa0.01pp_reserva3pct"] = {
        "sobrevive": survived(traj), "veredito": verdict(traj)}
    print("controle sem choque rampa0.01 reserva3 ->", verdict(traj))
    # 2) fronteira q para tolerancia plausivel, com e sem margem de 20%
    for tol in (0.0015, 0.002, 0.0025, 0.0035):
        for margin in (0.0, 0.2):
            target = tol * (1 - margin)
            q = q_for_cost(target)
            res["fronteira_q"][f"tol{100*tol:.2f}_margem{100*margin:.0f}pct"] = {
                "q_max_pct": round(100 * q, 4),
                "custo_no_q_max_pct": round(100 * cost_per_cycle(0.30, q), 4)}
            print(f"tol {100*tol:.2f}% margem {100*margin:.0f}% -> q_max {100*q:.3f}%")
    # verificacao simulada na fronteira com margem: tol 0,20%, q do calculo
    q20 = q_for_cost(0.002 * 0.8)
    for label, q in (("q_fronteira_margem", q20), ("q_1pct_atual", 0.01)):
        traj = simulate(q, tol_true=0.002, cap0=0.003,
                        controller="adapt_bisect", ramp=0.0005, reserve0=0.03)
        res["fronteira_q"][f"sim_tol0.20_{label}"] = {
            "q_pct": round(100 * q, 4), "sobrevive": survived(traj),
            "veredito": verdict(traj)}
        print("sim tol0.20", label, f"q={100*q:.3f}%", "->", verdict(traj))
    # 3) quem paga: reserva extra acima de 3% e sobretaxa amortizada
    for extra in (0.01, 0.02, 0.03, 0.05):
        res["quem_paga"][f"extra{100*extra:.0f}pct_estoque"] = {
            "sobretaxa_h_pp_por_ciclo_60ciclos": round(100 * extra / 60, 4),
            "sobretaxa_h_pp_por_ciclo_12ciclos": round(100 * extra / 12, 4)}
    OUT.write_text(json.dumps(res, indent=1))
    print("salvo", OUT.name)


if __name__ == "__main__":
    main()
