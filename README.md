# BitChem Project — NIV

**An independent, level currency backed by overcollateralized Bitcoin —
derived from no state money.**

NIV is element No. 1 of the Bitiodic Table: *Nivonium* (Nv), the first
element of the BitChem Project, a laboratory for Bitcoin-derived
currencies whose differences create new monetary functions.

> **Honest status (2026-12-17): 100% of the design, engine, and
> simulations of v1.0, on a redefined ruler — NOT a product.** Adoption
> is zero, there is no way to hold money in it, and real-world
> stability, long-term drift, and adoption are unproven. Those are
> judged by post-v1.0 observation against real market data, with
> pre-registered readings on **2026-12-23** and **2027-01-12**; failure
> reopens the design. The 10-day reading was scored on 2026-12-24 as
> **PASSOU COM RESSALVA** (passed with reservations): NIV index −0.61%
> since genesis, zero bad debt, VOL absorption ratio 18.569 since
> round 198 — with a declared 26.7-hour delay (the first round after
> the deadline was round 278, because the observation loop was paused)
> and a calm-BTC-path reservation (|ΔBTC| < 5% does not test the
> liquidation cascade). Full scored report:
> `docs/pt-BR/leitura-forward-10d-2026-12-23.md`. The 30-day reading
> on **2027-01-12** remains pending. Nothing here is a contract, a mainnet deployment,
> or real money, and nothing here is financial advice.

Portuguese: [README.pt-BR.md](README.pt-BR.md)

## The problem

Stablecoins today mostly borrow their stability from state money: a
token that promises to be worth one dollar inherits the dollar's
issuer, its inflation, its jurisdiction, and its freeze button. The
question BitChem asks is narrower and harder: **can a currency stay
level on its own, backed only by Bitcoin, without deriving from any
fiat?**

In this project fiat is only a thermometer. Dollar prices are used to
*measure* volatility, drift, and drawdown from the outside — never as
a target, never as backing, never as a redemption promise.

## What NIV is

- **Backing:** Bitcoin, overcollateralized. NIV is issued against
  locked BTC and redeemed in BTC.
- **Backing is not a peg:** the internal redemption price `R`
  (BTC per coin) floats slowly. NIV is not promised to be worth a
  fixed amount of BTC, dollars, or anything else.
- **Controller:** issuance interest and locking yield adjust with the
  market premium or discount against the internal redemption price.
- **VOL, the junior tranche:** the residual of the pool after NIV's
  senior claim. VOL absorbs a Bitcoin fall first; NIV only takes a
  haircut after VOL is wiped out.
- **Insurance reserve** in BTC, gradual liquidations, and operator
  admission based on persistent identity with slashable locked stake
  (statistical detection of common control was measured and found
  ineffective, so admission carries the defense; group cap k = 7).
- **A family, not a single coin:** the Bitiodic Table explores derived
  elements along axes such as risk tranche, term and internal interest
  curve, redemption speed, yield, and contraction bonds — on the
  hypothesis that distinction between elements is what creates a
  monetary system.

Prices are never invented here. The project invents parameters and
theses; prices must emerge from real market behavior. The official
simulation runs forward from its genesis on 2026-12-13 against the
real Bitcoin price — historical backtests are learning material, not
evidence.

## What actually exists

- A frozen v1 specification and parameter set, each number carrying
  its date and origin (`docs/pt-BR/SPEC-v1.md`, `simulator/params_v1.py`).
- A working simulation engine: mechanism variants, Monte Carlo
  scenarios, the VOL tranche, gradual liquidation, and controllers
  (`simulator/simulator.py`, `simulator/vol_tranche.py`).
- The **nanocosm**: 300 fictitious clients with distinct personal cash
  boxes and personalities, allocating between the invented currencies
  on the real Bitcoin price. Money cannot appear from nothing; gains
  and losses accumulate per client, and a client can go bankrupt and
  leave the game (`simulator/nanocosm.py`, `simulator/nanocosm_forward.py`).
- Pre-registered forward readings with a deterministic scorer that
  refuses to score before the due date (`simulator/leitura_forward.py`).
- Hundreds of named research experiments — each script tests one
  thesis and prints its own verdict — plus the consolidated v1 report
  and an honest research log (`docs/RESEARCH-LOG.md`).
- An adversarial pass that found and fixed real flaws in the
  simulator's own evidence, and slices that **failed with numbers**
  and are recorded as failures, not hidden.

Historical documents and research scripts are in Portuguese; this
README and the research log are the English entry points.

## Run it

Requires Python 3.10 or newer. The demo and the core simulator use
only the standard library; the full test suite additionally uses
`numpy` for the emulated-forward tests.

One-command demo — no network, no prior state, under a second:

```bash
python3 simulator/hard_demo.py
```

You will see issuance against overcollateralized BTC (400% coverage in
the demo), the junior VOL tranche absorbing a declared −50% shock with
the senior claim intact, redemption in BTC, accounting conservation at
every step, and the honest limit: at −80%, VOL is wiped out first and
only then does NIV take a 20% haircut. Every criterion is
pre-registered in the script itself; if any fails, the command exits
with code 1.

Full test suite:

```bash
python3 simulator/run_tests.py
```

Reduced Monte Carlo:

```bash
python3 simulator/simulator.py --paths 20
```

Note that `run_continuous.py` and the nanocosm scripts **write local
state** under `state/` (gitignored), and some archived research
experiments expect state snapshots that are not published. The demo,
the test suite, and the core simulator run from a clean clone.

## Limits, stated plainly

- **Solvency is the strong part; drift and adoption are not proven.**
  Without a fiat or goods anchor, long-term drift is the open
  bottleneck, and one drift slice failed with numbers (ambiguity cost
  1.020%/year, 9.4× the free residual).
- Crisis numbers come in pairs: in the integrated crisis of the v1
  design, bad debt of **6.50% assumes a 25% reserve that has never
  been accumulated; without that reserve it is 19.00%**. Quote both or
  neither.
- The nanocosm's clients are fictitious. Real demand, real liquidity,
  a real market price for NIV or VOL, and crisis behavior of real
  people remain unobserved.
- There is no contract, no custody design proven in production, no
  audit by third parties, and no ticker verified for launch.

## An invitation

This idea is published the way you throw a message into the sea. If you
can build what is missing — a custody and issuance implementation, a
better drift defense, an independent adversarial review, or a real
market experiment — the specification, parameters, engine, failures,
and pre-registered criteria are all here to start from. The first
useful step is the smallest one that could prove the design wrong.

## License

MIT. See [LICENSE](LICENSE).
