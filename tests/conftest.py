import pytest

from subnet_doctor.model import Neuron, Snapshot

HK = lambda i: f"5Hotkey{i:04d}xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"  # noqa: E731
CK = lambda i: f"5Coldkey{i:04d}xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"  # noqa: E731


def make_snapshot(**kw) -> Snapshot:
    """A healthy 3-validator / 7-miner subnet; tests mutate it to trigger checks."""
    block = 100_000
    neurons = []
    # validators 0..2, distinct owners, fresh weights, honest but slightly different scoring
    vw = [
        {3: 0.30, 4: 0.25, 5: 0.20, 6: 0.15, 7: 0.10},
        {3: 0.28, 4: 0.27, 5: 0.18, 6: 0.17, 7: 0.10},
        {3: 0.25, 4: 0.22, 5: 0.23, 6: 0.12, 7: 0.10, 8: 0.08},
    ]
    stakes = [5000.0, 4000.0, 3000.0]
    for i in range(3):
        neurons.append(Neuron(uid=i, hotkey=HK(i), coldkey=CK(i), stake=stakes[i], validator_permit=True,
                              last_update=block - 50, block_at_registration=1000, weights=dict(vw[i]),
                              dividends=stakes[i] / 12000, axon=f"1.2.3.{i}:8091"))
    incs = {3: 0.27, 4: 0.24, 5: 0.2, 6: 0.15, 7: 0.1, 8: 0.04, 9: 0.0}
    for uid, inc in incs.items():
        neurons.append(Neuron(uid=uid, hotkey=HK(uid), coldkey=CK(uid), stake=1.0, incentive=inc,
                              pruning_score=inc, last_update=block - 10, block_at_registration=2000,
                              axon=f"10.0.0.{uid}:8091"))
    snap = Snapshot(netuid=42, block=block, network="unit", name="Unit", tempo=360, immunity_period=5000,
                    activity_cutoff=5000, commit_reveal=True, neurons=neurons)
    for k, v in kw.items():
        setattr(snap, k, v)
    return snap


@pytest.fixture
def snap():
    return make_snapshot()
