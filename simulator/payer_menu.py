"""BitChem: quem paga o buraco de 0,60 p.p./ano? (rodada 19:13)

Pergunta deixada pela rodada de 18:43: o desenho que passa no cenario
declarado (-50% em 3m, 100% nao-renovacao, markdown alfa=0,5) e T=24m,
buffer 1,49, escrow inicial 999,9 = 1,42x a demanda estavel 702, custo
pi(24)=1,26%/ano sobre o escrow = 1,79%/ano sobre a demanda. O spread
liquido real de hoje e 1,19%/ano. Faltam 0,60 p.p./ano = 4,21/ano em
unidades da demanda. Menu de pagadores testado aqui:
  A) taxa de carregamento so sobre a NIV (sNIV isenta);
  B) corte de rendimento do sNIV;
  C) taxa maior do tomador (quem toma emprestado contra BTC);
  D) metade A + metade B.
Aritmetica sem coeficiente (composicao do nanocosmo forward, rodada 27):
NIV e 37,7% do estavel, sNIV 62,3%. Logo A exige 0,60/0,377 = 1,59
p.p./ano sobre quem segura NIV; B exige corte de 0,60/0,623 = 0,96
p.p./ano no rendimento do sNIV; C exige +0,60 p.p. sobre a taxa do
tomador se o livro de emprestimos for do tamanho da demanda (taxa
bruta de hoje ~3,3%/ano -> 3,9%/ano, +18% relativo).

Resposta da demanda: utilidade softmax identica a de
nanocosm_forward.py (mesmos coeficientes inventados declarados, sem
ruido, rebalanceamento total), com exp_ret alterado pelo pagador.
Dois mundos:
  1) FECHADO: os 5 ativos de sempre. Objeccao: nao ha opcao externa;
     cliente descontente so pode ir para BTC/VOL/bNIV. Tolera taxa
     demais por construcao.
  2) COM FORA: sexto ativo "fora" (ficar fora do sistema; fiat so
     como termometro/concorrente, nunca lastro nem alvo), volatilidade
     percebida 0,02, rendimento 0, e uma constante de utilidade
     CALIBRADA para reproduzir a demanda estavel de hoje sem taxa.
     A calibracao e declarada: ela fixa o nivel, a resposta a taxa e
     o que se mede. Sensibilidade: constante +-0,5.

Ponto fixo / espiral: se o escrow ja esta travado (999,9 por 24m,
custo afundado), demanda menor => custo por estavel restante maior =>
taxa maior => demanda menor. Itera-se taxa ate fechar o buraco ou
divergir (teto declarado 5 p.p./ano). Se o escrow escala com a
demanda (desenho novo, menor), o custo por unidade nao muda: o
desenho se auto-ajusta em tamanho, nao em preco.

Tomador (C): receita = (spread + taxa_extra) x livro; livro encolhe
com elasticidade declarada eps em relacao ao aumento relativo da
taxa bruta (3,3%/ano). Resolve-se a taxa_extra que entrega
1,79%/ano sobre a demanda; se nao existe (receita maxima abaixo do
alvo), C sozinho nao paga. Nenhum coeficiente e medido: ordem de
grandeza e assimetria, nao previsao. Nenhuma moeda inventada tem
compradores hoje; demanda segue hipotese declarada.
"""
import json, math
from pathlib import Path

from nanocosm import PERSONALITIES, ASSETS

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "state" / "simulator_state" / "payer_menu_2026-12-13.json"
FWD = json.loads((BASE / "state" / "simulator_state"
                  / "nanocosm_forward.json").read_text())
CLIENTS = [c for c in FWD["clients"] if not c["bankrupt"]]

DEMAND0, ESCROW0, PI24 = 702.0, 999.9, 0.0126
COST_AA = PI24 * ESCROW0 / DEMAND0          # 1,79%/ano
NET_SPREAD, GROSS = 0.0119, 0.033
HOLE = COST_AA - NET_SPREAD                 # ~0,60 p.p./ano

VOL = {"BTC": 0.49, "NIV": 0.17, "VOL": 1.05, "sNIV": 0.16, "bNIV": 0.25,
       "fora": 0.02}
EXP = {"BTC": 0.10, "NIV": 0.0, "VOL": 0.05, "sNIV": 0.027, "bNIV": 0.01,
       "fora": 0.0}


def stable_share(exp, outside_const=None):
    """Fatia estavel (NIV+sNIV) da riqueza, por perfil e total."""
    assets = ASSETS + (["fora"] if outside_const is not None else [])
    per, tot_w, tot_s = {}, 0.0, 0.0
    for c in CLIENTS:
        ra, sp, yh, mo, lq = PERSONALITIES[c["kind"]]
        util = {}
        for a in assets:
            u = (yh * exp[a] * 4 - ra * VOL[a] ** 2 * 2
                 + sp * (0.5 - VOL[a])
                 - lq * (0.3 if a in ("sNIV", "bNIV") else 0))
            if a == "NIV":
                u -= FWD["premium"] * 6
            if a == "bNIV" and FWD["premium"] > -0.01:
                u -= 1.0
            if a == "fora":
                u += outside_const
            util[a] = u
        mx = max(util.values())
        exps = {a: math.exp((util[a] - mx) * 2.2) for a in assets}
        s = exps["NIV"] + exps["sNIV"]
        frac = s / sum(exps.values())
        per[c["kind"]] = per.get(c["kind"], 0.0) + c["wealth"] * frac
        tot_w += c["wealth"]
        tot_s += c["wealth"] * frac
    return tot_s / tot_w, per


def calibrate():
    """Constante do 'fora' que reproduz a fatia estavel atual."""
    target = sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
                 for c in CLIENTS) / sum(c["wealth"] for c in CLIENTS)
    lo, hi = -5.0, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if stable_share(EXP, mid)[0] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2, target


def menu(hole=HOLE):
    """Taxas por pagador para fechar `hole` (p.p./ano sobre a demanda)."""
    niv_share = (sum(c["wealth"] * c["w"]["NIV"] for c in CLIENTS)
                 / sum(c["wealth"] * (c["w"]["NIV"] + c["w"]["sNIV"])
                       for c in CLIENTS))
    return {"niv_share_of_stable": round(niv_share, 4),
            "A_fee_niv_aa": hole / niv_share,
            "B_cut_sniv_aa": hole / (1 - niv_share),
            "C_fee_borrower_aa": hole,
            "D_fee_niv_aa": hole / 2 / niv_share,
            "D_cut_sniv_aa": hole / 2 / (1 - niv_share)}


def apply(payer, hole=HOLE):
    m = menu(hole)
    exp = dict(EXP)
    if payer in ("A", "D"):
        exp["NIV"] -= m[f"{payer}_fee_niv_aa"]
    if payer in ("B", "D"):
        exp["sNIV"] -= m[f"{payer}_cut_sniv_aa"]
    return exp


def fixed_point(payer, outside_const):
    """Escrow travado: itera a taxa ate receita fechar o custo."""
    base_share, _ = stable_share(EXP, outside_const)
    hole = HOLE
    for it in range(50):
        share, _ = stable_share(apply(payer, hole), outside_const)
        demand = DEMAND0 * share / base_share
        need = PI24 * ESCROW0 / demand - NET_SPREAD
        if abs(need - hole) < 1e-5:
            return {"converged": True, "iters": it, "hole_aa": round(hole, 4),
                    "demand": round(demand, 1),
                    "demand_change": round(demand / DEMAND0 - 1, 4)}
        hole = need
        if hole > 0.05:
            return {"converged": False, "iters": it, "hole_aa": round(hole, 4),
                    "demand": round(demand, 1),
                    "demand_change": round(demand / DEMAND0 - 1, 4)}
    return {"converged": False, "iters": 50, "hole_aa": round(hole, 4),
            "demand": round(demand, 1),
            "demand_change": round(demand / DEMAND0 - 1, 4)}


def borrower(eps):
    """Taxa extra do tomador p/ receita (spread+x)*(1-eps*x/GROSS)=custo."""
    best_x, best_rev = 0.0, NET_SPREAD
    x = 0.0
    while x <= 0.10:
        rev = (NET_SPREAD + x) * max(0.0, 1 - eps * x / GROSS)
        if rev > best_rev:
            best_x, best_rev = x, rev
        if rev >= COST_AA:
            return {"eps": eps, "fee_extra_aa": round(x, 4),
                    "gross_new_aa": round(GROSS + x, 4),
                    "book_change": round(-eps * x / GROSS, 4),
                    "solvable": True}
        x += 0.0001
    return {"eps": eps, "solvable": False,
            "max_revenue_aa": round(best_rev, 4),
            "at_fee_extra_aa": round(best_x, 4)}


def main():
    const, target = calibrate()
    m = menu()
    result = {"round": FWD["rounds"], "btc_usd_thermometer": FWD["last_btc_usd"],
              "cost_aa": round(COST_AA, 4), "net_spread_aa": NET_SPREAD,
              "hole_aa": round(HOLE, 4), "hole_units_yr": round(HOLE * DEMAND0, 2),
              "menu": {k: round(v, 4) for k, v in m.items()},
              "outside_const_calibrated": round(const, 3),
              "stable_share_today": round(target, 4), "worlds": {}}
    for name, oc in (("fechado", None), ("com_fora", const),
                     ("com_fora_const+0.5", const + 0.5),
                     ("com_fora_const-0.5", const - 0.5)):
        base_share, base_per = stable_share(EXP, oc)
        world = {"base_stable_share": round(base_share, 4), "payers": {}}
        for payer in ("A", "B", "D"):
            share, per = stable_share(apply(payer), oc)
            exits = {k: round(per[k] / base_per[k] - 1, 4)
                     for k in sorted(per) if base_per[k] > 0}
            world["payers"][payer] = {
                "demand_change": round(share / base_share - 1, 4),
                "demand_new": round(DEMAND0 * share / base_share, 1),
                "escrow_needed_142x": round(1.424 * DEMAND0 * share / base_share, 1),
                "exits_by_profile": exits,
                "fixed_point_escrow_locked": fixed_point(payer, oc)}
        result["worlds"][name] = world
    result["borrower_C"] = [borrower(e) for e in (0.5, 1.0, 2.0, 3.0)]
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"custo={COST_AA:.2%}/ano spread_liq={NET_SPREAD:.2%} "
          f"buraco={HOLE:.2%}/ano ({HOLE*DEMAND0:.2f}/ano)")
    print(f"menu: A taxa NIV={m['A_fee_niv_aa']:.2%}/ano | "
          f"B corte sNIV={m['B_cut_sniv_aa']:.2%}/ano | "
          f"C tomador +{m['C_fee_borrower_aa']:.2%} (bruta "
          f"{GROSS:.1%}->{GROSS+m['C_fee_borrower_aa']:.1%}) | "
          f"D metade/metade {m['D_fee_niv_aa']:.2%}+{m['D_cut_sniv_aa']:.2%}")
    print(f"constante 'fora' calibrada={const:.3f} "
          f"(fatia estavel hoje={target:.1%})")
    for name, w in result["worlds"].items():
        print(f"[{name}] base={w['base_stable_share']:.1%}")
        for p, r in w["payers"].items():
            fp = r["fixed_point_escrow_locked"]
            worst = min(r["exits_by_profile"].items(), key=lambda kv: kv[1])
            print(f"  {p}: demanda {r['demand_change']:+.1%} -> "
                  f"{r['demand_new']} (escrow 1,42x={r['escrow_needed_142x']}); "
                  f"quem mais sai: {worst[0]} {worst[1]:+.1%}; "
                  f"ponto fixo escrow travado: convergiu={fp['converged']} "
                  f"buraco={fp['hole_aa']:.2%}/ano demanda={fp['demand']}")
    for b in result["borrower_C"]:
        print(f"  C eps={b['eps']}: {b}")


if __name__ == "__main__":
    main()
