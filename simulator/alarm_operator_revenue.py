"""BitChem alarm layer, option (a): operator revenue ("quem opera, por que")
(named next attack 2026-12-16 00:43, after layered appeal).

Inherited form: M=21 median operators, cap k=7, persistent identity +
collective slash on external proof, S=5.12 at scenario q_ext=0.1,
deductible X=S with S'=5.59 (00:13), accuser bond C~S, appeal jury
N=45 supermajority 2/3 with juror stake J=S and appeal bond A=C
(00:43). Nobody has yet paid for any of this. Question: is there a
revenue source, anchored in real markets, >= total honest-operator
cost per horizon (carry + expected false-proof slash + amortised
jury fee + identity/operating cost), without a fiat target and
without invented demand? Pre-registered criterion (00:43).

Units are the alarm model's own (gain units per horizon; horizon
duration is NOT established -- r scenarios 0.1%/1%/3.8% per horizon
are declared, 3.8% being the stable-lending ruler already used in
the nanocosm, only an annual rate if the horizon is ~1 year).

Cost per operator per horizon:
  carry        r * S'
  false proof  f * max(0, S' - X/n_h), f=0.05 scenario, n_h = size
               of the honest group falsely accused together
  jury         lambda * (N*r*J*d + N*w) / M, lambda = cases per
               horizon, d = case duration as horizon fraction,
               w = work fee per juror (bond A=C covers w <= A/N)
  identity     c_id, declared scenario (persistent identity +
               running the node); nobody has measured it

Revenue candidates, each solved for the rate that exactly covers
M * cost, as a function of NIV stock Q (scenario multiples of the
slash pool P=56.32 -- Q is demand, hence declared, never asserted):
  A. demurrage / stability fee delta on stock:  delta = M*cost/Q
  B. mint/redeem fee phi with turnover tau:     phi = M*cost/(tau*Q)
     (wedge 2*phi against the +-5% NIV criterion; revenue is
     pro-cyclical: mint fees vanish in contraction, redeem fees
     tax exit exactly in a run -- MMF liquidity-fee analogy)
  C. VOL premium: pi = M*cost/(s_vol*Q), s_vol=2.5% is the
     nanocosm's emergent allocation, not demand evidence
  D. collateral yield: BTC supplied on reference lending protocol earns <0.01%/yr
     (wrapped BTC the reference chain's core market, 2026-12-16, utilisation 1.8%, borrow
     0.31%/yr) -- real anchor fetched this round. Locking BTC
     "earning ~0" means the holder's opportunity cost is ~0 AND
     the cash generated is ~0: a subsidy is not cash unless the
     holder pays a fee, which is candidate A with other incidence.
  E. median spread extraction: gross iid fabricator take was
     7.00/horizon (22:13) -- that is the theft the alarm exists to
     stop, not a revenue model; a sanctioned spread is candidate B
     with worse transparency and an incentive to widen it.

Feedback nobody had priced: if revenue is paid FLAT PER IDENTITY,
each extra Sybil identity earns the flat pay, so the collusion gain
at k=11 grows by (11-7)*pay and S must be resized:
  q*(11*S' - X) >= gain11 + 4*pay,  pay = cost(S')
a fixed point (pay grows with S' through carry and false proof).
Paid proportional to stake, splitting is neutral -- but then the
"revenue" is just interest on S funded by candidate A/B, and the
question returns to who pays delta/phi. Paid in NIV, operators are
paid in the unit whose reported level they control; paid in BTC,
fees must be collected in BTC.

Declared scenario variables, never measured facts: q_ext, f, r,
n_h, lambda, d, w, c_id, Q, tau. Hypothesis, not forward evidence;
marco zero intact.
"""
import json
from pathlib import Path

M, CAP, K_BIND = 21, 7, 11
S, X, Q_EXT, F = 5.12, 5.12, 0.1, 0.05
S_DED = 5.59                      # S' after deductible (00:13)
POOL = K_BIND * S                 # 56.32
GAIN11 = 5.63                     # measured 22:13, gain vs cap
N_JURY, J, A_BOND = 45, S, S
HONEST_CONFISCATION = 0.444       # per horizon, out of regime (22:13)
BRUTO_IID = 7.00                  # per horizon gross fabricator (22:13)
BTC_SUPPLY_APY = 0.0001           # <0.01%/yr wrapped BTC reference lending protocol, 2026-12-16
BTC_BORROW_APY = 0.0031           # 0.31%/yr, utilisation 1.8%


def cost(r=0.01, n_h=1, lam=0.1, d=0.1, w=0.1, c_id=0.0, s=S_DED):
    carry = r * s
    false_proof = F * max(0.0, s - X / n_h)
    jury = lam * (N_JURY * r * J * d + N_JURY * w) / M
    return {"carry": carry, "false_proof": false_proof, "jury": jury,
            "identity": c_id, "total": carry + false_proof + jury + c_id}


def main():
    out = {"M": M, "S_ded": S_DED, "pool": POOL, "costs": {}, "revenue": {}}
    print("Custo por operador/horizonte (unidades do modelo):")
    for r in (0.001, 0.01, 0.038):
        for n_h in (1, 3, 7):
            c = cost(r=r, n_h=n_h)
            key = f"r={r},n_h={n_h}"
            out["costs"][key] = {k: round(v, 4) for k, v in c.items()}
            print(f" {key}: total={c['total']:.4f} carry={c['carry']:.4f} "
                  f"falsa_prova={c['false_proof']:.4f} juri={c['jury']:.4f} "
                  f"= {c['total']/HONEST_CONFISCATION:.2f}x confisco honesto, "
                  f"{c['total']/BRUTO_IID*100:.1f}% do bruto fabricador")
    for lam in (0.01, 0.1, 1.0):
        for w in (0.0, 0.1, 0.5):
            c = cost(lam=lam, w=w)
            out["costs"][f"lam={lam},w={w}"] = round(c["total"], 4)
    print(f" caucao A={A_BOND} cobre taxa/jurado ate {A_BOND/N_JURY:.3f} "
          f"(N={N_JURY}); juri so pesa se lambda*w for grande")

    # Revenue rates needed, base cost r=1%, n_h=1 and adverse n_h=7
    for label, c in (("base_r1_nh1", cost()), ("adverso_r1_nh7", cost(n_h=7)),
                     ("caro_r38_nh7", cost(r=0.038, n_h=7))):
        total = M * c["total"]
        row = {"cost_per_op": round(c["total"], 4), "total_M": round(total, 3)}
        for qmult in (1, 10, 100, 1000):
            q = qmult * POOL
            row[f"Q={qmult}P"] = {
                "delta_demurrage_pct": round(total / q * 100, 4),
                "phi_tau0.1_pct": round(total / (0.1 * q) * 100, 4),
                "phi_tau1_pct": round(total / q * 100, 4),
                "phi_tau10_pct": round(total / (10 * q) * 100, 4),
                "pi_vol_s2.5_pct": round(total / (0.025 * q) * 100, 3),
            }
        out["revenue"][label] = row
        print(f"\nReceita {label}: custo/op={c['total']:.4f} total M={total:.3f}")
        for qmult in (1, 10, 100, 1000):
            v = row[f"Q={qmult}P"]
            print(f" Q={qmult:>4}xP: delta={v['delta_demurrage_pct']:.4f}%/horiz "
                  f"phi(tau=1)={v['phi_tau1_pct']:.4f}% phi(tau=0.1)={v['phi_tau0.1_pct']:.3f}% "
                  f"pi_VOL={v['pi_vol_s2.5_pct']:.2f}%")
    # Collateral-yield ceiling: collateral = c_ratio * Q earning supply APY.
    # Only comparable if horizon ~1 year (declared); shown as % of Q.
    out["collateral_yield_pct_of_Q"] = {
        f"c={c}": round(c * BTC_SUPPLY_APY * 100, 4) for c in (1.5, 2, 3)}
    print(f"\nRendimento do colateral (BTC emprestado, ancora real "
          f"<0,01%/ano): teto {out['collateral_yield_pct_of_Q']} % de Q/ano; "
          f"borrow {BTC_BORROW_APY*100:.2f}%/ano com utilizacao 1,8% -- "
          f"quem trava BTC ganhando ~0 nao gera caixa, so nao cobra.")

    # Feedback: flat pay per identity subsidises Sybil -> resize S'
    print("\nFeedback pagamento fixo por identidade (pay=custo, ponto fixo):")
    out["sybil_feedback"] = {}
    for label, kw in (("base", {}), ("adverso_nh7", {"n_h": 7}),
                      ("caro_r38_nh7", {"r": 0.038, "n_h": 7})):
        s = S_DED
        for _ in range(200):
            pay = cost(s=s, **kw)["total"]
            s_new = (GAIN11 + (K_BIND - CAP) * pay) / (Q_EXT * K_BIND) + X / K_BIND
            if abs(s_new - s) < 1e-9:
                s = s_new
                break
            s = s_new
        pay = cost(s=s, **kw)["total"]
        out["sybil_feedback"][label] = {
            "S_ded_resized": round(s, 3), "pay": round(pay, 4),
            "extra_gain_4_identities": round(4 * pay, 3),
            "S_growth_pct": round((s / S_DED - 1) * 100, 1)}
        print(f" {label}: pay={pay:.4f} ganho extra 4 identidades="
              f"{4*pay:.3f} S' {S_DED}->{s:.3f} ({(s/S_DED-1)*100:+.1f}%)")
    print(" Pago proporcional ao stake: dividir e neutro, mas a fonte "
          "volta a ser delta/phi; pago em NIV, operador recebe na "
          "unidade que ele mesmo reporta.")

    path = (Path(__file__).resolve().parents[1] / "state"
            / "simulator_state" / "alarm_operator_revenue_2026-12-16.json")
    path.write_text(json.dumps(out, indent=1))
    print(f"\nSalvo em {path.name}")


if __name__ == "__main__":
    main()
