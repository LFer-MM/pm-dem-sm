"""Acceptance criteria: one prediction against its reference band (C18-3, C18-6, C18-7).

Applies docs/scientific_rationale/18_acceptance_criteria.md to a prediction
written by :func:`pm_dem_sm.model.prediction.predict_frames` and the band
of the target run's initial condition written by the data-processing stage:

- every comparison is "inside the band widened by eps":
  ``[band min - eps, band max + eps]`` (E3);
- **Lacey** (uncapped) at every predicted frame of the band, eps = 2 % of
  the band mean, passing at >= 90 % of the frames;
- **radial profile** pooled over the revolution ending at each snapshot,
  eps = 0.05, every bin holding >= 1 % of the particles;
- **speed** quantiles of balls and rocks at each snapshot, eps = 5 % of the
  band mean;
- **granular temperature** quantiles at each snapshot, eps = 10 %;
- a case passes when all four pass (E4). Every value is reported; the
  thresholds only make the pass / fail line.

Reported only: the time-averaged relative error of Lacey and the relative
error of the mean speed (against the reference's 1.8 % / 2-7 %), the bulk
toe / shoulder of prediction and DEM over the last snapshot's revolution,
and the computing speed (E7).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..data_processing import bands, integrity
from ..data_processing.scaling import MillScale
from ..provenance import provenance, write_json
from ..simulation import checks
from ..simulation.postprocess import BULK_THRESHOLD_REL

# --- Constants ---------------------------------------------------------------

#: Lacey: eps relative to the band mean, and the share of frames that must pass.
LACEY_EPS_REL = 0.02
LACEY_MIN_SHARE = 0.90
#: Radial large-particle fraction: absolute eps, and bins judged (share of particles).
RADIAL_EPS = 0.05
RADIAL_MIN_SHARE = 0.01
#: Speed and granular-temperature quantiles: eps relative to the band mean.
SPEED_EPS_REL = 0.05
GRANULAR_EPS_REL = 0.10


# --- Public functions --------------------------------------------------------


def inside(value, lo, hi, eps) -> np.ndarray:
    """``lo - eps <= value <= hi + eps``, elementwise (NaN bounds never pass)."""
    value, lo, hi, eps = (np.asarray(a, dtype=float) for a in (value, lo, hi, eps))
    return (value >= lo - eps) & (value <= hi + eps)


def evaluate_prediction(pred_dir, band_dir, processing_seconds: float | None = None) -> dict:
    """Judge one prediction against the band of its target's initial condition.

    Args:
        pred_dir: Prediction output directory (``manifest.json``, ``pred_frames/``).
        band_dir: Band directory of the target run's condition.
        processing_seconds: Wall time of the data processing for this model's
            dataset (for the all-steps computing speed); ``None`` if unknown.

    Returns:
        dict: ``verdict`` (``passed`` and one entry per metric), the reported
        values, and the computing speed; also written as
        ``<pred_dir>/evaluation.json`` with the per-frame Lacey comparison in
        ``evaluation_lacey.parquet``.

    Raises:
        ValueError: If the target run is not one of the band's runs.
    """
    pred_dir, band_dir = Path(pred_dir), Path(band_dir)
    pm = json.loads((pred_dir / "manifest.json").read_text(encoding="utf-8"))
    bm = json.loads((band_dir / "manifest.json").read_text(encoding="utf-8"))
    target = Path(pm["target_run"])
    if str(target) not in bm["runs"]:
        raise ValueError(f"{target} is not one of the runs of the band {band_dir}")
    scale = MillScale.from_dict(bm["mill_scale"])
    times = integrity.frame_times(target)
    R, r_large = scale.radius_m, scale.r_large_m

    lacey = _lacey(pred_dir, band_dir, times, R, r_large)
    snapshots = _snapshots(pred_dir, band_dir, bm, times, R, r_large)
    verdict = {
        "lacey": lacey.pop("passed"),
        "radial": snapshots.pop("radial_passed"),
        "speed": snapshots.pop("speed_passed"),
        "granular_temperature": snapshots.pop("granular_passed"),
    }
    verdict["passed"] = all(verdict.values())

    result = {
        "kind": "evaluation",
        **provenance(),
        "prediction": str(pred_dir),
        "band": str(band_dir),
        "target_run": str(target),
        "condition": bm["condition"],
        "model_condition": pm["model"]["condition"],
        "sr_seed": pm["sr_seed"],
        "verdict": verdict,
        "thresholds": {
            "lacey_eps_rel": LACEY_EPS_REL,
            "lacey_min_share": LACEY_MIN_SHARE,
            "radial_eps": RADIAL_EPS,
            "radial_min_share": RADIAL_MIN_SHARE,
            "speed_eps_rel": SPEED_EPS_REL,
            "granular_eps_rel": GRANULAR_EPS_REL,
        },
        "lacey": lacey,
        "snapshots": snapshots,
        "charge_shape": _charge_shape(pred_dir, target, bm, times),
        "corrections": pm["corrections"],
        "computing_speed": computing_speed(pm, target, processing_seconds),
    }
    write_json(pred_dir / "evaluation.json", result)
    return result


def computing_speed(pred_manifest: dict, target_run, processing_seconds=None) -> dict:
    """Kishida's dimensionless computing speed for one prediction (E7).

    The DEM rate is the target run's record wall time over the simulated time
    it covers (the scenario's record duration: for the SIC runs extended from
    35 s to 85 s the extension was not timed, so the 85 s is **estimated** at
    the rate of the first 35 s, same machine and threads).

    Args:
        pred_manifest: The prediction's ``manifest.json``.
        target_run: The predicted DEM run.
        processing_seconds: Data-processing wall time, or ``None``.

    Returns:
        dict: DEM and surrogate wall times, the two speeds and how they were
        obtained.
    """
    target_run = Path(target_run)
    manifest = json.loads((target_run / "manifest.json").read_text(encoding="utf-8"))
    scenario = integrity.load_scenario(target_run)
    times = integrity.frame_times(target_run)
    covered = float(scenario.record.duration_s)
    rate = float(manifest["stages"]["record"]["wall_s"]) / covered
    t_end = float(times[-1])
    first_pred = int(pred_manifest["predicted_frames"][0])
    t_window_end = float(times[pred_manifest["seed_frames"][-1]])
    dem_predicted = rate * (t_end - t_window_end)
    dem_full = rate * t_end
    model_meta = _model_meta(pred_manifest["model_path"])
    train_s = float(model_meta.get("train_seconds", 0.0))
    predict_s = float(pred_manifest["predict_seconds"])
    all_steps = rate * t_window_end + (processing_seconds or 0.0) + train_s + predict_s
    return {
        "dem_seconds_per_simulated_second": rate,
        "dem_rate_from_s": covered,
        "dem_estimated": t_end > covered + 1.0,
        "dem_threads": manifest.get("threads"),
        "dem_predicted_span_s": dem_predicted,
        "dem_full_run_s": dem_full,
        "first_predicted_time_s": float(times[first_pred]),
        "surrogate_predict_s": predict_s,
        "surrogate_train_s": train_s,
        "processing_s": processing_seconds,
        "surrogate_all_steps_s": all_steps,
        "speed_prediction_only": dem_predicted / predict_s if predict_s > 0 else None,
        "speed_all_steps": dem_full / all_steps if all_steps > 0 else None,
        "surrogate_threads": pred_manifest.get("host_threads"),
    }


# --- Private helper functions ------------------------------------------------


def _lacey(pred_dir, band_dir, times, R, r_large) -> dict:
    """Lacey at every band frame, against the widened band (E3, E4)."""
    band = pd.read_parquet(band_dir / "band.parquet")
    lb = band[band["metric"] == "lacey"].set_index("frame").sort_index()
    pred = bands.replicate_curves(
        pred_dir, list(lb.index), R, r_large, frame_file=bands.PRED_FRAME_FILE, times=times
    ).set_index("frame")
    eps = LACEY_EPS_REL * lb["mean"].to_numpy()
    ok = inside(pred["lacey"], lb["min"], lb["max"], eps)
    rel = np.abs(pred["lacey"].to_numpy() - lb["mean"].to_numpy()) / lb["mean"].to_numpy()
    table = pd.DataFrame(
        {
            "frame": lb.index,
            "time": pred["time"].to_numpy(),
            "pred": pred["lacey"].to_numpy(),
            "band_mean": lb["mean"].to_numpy(),
            "band_min": lb["min"].to_numpy(),
            "band_max": lb["max"].to_numpy(),
            "inside": ok,
        }
    )
    table.to_parquet(Path(pred_dir) / "evaluation_lacey.parquet", index=False)
    share = float(np.mean(ok))
    return {
        "passed": share >= LACEY_MIN_SHARE,
        "share_inside": share,
        "frames": int(len(ok)),
        "mean_relative_error": float(np.mean(rel)),
        "pred_first_last": [float(pred["lacey"].iloc[0]), float(pred["lacey"].iloc[-1])],
        "band_mean_first_last": [float(lb["mean"].iloc[0]), float(lb["mean"].iloc[-1])],
    }


def _snapshots(pred_dir, band_dir, bm, times, R, r_large) -> dict:
    """Radial, speed and granular temperature at every snapshot (E3, E4)."""
    snap = pd.read_parquet(band_dir / "snapshots.parquet")
    stride = int(bm["time_step"]["stride"])
    rows, radial_ok, speed_ok, granular_ok = [], [], [], []
    for (frame_t, frame_t1), window in zip(
        bm["snapshots"]["pairs"], bm["snapshots"]["radial_window_frames"]
    ):
        s = snap[snap["frame"] == frame_t1]
        pm = bands.snapshot_metrics(
            pred_dir, frame_t, frame_t1, R, r_large, bands.PRED_FRAME_FILE, times
        )
        entry = {"frame": int(frame_t1), "time": float(times[frame_t1])}
        for metric, eps_rel, sink in (
            ("speed_large", SPEED_EPS_REL, speed_ok),
            ("speed_small", SPEED_EPS_REL, speed_ok),
            ("granular_temperature", GRANULAR_EPS_REL, granular_ok),
        ):
            q = s[s["metric"] == metric].sort_values("quantile")
            ok = inside(pm[metric], q["min"], q["max"], eps_rel * q["mean"].to_numpy())
            sink.append(bool(ok.all()))
            entry[metric] = {
                "pred": np.asarray(pm[metric]).tolist(),
                "band_mean": q["mean"].tolist(),
                "inside": ok.tolist(),
            }
        dem_mean = [
            bands.snapshot_metrics(run, frame_t, frame_t1, R, r_large) for run in bm["runs"]
        ]
        for species in ("large", "small"):
            dem = float(np.mean([d[f"mean_speed_{species}"] for d in dem_mean]))
            entry[f"mean_speed_{species}"] = {
                "pred": pm[f"mean_speed_{species}"],
                "dem_mean": dem,
                "relative_error": abs(pm[f"mean_speed_{species}"] - dem) / dem,
            }
        frames = list(range(window[0], window[1] + 1, stride)) if window else []
        prof = bands.window_radial_profile(
            pred_dir, frames, R, r_large, frame_file=bands.PRED_FRAME_FILE
        )
        rb = s[s["metric"] == "radial"].sort_values("bin")
        judged = rb["share"].to_numpy() >= RADIAL_MIN_SHARE
        ok = inside(prof["fraction"], rb["min"], rb["max"], RADIAL_EPS)
        radial_ok.append(bool(ok[judged].all()))
        entry["radial"] = {
            "pred": prof["fraction"].tolist(),
            "band_mean": rb["mean"].tolist(),
            "judged": judged.tolist(),
            "inside": ok.tolist(),
        }
        rows.append(entry)
    return {
        "radial_passed": bool(all(radial_ok)) if radial_ok else False,
        "speed_passed": bool(all(speed_ok)) if speed_ok else False,
        "granular_passed": bool(all(granular_ok)) if granular_ok else False,
        "per_snapshot": rows,
    }


def _charge_shape(pred_dir, target, bm, times) -> dict:
    """Bulk toe / shoulder over the last snapshot's revolution, prediction and DEM (reported)."""
    windows = bm["snapshots"]["radial_window_frames"]
    if not windows or not windows[-1]:
        return {}
    stride = int(bm["time_step"]["stride"])
    frames = list(range(windows[-1][0], windows[-1][1] + 1, stride))
    scenario = integrity.load_scenario(target)
    r_top = scenario.mill.lifter_top_radius_m
    band = (r_top - 2.0 * 2.0 * scenario.large.radius_m, r_top)  # as the DEM post-processing

    def angles(root, pattern):
        xy = (
            pd.read_parquet(Path(root) / pattern.format(k=k), columns=["x", "y"]).to_numpy(float)
            for k in frames
        )
        out = checks.toe_shoulder(xy, *band, threshold_rel=BULK_THRESHOLD_REL)
        return {k: v for k, v in out.items() if k != "density"}

    pred = angles(pred_dir, bands.PRED_FRAME_FILE)
    dem = angles(target, bands.FRAME_FILE)
    return {"frames": [frames[0], frames[-1], len(frames)], "prediction": pred, "dem": dem}


def _model_meta(model_path) -> dict:
    """The trained model's metadata (empty if missing)."""
    path = Path(model_path).with_suffix(".meta.json")
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
