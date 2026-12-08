"""Tests for RNNSR training on a processed dataset: GRU, SR model and metadata (C19-5, C19-6, C19-7)."""

from __future__ import annotations

import json
from pathlib import Path

import helpers
import numpy as np
import pytest

from pm_dem_sm.config import ExperimentConfig, TrainingOptions
from pm_dem_sm.model import training
from pm_dem_sm.model.rnn import RNNModel
from pm_dem_sm.model.rnn import training as rnn_training
from pm_dem_sm.model.sr import SRModel

# --- Helpers -----------------------------------------------------------------


@pytest.fixture(scope="module")
def processed(tmp_path_factory):
    """The data-processing stage run once on synthetic replicates."""
    return helpers.processed_datasets(tmp_path_factory.mktemp("processed"))


class _StubHistory:
    """Minimal stand-in for a Keras ``History``."""

    def __init__(self, history):
        self.history = history


class _StubNetwork:
    """Keras-network stand-in: records what it was fitted on, empty file on ``save``."""

    def summary(self):
        pass

    def fit(self, X, y, validation_data=None, epochs=1, batch_size=1, verbose=1, callbacks=None):
        self.n_train, self.n_val = len(X), len(validation_data[0])
        return _StubHistory({"loss": [1.0, 0.5], "val_loss": [1.1, 0.6]})

    def save(self, path):
        Path(path).touch()


def _config(tmp_path, dataset_dir, **training_kw):
    """A training config on ``dataset_dir`` writing models under ``tmp_path``."""
    return ExperimentConfig(
        model_path=tmp_path / "models" / "m.keras",
        training=TrainingOptions(dataset_dir=dataset_dir, **training_kw),
    )


# --- Tests -------------------------------------------------------------------


def test_training_writes_model_history_sr_and_metadata(tmp_path, processed, monkeypatch):
    stub = _StubNetwork()
    monkeypatch.setattr(rnn_training.RNNModel, "build", lambda *a, **k: RNNModel(stub))
    dataset = Path(processed["rmic"]["train_dir"])

    model, history = training.train_and_save(_config(tmp_path, dataset))

    assert model.network is stub
    assert (stub.n_train, stub.n_val) == (5 * 450, 5 * 50)  # split by particle, 10 %
    for name in ("m.keras", "m.history.json", "m.sr.npz", "m.meta.json"):
        assert (tmp_path / "models" / name).is_file()
    meta = training.load_meta(tmp_path / "models" / "m.keras")
    assert meta["kind"] == "rnnsr_model" and meta["dataset_dir"] == str(dataset)
    assert meta["training"]["train_seed"] == 0 and meta["training"]["final_val_loss"] == 0.6
    assert meta["time_step"]["stride"] == 3 and len(meta["frames"]["seed"]) == 15
    assert meta["dataset"]["dem_seed"] in (0, 1)


def test_sr_grid_is_anchored_to_the_mill_with_one_full_depth_cell(tmp_path, processed, monkeypatch):
    monkeypatch.setattr(rnn_training.RNNModel, "build", lambda *a, **k: RNNModel(_StubNetwork()))
    training.train_and_save(_config(tmp_path, Path(processed["rmic"]["train_dir"])))
    sr = SRModel.load(tmp_path / "models" / "m.sr.npz")
    meta = training.load_meta(tmp_path / "models" / "m.keras")
    radius = meta["mill_scale"]["radius_m"]
    assert np.allclose(sr.cell_size, [4 * 0.1397, 4 * 0.1397, meta["mill_scale"]["depth_m"]])
    assert np.allclose(sr.origin, [-radius, -radius, 0.0])
    assert {key[2] for key in sr.sigma_by_cell} == {0}  # one cell through the depth
    assert meta["sr"]["cells"] == len(sr.sigma_by_cell) > 0


def test_training_needs_a_processed_dataset(tmp_path):
    with pytest.raises(ValueError, match="dataset_dir"):
        training.train_and_save(_config(tmp_path, None))
    with pytest.raises(FileNotFoundError, match="meta.json"):
        training.load_meta(tmp_path / "nothing.keras")


def test_training_is_deterministic_for_a_train_seed(tmp_path, processed):
    pytest.importorskip("tensorflow")
    dataset = Path(processed["rmic"]["train_dir"])
    weights = []
    for name in ("a", "b"):
        config = _config(tmp_path / name, dataset, epochs=1, early_stopping=False)
        model, _ = training.train_and_save(config)
        weights.append([w.copy() for w in model.network.get_weights()])
    assert all(np.array_equal(a, b) for a, b in zip(*weights))
    history = json.loads((tmp_path / "a" / "models" / "m.history.json").read_text())
    assert set(history) >= {"loss", "val_loss"}
