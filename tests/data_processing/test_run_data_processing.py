"""End-to-end tests of the data-processing stage on synthetic replicates (phase 6)."""

from __future__ import annotations

import json
from pathlib import Path

import helpers
import numpy as np
import pandas as pd
import pytest

from pm_dem_sm.config import ExperimentConfig, ProcessingOptions
from pm_dem_sm.data_processing import run_data_processing as stage

# --- Helpers -----------------------------------------------------------------


def _runs(tmp_path, n=2):
    """Two RMIC and two SIC synthetic replicates: T 4 s, 10 s each."""
    out = {}
    for condition in ("rmic", "sic"):
        out[condition] = [
            str(
                helpers.write_dataset_run(
                    tmp_path / f"{condition}_s{i}",
                    n_small=400,
                    n_large=100,
                    duration_s=10.0,
                    period_s=4.0,
                    seed=i + (10 if condition == "sic" else 0),
                )
            )
            for i in range(n)
        ]
    return out


def _config(tmp_path, runs, **kw):
    """Stage settings scaled to the synthetic runs (window 1-4 s; no snapshots unless given)."""
    kw = {"rmic_snapshot_times_s": [], "sic_snapshot_times_s": []} | kw
    opts = ProcessingOptions(
        rmic_runs=runs["rmic"],
        sic_runs=runs["sic"],
        processed_dir=tmp_path / "processed",
        name_prefix="t",
        window_start_s=1.0,
        period_start_s=1.0,
        period_end_s=9.0,
        sic_reference_span_s=1.0,
        **kw,
    )
    return ExperimentConfig(processing=opts)


def _refuse(run):
    """Make a run fail its validation check."""
    (run / "validation.json").write_text(
        json.dumps(
            {"V2": {"status": "fail"}, "V7": {"status": "pass", "value": {"kinetic_s": 1.0}}}
        )
    )


# --- Tests -------------------------------------------------------------------


def test_stage_writes_training_datasets_and_bands(tmp_path):
    runs = _runs(tmp_path)
    summary = stage.process_datasets(_config(tmp_path, runs))

    assert summary["period"]["mean_s"] == pytest.approx(4.0, rel=0.1)
    assert summary["time_step"]["stride"] == 3  # 0.04 x 4 s = 0.16 s -> 3 x 0.05 s
    for condition in ("rmic", "sic"):
        chosen = json.loads((Path(summary[condition]["chosen_run"]) / "manifest.json").read_text())
        train = tmp_path / "processed" / f"t_train_{condition}_s{chosen['scenario']['seed']}"
        assert summary[condition]["train_dir"] == str(train)
        samples = np.load(train / "samples.npz")
        window = np.load(train / "window.npz")
        n = 500
        assert samples["X"].shape == ((20 - 15) * n, 15, 4)
        assert samples["y"].shape == ((20 - 15) * n, 3)
        assert window["pos"].shape == (20, n, 3) and window["vel"].shape == (20, n, 3)
        assert samples["val_mask"].sum() == 50  # 10 % of each species: 40 + 10
        assert samples["sample_val"].sum() == 5 * 50
        # positions in mill radii, radius feature 0.6 / 1 (0.03 / 0.05 m)
        assert np.abs(samples["X"][..., :3]).max() < 1.0
        assert np.allclose(np.unique(samples["X"][..., 3]), [0.6, 1.0])

        manifest = json.loads((train / "manifest.json").read_text())
        assert manifest["kind"] == "training" and manifest["condition"] == condition
        assert manifest["frames"]["window"][0] == 23 and len(manifest["frames"]["window"]) == 20
        assert manifest["frames"]["seed"] == manifest["frames"]["window"][-15:]
        assert manifest["time_step"]["stride"] == 3
        assert manifest["mill_scale"]["radius_m"] > 0 and manifest["code_commit"]
        assert len(manifest["validation"]["ids"]) == 50

        band_dir = tmp_path / "processed" / f"t_band_{condition}"
        band = pd.read_parquet(band_dir / "band.parquet")
        assert set(band["metric"]) == {"lacey", "radial"}
        assert band["frame"].min() == manifest["frames"]["predicted_first"]
        assert (band["n_runs"][band["metric"] == "lacey"] == 2).all()
        assert not (band_dir / "snapshots.parquet").exists()


def test_snapshot_band_is_written_when_times_are_set(tmp_path):
    runs = _runs(tmp_path)
    stage.process_datasets(_config(tmp_path, runs, sic_snapshot_times_s=[5.0, 8.0]))
    snap = pd.read_parquet(tmp_path / "processed" / "t_band_sic" / "snapshots.parquet")
    assert set(snap["metric"]) == {"speed_large", "speed_small", "granular_temperature", "radial"}
    radial = snap[snap["metric"] == "radial"]
    assert (
        len(radial) == 2 * 12
        and radial["share"].groupby(radial["frame"]).sum().round(6).eq(1).all()
    )
    assert not (tmp_path / "processed" / "t_band_rmic" / "snapshots.parquet").exists()
    manifest = json.loads((tmp_path / "processed" / "t_band_sic" / "manifest.json").read_text())
    assert manifest["snapshots"]["times_s"] == [5.0, 8.0] and manifest["lacey"].startswith(
        "uncapped"
    )
    # smoke mill at its speed: one revolution of predicted frames ending at the snapshot
    assert all(w[2] > 1 for w in manifest["snapshots"]["radial_window_frames"])


def test_refused_chosen_run_stops_and_names_the_next(tmp_path):
    runs = _runs(tmp_path)
    first = stage.process_datasets(_config(tmp_path / "a", runs))
    top = first["rmic"]["ranking"][0]["run"]
    other = first["rmic"]["ranking"][1]["run"]
    _refuse(tmp_path / top.split("/")[-1])

    with pytest.raises(stage.ProcessingStopped, match="next-ranked accepted replicate") as info:
        stage.process_datasets(_config(tmp_path / "b", runs))
    assert info.value.report["next_ranked"] == other
    assert not (tmp_path / "b" / "processed" / "t_band_rmic").exists()

    named = stage.process_datasets(_config(tmp_path / "c", runs, rmic_replacement=other))
    assert named["rmic"]["chosen_run"] == other
    assert named["rmic"]["refused"] == [top]
    band = pd.read_parquet(tmp_path / "c" / "processed" / "t_band_rmic" / "band.parquet")
    assert (band["n_runs"][band["metric"] == "lacey"] == 1).all()


def test_existing_output_is_kept_unless_overwrite(tmp_path):
    runs = _runs(tmp_path)
    stage.process_datasets(_config(tmp_path, runs))
    with pytest.raises(FileExistsError, match="overwrite"):
        stage.process_datasets(_config(tmp_path, runs))
    stage.process_datasets(_config(tmp_path, runs, overwrite=True))


def test_runs_of_different_materials_are_refused(tmp_path):
    runs = _runs(tmp_path)
    path = tmp_path / "sic_s1" / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["scenario"]["materials"]["rock"]["density"] = 2000.0
    path.write_text(json.dumps(manifest))
    with pytest.raises(stage.ProcessingStopped, match="material set"):
        stage.process_datasets(_config(tmp_path, runs))


def test_pooled_dataset_is_an_extra_folder(tmp_path):
    runs = _runs(tmp_path)
    summary = stage.process_datasets(_config(tmp_path, runs, pool_replicates=True))
    for condition in ("rmic", "sic"):
        pooled = Path(summary[condition]["pooled_dir"])
        assert pooled.name == f"t_{'train'}_{condition}_pooled"
        single = np.load(Path(summary[condition]["train_dir"]) / "samples.npz")
        both = np.load(pooled / "samples.npz")
        assert both["X"].shape[0] == 2 * single["X"].shape[0]  # two replicates
        assert both["sample_val"].sum() == 2 * single["sample_val"].sum()
        assert both["sample_particle"].max() == 2 * 500 - 1
        manifest = json.loads((pooled / "manifest.json").read_text())
        assert manifest["kind"] == "training_pooled" and len(manifest["pooled_runs"]) == 2
        assert (
            manifest["frames"]
            == json.loads((Path(summary[condition]["train_dir"]) / "manifest.json").read_text())[
                "frames"
            ]
        )
