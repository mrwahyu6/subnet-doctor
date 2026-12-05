"""Normalized, SDK-independent snapshot of one subnet.

Every analysis in subnet-doctor runs on this plain-data model, so the checks are
pure functions that are easy to test offline and work with any data source
(the bittensor SDK, a saved JSON file, a local chain, or a custom indexer).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1


@dataclass
class Neuron:
    uid: int
    hotkey: str
    coldkey: str
    stake: float = 0.0  # total stake in subnet units (alpha-weighted, as reported by chain)
    validator_permit: bool = False
    active: bool = True
    last_update: int = 0  # block of last weight set/commit
    block_at_registration: int = 0
    rank: float = 0.0
    trust: float = 0.0
    consensus: float = 0.0
    incentive: float = 0.0
    dividends: float = 0.0
    emission: float = 0.0
    validator_trust: float = 0.0
    pruning_score: float = 0.0
    axon: str | None = None  # "ip:port" when served
    # sparse weights set by this neuron: {target_uid: normalized weight in [0,1]}
    weights: dict[int, float] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Neuron":
        d = dict(d)
        d["weights"] = {int(k): float(v) for k, v in (d.get("weights") or {}).items()}
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class Snapshot:
    netuid: int
    block: int
    network: str = "unknown"
    name: str = ""
    tempo: int = 360
    immunity_period: int = 0
    activity_cutoff: int = 5000
    commit_reveal: bool = False
    max_validators: int = 64
    neurons: list[Neuron] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    # ---- convenience ----
    def by_uid(self) -> dict[int, Neuron]:
        return {n.uid: n for n in self.neurons}

    def by_hotkey(self) -> dict[str, Neuron]:
        return {n.hotkey: n for n in self.neurons}

    @property
    def validators(self) -> list[Neuron]:
        """Neurons with a validator permit that actually set weights."""
        return [n for n in self.neurons if n.validator_permit]

    # ---- (de)serialization ----
    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["schema_version"] = SCHEMA_VERSION
        for n in d["neurons"]:
            n["weights"] = {str(k): v for k, v in n["weights"].items()}
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Snapshot":
        ver = d.get("schema_version", SCHEMA_VERSION)
        if ver != SCHEMA_VERSION:
            raise ValueError(f"unsupported snapshot schema_version {ver} (expected {SCHEMA_VERSION})")
        d = dict(d)
        d.pop("schema_version", None)
        neurons = [Neuron.from_dict(n) for n in d.pop("neurons", [])]
        known = {f for f in cls.__dataclass_fields__}
        return cls(neurons=neurons, **{k: v for k, v in d.items() if k in known})

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=1, sort_keys=True))

    @classmethod
    def load(cls, path: str | Path) -> "Snapshot":
        try:
            data = json.loads(Path(path).read_text())
        except json.JSONDecodeError as e:
            raise ValueError(f"{path}: not valid snapshot JSON ({e})") from e
        return cls.from_dict(data)
