"""BitChem alarm layer, option (a): minimum scale / bootstrap and c_id
(named next attack 2026-12-16 01:43, after self-authenticating fraction).

Inherited form: M=21 median operators, cap k=7, persistent identity +
collective slash on external proof, S'=5.59 with deductible X=5.12,
pool at k=11 of 56.37, collusion gain 5.63/horizon (1.4075 per extra
identity beyond the cap), honest cost 0.102/operator/horizon base
(01:13), demurrage delta on stock Q covering M*cost only at
Q >= ~38xP for delta <= 0.1%/horizon. c_id (persistent unique-person
identity + running the node) was unmeasured; c_d (attacker discipline /
nominee cost) needed >= 1.41/extra identity/horizon if the documentary
channel collapses (01:43). Honest c_id and attacker c_d are the same
identity market seen from two sides.

Questions: (1) does a smaller M at bootstrap reopen the collusion the
k=7-of-21 cap closed, and what does it save? (2) what do real anchors
say c_id/c_d cost?

Model, declared scalings (hypothesis, not forward evidence):
  cap = floor(M/3) (the 7-of-21 rule), binding collusion size
  k = floor(M/2)+1 (median majority), extra e = k-cap.
  Gain scaling A: 1.4075 per extra identity (measured only at M=21).
  S' required at scenario q_ext=0.1: q*(k*S'-X) >= gain.
  Honest cost/operator = r*S' + f*(S'-X) + jury_total/M + c_id,
  r=1%, f=0.05, n_h=1, jury_total=0.462 (0.022/op at M=21, 01:13;
  jury N=45 is FIXED by the appeal design, so its total does not
  shrink with M -- and N=45 > M means jurors cannot all be operators).
  Q_min(delta<=0.1%) = M*cost/0.001, expressed in multiples of P=56.37.

Real anchors fetched this round (2026-12-16): a full KYC check
(document + liveness + face match) lists at US$0.33-1.50 per check
(2026 vendor pricing indices; monthly minimums US$49-500 at several
vendors dominate at low volume). That prices VERIFICATION of a
document presented once. It does not price UNIQUENESS across vendors,
stolen/forged documents, or renting a person who bears slash/ban
risk and stays silent against a whistleblower bounty b*P -- which is
what c_d must buy. And a KYC vendor is a central, fiat-identity
authority: importing it imports exactly the dependence the NIV thesis
exists to avoid, unless used only as one declared bootstrap crutch.
Unit conversion is NOT asserted: model units have no dollar price
until Q and stake size are chosen by real demand (none today), so
c_id is scanned in model units and the KYC fee is compared to stake
size scenarios only.
"""
import json
from pathlib import Path

S_DED, X, P = 5.59, 5.12, 56.37
GAIN_PER_EXTRA = 5.63 / 4          # 1.4075, measured at M=21 only
Q_EXT, R, F = 0.1, 0.01, 0.05
JURY_TOTAL = 0.462                 # per horizon, fixed N=45 design
DELTA_MAX = 0.001                  # 0.1%/horizon


def row(M, c_id=0.0):
    cap, k = M // 3, M // 2 + 1
    e = k - cap
    gain = GAIN_PER_EXTRA * e
    pool = k * S_DED - X
    s_req = (gain / Q_EXT + X) / k
    cost = R * s_req + F * max(0.0, s_req - X) + JURY_TOTAL / M + c_id
    q_min = M * cost / DELTA_MAX
    return {"M": M, "cap": cap, "k_majority": k, "extra": e,
            "gain": round(gain, 2), "pool_at_S59": round(pool, 2),
            "q_req_at_S59": round(gain / pool, 4),
            "S_req_q01": round(s_req, 2),
            "total_stake": round(M * s_req, 1),
            "cost_per_op": round(cost, 4),
            "total_cost": round(M * cost, 3),
            "Q_min_xP": round(q_min / P, 1)}


def main():
    out = {"by_M": {}, "c_id_scan_M21": {}, "bootstrap_deficit": {},
           "kyc_anchor": {}}
    print("M: cap k extra ganho pool q_req S'_req stake_total custo/op "
          "custo_total Qmin(xP, delta<=0,1%)")
    for M in (3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 25, 31):
        r = row(M)
        out["by_M"][str(M)] = r
        print(f" M={M:2d} cap={r['cap']} k={r['k_majority']:2d} "
              f"e={r['extra']} ganho={r['gain']:.2f} pool={r['pool_at_S59']:.1f} "
              f"q_req={r['q_req_at_S59']:.3f} S'={r['S_req_q01']:.2f} "
              f"stake={r['total_stake']:.0f} custo/op={r['cost_per_op']:.3f} "
              f"total={r['total_cost']:.2f} Qmin={r['Q_min_xP']:.0f}xP")

    print("\nc_id scan (M=21):")
    for c in (0.0, 0.01, 0.05, 0.1, 0.5):
        r = row(21, c)
        out["c_id_scan_M21"][str(c)] = r
        print(f" c_id={c}: custo/op={r['cost_per_op']:.3f} "
              f"Qmin={r['Q_min_xP']:.0f}xP")

    # Bootstrap deficit: revenue at delta_max vs total cost, M=21 base.
    print("\ndeficit de bootstrap (M=21, c_id=0, delta teto 0,1%):")
    total = row(21)["total_cost"]
    for mult in (1, 5, 10, 20, 38, 100):
        rev = DELTA_MAX * mult * P
        out["bootstrap_deficit"][f"Q={mult}xP"] = {
            "revenue": round(rev, 3), "deficit": round(total - rev, 3),
            "delta_needed_pct": round(100 * total / (mult * P), 3)}
        print(f" Q={mult}xP: receita={rev:.3f} deficit={total-rev:.3f} "
              f"delta_necessario={100*total/(mult*P):.2f}%/horizonte")

    # KYC fee vs stake-size scenarios (fee is one-time; c_d needed is
    # 1.41 units = 25.2% of S' PER horizon if documentary channel dies).
    print("\nancora KYC (US$0,33-1,50/check unico) vs stake do operador:")
    for stake_usd in (1_000, 10_000, 100_000):
        unit_usd = stake_usd / S_DED
        cd_usd = 1.4075 * unit_usd
        out["kyc_anchor"][f"stake_usd={stake_usd}"] = {
            "unit_usd": round(unit_usd, 2),
            "kyc_fee_pct_of_stake": [round(100 * 0.33 / stake_usd, 4),
                                     round(100 * 1.50 / stake_usd, 4)],
            "c_d_needed_usd_per_horizon": round(cd_usd, 2)}
        print(f" stake=US${stake_usd}: unidade=US${unit_usd:.0f} "
              f"KYC={100*0.33/stake_usd:.3f}-{100*1.5/stake_usd:.3f}% do stake "
              f"(unico); c_d necessario=US${cd_usd:.0f}/horizonte/identidade extra")
    print("c_d necessario = 1,4075 unidades = "
          f"{100*1.4075/S_DED:.1f}% de S' por horizonte; taxa KYC unica "
          "nao compra unicidade nem silencio de laranja.")

    dest = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_bootstrap_cid_2026-12-16.json")
    dest.write_text(json.dumps(out, indent=2))
    print(f"\nsalvo em {dest.name}")


if __name__ == "__main__":
    main()
