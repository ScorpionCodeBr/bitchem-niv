import random

from simulator import Params, initial_state, monte_carlo, run, step


def test_invariants_hold():
    p = Params(variant="tracking", collateral_ratio=4.0)
    s = initial_state(p)
    rng = random.Random(7)
    for _ in range(3650):
        step(s, p, rng)
        assert s.supply > 0
        assert s.collateral_btc >= 0
        assert s.reserve_btc >= 0
        assert s.redemption_btc > 0


def test_fixed_redemption_inherits_btc_crash():
    crash = {"crash_day": 10, "crash_size": -0.75, "crash_days": 30, "days": 120,
              "btc_vol": 0.0, "demand_vol": 0.0, "demand_mean_reversion": 0.0}
    fixed = run(Params(variant="fixed", collateral_ratio=4.0, **crash))
    tracking = run(Params(variant="tracking", collateral_ratio=4.0, **crash))
    # Com R fixo, o valor de resgate cai com o BTC; com tracking, R sobe e
    # amortece parte da queda no índice externo.
    assert tracking["final_price_index"] > fixed["final_price_index"]


def test_monte_carlo_shape():
    out = monte_carlo("tracking", 4.0, "base", paths=5)
    assert out["paths"] == 5
    assert out["median_volatility"] >= 0


def test_vol_instant_redemption_drains_cushion():
    # VOL resgatável no pool: a fuga na crise piora o haircut da NIV
    # contra o mesmo caminho sem fuga. Secundário/surplus preservam.
    from vol_tranche import VolParams, run_vol
    base = dict(thickness=0.75, crash_size=-0.50, seed=3)
    calm = run_vol(VolParams(regime="secondary", flee_per_day=0.0, **base))
    flee_instant = run_vol(VolParams(regime="instant", flee_per_day=0.10, **base))
    flee_surplus = run_vol(VolParams(regime="surplus", flee_per_day=0.10, **base))
    assert flee_instant["senior_haircut"] > calm["senior_haircut"]
    assert flee_surplus["senior_haircut"] <= calm["senior_haircut"] + 0.05


def test_vol_cost_thick_tranche_unfundable_at_market_fee():
    # VOL grossa (75%): taxa exigida pelo comprador >> piso real que o
    # tomador pagaria (stablecoin emprestada 2,6-5,0% a.a.); e o valor-
    # tempo da call some na tranche grossa, sobra na fina.
    from vol_cost import call_time_value, required_fee
    assert required_fee(0.75)["required_stability_fee_on_senior"] > 0.20
    assert call_time_value(0.75)["time_value_per_junior_capital"] < 0.01
    assert call_time_value(0.25)["time_value_per_junior_capital"] > 0.20


if __name__ == "__main__":
    # Runner sem pytest: exit 0 nunca mais vácuo (burst hard 2026-12-17).
    import sys
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    failed = 0
    for name, fn in fns:
        try:
            fn(); print(f"PASSOU {name}")
        except Exception as e:
            failed += 1; print(f"REPROVOU {name}: {e}")
    print(f"{len(fns)-failed}/{len(fns)} testes passaram")
    sys.exit(1 if failed else 0)
