"""BitChem: teto de emissao dinamico ligado ao escrow financia a si mesmo?

Pergunta deixada pela rodada de 15:43. Hipotese declarada, ancorada no
nanocosmo forward (rodada 21, BTC real US$ 47.975,16 as 19:11 UTC,
exchange de referência BTC/USDT via feed de mercado; fiat so termometro) e nas reguas reais de
hoje: estavel fiat ~3,3% a.a., BTC emprestado ~0% a.a., spread real
registrado 1,19% a.a. Marco zero: cenario declarado, nao evidencia.

Regra testada (covered bond): estaveis <= escrow/k, k = 0,5/(1-crash)
para a promessa de entregar pool de 0,5x pos-crash. Premio do escrow
pi (0 a 2% a.a.) sai do spread: custo por unidade estavel = pi*k.

Tres contas:
1) Estatica: com a fatia BTC atual dos caixas, qual o teto e quanto da
   demanda atual (posicoes NIV+sNIV) ele atende?
2) Ponto fixo dinamico: quem e racionado migra para BTC (utilidades do
   nanocosm_forward, softmax), a fatia BTC cresce, a oferta de escrow
   (escrow_supply.supply) cresce e o teto relaxa. Equilibrio onde
   demanda estavel ao premio de escassez m iguala escrow(m)/k.
   Correcao declarada: o premio penaliza NIV e sNIV (ambas sob o teto);
   no forward so a NIV era penalizada, o que vazava demanda para sNIV.
   O coeficiente de penalidade (6 no forward) e parametro inventado,
   nao preco medido: varremos 6/20/60. A quantidade de equilibrio nao
   depende dele; o premio m* depende.
3) Financiamento: custo pi*k contra spread liquido 1,19% e bruto 3,3%;
   e receita de leilao de emissao se o premio m* for capturado como taxa
   de cunhagem amortizada pelo prazo medio de detencao H (1 e 3 anos).
"""
import json, math
from pathlib import Path

from escrow_supply import supply
from nanocosm import PERSONALITIES, ASSETS
from niv_c_auction import SPREAD_REAL

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "emission_ceiling_2026-12-13.json"
STABLE_GROSS_AA = 0.033
DELTA_FULL, UTIL, P_EVENT = 0.0518, 0.286, 0.25
EXP_GAIN = P_EVENT * UTIL * DELTA_FULL / (1 - DELTA_FULL)
PREMIUMS = (0.0, 0.005, 0.01, 0.02)
CRASHES = (0.3, 0.5, 0.7)
COEFS = (6, 20, 60)
PERCEIVED = {"BTC": 0.49, "NIV": 0.17, "VOL": 1.05, "sNIV": 0.16, "bNIV": 0.25}
EXP_RET = {"BTC": 0.10, "NIV": 0.0, "VOL": 0.05, "sNIV": 0.027, "bNIV": 0.01}


def base_clients(alive):
    out = []
    for c in alive:
        ra, sp, yh, _mo, lq = PERSONALITIES[c["kind"]]
        util = {}
        for a in ASSETS:
            u = (yh * EXP_RET[a] * 4 - ra * PERCEIVED[a] ** 2 * 2
                 + sp * (0.5 - PERCEIVED[a])
                 - lq * (0.3 if a in ("sNIV", "bNIV") else 0))
            if a == "bNIV":
                u -= 1.0
            util[a] = u
        out.append((c["kind"], c["wealth"], util))
    return out


def alloc(clients, m, coef):
    tot = {a: 0.0 for a in ASSETS}
    by_btc = []
    for kind, wealth, util0 in clients:
        util = dict(util0)
        util["NIV"] -= m * coef
        util["sNIV"] -= m * coef
        mx = max(util.values())
        ex = {a: math.exp((util[a] - mx) * 2.2) for a in ASSETS}
        t = sum(ex.values())
        for a in ASSETS:
            tot[a] += wealth * ex[a] / t
        by_btc.append((kind, wealth * ex["BTC"] / t))
    return tot, by_btc


def equilibrium(clients, pi, crash, coef):
    k = 0.5 / (1 - crash)
    lo, hi = 0.0, 0.8
    for _ in range(45):
        m = (lo + hi) / 2
        tot, by_btc = alloc(clients, m, coef)
        locked, _ = supply(by_btc, pi, EXP_GAIN)
        if tot["NIV"] + tot["sNIV"] > locked / k:
            lo = m
        else:
            hi = m
    m = (lo + hi) / 2
    tot, by_btc = alloc(clients, m, coef)
    locked, _ = supply(by_btc, pi, EXP_GAIN)
    stable = tot["NIV"] + tot["sNIV"]
    return {
        "premium_escrow_aa": pi, "crash_promise": crash, "k": round(k, 3),
        "coef_penalty": coef, "scarcity_premium_m": round(m, 4),
        "stable_equilibrium": round(stable, 1),
        "btc_slice_equilibrium": round(tot["BTC"], 1),
        "escrow_locked": round(locked, 1),
        "cost_per_stable_aa": round(pi * k, 4),
        "cost_vs_net_spread": round(pi * k / SPREAD_REAL, 2),
        "cost_vs_gross_stable": round(pi * k / STABLE_GROSS_AA, 2),
        "mint_auction_rev_aa_H1": round(m, 4),
        "mint_auction_rev_aa_H3": round(m / 3, 4),
    }


def main():
    fwd = json.loads((BASE / "state" / "simulator_state"
                      / "nanocosm_forward.json").read_text())
    alive = [c for c in fwd["clients"] if not c["bankrupt"]]
    stable_now = sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"]) for c in alive)
    btc_now = sum(c["wealth"] * c["w"]["BTC"] for c in alive)
    cs_btc = [(c["kind"], c["wealth"] * c["w"]["BTC"]) for c in alive]
    clients = base_clients(alive)
    demand0, _ = alloc(clients, 0.0, 6)
    demand0 = demand0["NIV"] + demand0["sNIV"]

    static_rows = []
    for pi in PREMIUMS:
        locked, _ = supply(cs_btc, pi, EXP_GAIN)
        for crash in CRASHES:
            k = 0.5 / (1 - crash)
            cap = locked / k
            static_rows.append({
                "premium_escrow_aa": pi, "crash_promise": crash,
                "k": round(k, 3), "escrow_locked_static": round(locked, 1),
                "cap_static": round(cap, 1),
                "cap_frac_of_stable_now": round(cap / stable_now, 3),
                "cost_per_stable_aa": round(pi * k, 4),
            })

    eq_rows = [equilibrium(clients, pi, crash, coef)
               for coef in COEFS for pi in PREMIUMS[1:] for crash in CRASHES]

    result = {
        "round": fwd["rounds"], "btc_usd_thermometer": fwd["last_btc_usd"],
        "stable_now": round(stable_now, 1), "btc_slice_now": round(btc_now, 1),
        "demand_at_zero_premium": round(demand0, 1),
        "rulers_aa": {"net_spread": SPREAD_REAL, "gross_stable": STABLE_GROSS_AA},
        "exp_discount_gain_aa": round(EXP_GAIN, 5),
        "static_ceiling": static_rows, "dynamic_equilibrium": eq_rows,
    }
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"round={fwd['rounds']} stable_now={stable_now:.0f} btc={btc_now:.0f} "
          f"demanda_m0={demand0:.0f}")
    for r in static_rows:
        if r["crash_promise"] in (0.5, 0.7):
            print(f"estatico pi={r['premium_escrow_aa']:.3f} crash={r['crash_promise']} "
                  f"teto={r['cap_static']:.0f} ({r['cap_frac_of_stable_now']:.0%} do atual) "
                  f"custo/estavel={r['cost_per_stable_aa']*100:.2f}%/ano")
    for r in eq_rows:
        if r["coef_penalty"] in (6, 60) and r["crash_promise"] in (0.5, 0.7):
            print(f"equilibrio coef={r['coef_penalty']} pi={r['premium_escrow_aa']:.3f} "
                  f"crash={r['crash_promise']} m*={r['scarcity_premium_m']*100:.1f}% "
                  f"estavel={r['stable_equilibrium']:.0f} BTC={r['btc_slice_equilibrium']:.0f} "
                  f"escrow={r['escrow_locked']:.0f} custo={r['cost_per_stable_aa']*100:.2f}%/ano "
                  f"({r['cost_vs_net_spread']}x spread liquido, "
                  f"{r['cost_vs_gross_stable']}x bruto)")


if __name__ == "__main__":
    main()
