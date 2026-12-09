"""Tests for the four cases: configurations and the train / predict / evaluate runner (C18-4)."""

from __future__ import annotations

import json
from pathlib import Path

import helpers
import pytest

from pm_dem_sm.config import ExperimentConfig
from pm_dem_sm.model import cases
from pm_dem_sm.model.rnn import RNNModel
from pm_dem_sm.model.rnn import training as rnn_training

# --- Helpers -----------------------------------------------------------------


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    """A data root with processed synthetic datasets and bands (snapshots at 6 and 9 s)."""
    root = tmp_path_factory.mktemp("cases")
    helpers.processed_datasets(root, snapshot_times_s=(6.0, 9.0))
    return root


class _StubHistory:
    """Minimal stand-in for a Keras ``History``."""

    def __init__(self, history):
        self.history = history


class _StubNetwork:
    """Keras-network stand-in: trains instantly, predicts the last input frame."""

    input_shape = (None, 15, 4)
    output_shape = (None, 3)

    def summary(self):
        pass

    def fit(self, X, y, validation_data=None, epochs=1, batch_size=1, verbose=1, callbacks=None):
        return _StubHistory({"loss": [1.0], "val_loss": [1.1]})

    def save(self, path):
        Path(path).touch()

    def predict(self, x_in, batch_size=32, verbose=0):
        return x_in[:, -1, :3]


# --- Tests -------------------------------------------------------------------


def test_configs_cover_four_cases_and_five_seeds_with_relative_paths(root):
    configs = cases.case_configs(root=root, processed_dir="processed", prefix="t")
    names = sorted(configs)
    assert names[:2] == ["case1_sr0", "case1_sr1"] and len(names) == 2 + 4 * 5
    c2 = configs["case2_sr3"]
    assert c2.stochastic.sr_seed == 3 and c2.prediction.autoregressive and c2.stochastic.enabled
    assert c2.model_path == configs["train_rmic"].model_path
    assert str(c2.prediction.target_run).startswith("sic_s")  # relative to the root
    assert not Path(c2.training.dataset_dir).is_absolute()
    assert configs["case3_sr0"].training.dataset_dir == configs["train_sic"].training.dataset_dir


def test_written_configs_load_back(root, tmp_path):
    configs = cases.case_configs(root=root, processed_dir="processed", prefix="t")
    paths = cases.write_case_configs(configs, tmp_path / "surrogate")
    assert len(paths) == 22
    loaded = ExperimentConfig.from_json(tmp_path / "surrogate" / "case4_sr2.json")
    assert loaded.stochastic.sr_seed == 2 and loaded.prediction.pred_out_dir.name == "case4_sr2"
    assert loaded == configs["case4_sr2"]


def test_written_configs_hold_no_absolute_paths(root, tmp_path):
    configs = cases.case_configs(root=root, processed_dir="processed", prefix="t")
    cases.write_case_configs(configs, tmp_path / "surrogate")

    def strings(value):
        if isinstance(value, dict):
            for v in value.values():
                yield from strings(v)
        elif isinstance(value, list):
            for v in value:
                yield from strings(v)
        elif isinstance(value, str):
            yield value

    for path in (tmp_path / "surrogate").glob("*.json"):
        absolute = [s for s in strings(json.loads(path.read_text())) if s.startswith("/")]
        assert not absolute, f"{path.name}: {absolute}"


def test_runner_trains_predicts_and_evaluates(root, tmp_path, monkeypatch):
    monkeypatch.setattr(rnn_training.RNNModel, "build", lambda *a, **k: RNNModel(_StubNetwork()))
    monkeypatch.setattr(
        "pm_dem_sm.model.prediction.load_rnn", lambda path: RNNModel(_StubNetwork())
    )
    configs = cases.case_configs(root=root, processed_dir="processed", prefix="t")
    summary = tmp_path / "summary.json"
    rows = cases.run_cases(
        configs, names=["case1_sr0", "case2_sr0"], root=root, summary_path=summary
    )
    assert [r["name"] for r in rows] == ["case1_sr0", "case2_sr0"]
    assert all(r["judged"] for r in rows) and {r["sr_seed"] for r in rows} == {0}
    assert set(rows[0]) >= {"passed", "pass_lacey", "pass_radial", "speed_prediction_only"}
    assert len(list((root / "models").glob("rnnsr_rmic_s*.meta.json"))) == 1
    assert (root / "data" / "interim" / "predictions" / "case2_sr0" / "evaluation.json").is_file()
    assert json.loads(summary.read_text())["rows"] == rows
