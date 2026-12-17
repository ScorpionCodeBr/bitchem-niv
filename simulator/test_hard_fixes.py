"""Regressoes das falhas A8 (burst hard 2026-12-17). Roda sem pytest."""
import random, sys
from simulator import Params, initial_state, step

def test_taxa_nao_cria_btc():
    p = Params(variant="fixed", btc_vol=0.0, demand_vol=0.0, demand_mean_reversion=0.0)
    s = initial_state(p); rng = random.Random(1)
    total0 = s.collateral_btc + s.reserve_btc
    for _ in range(365): step(s, p, rng)
    assert s.collateral_btc + s.reserve_btc <= total0 + 1e-6, (total0, s.collateral_btc+s.reserve_btc)

def test_liquidacao_a_premio_nao_piora_cobertura():
    p = Params(variant="fixed", btc_vol=0.0, demand_vol=0.0, demand_mean_reversion=0.0)
    s = initial_state(p); rng = random.Random(1)
    s.collateral_btc = 1.40 * s.supply * s.redemption_btc  # cobertura 1,40 < 1,5
    s.demand = 2.0 * s.supply  # preco 2x o resgate: liquidar pioraria
    cov0 = s.coverage; step(s, p, rng)
    assert s.coverage >= cov0 - 1e-9, (cov0, s.coverage)

def test_sem_tomador_novo_nao_cunha():
    p = Params(variant="tracking", borrower_supply_daily_frac=0.0,
               crash_day=1, crash_size=-0.75, crash_days=365, days=365)
    s = initial_state(p); rng = random.Random(3); supply0 = s.supply
    for _ in range(365): step(s, p, rng)
    assert s.minted_coins == 0.0 and s.supply <= supply0

if __name__ == "__main__":
    fns = [(n,f) for n,f in sorted(globals().items()) if n.startswith("test_")]
    bad = 0
    for n,f in fns:
        try: f(); print("PASSOU", n)
        except Exception as e: bad+=1; print("REPROVOU", n, e)
    print(f"{len(fns)-bad}/{len(fns)} testes passaram"); sys.exit(1 if bad else 0)
