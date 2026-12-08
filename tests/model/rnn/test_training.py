"""Tests for GRU training on processed samples: split, model and history persistence (no TensorFlow)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from pm_dem_sm.config import ExperimentConfig
from pm_dem_sm.model.rnn import RNNModel, training

# --- Helpers -----------------------------------------------------------------


class _StubHistory:
    """Minimal stand-in for a Keras ``History``."""

    def __init__(self, history):
        self.history = history


class _StubNetwork:
    """Keras-network stand-in: records the fit inputs, empty file on ``save``."""

    def summary(self):
        pass

    def fit(self, X, y, validation_data=None, epochs=1, batch_size=1, verbose=1, callbacks=None):
        self.train_y, self.val_y = y, validation_data[1]
        self.epochs, self.batch_size = epochs, batch_size
        return _StubHistory({"loss": [1.0, 0.5], "val_loss": [1.1, 0.6]})

    def save(self, path):
        Path(path).touch()


# --- Tests -------------------------------------------------------------------


def test_validation_samples_are_the_flagged_ones(tmp_path, monkeypatch):
    stub = _StubNetwork()
    monkeypatch.setattr(training.RNNModel, "build", lambda *a, **k: RNNModel(stub))
    y = np.arange(10 * 3, dtype=np.float32).reshape(10, 3)
    val = np.array([False, True] * 5)
    samples = {"X": np.zeros((10, 15, 4)), "y": y, "sample_val": val}
    config = ExperimentConfig(model_path=tmp_path / "models" / "m.keras")

    model, history = training.train_and_save_rnn(samples, config)

    assert model.network is stub
    assert np.array_equal(stub.val_y, y[val]) and np.array_equal(stub.train_y, y[~val])
    # early stopping on: at most Kishida's ~540,000 updates (5 training samples -> 1 per epoch)
    assert (stub.epochs, stub.batch_size) == (540_000, 500)
    assert (tmp_path / "models" / "m.keras").is_file()
    saved = json.loads((tmp_path / "models" / "m.history.json").read_text())
    assert saved == {"loss": [1.0, 0.5], "val_loss": [1.1, 0.6]}
    assert history.history == saved


def test_max_epochs_follows_the_update_cap():
    # SAG_A: 93,180 training samples, batch 500 -> 187 updates per epoch
    assert training.max_epochs(93_180, 500, 540_000) == 2887
    assert training.max_epochs(10, 500, 0) == 1


def test_without_early_stopping_table_1_epochs_are_used(tmp_path, monkeypatch):
    stub = _StubNetwork()
    monkeypatch.setattr(training.RNNModel, "build", lambda *a, **k: RNNModel(stub))
    samples = {"X": np.zeros((2, 15, 4)), "y": np.zeros((2, 3)), "sample_val": np.array([False, True])}
    config = ExperimentConfig(model_path=tmp_path / "m.keras").with_overrides(early_stopping=False)
    training.train_and_save_rnn(samples, config)
    assert stub.epochs == 20


def test_non_keras_suffix_is_saved_as_keras(tmp_path, monkeypatch):
    monkeypatch.setattr(training.RNNModel, "build", lambda *a, **k: RNNModel(_StubNetwork()))
    samples = {"X": np.zeros((2, 15, 4)), "y": np.zeros((2, 3)), "sample_val": np.array([False, True])}
    training.train_and_save_rnn(samples, ExperimentConfig(model_path=tmp_path / "m.h5"))
    assert (tmp_path / "m.keras").is_file()
    assert (tmp_path / "m.history.json").is_file()
