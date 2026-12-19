"""Executor reproduzível de experimentos com semente fixa e manifesto SHA-256.

Permite registrar parâmetros, versão do ambiente Python, semente determinística
e checksum dos resultados numéricos para detectar regressões científicas entre
execuções (``diff_manifests``).
"""
from __future__ import annotations

import hashlib
import json
import platform
from typing import Any, Callable


def _canonical_sha256(payload: Any) -> str:
    raw = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def run_reproducible_experiment(
    name: str,
    seed: int,
    params: dict[str, Any],
    runner: Callable[[int, dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    """Executa ``runner(seed, params)`` e devolve um manifesto verificável."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name deve ser uma string não vazia")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed deve ser um inteiro")
    if not isinstance(params, dict):
        raise ValueError("params deve ser um dict")

    result = runner(seed, dict(params))
    if not isinstance(result, dict):
        raise ValueError("runner deve retornar um dict JSON-serializável")

    params_sha = _canonical_sha256(params)
    result_sha = _canonical_sha256(result)
    core: dict[str, Any] = {
        "schema_version": 1,
        "experiment": name.strip(),
        "seed": seed,
        "python_version": platform.python_version(),
        "params": params,
        "params_sha256": params_sha,
        "result": result,
        "result_sha256": result_sha,
    }
    return {**core, "manifest_sha256": _canonical_sha256(core)}


def diff_manifests(baseline: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Compara dois manifestos de experimento e resume divergências exatas."""
    same_params = baseline.get("params_sha256") == candidate.get("params_sha256")
    same_seed = baseline.get("seed") == candidate.get("seed")
    same_result = baseline.get("result_sha256") == candidate.get("result_sha256")

    b_res = baseline.get("result") or {}
    c_res = candidate.get("result") or {}
    all_keys = sorted(set(b_res) | set(c_res))
    changed_keys = [
        k for k in all_keys if b_res.get(k) != c_res.get(k)
    ]
    return {
        "identical_result": same_result,
        "same_seed": same_seed,
        "same_params": same_params,
        "changed_keys": changed_keys,
        "baseline_result_sha256": baseline.get("result_sha256"),
        "candidate_result_sha256": candidate.get("result_sha256"),
    }
