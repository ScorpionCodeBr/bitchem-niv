"""BitChem alarm layer, option (a): liquidation avoidance, the no-flow
channel (named next attack 2026-12-16 05:13, after mirror trigger).

Inherited: mirror trigger flipped conjunct -- (d>+delta) AND (net
minting > psi*Q), psi=5% caps mint extraction at 0.54-2.14/horizon
for delta=0.5-2% (collusion gain 5.63/horizon, 11 operators' stake
61.49, Q=38P=2142, honest cost 0.102/op/horizon, false-trigger
budget p_falso <= 1.82%/horizon). Residual hole: inflating the
median also dodges liquidations -- no mint, no exit, no flow.

Priced here (declared scenarios, not forward evidence; marco zero
intact; position density near the threshold, cartel borrower share
and recovery probabilities are not observable without a NIV market):
 1. Band value: debt whose true CR sits in [CR_liq/(1+delta),
    CR_liq) dodges liquidation. Saving per unit debt = penalty pi
    avoided (real anchors fetched this round: reference lending protocol wrapped BTC bonus 6.5%,
    reference lending protocol range 5-15%, reference CDP protocol ETH-vault penalty 13%, liquidation ratios
    ~110% reference lending protocol/another CDP protocol vs 145-150% reference CDP protocol) times P(no cure needed).
    Density is endogenous: a cartel that is also a borrower can
    pre-position at max leverage just above CR_liq, so the binding
    size is cartel debt share, not the honest density near CR_liq.
    But the saving only realizes if BTC actually falls -- inflation
    alone, with spot flat, saves a position at the threshold nothing.
 2. Separation by persistence-without-fall: honest lag gives
    d ~ -(spot return over the lag window); d>delta while spot is
    flat/rising over that window is inconsistent with lag. A cartel
    dodging a real fall must KEEP d>delta after the fall stops
    (position still below threshold at true spot), while an honest
    median catches up within its heartbeat (reference oracle BTC/USD: 0.5%
    threshold, 1h heartbeat, fetched 04:43 round). Trigger:
    d>delta sustained past catch-up window with spot not falling
    => cure the position (real collateral/repay) or burn stake.
    Extraction is then capped at falls that recover inside the
    grace window, plus bad debt from a fall accelerating past the
    CR buffer inside that same window.
 3. Slow mint under psi (residual from 05:13): per-horizon psi is a
    speed limit, not a total, if deviation persists. Leaky bucket
    on cumulative mint-while-deviated caps the sustainable rate at
    delta*lambda*Q; honest constraint is that average honest
    mint-while-deviated stays below the leak lambda (unobservable
    without a market -- declared, not measured).

Real anchors fetched this round (2026-12-16): BTC US$ 44,413.90
(reference exchange BTC/USDT via market-data feed, 08:40 UTC); liquidation penalties
5-15% reference lending protocol / 13% reference CDP protocol, ratios 110% vs 145-150% (search this
round). Fiat is thermometer only.
"""
import json
from pathlib import Path
from statistics import NormalDist

N = NormalDist()
S_DED, COST_OP, GAIN, P = 5.59, 0.102, 5.63, 56.37
P_FALSE_MAX = COST_OP / S_DED
Q38 = 38 * P
STAKE11 = 61.49
DEBT = Q38 / 1.5  # avg CR 150% scenario


def delta_for(q_cond, sigma):
    p_dev = P_FALSE_MAX / q_cond
    if p_dev >= 0.5:
        return 0.0
    return N.inv_cdf(1 - p_dev) * sigma


def main():
    out = {}
    print(f"p_falso max={100*P_FALSE_MAX:.2f}%/horizonte; Q={Q38:.0f}; "
          f"divida(CRmedio150%)={DEBT:.0f}; ganho={GAIN}; stake11={STAKE11}\n")

    print("1) banda honesta (densidade uniforme CR em largura 0,8) vs "
          "cartel-tomador pre-posicionado:")
    out["band"] = {}
    for cr_liq in (1.1, 1.5):
        for delta in (0.005, 0.01, 0.02):
            frac = delta * cr_liq / 0.8
            band = frac * DEBT
            row = {"band_debt": round(band, 2),
                   "saving_pi13": round(0.13 * band, 2),
                   "saving_pi13_cluster3x": round(0.39 * band, 2)}
            out["band"][f"CRliq={cr_liq} delta={delta}"] = row
            print(f" CR_liq={cr_liq} delta={100*delta:.1f}%: banda={band:.1f} "
                  f"({100*frac:.2f}% da divida); economia pi=13%: "
                  f"{0.13*band:.2f} (agrupamento 3x: {0.39*band:.2f})")
    out["cartel_borrower"] = {}
    for share in (0.01, 0.05, 0.10):
        for pi in (0.065, 0.13):
            saving = share * DEBT * pi
            out["cartel_borrower"][f"share={share} pi={pi}"] = round(saving, 2)
            print(f" cartel tomador {100*share:.0f}% da divida, pi={100*pi:.1f}%: "
                  f"economia se BTC cair alem do limiar = {saving:.2f} "
                  f"({saving/GAIN:.1f}x ganho/horizonte, "
                  f"{100*saving/STAKE11:.0f}% do stake dos 11)")

    print("\n2) persistencia sem queda (d>delta com spot parado/subindo "
          "na janela de atraso):")
    out["persistence_delta"] = {}
    for q in (0.02, 0.05, 0.10, 0.30):
        d = delta_for(q, 0.005)
        out["persistence_delta"][f"q={q}"] = round(d, 5)
        print(f" q_cond={q:.2f}: delta_+={100*d:.2f}% (sigma_d=0,50%)")
    print(" buffer ate bad debt: CR_liq=1,1 -> queda >9,1%; "
          "CR_liq=1,5 -> queda >33,3% (dentro da janela de graca)")
    out["buffer"] = {str(cr): round(1 - 1 / cr, 4) for cr in (1.1, 1.5)}
    out["grace_capped_saving"] = {}
    for share in (0.05, 0.10):
        for p_rec in (0.3, 0.5):
            v = share * DEBT * 0.13 * p_rec
            out["grace_capped_saving"][f"share={share} p_rec={p_rec}"] = round(v, 2)
            print(f" teto com cura-ou-queima: cartel {100*share:.0f}% divida, "
                  f"P(recuperar na graca)={p_rec}: valor esperado "
                  f"{v:.2f}/evento de queda (pi=13%)")

    print("\n3) cunhagem lenta sob psi: balde furado (leaky bucket) "
          "sobre cunhagem acumulada com d>delta:")
    out["leaky_bucket"] = {}
    for lam in (0.005, 0.01, 0.02):
        for delta in (0.005, 0.01, 0.02):
            rate = delta * lam * Q38
            out["leaky_bucket"][f"lambda={lam} delta={delta}"] = round(rate, 3)
            print(f" vazamento lambda={100*lam:.1f}%Q/horizonte, "
                  f"delta={100*delta:.1f}%: extracao sustentavel "
                  f"{rate:.2f}/horizonte ({100*rate/GAIN:.0f}% do ganho de conluio)")

    path = (Path(__file__).resolve().parents[1] / "state" /
            "simulator_state" / "alarm_liquidation_avoidance_2026-12-16.json")
    path.write_text(json.dumps(out, indent=1))
    print(f"\nsalvo em {path.name}")


if __name__ == "__main__":
    main()
