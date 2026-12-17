"""Avança um mundo simulado persistente a cada execução.

Cada chamada avança N dias simulados (padrão: 30) do modelo principal
(tracking, colateral 400%) e acrescenta uma linha ao histórico. É assim que
o teste "fica rodando": o agendamento chama este script a cada rodada e o
estado continua de onde parou. Nenhum dado real de mercado é usado; BTC e
demanda são processos sintéticos declarados em simulator.py.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from dataclasses import asdict
from pathlib import Path

from simulator import Params, State, initial_state, step

BASE = Path(__file__).resolve().parents[1] / "state" / "simulator_state"
STATE_FILE = BASE / "state.json"
HISTORY_FILE = BASE / "history.csv"


def load_state() -> State:
    if STATE_FILE.exists():
        data = json.loads(STATE_FILE.read_text())
        return State(**data)
    return initial_state(Params())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    args = ap.parse_args()

    BASE.mkdir(parents=True, exist_ok=True)
    params = Params(variant="tracking", collateral_ratio=4.0)
    state = load_state()
    rng = random.Random(10_000 + state.day)
    start_price = state.price
    for _ in range(args.days):
        step(state, params, rng)

    STATE_FILE.write_text(json.dumps(asdict(state)))
    row = {
        "sim_day": state.day,
        "price_index": round(state.price, 4),
        "price_change_pct": round((state.price / start_price - 1) * 100, 2),
        "btc_index": round(state.btc, 2),
        "coverage": round(state.coverage, 3),
        "min_coverage": round(state.min_coverage, 3),
        "supply": round(state.supply, 1),
        "reserve_btc": round(state.reserve_btc, 1),
        "bad_debt_coins": round(state.bad_debt, 1),
        "liquidated_coins": round(state.liquidated_coins, 1),
    }
    new_file = not HISTORY_FILE.exists()
    with HISTORY_FILE.open("a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(row))
        if new_file:
            writer.writeheader()
        writer.writerow(row)
    print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
