"""The network matches Kishida et al. (2025), Table 1 (C19-1; needs TensorFlow)."""

from __future__ import annotations

import pytest

pytest.importorskip("tensorflow")

from pm_dem_sm.model.rnn import RNNModel  # noqa: E402


def test_parameter_counts_match_table_1():
    network = RNNModel.build(frames_in=15).network
    counts = [layer.count_params() for layer in network.layers]
    assert counts == [1560, 315, 48]
    assert network.input_shape == (None, 15, 4)
    assert network.output_shape == (None, 3)
