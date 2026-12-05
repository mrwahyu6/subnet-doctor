"""subnet-doctor: health checks, anomaly detection and diffs for Bittensor subnets.

Read-only by design: it never needs a wallet, never signs, never submits.
"""

__version__ = "0.1.0"

from .model import Neuron, Snapshot  # noqa: F401
from .analyze import analyze, Finding, Report  # noqa: F401
