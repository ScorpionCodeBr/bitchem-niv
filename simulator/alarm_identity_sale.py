"""BitChem: identity sale as disguised transfer of time credit (2026-12-16).

Previous round (09:13): surviving design = intransferible dwell-time
credit, no/long expiry, bucket E charged at full tau_d. Declared hole:
selling the whole identity (key + credit stock) is transfer in
disguise. This round prices that sale.

Anchors (unchanged): resid/lot 1.394, cap 0.42/T0, f(tau=0)=0.974,
tau_d=2.32, LOCKED=2.68, asym 0.62-1.04/event, h=0.5 events/T0,
early lots 0.25/T0, aggregate spend demand 0.58 units/T0, T0=7d,
mu_c=0.31%/yr (reference lending protocol wrapped BTC ruler). Option (a) decided by the project owner:
persistent operator identity + locked stake slashable on external
proof of common control, group cap k=7.

Buyer of an identity gets: credit stock (spendable <= tau_d per
early-exit decision), future issuance to that identity, and inherits:
locked stake (must stay locked; seller cannot withdraw it without
destroying what was sold), slash risk from seller's other identities
(common-control proof implicates the group), bucket/dwell state, and
key-copy risk (seller cannot prove key deletion; if protocol allows
key rotation the buyer races to rotate, if not, seller retains access
forever).

Key asymmetry: stake lockup carry costs mu_b*stake for the buyer but
~mu_c*stake for the cartel seller/replacement. Identity sale thus
reintroduces mu-screening through the stake, unlike bare credit
transfer. Declared scenarios; not forward evidence.
"""
import json
from pathlib import Path

RESID, CAP, F0, TAU_D, LOCKED = 1.394, 0.42, 0.974, 2.32, 2.68
ASYM, H, EARLY = (0.62, 1.04), 0.5, 0.25
T0_YR = 7 / 365
DEMAND = EARLY * TAU_D                      # 0.58 units/T0 aggregate
MU_C = 0.0031
PRICE_CAP = F0 / TAU_D                      # 0.42/unit

def val(mu):
    return mu * LOCKED * T0_YR

out = {"demand_units_per_T0": round(DEMAND, 3),
       "price_cap_per_unit": round(PRICE_CAP, 3)}

# 1) Frictionless identity sale = transferable credit (09:13 result):
# aggregate monetization bounded by demand, not by stock.
out["frictionless_rho"] = {}
for mu_b in (0.95, 2.0, 8.16):
    price = min(val(mu_b), PRICE_CAP)
    for a in ASYM:
        out["frictionless_rho"][f"mu_b={mu_b},asym={a}"] = round(
            DEMAND * price / (H * a), 3)

# 2) Stake-carry friction: buyer must keep stake S locked in the bought
# identity (incremental: a second identity = second stake). Carry per
# T0 = mu_b*S*T0_YR, spread over aggregate spend DEMAND units/T0.
# Net unit price = min(val, cap) - carry/unit; floor 0 (no sale).
# Seller replacement carry mu_c*S*T0_YR is negligible (checked below).
out["stake_carry"] = {}
for mu_b in (0.95, 8.16):
    for S in (0.0, 0.5, 1.0, 2.0, 5.0, 10.0):
        carry_unit = mu_b * S * T0_YR / DEMAND
        net = max(min(val(mu_b), PRICE_CAP) - carry_unit, 0.0)
        out["stake_carry"][f"mu_b={mu_b},stake={S}"] = {
            "carry_per_unit": round(carry_unit, 3),
            "net_price_per_unit": round(net, 3),
            "rho_eff": [round(DEMAND * net / (H * a), 3) for a in ASYM]}
# Stake that zeroes the sale at each mu_b (carry/unit = price):
out["stake_zeroing_sale"] = {
    f"mu_b={mu_b}": round(min(val(mu_b), PRICE_CAP) * DEMAND
                          / (mu_b * T0_YR), 2)
    for mu_b in (0.95, 2.0, 8.16)}
# Stake that pushes rho <= 0.10 at worst asym=0.62:
out["stake_for_rho_le_0.10"] = {}
for mu_b in (0.95, 8.16):
    p = min(val(mu_b), PRICE_CAP)
    net_needed = 0.10 * H * ASYM[0] / DEMAND
    out["stake_for_rho_le_0.10"][f"mu_b={mu_b}"] = round(
        max(p - net_needed, 0.0) * DEMAND / (mu_b * T0_YR), 2)
# Seller-side replacement carry at those stakes (mu_c):
out["seller_replacement_carry_per_T0"] = {
    f"stake={S}": round(MU_C * S * T0_YR, 5) for S in (1.0, 5.0, 10.0)}

# 3) Key-copy discount d (seller retains key; buyer races rotation or
# shares access forever) multiplicative on gross price, stake=1.
out["key_copy_discount_stake1"] = {}
for mu_b in (0.95, 8.16):
    for d in (0.0, 0.3, 0.6, 0.9):
        net = max(min(val(mu_b), PRICE_CAP) * (1 - d)
                  - mu_b * 1.0 * T0_YR / DEMAND, 0.0)
        out["key_copy_discount_stake1"][f"mu_b={mu_b},d={d}"] = {
            "net_price_per_unit": round(net, 3),
            "rho_eff": [round(DEMAND * net / (H * a), 3) for a in ASYM]}

# 4) Stock ceiling per identity (excess issuance burned): caps value
# per identity sold but NOT aggregate (cartel sells more identities);
# only binds if identity creation/ageing is rate-limited. Value per
# identity at ceiling c*tau_d units, mu_b=8.16, stake=1, d=0.3:
out["stock_ceiling_value_per_identity"] = {}
for c in (1, 2, 4):
    units = c * TAU_D
    gross = units * PRICE_CAP * 0.7
    out["stock_ceiling_value_per_identity"][f"ceiling={c}x_tau_d"] = {
        "units": round(units, 2), "gross_value": round(gross, 3)}
# Identities cartel must sell per T0 to monetize full demand if each
# carries ceiling stock and buyer spends it all: DEMAND/units.
out["identities_sold_per_T0_at_ceiling"] = {
    f"ceiling={c}x_tau_d": round(DEMAND / (c * TAU_D), 3)
    for c in (1, 2, 4)}

# 5) Slash-risk inheritance: buyer inherits probability p_slash that
# seller's group is proven common-controlled, losing stake S.
# Expected loss p*S amortized over stock units bought (ceiling 2x).
out["slash_inheritance"] = {}
for p in (0.01, 0.05, 0.20):
    for S in (1.0, 5.0):
        loss_unit = p * S / (2 * TAU_D)
        out["slash_inheritance"][f"p={p},stake={S}"] = round(loss_unit, 3)

out["verdict"] = (
    "Frictionless identity sale reproduces transferable-credit rho "
    "(0.05-0.09 at mu_b=0.95, 0.47-0.79 at mu_b=8.16): aggregate "
    "monetization is bounded by spend demand 0.58 u/T0, not stock, "
    "so stock ceilings alone do not help (cartel sells more "
    "identities, 0.06-0.25/T0). What screens is the inherited "
    "locked stake: carry mu_b*S reintroduces mu-autotriage that "
    "bare transfer destroyed. Stake ~1.6 zeroes the sale at "
    "mu_b=8.16 (price cap binds), stake ~1.3 pushes rho<=0.10; at "
    "mu_b=0.95 stake ~1.5 zeroes it. Seller replacement carry at "
    "mu_c is ~0.00006-0.0006/T0, negligible -- asymmetry is the "
    "defence, same shape as the credit itself. Key-copy discount "
    "and slash-risk inheritance only add friction. Design "
    "requirement: credit-bearing identity must carry locked stake "
    "of order 1-2 (vs LOCKED=2.68 per lot) that cannot be "
    "withdrawn while stock is unspent, and stake must not be "
    "reimbursable separately from the identity. Residual holes: "
    "(1) buyer with mu_b high but stake funded by third party / "
    "rented stake re-fungibilizes carry; (2) seller who never "
    "posted stake (receiver-only identity) -- credit must only "
    "accrue to staked identities; (3) mu_b distribution still "
    "unobservable.")

if __name__ == "__main__":
    p = (Path(__file__).resolve().parents[1] / "state" /
         "simulator_state" / "alarm_identity_sale_2026-12-16.json")
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
