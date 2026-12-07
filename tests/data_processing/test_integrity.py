"""Tests for the integrity gate of DEM dataset runs (C17-1, C17-6)."""

from __future__ import annotations

import json

import helpers
import numpy as np
import pandas as pd
import pytest

from pm_dem_sm.data_processing import integrity
from pm_dem_sm.data_processing.integrity import particle_radius_counts_per_file

# --- Helpers -----------------------------------------------------------------


def _check(run, condition="rmic"):
    """Gate a synthetic run with a 1-2 s window and a 1 s reference span."""
    return integrity.check_run(run, condition, 1.0, 2.0, reference_span_s=1.0)


def _edit_frame(run, k, edit):
    """Apply ``edit`` to frame ``k`` of ``run`` and write it back."""
    path = run / "frames" / f"frame_{k:05d}.parquet"
    df = pd.read_parquet(path)
    pd.DataFrame(edit(df)).to_parquet(path, index=False)


def _failed(report):
    """Names of the failed checks."""
    return sorted(k for k, c in report["checks"].items() if not c["ok"])


# --- Tests -------------------------------------------------------------------


def test_clean_run_passes(tmp_path):
    report = _check(helpers.write_dataset_run(tmp_path / "run"))
    assert report["passed"], _failed(report)
    assert report["interval_s"] == pytest.approx(0.05)
    assert report["checks"]["interval"]["value"]["joins"] == []
    assert integrity.require_passed(report) is report


@pytest.mark.parametrize(
    ("edit", "check"),
    [
        (lambda df: df.iloc[:-1], "ids"),
        (lambda df: df.assign(id=np.r_[df["id"].to_numpy()[:-1], 0]), "ids"),
        (lambda df: df.assign(x=np.r_[np.nan, df["x"].to_numpy()[1:]]), "finite"),
        (lambda df: df.assign(x=np.r_[5.0, df["x"].to_numpy()[1:]]), "inside"),
        (lambda df: df.assign(z=np.r_[-0.1, df["z"].to_numpy()[1:]]), "inside"),
        (lambda df: df.assign(r=np.r_[0.04, df["r"].to_numpy()[1:]]), "radii"),
        (lambda df: df.assign(r=np.r_[0.05, df["r"].to_numpy()[1:]]), "counts"),
    ],
)
def test_corrupted_frame_is_refused(tmp_path, edit, check):
    run = helpers.write_dataset_run(tmp_path / "run")
    _edit_frame(run, 30, edit)
    report = _check(run)
    assert check in _failed(report)
    assert report["checks"][check]["value"]["first"] == [30]
    with pytest.raises(integrity.IntegrityError, match=check):
        integrity.require_passed(report)


def test_missing_frame_file_is_refused(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run")
    (run / "frames" / "frame_00010.parquet").unlink()
    assert "frames" in _failed(_check(run))


def test_failed_validation_is_refused(tmp_path):
    validation = {"V2": {"status": "fail"}, "V7": {"status": "pass", "value": {"kinetic_s": 1.0}}}
    report = _check(helpers.write_dataset_run(tmp_path / "run", validation=validation))
    assert _failed(report) == ["validation"]
    assert report["checks"]["validation"]["value"] == ["V2"]


def test_jitter_of_one_dem_step_passes_and_joins_are_located(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run")
    index = pd.read_csv(run / "frames_index.csv")
    index["time"] += 2.5e-5 * (index["frame"] // 2)  # intervals of 2,000 or 2,001 steps
    index.loc[60:, "time"] -= 0.004  # an extension join after frame 59 (2.95 s)
    index.to_csv(run / "frames_index.csv", index=False)
    report = _check(run)
    assert report["passed"], _failed(report)
    joins = report["checks"]["interval"]["value"]["joins"]
    assert [j[0] for j in joins] == [59]


def test_join_inside_the_window_is_refused(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run")
    index = pd.read_csv(run / "frames_index.csv")
    index.loc[30:, "time"] -= 0.004  # join at 1.45 s, inside the 1-2 s window
    index.to_csv(run / "frames_index.csv", index=False)
    assert _failed(_check(run)) == ["interval"]


def test_rmic_window_uses_the_v7_kinetic_energy_time(tmp_path):
    assert _check(helpers.write_dataset_run(tmp_path / "a", v7_kinetic_s=1.0))["passed"]
    late = _check(helpers.write_dataset_run(tmp_path / "b", v7_kinetic_s=1.5))
    assert _failed(late) == ["window_kinetic_energy"]


def test_sic_window_uses_the_kinetic_energy_level_after_it(tmp_path):
    def bump(size):
        return lambda t: 50.0 * (1.0 + size) if 1.0 <= t < 2.0 else 50.0

    ok = _check(
        helpers.write_dataset_run(tmp_path / "a", kinetic=bump(0.08), v7_kinetic_s=3.0), "sic"
    )
    assert ok["passed"], _failed(ok)
    assert ok["checks"]["window_kinetic_energy"]["value"] == pytest.approx(0.08)
    high = _check(helpers.write_dataset_run(tmp_path / "b", kinetic=bump(0.12)), "sic")
    assert _failed(high) == ["window_kinetic_energy"]


def test_power_and_angle_are_recorded_not_judged(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run")
    log = pd.read_csv(run / "mill_log.csv")
    log.loc[(log["time"] >= 1.0) & (log["time"] < 2.0), "angle_all_deg"] += 10.0
    log.to_csv(run / "mill_log.csv", index=False)
    report = _check(run, "sic")
    assert report["passed"]
    assert report["window_signals"]["charge_angle"]["per_second"] == [pytest.approx(10.0)]


def test_runs_with_different_material_sets_are_inconsistent(tmp_path):
    a = helpers.write_dataset_run(tmp_path / "a")
    b = helpers.write_dataset_run(tmp_path / "b")
    assert integrity.check_consistent([a, b])["ok"]
    manifest = json.loads((b / "manifest.json").read_text())
    manifest["scenario"]["materials"]["rock"]["density"] = 2000.0
    (b / "manifest.json").write_text(json.dumps(manifest))
    result = integrity.check_consistent([a, b])
    assert not result["ok"]
    assert len(result["material_set_id"]) == 2


def test_unknown_condition_raises(tmp_path):
    with pytest.raises(ValueError, match="condition"):
        _check(helpers.write_dataset_run(tmp_path / "run"), "other")


def test_particle_radius_counts_per_file(tmp_path):
    d = tmp_path / "d"
    d.mkdir()
    pd.DataFrame({"r": [0.1, 0.1, 0.2]}).to_parquet(d / "a.parquet", index=False)
    df = particle_radius_counts_per_file(str(d), size_column="r")
    assert df.shape[0] == 1
    assert df.to_numpy().sum() > 0
