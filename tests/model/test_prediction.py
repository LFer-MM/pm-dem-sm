"""Tests for RNNSR prediction on a DEM run: seed, GRU, SR, boundary, outputs (C19-2 ... C19-7)."""

from __future__ import annotations

import json
from pathlib import Path

import helpers
import numpy as np
import pandas as pd
import pytest

from pm_dem_sm.config import (
    ExperimentConfig,
    PredictionOptions,
    StochasticOptions,
    TrainingOptions,
)
from pm_dem_sm.model import prediction, training
from pm_dem_sm.model.boundary import MillAngleMismatch
from pm_dem_sm.model.rnn import RNNModel
from pm_dem_sm.model.rnn import training as rnn_training

# --- Helpers -----------------------------------------------------------------


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    """Processed synthetic datasets and a model trained (stub GRU) on the RMIC one."""
    root = tmp_path_factory.mktemp("rnnsr")
    processed = helpers.processed_datasets(root)
    model_path = root / "models" / "m.keras"
    config = ExperimentConfig(
        model_path=model_path,
        training=TrainingOptions(dataset_dir=Path(processed["rmic"]["train_dir"])),
    )
    original = rnn_training.RNNModel.build
    rnn_training.RNNModel.build = lambda *a, **k: RNNModel(_StubNetwork())
    try:
        training.train_and_save(config)
    finally:
        rnn_training.RNNModel.build = original
    return {"processed": processed, "model_path": model_path, "root": root}


class _StubHistory:
    """Minimal stand-in for a Keras ``History``."""

    def __init__(self, history):
        self.history = history


class _StubNetwork:
    """Keras-network stand-in for training: fixed history, empty file on ``save``."""

    def summary(self):
        pass

    def fit(self, X, y, validation_data=None, epochs=1, batch_size=1, verbose=1, callbacks=None):
        return _StubHistory({"loss": [1.0], "val_loss": [1.1]})

    def save(self, path):
        Path(path).touch()


class _LastFrameNetwork:
    """GRU stand-in: 'predicts' the last input frame's (scaled) position."""

    input_shape = (None, 15, 4)
    output_shape = (None, 3)

    def predict(self, x_in, batch_size=32, verbose=0):
        return x_in[:, -1, :3]


def _predict(trained, out, target=None, **kw):
    """Run a prediction of ``target`` (default: the first SIC run) into ``out``."""
    stochastic = StochasticOptions(**{k: kw.pop(k) for k in ("enabled", "sr_seed") if k in kw})
    config = ExperimentConfig(
        model_path=trained["model_path"],
        prediction=PredictionOptions(
            target_run=target or trained["processed"]["runs"]["sic"][0], pred_out_dir=out, **kw
        ),
        stochastic=stochastic,
    )
    return prediction.predict_frames(config, model=RNNModel(_LastFrameNetwork()))


def _frame(out, k):
    """A predicted frame by its run frame number."""
    return pd.read_parquet(Path(out) / "pred_frames" / f"pred_frame_{k:05d}.parquet")


# --- Tests -------------------------------------------------------------------


def test_prediction_writes_every_step_with_the_run_frame_numbers(trained, tmp_path):
    manifest = _predict(trained, tmp_path / "p")
    first, last, count = manifest["predicted_frames"]
    assert (first, last) == (
        manifest["seed_frames"][-1] + 3,
        197,
    )  # every 3rd frame to the end (199)
    assert count == len(list((tmp_path / "p" / "pred_frames").glob("pred_frame_*.parquet")))
    frame = _frame(tmp_path / "p", first)
    assert list(frame.columns) == ["id", "x", "y", "z", "r", "time"]
    assert len(frame) == 500 and frame["id"].is_monotonic_increasing
    assert frame["time"].iloc[0] == pytest.approx(first * 0.05)
    corrections = pd.read_csv(tmp_path / "p" / "corrections.csv")
    assert len(corrections) == count and set(corrections.columns) >= {"radial", "axial"}
    assert manifest["angle_check"]["max_diff_deg"] < 1e-6
    assert manifest["autoregressive"] and manifest["sr_enabled"] and manifest["sr_seed"] == 0
    saved = json.loads((tmp_path / "p" / "manifest.json").read_text())
    assert saved["target_run"] == trained["processed"]["runs"]["sic"][0]


def test_seed_frames_are_converted_with_eq_1(trained, tmp_path):
    # The stub returns the last seed frame's local-mean position, x - v * dt.
    _predict(trained, tmp_path / "p", enabled=False, predict_until_end=False, max_steps=1)
    manifest = json.loads((tmp_path / "p" / "manifest.json").read_text())
    k_seed, k_first = manifest["seed_frames"][-1], manifest["predicted_frames"][0]
    seed = pd.read_parquet(
        Path(manifest["target_run"]) / "frames" / f"frame_{k_seed:05d}.parquet"
    ).sort_values("id")
    expected = seed[["x", "y", "z"]].to_numpy().copy()
    expected[:, :2] -= seed[["vx", "vy"]].to_numpy() * manifest["dt_rnn_s"]  # Eq. 1 in x, y only
    assert manifest["local_mean_axes"] == [0, 1]
    got = _frame(tmp_path / "p", k_first)[["x", "y", "z"]].to_numpy()
    assert np.allclose(got, expected, atol=1e-5)


def test_sr_noise_is_reproducible_per_seed(trained, tmp_path):
    kw = {"predict_until_end": False, "max_steps": 2}
    a = _predict(trained, tmp_path / "a", sr_seed=0, **kw)
    b = _predict(trained, tmp_path / "b", sr_seed=0, **kw)
    c = _predict(trained, tmp_path / "c", sr_seed=3, **kw)
    k = a["predicted_frames"][1]
    xa, xb, xc = (_frame(tmp_path / d, k)[["x", "y", "z"]].to_numpy() for d in "abc")
    assert np.array_equal(xa, xb)
    assert not np.allclose(xa, xc)
    assert c["sr_seed"] == 3


def test_teacher_forced_reads_the_dem_frames(trained, tmp_path):
    manifest = _predict(
        trained,
        tmp_path / "p",
        enabled=False,
        autoregressive=False,
        predict_until_end=False,
        max_steps=3,
    )
    assert manifest["autoregressive"] is False and manifest["predicted_frames"][2] == 3


def test_target_of_another_mill_is_refused(trained, tmp_path):
    run = Path(trained["processed"]["runs"]["sic"][1])
    path = run / "manifest.json"
    original = path.read_text()
    data = json.loads(original)
    data["scenario"]["mill"]["depth_m"] = 0.3
    path.write_text(json.dumps(data))
    try:
        with pytest.raises(prediction.MillMismatch):
            _predict(trained, tmp_path / "p", target=str(run))
    finally:
        path.write_text(original)


def test_wrong_recorded_angles_stop_the_prediction(trained, tmp_path):
    run = Path(trained["processed"]["runs"]["rmic"][1])
    path = run / "preview_index.csv"
    original = path.read_text()
    index = pd.read_csv(path)
    index["mill_angle_deg"] = (index["mill_angle_deg"] + 10.0) % 360.0
    index.to_csv(path, index=False)
    try:
        with pytest.raises(MillAngleMismatch):
            _predict(trained, tmp_path / "p", target=str(run))
    finally:
        path.write_text(original)


def test_existing_output_and_missing_target_are_refused(trained, tmp_path):
    _predict(trained, tmp_path / "p", enabled=False, predict_until_end=False, max_steps=1)
    with pytest.raises(FileExistsError, match="already holds"):
        _predict(trained, tmp_path / "p", enabled=False, predict_until_end=False, max_steps=1)
    config = ExperimentConfig(model_path=trained["model_path"])
    with pytest.raises(ValueError, match="target_run"):
        prediction.predict_frames(config, model=RNNModel(_LastFrameNetwork()))


def test_defaults_are_the_rnnsr():
    config = ExperimentConfig()
    assert config.prediction.autoregressive is True
    assert config.stochastic.enabled is True
    assert config.stochastic.velocity_cell_depth is None
