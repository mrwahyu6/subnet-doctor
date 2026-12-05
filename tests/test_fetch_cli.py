import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from subnet_doctor.cli import main
from subnet_doctor.fetch import _from_sdk11, from_legacy_metagraph
from conftest import make_snapshot

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_from_sdk11_with_fake_objects():
    class Bal:
        def __init__(self, a): self.alpha = a
    mn = lambda uid, permit: NS(uid=uid, hotkey=f"hk{uid}", coldkey=f"ck{uid}", total_stake=Bal(10.0 * (uid + 1)),  # noqa: E731
                                validator_permit=permit, active=True, last_update=90, block_at_registration=5,
                                rank=0.1, trust=0.2, consensus=0.3, incentive=0.4 if not permit else 0.0,
                                dividends=0.5 if permit else 0.0, emission=Bal(1.5), pruning_score=0.6,
                                axon="1.1.1.1:1" if uid else None)
    mg = NS(block=100, tempo=99, neurons=[mn(0, True), mn(1, False)],
            raw={"identity": {"subnet_name": list(b"Apex")}, "immunity_period": 7200, "activity_cutoff": 4950,
                 "commit_reveal_weights_enabled": True, "max_validators": 64})
    full = [NS(uid=0, raw={"weights": [(1, 65535)], "validator_trust": 65535}),
            NS(uid=1, raw={"weights": [], "validator_trust": 0})]
    s = _from_sdk11("finney", 1, mg, full)
    assert s.name == "Apex" and s.block == 100 and s.commit_reveal and s.activity_cutoff == 4950
    v = s.by_uid()[0]
    assert v.weights == {1: 1.0} and v.validator_trust == 1.0 and v.stake == 10.0 and v.axon is None
    assert s.by_uid()[1].axon == "1.1.1.1:1"


def test_from_legacy_metagraph():
    m = NS(netuid=5, block=1000, uids=[0, 1], hotkeys=["a", "b"], coldkeys=["c", "d"], S=[100.0, 1.0],
           validator_permit=[True, False], active=[1, 1], last_update=[990, 900], block_at_registration=[1, 2],
           R=[0, 0.5], T=[0, 1], C=[0, 1], I=[0, 1.0], D=[1.0, 0], E=[1, 1], Tv=[1, 0], pruning_score=[0, 1],
           W=[[0.0, 1.0], [0.0, 0.0]],
           axons=[NS(ip="0.0.0.0", port=0), NS(ip="8.8.8.8", port=8091)])
    s = from_legacy_metagraph(m, network="finney")
    assert s.by_uid()[0].weights == {1: 1.0}
    assert s.by_uid()[1].axon == "8.8.8.8:8091" and s.by_uid()[0].axon is None


def test_cli_check_offline_exit_codes(tmp_path, capsys):
    p = tmp_path / "s.json"
    make_snapshot().save(p)
    assert main(["check", "-s", str(p), "--fail-on", "warn"]) == 0
    s = make_snapshot()
    s.by_uid()[0].last_update = s.block - 9000
    s.save(p)
    assert main(["check", "-s", str(p), "--fail-on", "error"]) == 1
    assert main(["check", "-s", str(p), "--min-score", "90"]) == 1
    assert main(["check", "-s", str(p), "-f", "json"]) == 0
    out = capsys.readouterr().out
    assert '"code": "SD001"' in out


def test_cli_inspect_and_diff(tmp_path, capsys):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    make_snapshot().save(a)
    s = make_snapshot(block=200_000)
    s.by_uid()[3].incentive = 0.9
    s.save(b)
    assert main(["inspect", "-s", str(a), "--uid", "3"]) == 0
    assert main(["diff", str(a), str(b)]) == 0
    out = capsys.readouterr().out
    assert '"role": "miner"' in out and '"to_block": 200000' in out


def test_cli_errors(tmp_path):
    assert main(["check", "-s", str(tmp_path / "missing.json")]) == 2
    assert main(["inspect", "-s", str(EXAMPLES / "sn1-finney.json"), "--uid", "9999"]) == 2


@pytest.mark.parametrize("f", sorted(EXAMPLES.glob("*.json")))
def test_real_chain_snapshots(f):
    """Real snapshots captured from finney/testnet run through every renderer without error."""
    s = json.loads(f.read_text())
    assert s["schema_version"] == 1 and len(s["neurons"]) > 0
    assert main(["check", "-s", str(f), "-f", "prom"]) == 0


@pytest.mark.live
def test_live_testnet_read():
    pytest.importorskip("bittensor")
    from subnet_doctor.fetch import fetch_snapshot
    s = fetch_snapshot(3, "test")
    assert s.block > 0 and len(s.neurons) > 0
