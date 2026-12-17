"""BitChem round 2026-12-16 20:43 -03: BTC primitive for self-custody
pre-signed liquidation + adverse selection of the K_c commitment seller.

Declared hypotheses only (marco zero: no backtest is evidence).
Anchors inherited: CR 1.5, crash base p* 1.84% (maximalist, -50%),
pi declared 3.5%/period split by failure mode (20:13 round),
R speed cap v=3%/day, liquidation bonus b=10%, Delta=10% of Q,
K_c lock = 15% of Q. Fiat is thermometer only; all values in R units.
"""
import json, math
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "state" / "simulator_state" / "alarm_btc_primitive_kc_2026-12-16.json"
CR, B, V = 1.5, 0.10, 0.03
P_BASE = 0.0184          # p* with no system risk (19:43/20:13)
EQUITY = CR - 1.0        # 0.5R at risk for minter who sold (20:13 correction)

def p_star(pi_lgd):
    """pi_lgd = sum pi_mode * LGD_mode (in R per unit face).
    p* solves p = P_BASE + pi_lgd - pi_total*p approx -> use additive
    first-order, as in previous rounds (error <0.2pp at these sizes)."""
    return P_BASE + pi_lgd

# --- 1. Failure modes x primitive paths (declared pi, LGD in R/face) ---
# modes: custody theft, freeze bug, R capture, liveness death
PI = {"theft": 0.010, "freeze": 0.010, "capture": 0.010, "liveness": 0.005}
# LGD per path: theft of collateral loses equity 0.5; freeze/liveness with
# dead-man timelock = delay cost ~ mu*T*CR (mu 5%/yr, 90d -> 0.0185);
# capture capped at bonus 0.10 when liquidation returns surplus.
DELAY = 0.05 * 90/365 * CR
paths = {
 # pooled multisig 11/21: theft/freeze hit equity, capture uncapped-ish
 "pooled_multisig": {"theft": EQUITY, "freeze": EQUITY, "capture": 0.10, "liveness": EQUITY},
 # pre-signed tx + CLTV dead-man, self-custody: no third party can move;
 # residual = stale liquidation tx (see grid below), fee/RBF failure,
 # minter offline at renewal. Declared residual pi_theft 0.1% (key loss/
 # coercion), freeze->delay, capture->bonus cap.
 "presigned_timelock": {"theft": EQUITY, "freeze": DELAY, "capture": 0.10, "liveness": DELAY},
 "presigned_pi_adj": None,  # pi adjusted below
 # DLC: oracle attests outcome; oracle = median renamed (13:43). Oracle
 # collusion/false attestation reopens theft-like LGD on equity with
 # declared pi_oracle 0.5%; freeze->delay via refund timelock.
 "dlc_oracle": {"theft": EQUITY, "freeze": DELAY, "capture": 0.10, "liveness": DELAY},
 # BitVM optimistic: fraud proof needs watcher liveness + capital locked
 # during challenge (declared 14d, mu 5%/yr on CR -> 0.0029) and operator
 # can grief/delay; theft only if no honest watcher (declared pi 0.2%).
 "bitvm_optimistic": {"theft": EQUITY, "freeze": DELAY, "capture": 0.10, "liveness": DELAY},
 # rich-contract chain via bridge: custodian/bridge theft + contract bug
 # both hit equity; declared extra pi_bridge 1.5%, pi_contract 1%.
 "bridge_rich_contract": {"theft": EQUITY, "freeze": EQUITY, "capture": 0.10, "liveness": EQUITY},
}
pi_adj = {
 "pooled_multisig": PI,
 "presigned_timelock": {"theft": 0.001, "freeze": 0.010, "capture": 0.010, "liveness": 0.005},
 "dlc_oracle": {"theft": 0.005, "freeze": 0.005, "capture": 0.010, "liveness": 0.005},
 "bitvm_optimistic": {"theft": 0.002, "freeze": 0.010, "capture": 0.010, "liveness": 0.005},
 "bridge_rich_contract": {"theft": 0.025, "freeze": 0.020, "capture": 0.010, "liveness": 0.010},
}
res_paths = {}
for name, lgd in paths.items():
    if lgd is None: continue
    pi = pi_adj[name]
    loss = sum(pi[m]*lgd[m] for m in PI)
    res_paths[name] = {"pi_total": round(sum(pi.values()),4),
                       "expected_loss_R": round(loss,4),
                       "p_star_pct": round(100*p_star(loss),2)}

# --- 2. Staleness of a pre-signed liquidation tx as R moves ---
# Liquidation tx signed at R0 pays debt*(1+b)*R0 sats, returns surplus.
# If R has risen x% by execution, buyer underpays by ~x of face (loss to
# minter/system) unless a grid of txs at R levels is pre-signed.
# Days for R to move x at cap v; grid spacing s -> worst underpay s,
# number of txs to cover R +36% (CR 1.5->1.1 trigger, 18:43).
grid = {}
for s in (0.01, 0.02, 0.05, 0.10):
    n = math.ceil(math.log(1.36)/math.log(1+s))
    grid[f"spacing_{s:.0%}"] = {"n_txs_per_vault": n, "worst_underpay_pct_face": round(100*s,1)}
stale_days = {f"R_plus_{x:.0%}": round(math.log(1+x)/math.log(1+V),1) for x in (0.02,0.05,0.10,0.36)}
# fee-bump failure: pre-signed tx with fixed fee in a fee spike; CPFP by
# buyer (anyone-can-pay anchor) costs buyer, capped by bonus 10%:
# declared fee spike 10x base 0.1% of face -> 1% << bonus. Not binding.
fee = {"base_fee_pct_face": 0.1, "spike_10x_pct_face": 1.0, "bonus_pct_face": 10.0}

# covenant (CTV/APO) not activated on BTC mainnet: cannot be a v1.0
# dependency under 'so nos e codigo'; recorded as post-v1.0 limit.
# What pre-signing cannot do: enforce *future* mint/redeem rules or
# prevent minter double-pledge before vault tx confirms / RBF of the
# funding tx invalidating the pre-signed chain (mitigated: wait
# confirmations, no RBF flag, anchor outputs). Declared residual above.

# --- 3. Adverse selection of K_c seller ---
# Types (declared shares of willing sellers in calm): naive pi_hat 0.5%,
# informed pi_hat 3.5% (=true), capturer values control.
# Commitment: lock 15% of Q, deliver Delta=10% of Q mint-and-sell at
# trigger premium 2% when crash premium p*_crash=3.24% (20:13 corrected).
DELTA, LOCK, P_CRASH, TRIG, LAM = 0.10, 0.15, 0.0324, 0.02, 0.5
def fair_fee(pi_hat):  # % of Q per year, seller's own pricing
    # expected exercise shortfall + expected system loss on equity locked
    return LAM*(P_CRASH-TRIG)*DELTA + LAM*pi_hat*EQUITY*DELTA
types = {"naive": (0.5, 0.005), "informed": (0.4, 0.035), "capturer": (0.1, 0.035)}
fees = {k: round(100*fair_fee(pi),3) for k,(_,pi) in types.items()}
true_fee = round(100*fair_fee(0.035),3)
# Lowest-fee auction: naive wins whenever present. If commitment is an
# irrevocable pre-funded escrow, delivery does not depend on seller
# belief: underpricing is a gift, shortfall = 0 this period. If it is an
# uncollateralized promise, naive reneges/defaults in the state he
# underpriced: declared default prob given crash+system event 50%.
escrow = {"delivery_collateralized": 1.0,
          "delivery_uncollateralized_naive": 0.5,
          "fee_naive_pct_Q_yr": fees["naive"], "fee_true_pct_Q_yr": true_fee,
          "gift_pct_Q_yr": round(true_fee-fees["naive"],3)}
# Bond screening fails against naive: bond B forfeited on non-delivery;
# naive expected forfeit pi_hat*B << informed pi*B, so bond is cheapest
# for exactly the type it should screen out.
bond = {f"B={b}": {"naive_exp_forfeit": round(0.005*b,4),
                   "informed_exp_forfeit": round(0.035*b,4)} for b in (0.05,0.15)}
# Real risk = renewal cliff + concentration: after first crash naive
# learns pi, fee jumps naive->true; staggered maturities T=12 (17:13)
# cap repricing per window at 1/12 of K_c.
renewal = {"fee_jump_x": round(true_fee/fees["naive"],2),
           "repriced_per_window_T12_pct_Kc": round(100/12,1),
           "capturer_control_value_note": "capturer bids below naive if control value > fee gap; pro-rata at floor, not lowest-bid (17:13), removes the prize"}
# Capturer bid: control value declared up to 8.85%/yr of K_c (17:13) ->
# as % of Q: 8.85%*LOCK. Compare fee gap.
capturer = {"control_value_pct_Q_yr": round(8.85*LOCK,3),
            "fee_gap_naive_to_zero_pct_Q_yr": fees["naive"]}

out = {"paths": res_paths, "delay_cost_R": round(DELAY,4),
       "presigned_grid": grid, "stale_days_at_v3pct": stale_days, "fee": fee,
       "kc_fees_pct_Q_yr": fees, "escrow_vs_promise": escrow,
       "bond_screening": bond, "renewal": renewal, "capturer": capturer}
OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
