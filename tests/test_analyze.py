from subnet_doctor.analyze import Thresholds, analyze, inspect_neuron
from conftest import CK, make_snapshot

import pytest


def codes(r):
    return {f.code for f in r.findings}


def test_healthy_subnet_has_no_warnings(snap):
    r = analyze(snap)
    assert r.worst() in ("ok", "info")
    assert r.health_score == 100
    assert r.summary["validators"] == 3 and r.summary["miners"] == 7
    assert r.summary["mean_estimated_vtrust"] > 0.8


def test_stale_and_dead_validators(snap):
    by = snap.by_uid()
    by[0].last_update = snap.block - 6000  # past cutoff
    by[1].last_update = snap.block - 1000  # > 2 tempos
    r = analyze(snap)
    assert "SD001" in codes(r) and "SD002" in codes(r)
    f = next(f for f in r.findings if f.code == "SD001")
    assert f.uids == [0] and f.severity == "error"
    assert r.health_score == 100 - 15 - 5


def test_validator_without_weights(snap):
    snap.by_uid()[2].weights = {}
    assert "SD003" in codes(analyze(snap))


def test_weight_copy_vs_consensus_mirroring():
    s = make_snapshot()
    by = s.by_uid()
    # validator 1 copies validator 2's distinctive vector; both differ from stake-weighted consensus
    odd = {6: 0.3, 7: 0.3, 8: 0.2, 9: 0.2}
    by[1].weights, by[2].weights = dict(odd), dict(odd)
    by[0].stake = 20_000  # the honest validator holds the majority, so it defines consensus
    r = analyze(s)
    f = next(f for f in r.findings if f.code == "SD004")
    assert f.uids == [1, 2] and f.severity == "warn"


def test_same_coldkey_is_not_copying():
    s = make_snapshot()
    by = s.by_uid()
    odd = {6: 0.3, 7: 0.3, 8: 0.2, 9: 0.2}
    by[1].weights, by[2].weights = dict(odd), dict(odd)
    by[2].coldkey = by[1].coldkey
    assert "SD004" not in codes(analyze(s))


def test_consensus_mirroring_severity_depends_on_commit_reveal():
    for cr, sev in ((True, "info"), (False, "warn")):
        s = make_snapshot(commit_reveal=cr)
        same = {3: 0.3, 4: 0.25, 5: 0.2, 6: 0.15, 7: 0.1}
        for v in s.validators:
            v.weights = dict(same)
        f = next(f for f in analyze(s).findings if f.code == "SD011")
        assert f.severity == sev


def test_concentrated_vectors_are_not_flagged_as_copying():
    s = make_snapshot(commit_reveal=False)
    for v in s.validators:
        v.weights = {3: 1.0}  # winner-take-all: identical but not evidence of copying
    assert not {"SD004", "SD011"} & codes(analyze(s))


def test_divergent_validator_low_alignment(snap):
    snap.by_uid()[2].weights = {9: 1.0}
    r = analyze(snap)
    f = next(f for f in r.findings if f.code == "SD005")
    assert f.uids == [2]
    assert r.alignment[2] == 0.0


def test_stake_concentration(snap):
    snap.by_uid()[0].stake = 1_000_000
    assert "SD006" in codes(analyze(snap))
    assert "SD006" not in codes(analyze(snap, Thresholds(nakamoto_warn=0)))


def test_coldkey_cluster(snap):
    by = snap.by_uid()
    for u in (3, 4, 5):
        by[u].coldkey = CK(99)
    f = next(f for f in analyze(snap).findings if f.code == "SD007")
    assert f.uids == [3, 4, 5] and f.data["share"] > 0.3


def test_unweighted_miner_and_dereg_queue(snap):
    r = analyze(snap)
    f8 = next(f for f in r.findings if f.code == "SD008")
    assert f8.uids == [9]
    f9 = next(f for f in r.findings if f.code == "SD009")
    assert f9.uids[0] == 9  # lowest pruning score goes first


def test_immune_miners_are_not_dereg_candidates(snap):
    for n in snap.neurons:
        n.block_at_registration = snap.block - 10
    assert not {"SD008", "SD009"} & codes(analyze(snap))


def test_unserved_earning_miner(snap):
    snap.by_uid()[3].axon = None
    f = next(f for f in analyze(snap).findings if f.code == "SD010")
    assert f.uids == [3]


def test_empty_snapshot_does_not_crash():
    s = make_snapshot(neurons=[])
    r = analyze(s)
    assert r.health_score == 100 and r.summary["neurons"] == 0


def test_inspect_miner(snap):
    d = inspect_neuron(snap, 3)
    assert d["role"] == "miner"
    assert d["incentive_percentile"] > 0.8
    assert [b["uid"] for b in d["weighted_by_validators"]] == [0, 1, 2]
    assert d["stake_share_weighting_me"] == 1.0
    d9 = inspect_neuron(snap, "9")
    assert d9["dereg_queue_position"] == 1 and d9["weighted_by_validators"] == []


def test_inspect_validator_by_hotkey(snap):
    d = inspect_neuron(snap, snap.by_uid()[1].hotkey)
    assert d["role"] == "validator" and d["estimated_vtrust"] > 0.8 and not d["past_activity_cutoff"]


def test_inspect_unknown(snap):
    with pytest.raises(KeyError):
        inspect_neuron(snap, 999)
