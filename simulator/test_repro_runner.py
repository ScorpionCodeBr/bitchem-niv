"""Testes unitários para simulator/repro_runner.py."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from repro_runner import diff_manifests, run_reproducible_experiment  # noqa: E402


def _toy_sim(seed: int, params: dict) -> dict:
    rng = random.Random(seed)
    steps = params["steps"]
    total = sum(rng.randint(1, 10) for _ in range(steps))
    return {"total": total, "steps": steps}


def test_repro_runner_manifesto_deterministico_e_diff():
    m1 = run_reproducible_experiment("exp-a", 42, {"steps": 5}, _toy_sim)
    m2 = run_reproducible_experiment("exp-a", 42, {"steps": 5}, _toy_sim)
    m3 = run_reproducible_experiment("exp-a", 99, {"steps": 5}, _toy_sim)

    assert m1["manifest_sha256"] == m2["manifest_sha256"]
    d_same = diff_manifests(m1, m2)
    assert d_same["identical_result"] is True
    assert d_same["changed_keys"] == []

    d_diff = diff_manifests(m1, m3)
    assert d_diff["same_seed"] is False
    assert d_diff["same_params"] is True
    assert "total" in d_diff["changed_keys"]


def test_repro_runner_valida_entradas():
    with pytest.raises(ValueError):
        run_reproducible_experiment("  ", 1, {}, _toy_sim)
    with pytest.raises(ValueError):
        run_reproducible_experiment("ok", True, {}, _toy_sim)
