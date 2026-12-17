"""BitChem round 2026-12-16 21:13 -03: custody of pre-signed liquidation
grid + re-signing frequency + alpha of irrevocable-escrow K_c seller.
Declared hypotheses only (marco zero). Anchors: CR 1.5, bonus 10%,
v=3%/day, grid 2% covering +36% in R (16 txs), p*_presigned 2.02%,
K_c lock 15% of Q, fair fee 0.074-0.149% of Q/yr, reference lending protocol BTC 0.31%/yr
and perp funding ~7%/yr as real-market rulers (fiat = thermometer)."""
import json, math
from pathlib import Path
OUT = Path(__file__).resolve().parents[1]/"state"/"simulator_state"/"alarm_grid_custody_resign_2026-12-16.json"
CR,B,V,P_PRE = 1.5,0.10,0.03,0.0202
res={}

# 1. Early execution: outputs are fixed (surplus->minter, debt*(1+b)->pool),
# so holder cannot steal to self; grief = forced early liquidation.
# LGD_grief = bonus B (0.10 of face) + declared re-entry cost 0.01.
LGD_GRIEF=B+0.01
res["early_exec"]={f"pi_grief_{p}": {"p_star":round(P_PRE+p*LGD_GRIEF,4)}
                   for p in (0.001,0.01,0.05,0.20)}
# vs pooled theft LGD 0.5: same pi costs 4.5x less here.
res["lgd_ratio_vs_theft"]=round(0.5/LGD_GRIEF,2)

# 2. nLockTime staggered per grid step: step k (+2% each) valid only after
# k*L days. Legit trigger reaches step k at t=k*ln1.02/ln1.03 (v max).
# Lag if L>0.67d/step; during lag R keeps rising at v, CR erodes.
t_step=math.log(1.02)/math.log(1+V)
lock={}
for L in (0.5,1.0,2.0,7.0):
    lag16=max(0.0,16*L-16*t_step)          # lag at deepest step
    r_extra=(1+V)**lag16-1                  # extra R rise during lag
    cr_exec=CR/1.36/(1+r_extra)             # CR 1.5 -> trigger 1.10 -> eroded
    lock[f"L={L}d"]={"lag_deepest_d":round(lag16,1),"extra_R":round(r_extra,3),
                     "CR_at_exec":round(cr_exec,3),
                     "bad_debt":bool(cr_exec<1.0)}
res["locktime"]={"t_step_at_vmax_d":round(t_step,2),**lock}
# L<=0.67d/step: lock never binds legit path, only blocks grief in first
# k*L days -- but grief after that is unblocked. Protection window total:
res["locktime"]["protection_window_L0.5_d"]=8.0

# 3. Re-centering: re-sign when R drifted band w. Drift scenarios declared.
resign={}
for drift in (0.001,0.003,0.01,0.03):
    for w in (0.10,0.18,0.36):
        sess=365*drift/w
        resign[f"drift{drift}/band{w}"]={"sessions_yr":round(sess,1)}
res["resign_sessions"]=resign
# pi per online session declared; annual pi_theft add, p* add = pi*0.5
res["resign_pi"]={}
for sess in (2,6,12,36,110):
    for pi_s in (0.0001,0.001):
        pi_yr=1-(1-pi_s)**sess
        res["resign_pi"][f"sess{sess}_pi{pi_s}"]={"pi_yr":round(pi_yr,4),
            "p_star_add_pp":round(pi_yr*0.5*100,3)}
# Cold-key ceremony: sign grid offline, only broadcast funding tx online.
# Online window holds no key -> pi_s is for the hot funding key only,
# whose balance can be ~fee-sized. Declared LGD_hot=0.001 of face.

# 4. Threshold custody of grid txs: t-of-n Shamir shares, leak/collude
# prob per holder declared p; P(>=t leak) binomial.
def binom_tail(n,t,p):
    return sum(math.comb(n,k)*p**k*(1-p)**(n-k) for k in range(t,n+1))
res["threshold"]={}
for n,t in ((3,2),(5,3),(7,4),(11,6)):
    for p in (0.01,0.05,0.10):
        q=binom_tail(n,t,p)
        res["threshold"][f"{t}of{n}_p{p}"]={"P_early_exec":round(q,5),
            "p_star":round(P_PRE+q*LGD_GRIEF,4)}

# 5. Alpha of irrevocable escrow seller: fee on Q -> yield on locked 15%Q
res["escrow_alpha"]={}
for fee in (0.00074,0.00149):
    y=fee/0.15
    res["escrow_alpha"][f"fee{fee}"]={"yield_on_locked":round(y,4),
        "spread_over_lending_btc_pp":round((y-0.0031)*100,2),
        "spread_over_funding_pp":round((y-0.07)*100,2),
        "breakeven_pi_LGD1":round(y-0.0031,4)}
# Seller already holding BTC idle: opportunity 0-0.31%; forced-mint
# downside is capped (receives premium sale), so LGD<<1 declared 0.1:
res["escrow_alpha"]["breakeven_pi_LGD0.1_fee_hi"]=round((0.00149/0.15-0.0031)/0.1,3)
# Scale: Q=1% of BTC supply, K_c=0.15% of supply must be idle-maximalist BTC
res["escrow_alpha"]["kc_share_of_supply_at_Q1pct"]=0.0015

OUT.write_text(json.dumps(res,indent=1))
print(json.dumps(res,indent=1))
