import math

import pytest

from subnet_doctor import metrics as M


def test_gini_bounds():
    assert M.gini([1, 1, 1, 1]) == pytest.approx(0.0)
    assert M.gini([0, 0, 0, 10]) == pytest.approx(0.75)
    assert M.gini([]) == 0.0 and M.gini([0, 0]) == 0.0


def test_hhi_and_effective_count():
    assert M.hhi([1, 1, 1, 1]) == pytest.approx(0.25)
    assert M.effective_count({1: 0.5, 2: 0.5}) == pytest.approx(2.0)
    assert M.effective_count({}) == 0.0


def test_nakamoto():
    assert M.nakamoto([60, 20, 20]) == 1
    assert M.nakamoto([30, 30, 20, 20]) == 2
    assert M.nakamoto([]) == 0


def test_cosine():
    assert M.cosine({1: 1.0}, {1: 2.0}) == pytest.approx(1.0)
    assert M.cosine({1: 1.0}, {2: 1.0}) == 0.0
    assert M.cosine({}, {1: 1}) == 0.0
    assert M.cosine({1: 1, 2: 1}, {1: 1}) == pytest.approx(1 / math.sqrt(2))


def test_normalize():
    assert M.normalize({1: 2, 2: 2, 3: 0}) == {1: 0.5, 2: 0.5}
    assert M.normalize({1: 0}) == {}


def test_weighted_quantile_is_stake_weighted_median():
    # 70% of stake says 0.1, 30% says 0.9 -> consensus 0.1
    assert M.weighted_quantile([0.1, 0.9], [70, 30], 0.5) == 0.1
    assert M.weighted_quantile([0.1, 0.9], [30, 70], 0.5) == 0.9
    assert M.weighted_quantile([], [], 0.5) == 0.0


def test_consensus_clips_outlier_validator():
    w = {0: {1: 0.5, 2: 0.5}, 1: {1: 0.5, 2: 0.5}, 2: {1: 0.0, 2: 0.0, 3: 1.0}}
    stake = {0: 40, 1: 40, 2: 20}
    cons = M.yuma_lite_consensus(w, stake)
    assert cons == {1: 0.5, 2: 0.5}
    assert M.clipped_alignment(w[0], cons) == pytest.approx(1.0)
    assert M.clipped_alignment({3: 1.0}, cons) == 0.0  # the outlier keeps nothing


def test_percentile_rank():
    assert M.percentile_rank(5, [1, 2, 3, 10]) == 0.75
    assert M.percentile_rank(1, []) == 0.0
