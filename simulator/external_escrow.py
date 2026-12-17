"""BitChem: escrow externo levanta o teto sem premio de escassez?

Pergunta deixada pela rodada de 16:13. Hipotese declarada, ancorada no
nanocosmo forward (rodada 22, BTC real US$ 47.984,26 as 19:35 UTC,
exchange de referência BTC/USDT via feed de mercado; fiat so termometro) e nas reguas reais de
hoje: BTC emprestado ~0% a.a. ao supridor, estavel fiat ~3,3% a.a.,
spread liquido registrado 1,19% a.a.; funding BTC mediano 0,0029%/8h
as 19:00 UTC (agregador de funding), exchange de referência +0,0026%/8h. Marco zero:
cenario declarado, nao evidencia historica.

Desenho: detentores externos de BTC, que nao querem a estavel, travam
BTC em escrow em troca de premio pi (pago pelo spread). 1 "equivalente
externo" = agregado de BTC igual a fatia BTC atual dos caixas internos
(mesma definicao da rodada de 15:43), distribuido entre os 8 perfis na
mesma proporcao (mix igual) ou so maximalistas (mix maximalista, custo
de trava menor). A oferta usa escrow_supply.supply (custo de trava
declarado por perfil + ganho esperado do desconto de crise).

Contas:
1) Tamanho: para atender 100% da demanda interna com premio de
   escassez m = 0 e m = 5% (coeficiente 6 do forward), quanto escrow
   total exige a promessa pool 0,5x pos-crash de -50%/-70%
   (k = 1,00/1,67), quanto o interno fornece a cada pi e quantos
   equivalentes externos faltam.
2) Preco: custo por estavel = pi*k contra spread liquido/bruto; quem
   paga e o detentor de sNIV/tomador, quem recebe e o externo.
3) Fuga externa no crash: dimensionado exatamente, qualquer saida do
   escrow externo quebra a promessa. Cobertura do pool pos-crash se so
   uma fracao phi do externo ficar, e o buffer de superdimensionamento
   necessario para tolerar a saida total do externo.
"""
import json
from pathlib import Path

from emission_ceiling import alloc, base_clients, EXP_GAIN, STABLE_GROSS_AA
from escrow_supply import supply
from niv_c_auction import SPREAD_REAL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "external_escrow_2026-12-13.json"
PREMIUMS = (0.0, 0.005, 0.01, 0.02)
CRASHES = (0.5, 0.7)
TARGETS_M = (0.0, 0.05)
COEF = 6
PHIS = (0.0, 0.25, 0.5, 0.75, 1.0)


def external_per_equivalent(by_btc, btc_slice_now, mix):
    """BTC travado por 1 equivalente externo, a cada premio."""
    if mix == "maximalista":
        cs = [("maximalista", btc_slice_now)]
    else:  # mesmo mix de perfis da fatia BTC interna
        scale = btc_slice_now / max(sum(b for _, b in by_btc), 1e-9)
        cs = [(kind, b * scale) for kind, b in by_btc]
    return {pi: supply(cs, pi, EXP_GAIN)[0] for pi in PREMIUMS}


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    alive = [c for c in fwd["clients"] if not c["bankrupt"]]
    stable_now = sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"]) for c in alive)
    btc_slice_now = sum(c["wealth"] * c["w"]["BTC"] for c in alive)
    clients = base_clients(alive)

    rows = []
    for m in TARGETS_M:
        tot, by_btc = alloc(clients, m, COEF)
        demand = tot["NIV"] + tot["sNIV"]
        for crash in CRASHES:
            k = 0.5 / (1 - crash)
            need = k * demand
            for pi in PREMIUMS:
                internal, _ = supply(by_btc, pi, EXP_GAIN)
                gap = max(0.0, need - internal)
                row = {
                    "target_scarcity_m": m, "crash_promise": crash,
                    "k": round(k, 3), "premium_escrow_aa": pi,
                    "demand_stable": round(demand, 1),
                    "escrow_needed": round(need, 1),
                    "internal_supply": round(internal, 1),
                    "external_gap": round(gap, 1),
                    "external_share_of_escrow": round(gap / need, 3) if need else 0,
                    "cost_per_stable_aa": round(pi * k, 4),
                    "cost_vs_net_spread": round(pi * k / SPREAD_REAL, 2),
                    "cost_vs_gross_stable": round(pi * k / STABLE_GROSS_AA, 2),
                }
                for mix in ("mix_igual", "maximalista"):
                    per_eq = external_per_equivalent(by_btc, btc_slice_now, mix)[pi]
                    row[f"locked_per_equivalent_{mix}"] = round(per_eq, 1)
                    row[f"equivalents_needed_{mix}"] = (
                        round(gap / per_eq, 2) if per_eq > 0 else None)
                # fuga externa: pool pos-crash / promessa 0,5x estaveis
                row["pool_coverage_by_phi_staying"] = {
                    str(phi): round((internal + phi * gap) * (1 - crash)
                                    / (0.5 * demand), 3)
                    for phi in PHIS}
                # buffer: superdimensionar o gap externo por 1/phi para
                # a promessa sobreviver se so a fracao phi ficar no crash;
                # pi e pago sobre todo o escrow travado
                row["buffer_cost_by_phi_staying"] = {}
                for phi in (0.5, 0.25):
                    total_locked = internal + gap / phi
                    cost = pi * total_locked / demand if demand else 0.0
                    row["buffer_cost_by_phi_staying"][str(phi)] = {
                        "total_locked": round(total_locked, 1),
                        "cost_per_stable_aa": round(cost, 4),
                        "cost_vs_net_spread": round(cost / SPREAD_REAL, 2),
                        "cost_vs_gross_stable": round(cost / STABLE_GROSS_AA, 2),
                    }
                rows.append(row)

    result = {
        "round": fwd["rounds"], "btc_usd_thermometer": fwd["last_btc_usd"],
        "stable_now": round(stable_now, 1),
        "btc_slice_now": round(btc_slice_now, 1),
        "rulers_aa": {"net_spread": SPREAD_REAL,
                      "gross_stable": STABLE_GROSS_AA,
                      "btc_lending_supplier": 0.0},
        "exp_discount_gain_aa": round(EXP_GAIN, 5),
        "rows": rows,
    }
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"round={fwd['rounds']} stable_now={stable_now:.0f} "
          f"btc_slice={btc_slice_now:.0f}")
    for r in rows:
        if r["target_scarcity_m"] == 0.0:
            print(f"m=0 crash={r['crash_promise']:.0%} pi={r['premium_escrow_aa']*100:.1f}%/ano "
                  f"demanda={r['demand_stable']:.0f} precisa={r['escrow_needed']:.0f} "
                  f"interno={r['internal_supply']:.0f} gap_ext={r['external_gap']:.0f} "
                  f"({r['external_share_of_escrow']:.0%} do escrow) "
                  f"equiv_mix={r['equivalents_needed_mix_igual']} "
                  f"equiv_maxi={r['equivalents_needed_maximalista']} "
                  f"custo={r['cost_per_stable_aa']*100:.2f}%/ano "
                  f"({r['cost_vs_net_spread']}x liq) "
                  f"cobertura_phi0={r['pool_coverage_by_phi_staying']['0.0']} "
                  f"phi0.5={r['pool_coverage_by_phi_staying']['0.5']}")
    for r in rows:
        if r["target_scarcity_m"] == 0.05 and r["premium_escrow_aa"] in (0.005, 0.01):
            print(f"m=5% crash={r['crash_promise']:.0%} pi={r['premium_escrow_aa']*100:.1f}%/ano "
                  f"demanda={r['demand_stable']:.0f} precisa={r['escrow_needed']:.0f} "
                  f"gap_ext={r['external_gap']:.0f} equiv_mix={r['equivalents_needed_mix_igual']} "
                  f"equiv_maxi={r['equivalents_needed_maximalista']}")


if __name__ == "__main__":
    main()
