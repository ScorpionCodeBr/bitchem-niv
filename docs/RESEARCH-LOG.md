# Research log — what is public, what is not, and where each claim can be checked

This is an index, not a new set of results. Every number below comes from
the documents in `pt-BR/` or from running the code in `../simulator/`;
nothing here adds a number of its own. The historical material is in
Brazilian Portuguese, published as written (paths adjusted to this
repository, commercial platform names replaced by generic descriptions
such as "reference exchange" or "reference lending protocol", and the
project owner referred to by role). The one functional exception is the
public market-data API URL in `simulator/real_data_backtest.py`, kept
because the code needs it to fetch data.

## Status, in the mandatory label

**100% of the design, the engine and the simulations/adversarial work of
v1.0 — not a product.** Nobody uses it, adoption is 0, there is no way to
hold money in it, and real-world stability, drift and adoption are
unproven. They are post-v1.0 observation against real market data, with
readings on **2026-12-23** (10 days) and **2027-01-12** (30 days); a
failure in that observation reopens the design. See
`pt-BR/fechamento-v1-100.md`. No testnet, no mainnet, no real money, no
pilot with people. Fiat appears only as an external thermometer, never as
a target, backing or redemption promise. No coin price is invented:
parameters and theses are invented, prices emerge from real BTC data and
declared modelled behaviour.

## The curation criterion — read this before trusting anything

The research ran in many short rounds between 2026-12-13 and 2026-12-17.
**242 round notes, the chronological round register, the forward market
register, the council minutes and all persistent simulator state were
left out of this package.** They are working notes and live state, not
evidence a reader can re-run, and the live forward state in particular is
a single path that must not be reconstructed or re-rolled.

That choice has a cost, stated plainly: some statements in the historical
documents cite a round note or a live-state snapshot that you cannot
inspect here. Where that happens the text is marked "não publicada /
não publicado" (not published). Treat those citations as provenance, not
as proof. What *is* public evidence is:

1. **Named experiment scripts** in `simulator/` — each declares its
   hypothesis, its real-market anchors with dates, and its criterion at
   the top of the file, and prints its own result.
2. **The frozen specification and parameters** — `pt-BR/SPEC-v1.md`
   (with the v1.1 amendment and dated addenda) and
   `simulator/params_v1.py`, where every number carries a date and an
   origin, including parameters that are absent and declared absent.
3. **The consolidated report and the closing documents** in `pt-BR/`,
   including the v1.0 ruler itself, the pre-registered forward criteria,
   the emulated-forward closing, the drift closing and the closing audit.
4. **The test suite** — `simulator/run_tests.py`, which fails on purpose
   if it finds no tests, plus the one-command demo with pre-registered
   criteria C1–C6.
5. **The BTC price cache** `simulator/btc_real_365d.json` (daily BTC/USD,
   fiat as thermometer only), so the emulated forward and the backtest
   shocks are the same shocks, not a fresh draw.

## Timeline

- **2026-12-13 — marco zero (ground zero).** Genesis at 06:10 -03:
  NIV index 1.0000, 1 NIV = 2,000 sats, BTC about US$ 48,248 as
  thermometer (`pt-BR/criterios_forward_v1.md`). BTC history before this
  date is not evidence for the project; stress scenarios are declared
  hypotheses anchored on the current real price. The family, the
  Bitiodic Table axes, the client nanocosm, personal cash ledgers and
  bankruptcy are all dated to this day in
  `pt-BR/PLANO_TESTE_DADOS_REAIS.md`.
- **2026-12-13 to 2026-12-16 — the rounds.** Engine, VOL tranche,
  escrow/auction/contraction experiments, then a long adversarial series
  on the operator "alarm" layer (most of the `alarm_*.py` scripts).
  Operator option A — persistent identity plus a pre-signed grid — was
  decided by the project owner on 2026-12-15
  (`simulator/alarm_option_a.py`, `simulator/alarm_synthesis.py`).
  The Bitiodic Table is executable in `simulator/bitiodic_table.py`.
- **2026-12-17, early — a ruler, and an uncomfortable finding.**
  `pt-BR/A-regua-v1.md` defines 20 verifiable slices and records that
  the previously documented test command could exit 0 without running a
  single assert. The engine passed when the tests were actually invoked;
  the verification ritual was what was broken. `run_tests.py` is the fix.
- **2026-12-17 — closing under a redefined ruler.** The project owner
  revoked the 30-day calendar gate as a v1.0 slice. Slice 06 closed by a
  pre-registered emulated forward, slice 08 by an executable drift
  design with a named hypothesis, and the real forward became post-v1.0
  observation. 20/20 on that ruler, with the label above attached by an
  eight-seat council (minutes not published). The closing audit
  (`pt-BR/auditoria-fechamento.md`) re-ran the suite, the demo in a clean
  copy, the crisis and payer scripts, and injected a failing test to
  prove the suite can fail.
- **2026-12-23 and 2027-01-12 — the readings that can still refute it.**
  Thresholds were frozen before the outcomes existed
  (`pt-BR/criterios_forward_v1.md`); `simulator/leitura_forward.py`
  applies them mechanically, refuses to score before the deadline, scores
  the first round at or after it (never the most favourable one), and
  labels any rehearsal as a rehearsal.
- **2026-12-24 — the 10-day reading, scored late and declared late.**
  The observation loop was paused after round 277 (2026-12-19
  01:22 UTC), so no round existed at or after the 2026-12-23 09:10 UTC
  deadline; a scoring attempt on 2026-12-23 correctly refused (exit
  code 2, nothing scored). The loop resumed on 2026-12-24: one advance
  at the real BTC price (48,237.88 USDT, Binance via Finnhub, quote
  2026-12-24 11:49:15 UTC) produced round 278 at 11:53 UTC, and the
  scorer scored that first round after the deadline — never a more
  favourable one, and the past was not reconstructed. Verdict:
  **PASSOU COM RESSALVA**. Index component PASSOU (NIV 0.9939, −0.61%
  since genesis, inside the ±2.9% band); bad debt PASSOU (zero);
  VOL absorption PASSOU since the declared series start at round 198
  (VOL +14.40% vs NIV +0.78% in the stretch, ratio 18.569 — absorption
  since genesis remains unmeasurable). Reservations: 26.7-hour delay
  (> 24 h caps the verdict at PASSOU COM RESSALVA) and a calm BTC path
  (BTC −0.02% since genesis does not test the liquidation cascade).
  Design stretches reported separately: genesis → round 198 (old
  design) NIV −1.38%, BTC −6.72%; round 198 → scoring (new design)
  NIV +0.78%, BTC +7.18%. Full report:
  `pt-BR/leitura-forward-10d-2026-12-23.md` (+ `.json`). This proves
  only this single path with fictitious clients — not adoption,
  liquidity, or decade-scale stability. The 30-day reading remains
  due 2027-01-12 09:10 UTC.

Test, file and round counts inside the historical documents are the
counts at the moment of writing (the suite appears as 51, 58, 62 and 68
tests in documents written hours apart). In the published package the
suite is **68/68** in a clean copy, because the BTC cache ships inside
`simulator/` and the forward-scorer tests are included.

## Where each main claim can be checked

| Claim | Check it in |
|---|---|
| The mechanism's arithmetic: issuance only with coverage, VOL absorbs a declared −50% shock whole at 400% coverage, redemption in BTC does not drain the cushion, conservation holds, and −80% wipes VOL before a 20% NIV haircut | `python3 simulator/hard_demo.py` (criteria C1–C6, pre-registered in the file; exit 1 on any failure), cross-checked against `simulator/vol_tranche.py` |
| The demo is **not** the design: at the specification's CR = 1.5, a fast −50% gives bad debt of **6.50% of Q assuming a 25% of Q crisis reserve the ledger never accumulated — 19.00% of Q without it**; fast −75% gives 49.60% of Q; zero bad debt at −50%/−75% would need an initial CR of about 1.63/3.66 | `python3 simulator/crise_integrada.py`; `pt-BR/SPEC-v1.md` v1.1 amendment; `pt-BR/fechamento-v1-100.md` ("always the two together") |
| Who pays for stability, and where the account stops closing: a full ledger with a named payer per line, residual +0.043% of Q/year at Q = 38×P on the cheap route, the stable-rate ruler failing below roughly Q ≈ 91×P, a monthly anchor at 38×P not fitting the residual, and the simultaneous adoption condition (borrowed share, sNIV deposits, payment float) | `python3 simulator/adocao_pagador_v1.py`; `pt-BR/RELATORIO-CONSOLIDADO-v1.md` sections 3 and 6.2 |
| Every parameter, its date, its origin, and the parameters that have no number yet | `python3 simulator/params_v1.py` |
| Drift without an anchor: rolling denomination with quarterly reset at par, 0.328%/year (the document's *comp*) against 1.020% with no design, under a named rate-learning hypothesis — not a proven anchor for μ | `simulator/c_deriva_fechamento.py` and the refuted predecessors `c_deriva2.py`–`c_deriva4.py`; `pt-BR/deriva-fechamento.md` |
| The emulated forward: 1,000 thirty-day paths bootstrapped from real observed BTC shocks plus declared crashes, gates fixed before running, replica checked against the real `advance()` | `simulator/forward_emulado.py` (needs `numpy`; uses the published cache); pre-registration and results in `pt-BR/forward-emulado-fechamento.md`. Its JSON output is local and not published — re-running regenerates it from the same seeds |
| The operator layer and its attacks | `simulator/alarm_option_a.py`, `simulator/alarm_panel.py`, and the `alarm_*.py` experiment series; tests in `test_alarm_option_a.py` and `test_alarm_panel.py` |
| The nanocosm: fictional clients, individual cash, bankruptcy, margin stop | `simulator/nanocosm.py`, `simulator/nanocosm_forward.py`, `test_nanocosm_bankruptcy.py`, `test_vol_series.py` |
| What the forward thresholds are, and that they were frozen first | `pt-BR/criterios_forward_v1.md`; scorer `simulator/leitura_forward.py` with `test_leitura_forward.py` |
| The whole story, limits included, for a non-programmer | `pt-BR/MANUAL.md`, then `pt-BR/RELATORIO-CONSOLIDADO-v1.md` |
| How to run things, and what writes state | `pt-BR/SIMULADOR.md` |

## What you cannot check from this package

- **The live forward path.** Round counts, index values and bankruptcy
  counts quoted in the documents (for example round 199 on 2026-12-17)
  come from state that is not published. Running
  `nanocosm_forward.py init …` or `run_continuous.py` creates *your own*
  path under `state/`; it does not reproduce the project's readings, and
  the 2026-12-23 / 2027-01-12 readings are scored on the project's path,
  by the published scorer and the published thresholds.
- **Archived experiments that read a snapshot.** Many of the roughly two
  hundred experiment scripts load
  `state/simulator_state/nanocosm_forward.json` or another experiment's
  JSON, and some write their output JSON without creating the directory
  first. Before running one, create `state/simulator_state/` at the
  repository root and read the top of the file: if it reads prior state,
  the result depends on the snapshot you supply and is not a reproduction
  of the original round. Their value as published evidence is the declared
  hypothesis, anchors and criterion, and the code that produced the
  number quoted in the documents — not a guarantee of one-command replay.
- **Real demand, liquidity, a VOL buyer in a crisis, decade-scale
  stability, external audit, on-chain contracts.** None exist. The
  documents quantify several of these as conditions or limits; a
  quantified condition is not a fact.
- **Rates inherited from 2026-12-13.** Borrower, sNIV and market-ruler
  rates were not re-measured at closing, and the sensitivity in the
  documents shows the payer condition moving with them.

## Running the public proof

From the repository root:

```bash
python3 simulator/hard_demo.py    # no network, no prior state, C1-C6
python3 simulator/run_tests.py    # 68/68; the emulated forward tests import numpy
python3 simulator/params_v1.py
```

Python 3.10 or newer. Everything except the emulated forward (and some
archived experiments) is standard library only. Generated local state
goes to `state/` at the repository root and is not part of the package.
