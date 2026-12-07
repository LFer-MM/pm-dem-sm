"""Tests for replicate metrics, the choice of run and the reference bands (C17-8, C17-11)."""

from __future__ import annotations

import helpers
import numpy as np
import pandas as pd
import pytest

from pm_dem_sm.data_processing import bands
from pm_dem_sm.data_processing.scaling import MillScale

# --- Helpers -----------------------------------------------------------------


def _curve(lacey, radial):
    """A replicate_curves-like table on two frames, three radial bins."""
    data = {"frame": [10, 13], "time": [1.0, 1.15], "lacey": lacey}
    data.update({f"radial_{b}": radial[b] for b in range(3)})
    return pd.DataFrame(data)


# --- Tests -------------------------------------------------------------------


def test_frame_plan_matches_the_sag_a_window():
    times = np.arange(400) * 0.050009
    plan = bands.frame_plan(times, 6.0, stride=3, train_frames=20, frames_in=15)
    assert plan["window"][0] == 123 and plan["window"][-1] == 180
    assert len(plan["window"]) == 20
    assert plan["seed"] == list(range(138, 181, 3))
    assert plan["predicted"][0] == 183 and plan["predicted"][-1] == 399
    assert len(plan["predicted"]) == 73


def test_frame_plan_rejects_a_window_past_the_end():
    with pytest.raises(ValueError, match="past the end"):
        bands.frame_plan(np.arange(50) * 0.05, 1.0, 3, 20, 15)


def test_ranking_picks_the_replicate_closest_to_the_mean():
    radial = [[0.2, 0.2], [0.3, 0.3], [0.4, 0.4]]
    curves = {
        "s1": _curve([0.90, 0.90], radial),
        "s2": _curve([0.95, 0.95], radial),  # the mean of the four is 0.95
        "s3": _curve([1.00, 1.00], radial),
        "s4": _curve([0.95, 0.95], radial),
    }
    ranks = bands.rank_replicates(curves).set_index("run")["rank"]
    assert ranks["s2"] == 1  # tie with s4, the first given wins
    assert ranks["s4"] == 2
    assert set(ranks[["s1", "s3"]]) == {3, 4}


def test_band_is_the_mean_and_envelope():
    curves = {
        "a": _curve([0.8, 0.9], [[0.1, 0.2], [0.3, np.nan], [0.5, 0.5]]),
        "b": _curve([1.0, 0.9], [[0.3, 0.2], [0.3, np.nan], [0.7, 0.5]]),
    }
    out = bands.band(curves)
    lacey = out[out["metric"] == "lacey"].set_index("frame")
    assert lacey.loc[10, ["mean", "min", "max"]].tolist() == pytest.approx([0.9, 0.8, 1.0])
    radial = out[out["metric"] == "radial"].set_index(["frame", "bin"])
    assert radial.loc[(10, 0), "mean"] == pytest.approx(0.2)
    assert radial.loc[(13, 1), "n_runs"] == 0
    assert np.isnan(radial.loc[(13, 1), "mean"])


def test_replicate_curves_and_snapshots_on_a_synthetic_run(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run", n_small=400, n_large=100)
    scale = MillScale.from_run(run)
    curves = bands.replicate_curves(run, [0, 3, 6], scale.radius_m, scale.r_large_m)
    assert list(curves["frame"]) == [0, 3, 6]
    assert curves.filter(like="radial_").shape[1] == 12
    assert curves["lacey"].between(0, 1.1).all()  # uncapped (C18-1)

    snap = bands.snapshot_metrics(run, 3, 6, scale.radius_m, scale.r_large_m)
    assert snap["dt_s"] == pytest.approx(0.15)
    # orbits of radius 0.2-0.8 m at 2 s: chord speed close to 2 pi rho / 2
    assert 0.5 < snap["speed_small"][3] < 2.6
    assert len(snap["granular_temperature"]) == len(bands.SNAPSHOT_QUANTILES)


def test_snapshot_band_and_pairs(tmp_path):
    runs = {
        f"s{i}": helpers.write_dataset_run(tmp_path / f"s{i}", n_small=400, n_large=100, seed=i)
        for i in range(2)
    }
    times = np.arange(80) * 0.05
    pairs = bands.snapshot_pairs([2.0, 3.9], times, list(range(30, 80, 3)), 3)
    assert pairs == [(36, 39), (75, 78)]
    scale = MillScale.from_run(runs["s0"])
    out = bands.snapshot_band(runs, pairs, scale.radius_m, scale.r_large_m)
    assert set(out["metric"]) == {"speed_large", "speed_small", "granular_temperature"}
    assert len(out) == 2 * 3 * len(bands.SNAPSHOT_QUANTILES)
    assert (out["min"] <= out["mean"] + 1e-12).all() and (out["mean"] <= out["max"] + 1e-12).all()
    assert bands.snapshot_band(runs, [], scale.radius_m, scale.r_large_m).empty

    radial_frames = [
        bands.revolution_frames(times[k1], times, range(30, 80, 3), 1.0) for _, k1 in pairs
    ]
    assert radial_frames[0] == [30, 33, 36, 39]  # (0.95, 1.95] s, predicted frames only
    out = bands.snapshot_band(runs, pairs, scale.radius_m, scale.r_large_m, radial_frames)
    radial = out[out["metric"] == "radial"]
    assert len(radial) == 2 * 12
    assert radial.groupby("frame")["share"].sum().round(9).eq(1.0).all()
    assert radial["quantile"].isna().all() and (radial["bin"] >= 0).all()


def test_revolution_frames_end_at_the_snapshot():
    times = np.arange(100) * 0.05
    predicted = list(range(30, 100, 3))
    frames = bands.revolution_frames(times[60], times, predicted, 1.0)
    assert frames == [42, 45, 48, 51, 54, 57, 60]  # (2.0, 3.0] s
    early = bands.revolution_frames(times[33], times, predicted, 1.0)
    assert early == [30, 33]  # truncated at the first predicted frame


def test_float32_radii_are_matched_as_in_the_dem_frames():
    rng = np.random.default_rng(0)
    n = 4000
    df = pd.DataFrame(
        {
            "x": rng.uniform(-2, 2, n),
            "y": rng.uniform(-2, 2, n),
            "z": rng.uniform(0.0, 0.6, n),
            "r": rng.choice(np.array([0.034925, 0.06985], np.float32), n),
        }
    )
    lacey, radial = bands.frame_metrics(df, 5.3564, 0.06985)
    assert 0.95 < lacey < 1.05  # well mixed; uncapped (C18-1) may exceed 1
    assert np.nanmax(radial) > 0.0
    with pytest.raises(ValueError, match="scenario"):
        bands.frame_metrics(df, 5.3564, 0.05)
