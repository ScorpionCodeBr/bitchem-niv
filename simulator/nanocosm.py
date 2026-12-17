"""BitChem nanocosm: fictional clients allocating among invented coins.

The project owner's design (2026-12-13): everything hypothetical 'if this, then that',
but always on the real BTC price. ~300 fictional clients with different
balances and investor personalities allocate among BTC, NIV (senior stable),
VOL (thin junior option tranche), sNIV (locked savings) and bNIV (crisis
bond). Prices emerge from their order flow; parameters/theses are invented,
prices are not. Fiat appears only as thermometer (BTC series in USD).
"""
import json, math, random, statistics as st
from pathlib import Path

STATE = Path(__file__).resolve().parents[1] / "state" / "simulator_state"
_CACHE_LOCAL = Path(__file__).resolve().parent / "btc_real_365d.json"

PERSONALITIES = {
    # risk_aversion, stability_pref, yield_hunger, momentum, liquidity_need
    "conservador":  (3.0, 2.5, 0.3, -0.2, 0.5),
    "poupador":     (2.0, 1.5, 1.2, 0.0, 0.2),
    "comerciante":  (1.5, 2.0, 0.2, 0.0, 2.0),
    "tomador":      (1.0, 1.0, 0.5, 0.3, 1.0),
    "especulador":  (0.3, -0.5, 1.5, 1.5, 0.3),
    "arbitrador":   (1.0, 0.5, 1.0, -1.0, 1.5),
    "fundo":        (1.8, 1.2, 0.8, 0.2, 0.4),
    "maximalista":  (0.8, -1.5, 0.0, 0.5, 0.1),
}
ASSETS = ["BTC", "NIV", "VOL", "sNIV", "bNIV"]


def make_clients(n=300, seed=7):
    rng = random.Random(seed)
    kinds = list(PERSONALITIES)
    clients = []
    for i in range(n):
        kind = kinds[i % len(kinds)]
        # lognormal balances in BTC: many small, few whales
        balance = math.exp(rng.gauss(0.0, 1.6))
        # personal cash ledger: distinct starting balance, gains/losses
        # accumulate on it; money never appears from nothing (project owner)
        clients.append({"kind": kind, "wealth": balance, "initial": balance,
                        "peak": balance, "max_dd": 0.0, "pnl": 0.0,
                        "w": {"BTC": 1.0, "NIV": 0, "VOL": 0, "sNIV": 0, "bNIV": 0}})
    return clients


def run(seed=7, n_clients=300):
    series = json.load(open(_CACHE_LOCAL if _CACHE_LOCAL.exists() else STATE / "btc_real_365d.json"))
    prices = [p for _, p in series]
    rets = [prices[i + 1] / prices[i] - 1 for i in range(len(prices) - 1)]
    clients = make_clients(n_clients, seed)
    rng = random.Random(seed + 1)

    niv_index, premium = 1.0, 0.0
    reserve_pool = [0.0]  # receives remainders of bankrupt clients
    LEVERAGE = {"especulador": 1.8, "tomador": 1.4, "maximalista": 1.2}
    niv_hist, vol_hist = [1.0], [1.0]
    # declared market rulers (real, 2026-12-13): stable lending ~3.8% a.a. mid,
    # BTC lending ~0, funding ~0. Fee paid by borrowers funds sNIV/VOL premium.
    fee_daily = 0.038 / 365

    for day, r in enumerate(rets):
        # asset daily returns (thermometer terms); NIV controller dampens BTC
        # redemption price R tracks: dampened BTC pass-through, corrected
        # back toward the internal level (no fiat target; level is internal)
        niv_ret = 0.10 * r - 0.03 * math.log(niv_hist[-1]) - 0.10 * premium
        vol_ret = max(-0.9, 2.2 * r - fee_daily * 4)  # thin tranche leverage
        asset_ret = {"BTC": r, "NIV": niv_ret, "VOL": vol_ret,
                     "sNIV": niv_ret + fee_daily * 0.7,
                     "bNIV": niv_ret * 0.5 + (0.002 if premium < -0.01 else -fee_daily)}
        # trailing vol estimates agents perceive (declared, from real series)
        perceived_vol = {"BTC": 0.49, "NIV": 0.17, "VOL": 1.05, "sNIV": 0.16, "bNIV": 0.25}
        exp_ret = {"BTC": 0.10, "NIV": 0.0, "VOL": 0.05, "sNIV": 0.027, "bNIV": 0.01}
        mom = {a: (vol_hist[-1] / vol_hist[-8] - 1 if a == "VOL" and len(vol_hist) > 8
                   else (prices[day] / prices[max(0, day - 7)] - 1 if a == "BTC" else 0))
               for a in ASSETS}

        flow_niv = 0.0
        for c in clients:
            if c.get("bankrupt"):
                continue
            ra, sp, yh, mo, lq = PERSONALITIES[c["kind"]]
            util = {}
            for a in ASSETS:
                u = (yh * exp_ret[a] * 4 - ra * perceived_vol[a] ** 2 * 2
                     + sp * (0.5 - perceived_vol[a]) + mo * mom[a] * 0.5
                     - lq * (0.3 if a in ("sNIV", "bNIV") else 0)
                     + rng.gauss(0, 0.05))
                if a == "NIV":
                    u -= premium * 6  # expensive NIV repels buyers
                if a == "bNIV" and premium > -0.01:
                    u -= 1.0  # crisis bond only attractive in discount
                util[a] = u
            mx = max(util.values())
            exps = {a: math.exp((util[a] - mx) * 2.2) for a in ASSETS}
            tot = sum(exps.values())
            target = {a: exps[a] / tot for a in ASSETS}
            # partial adjustment (inertia), faster for arbitradors
            speed = 0.5 if c["kind"] == "arbitrador" else 0.15
            flow_niv += c["wealth"] * (target["NIV"] + target["sNIV"]
                                       - c["w"]["NIV"] - c["w"]["sNIV"]) * speed
            for a in ASSETS:
                c["w"][a] += (target[a] - c["w"][a]) * speed
            port_ret = sum(c["w"][a] * asset_ret[a] for a in ASSETS)
            port_ret *= LEVERAGE.get(c["kind"], 1.0)
            gain = c["wealth"] * port_ret
            c["wealth"] += gain
            c["pnl"] += gain
            c["peak"] = max(c["peak"], c["wealth"])
            c["max_dd"] = min(c["max_dd"], c["wealth"] / c["peak"] - 1)
            assert abs(sum(c["w"].values()) - 1.0) < 1e-6  # cash conservation
            # bankruptcy is part of the game (project owner): equity below 15% of
            # the starting cash (or wiped out) -> client exits, remainder
            # goes to the reserve pool; leveraged kinds feel it first
            if not c.get("bankrupt") and c["wealth"] < 0.15 * c["initial"]:
                c["bankrupt"] = True
                c["bankrupt_day"] = day
                reserve_pool[0] += max(c["wealth"], 0.0)
                c["wealth"] = 0.0
                c["w"] = {a: 0.0 for a in ASSETS}
        total_wealth = sum(c["wealth"] for c in clients)
        premium += 0.6 * flow_niv / max(total_wealth, 1e-9) - 0.05 * premium
        premium = max(-0.08, min(0.08, premium))
        niv_index *= (1 + niv_ret + 0.3 * (premium - (niv_hist[-1] and 0)))
        niv_hist.append(niv_hist[-1] * (1 + niv_ret))
        vol_hist.append(vol_hist[-1] * (1 + vol_ret))

    def agg(clients_subset):
        tw = sum(c["wealth"] for c in clients_subset)
        return {a: sum(c["wealth"] * c["w"][a] for c in clients_subset) / tw
                for a in ASSETS}, tw

    overall, tw = agg(clients)
    by_kind = {}
    for kind in PERSONALITIES:
        sub = [c for c in clients if c["kind"] == kind]
        w, wealth = agg(sub)
        by_kind[kind] = {"weights": {a: round(w[a], 3) for a in ASSETS},
                         "wealth_share": round(wealth / tw, 3),
                         "initial_total": round(sum(c["initial"] for c in sub), 2),
                         "final_total": round(wealth, 2),
                         "pnl_pct": round(wealth / sum(c["initial"] for c in sub) - 1, 4),
                         "median_max_dd": round(st.median([c["max_dd"] for c in sub]), 4),
                         "clients_in_profit": sum(1 for c in sub if c["pnl"] > 0),
                         "bankrupt": sum(1 for c in sub if c.get("bankrupt")),
                         "clients": len(sub)}
    niv_rets = [niv_hist[i + 1] / niv_hist[i] - 1 for i in range(len(niv_hist) - 1)]
    return {
        "clients": n_clients, "days": len(rets),
        "btc_year_return": round(prices[-1] / prices[0] - 1, 4),
        "niv_year_return": round(niv_hist[-1] - 1, 4),
        "niv_vol_annual": round(st.pstdev(niv_rets) * math.sqrt(365), 4),
        "vol_year_return": round(vol_hist[-1] - 1, 4),
        "final_premium": round(premium, 4),
        "overall_weights": {a: round(overall[a], 3) for a in ASSETS},
        "by_personality": by_kind,
    }


if __name__ == "__main__":
    for seed in (7, 42, 123):
        print(json.dumps(run(seed=seed), indent=1, ensure_ascii=False))
