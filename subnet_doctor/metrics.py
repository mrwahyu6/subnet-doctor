"""Pure numeric helpers (no numpy dependency, so the tool installs anywhere)."""

from __future__ import annotations

import math
from typing import Iterable, Mapping, Sequence


def normalize(w: Mapping[int, float]) -> dict[int, float]:
    s = sum(v for v in w.values() if v > 0)
    if s <= 0:
        return {}
    return {k: v / s for k, v in w.items() if v > 0}


def cosine(a: Mapping[int, float], b: Mapping[int, float]) -> float:
    """Cosine similarity of two sparse vectors. 0.0 if either is empty."""
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    if na == 0 or nb == 0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def gini(values: Iterable[float]) -> float:
    """Gini coefficient in [0, 1]; 0 = perfectly equal, ~1 = one holder takes all."""
    xs = sorted(max(0.0, float(v)) for v in values)
    n = len(xs)
    total = sum(xs)
    if n == 0 or total == 0:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(xs))
    return (2 * cum) / (n * total) - (n + 1) / n


def hhi(values: Iterable[float]) -> float:
    """Herfindahl-Hirschman index of shares, in [0, 1]."""
    xs = [max(0.0, float(v)) for v in values]
    total = sum(xs)
    if total == 0:
        return 0.0
    return sum((x / total) ** 2 for x in xs)


def nakamoto(values: Iterable[float], threshold: float = 0.5) -> int:
    """Smallest number of holders whose combined share exceeds `threshold`."""
    xs = sorted((max(0.0, float(v)) for v in values), reverse=True)
    total = sum(xs)
    if total == 0:
        return 0
    acc = 0.0
    for i, x in enumerate(xs, 1):
        acc += x
        if acc / total > threshold:
            return i
    return len(xs)


def weighted_quantile(values: Sequence[float], weights: Sequence[float], q: float) -> float:
    """Stake-weighted quantile used by Yuma consensus (q = kappa, usually 0.5).

    Returns the largest value v such that the stake supporting weight >= v is
    at least q of total stake.
    """
    pairs = sorted(zip(values, weights), key=lambda p: p[0], reverse=True)
    total = sum(w for _, w in pairs)
    if total <= 0:
        return 0.0
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc / total >= q:
            return v
    return 0.0


def yuma_lite_consensus(
    weights_by_validator: Mapping[int, Mapping[int, float]],
    stake_by_validator: Mapping[int, float],
    kappa: float = 0.5,
) -> dict[int, float]:
    """Approximate per-miner consensus weight, as in Yuma's stake-weighted median clip.

    For each miner j, consensus c_j is the weight that at least `kappa` of the
    validator stake assigns to j. Validators weighting above c_j get clipped.
    """
    vals = [v for v in weights_by_validator if stake_by_validator.get(v, 0) > 0]
    targets: set[int] = set()
    for v in vals:
        targets.update(weights_by_validator[v].keys())
    stakes = [stake_by_validator[v] for v in vals]
    out: dict[int, float] = {}
    for j in targets:
        col = [weights_by_validator[v].get(j, 0.0) for v in vals]
        c = weighted_quantile(col, stakes, kappa)
        if c > 0:
            out[j] = c
    return out


def clipped_alignment(w: Mapping[int, float], consensus: Mapping[int, float]) -> float:
    """Share of a validator's weight that survives consensus clipping (~ validator trust)."""
    total = sum(w.values())
    if total <= 0:
        return 0.0
    return sum(min(v, consensus.get(k, 0.0)) for k, v in w.items()) / total


def percentile_rank(value: float, population: Sequence[float]) -> float:
    """Fraction of population strictly below value, in [0, 1]."""
    if not population:
        return 0.0
    return sum(1 for p in population if p < value) / len(population)


def effective_count(w: Mapping[int, float]) -> float:
    """Effective number of targets (inverse HHI). 1.0 = all weight on one uid."""
    h = hhi(w.values())
    return 1.0 / h if h > 0 else 0.0
