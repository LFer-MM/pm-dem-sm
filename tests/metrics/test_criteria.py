"""Tests for the acceptance criteria applied to a prediction (C18-3, C18-6, C18-7)."""

from __future__ import annotations

import json
from pathlib import Path

import helpers
import numpy as np
import pandas as pd
import pytest

from pm_dem_sm.metrics import criteria

# --- Helpers -----------------------------------------------------------------


@pytest.fixture(scope="module")
def processed(tmp_path_factory):
    """Processed synthetic datasets with snapshots at 6 and 9 s."""
    return helpers.processed_datasets(
        tmp_path_factory.mktemp("criteria"), snapshot_times_s=(6.0, 9.0)
    )


def _fake_prediction(processed, out, condition="sic", shift=0.0):
    """A 'prediction' that copies a DEM replicate's frames (optionally shifted in x)."""
    band_dir = Path(processed[condition]["band_dir"])
    bm = json.loads((band_dir / "manifest.json").read_text())
    target = Path(bm["runs"][0])
    frames_dir = out / "pred_frames"
    frames_dir.mkdir(parents=True)
    times = pd.read_csv(target / "frames_index.csv")["time"].to_numpy()
    predicted = bm["predicted_frames"]
    for k in predicted:
        df = pd.read_parquet(
            target / "frames" / f"frame_{k:05d}.parquet", columns=["id", "x", "y", "z", "r"]
        )
        df["x"] = df["x"] + shift
        df["time"] = times[k]
        df.to_parquet(frames_dir / f"pred_frame_{k:05d}.parquet", index=False)
    stride = bm["time_step"]["stride"]
    manifest = {
        "target_run": str(target),
        "model": {"condition": "rmic"},
        "model_path": str(out / "missing.keras"),
        "sr_seed": 0,
        "corrections": {"radial_total": 0, "axial_total": 0},
        "predicted_frames": [predicted[0], predicted[-1], len(predicted)],
        "seed_frames": list(range(predicted[0] - 15 * stride, predicted[0], stride)),
        "predict_seconds": 2.0,
        "host_threads": 8,
    }
    (out / "manifest.json").write_text(json.dumps(manifest))
    return out, band_dir


# --- Tests -------------------------------------------------------------------


def test_a_dem_replicate_passes_every_criterion(processed, tmp_path):
    pred_dir, band_dir = _fake_prediction(processed, tmp_path / "p")
    result = criteria.evaluate_prediction(pred_dir, band_dir, processing_seconds=30.0)
    assert result["verdict"] == {
        "lacey": True,
        "radial": True,
        "speed": True,
        "granular_temperature": True,
        "passed": True,
    }
    assert result["lacey"]["share_inside"] == 1.0
    assert len(result["snapshots"]["per_snapshot"]) == 2
    snap = result["snapshots"]["per_snapshot"][0]
    assert snap["mean_speed_large"]["relative_error"] < 0.2
    assert (pred_dir / "evaluation.json").is_file() and (
        pred_dir / "evaluation_lacey.parquet"
    ).is_file()
    assert set(result["charge_shape"]) == {"frames", "prediction", "dem"}


def test_a_shifted_prediction_fails(processed, tmp_path):
    pred_dir, band_dir = _fake_prediction(processed, tmp_path / "p", shift=0.4)
    result = criteria.evaluate_prediction(pred_dir, band_dir)
    assert result["verdict"]["passed"] is False
    assert result["verdict"]["radial"] is False


def test_computing_speed_follows_kishida(processed, tmp_path):
    pred_dir, band_dir = _fake_prediction(processed, tmp_path / "p")
    result = criteria.evaluate_prediction(pred_dir, band_dir, processing_seconds=30.0)
    speed = result["computing_speed"]
    # synthetic DEM: 100 s of wall time per simulated second, 10 s recorded
    assert speed["dem_seconds_per_simulated_second"] == pytest.approx(100.0)
    assert speed["dem_estimated"] is False and speed["dem_threads"] == 4
    assert speed["speed_prediction_only"] == pytest.approx(speed["dem_predicted_span_s"] / 2.0)
    window_end = speed["dem_full_run_s"] / 100.0 - (speed["dem_predicted_span_s"] / 100.0)
    assert speed["surrogate_all_steps_s"] == pytest.approx(100.0 * window_end + 30.0 + 2.0)


def test_target_outside_the_band_is_refused(processed, tmp_path):
    pred_dir, _ = _fake_prediction(processed, tmp_path / "p")
    with pytest.raises(ValueError, match="not one of the runs"):
        criteria.evaluate_prediction(pred_dir, Path(processed["rmic"]["band_dir"]))


def test_inside_widens_the_band_by_eps():
    assert criteria.inside([0.89, 0.95, 1.12], [0.9, 0.9, 0.9], [1.0, 1.0, 1.0], 0.1).tolist() == [
        True,
        True,
        False,
    ]
    assert not criteria.inside([0.5], [np.nan], [np.nan], 0.1)[0]


def test_processing_records_its_wall_time(processed):
    for condition in ("rmic", "sic"):
        assert processed[condition]["processing_seconds"] > 0
        manifest = json.loads(
            (Path(processed[condition]["train_dir"]) / "manifest.json").read_text()
        )
        assert manifest["processing_seconds"] == pytest.approx(
            processed[condition]["processing_seconds"]
        )
