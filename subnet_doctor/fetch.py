"""Data sources -> Snapshot.

* fetch_snapshot(): live chain via the bittensor SDK (>= 11, read-only calls only).
* from_legacy_metagraph(): convert a classic `bt.metagraph` object (SDK <= 10)
  so existing scripts and notebooks can reuse every check.
"""

from __future__ import annotations

import time
from typing import Any

from .model import Neuron, Snapshot

U16 = 65535.0


class FetchError(RuntimeError):
    pass


def _num(x: Any) -> float:
    """Balance / numpy scalar / int -> float, without importing the SDK."""
    if x is None:
        return 0.0
    for attr in ("alpha", "tao"):
        try:
            v = getattr(x, attr)
            return float(v)
        except Exception:
            continue
    try:
        return float(x)
    except Exception:
        return 0.0


def _text(v: Any) -> str:
    if isinstance(v, (list, tuple)) and all(isinstance(i, int) for i in v):
        try:
            return bytes(v).decode("utf-8", "replace")
        except Exception:
            return ""
    return "" if v is None else str(v)


def fetch_snapshot(netuid: int, network: str = "finney", retries: int = 3, timeout_note: bool = True) -> Snapshot:
    """Read one subnet from chain. Needs `pip install bittensor` (>= 11). No wallet, no signing."""
    try:
        import bittensor as bt  # type: ignore
    except ImportError as e:  # pragma: no cover - depends on env
        raise FetchError("bittensor SDK not installed: pip install 'subnet-doctor[live]'") from e

    last: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            sub = bt.Subtensor(network)
            mg = sub.subnets.metagraph(netuid)
            if mg is None:
                raise FetchError(f"netuid {netuid} does not exist on {network}")
            full = sub.neurons.all(netuid=netuid, lite=False)
            return _from_sdk11(network, netuid, mg, full)
        except FetchError:
            raise
        except Exception as e:  # network hiccups: retry with backoff
            last = e
            time.sleep(min(8, 2 ** attempt))
    raise FetchError(f"could not read netuid {netuid} on {network}: {last!r}")


def _from_sdk11(network: str, netuid: int, mg: Any, full: list[Any]) -> Snapshot:
    raw = getattr(mg, "raw", {}) or {}
    weights: dict[int, dict[int, float]] = {}
    vtrust: dict[int, float] = {}
    for n in full:
        r = getattr(n, "raw", {}) or {}
        ws = {int(t): int(w) / U16 for t, w in (r.get("weights") or []) if int(w) > 0}
        weights[int(n.uid)] = ws
        vtrust[int(n.uid)] = int(r.get("validator_trust") or 0) / U16

    neurons = []
    for n in mg.neurons:
        uid = int(n.uid)
        neurons.append(Neuron(
            uid=uid,
            hotkey=str(n.hotkey),
            coldkey=str(n.coldkey),
            stake=_num(n.total_stake),
            validator_permit=bool(n.validator_permit),
            active=bool(n.active),
            last_update=int(n.last_update),
            block_at_registration=int(n.block_at_registration),
            rank=float(n.rank), trust=float(n.trust), consensus=float(n.consensus),
            incentive=float(n.incentive), dividends=float(n.dividends),
            emission=_num(n.emission), pruning_score=float(n.pruning_score),
            validator_trust=vtrust.get(uid, 0.0),
            axon=str(n.axon) if n.axon else None,
            weights=weights.get(uid, {}),
        ))
    ident = raw.get("identity") or {}
    name = _text(ident.get("subnet_name")) if isinstance(ident, dict) else ""
    return Snapshot(
        netuid=netuid,
        block=int(mg.block),
        network=network,
        name=name or _text(raw.get("name")),
        tempo=int(mg.tempo),
        immunity_period=int(raw.get("immunity_period") or 0),
        activity_cutoff=int(raw.get("activity_cutoff") or 5000),
        commit_reveal=bool(raw.get("commit_reveal_weights_enabled")),
        max_validators=int(raw.get("max_validators") or 64),
        neurons=neurons,
        meta={"source": "bittensor-sdk>=11", "fetched_at": int(time.time())},
    )


def from_legacy_metagraph(m: Any, network: str = "unknown", activity_cutoff: int = 5000,
                          immunity_period: int = 0, tempo: int = 360) -> Snapshot:
    """Convert a classic SDK metagraph (fields uids, hotkeys, S, W, I, ...) to a Snapshot.

    Pass a metagraph synced with lite=False so `W` (the weight matrix) is present.
    """
    def col(name: str, i: int, default: float = 0.0) -> float:
        arr = getattr(m, name, None)
        if arr is None:
            return default
        try:
            return float(arr[i])
        except Exception:
            return default

    W = getattr(m, "W", None)
    n_uids = len(m.hotkeys)
    neurons = []
    for i in range(n_uids):
        ws: dict[int, float] = {}
        if W is not None and len(W) > i:
            row = W[i]
            ws = {j: float(row[j]) for j in range(len(row)) if float(row[j]) > 0}
        axon = None
        axons = getattr(m, "axons", None)
        if axons is not None and i < len(axons):
            a = axons[i]
            ip, port = getattr(a, "ip", "0.0.0.0"), getattr(a, "port", 0)
            if port and ip not in ("0.0.0.0", 0, "0"):
                axon = f"{ip}:{port}"
        neurons.append(Neuron(
            uid=int(m.uids[i]), hotkey=str(m.hotkeys[i]), coldkey=str(m.coldkeys[i]),
            stake=col("S", i), validator_permit=bool(col("validator_permit", i)),
            active=bool(col("active", i, 1)), last_update=int(col("last_update", i)),
            block_at_registration=int(col("block_at_registration", i)),
            rank=col("R", i), trust=col("T", i), consensus=col("C", i), incentive=col("I", i),
            dividends=col("D", i), emission=col("E", i), validator_trust=col("Tv", i),
            pruning_score=col("pruning_score", i), axon=axon, weights=ws,
        ))
    return Snapshot(netuid=int(m.netuid), block=int(_num(m.block)), network=network, tempo=tempo,
                    immunity_period=immunity_period, activity_cutoff=activity_cutoff,
                    neurons=neurons, meta={"source": "legacy-metagraph"})
