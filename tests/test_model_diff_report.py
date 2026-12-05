import json

import pytest

from subnet_doctor import report
from subnet_doctor.analyze import analyze
from subnet_doctor.diff import diff
from subnet_doctor.model import Snapshot
from conftest import make_snapshot


def test_roundtrip(tmp_path, snap):
    p = tmp_path / "s.json"
    snap.save(p)
    back = Snapshot.load(p)
    assert back.to_dict() == snap.to_dict()
    assert back.by_uid()[0].weights[3] == pytest.approx(0.30)


def test_schema_mismatch(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"schema_version": 99, "netuid": 1, "block": 1}))
    with pytest.raises(ValueError):
        Snapshot.load(p)
    p.write_text("{not json")
    with pytest.raises(ValueError):
        Snapshot.load(p)


def test_diff_detects_dereg_movers_and_permits():
    old = make_snapshot()
    new = make_snapshot(block=old.block + 360)
    nb = new.by_uid()
    nb[9].hotkey = "5NewMinerxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
    nb[3].incentive = 0.05
    nb[4].validator_permit = True
    nb[2].validator_permit = False
    nb[0].stake += 100
    nb[1].last_update = old.by_uid()[1].last_update  # unchanged and now old
    new.block = old.block + 2000
    d = diff(old, new)
    assert d["deregistered_and_replaced"][0]["uid"] == 9
    assert d["incentive_movers"][0]["uid"] == 3
    assert d["validator_permit_gained"] == [4] and d["validator_permit_lost"] == [2]
    assert d["largest_stake_changes"][0] == {"uid": 0, "delta": 100.0}
    assert 1 in d["validators_went_quiet"]
    # argument order does not matter
    assert diff(new, old)["from_block"] == old.block


def test_diff_netuid_mismatch():
    with pytest.raises(ValueError):
        diff(make_snapshot(), make_snapshot(netuid=7))


def test_renderers(snap):
    snap.by_uid()[0].last_update = snap.block - 9000
    r = analyze(snap)
    t = report.text(r)
    assert "SD001" in t and "health score" in t
    md = report.markdown(r)
    assert md.startswith("# Subnet health") and "| validators | 3 |" in md
    j = json.loads(report.as_json(r))
    assert j["findings"][0]["code"] == "SD001"
    prom = report.prometheus(r)
    assert 'bittensor_subnet_health_score{netuid="42",network="unit"} 85' in prom
    for line in prom.splitlines():
        if not line.startswith("#"):
            name_labels, value = line.rsplit(" ", 1)
            float(value)  # every sample has a numeric value
            assert name_labels.startswith("bittensor_")
