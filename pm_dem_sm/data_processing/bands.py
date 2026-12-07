"""Replicate metrics, choice of the training run and reference bands (C17-8, C17-11).

For one initial condition and its five DEM replicates
(docs/scientific_rationale/17_data_processing.md, D4, D10, D11):

- :func:`frame_plan` places the training window, the seed frames and the
  predicted frames on the recorded frames (stride = Delta t_RNN / interval).
- :func:`replicate_curves` computes Lacey's index and the radial
  large-particle fraction per frame **from the frames**, with the shared
  metric definition (C17-9: cells anchored to the mill, bins 0 to R), so the
  band and the predictions are measured the same way.
- :func:`rank_replicates` scores each replicate by its distance from the
  five-run mean **over the training window only** (no test-period data in
  the choice) and names the most representative one.
- :func:`band` is the mean and min-max envelope of the replicates at every
  predicted frame.
- :func:`snapshot_band` gives speed distributions (balls / rocks) and
  granular temperature at chosen times, from positions one RNNSR step apart
  (velocity = position change over Delta t_RNN, using the two frames' actual
  times), as quantiles per replicate and their envelope, and the radial
  profile pooled over the revolution ending at each snapshot (C18-2,
  docs/scientific_rationale/18_acceptance_criteria.md, E3, E5).

Lacey is uncapped here (C18-1): the bands and the acceptance criteria keep
values above 1.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..config import METRIC_CELL_SIZE_M, METRIC_MIN_PARTICLES_PER_CELL, METRIC_RADIAL_BINS
from ..metrics.lacey_mixing_index import (
    detect_tracer_radius,
    lacey_index_for_frame,
    mill_cell_origin,
)
from ..metrics.segregation_profile import mill_radial_bin_edges, radial_fraction_profile
from ..metrics.velocity_metrics import granular_temperature_by_cell, velocity_speed_by_species
from .integrity import frame_times

# --- Constants ---------------------------------------------------------------

#: Quantiles stored for the snapshot distributions.
SNAPSHOT_QUANTILES = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
#: Columns read from frames for the metrics.
_COLUMNS = ["id", "x", "y", "z", "r"]
#: Frame file of a DEM run, relative to the run directory; predictions use
#: :data:`PRED_FRAME_FILE` relative to their output directory.
FRAME_FILE = "frames/frame_{k:05d}.parquet"
PRED_FRAME_FILE = "pred_frames/pred_frame_{k:05d}.parquet"


# --- Public functions --------------------------------------------------------


def frame_plan(
    times, window_start_s: float, stride: int, train_frames: int, frames_in: int
) -> dict:
    """Place the training window, seed frames and predicted frames.

    The window holds ``train_frames`` frames ``stride`` apart, the first one
    step after ``window_start_s`` (Kishida: "between 3.0 and 4.0 s (20
    frames)" at 0.05 s is 3.05 ... 4.00 s; here 6.15 ... 9.00 s). The seed is
    its last ``frames_in`` frames; predictions follow every ``stride``
    frames to the end of the run.

    Args:
        times: Frame times (s), index = frame number.
        window_start_s: Window start (s).
        stride: Recorded frames per RNNSR step.
        train_frames: Frames in the training window (m = 20).
        frames_in: Frames per input sequence (n = 15).

    Returns:
        dict: ``window``, ``seed`` and ``predicted`` frame numbers.
    """
    times = np.asarray(times, float)
    step = stride * float(np.median(np.diff(times)))
    first = int(np.flatnonzero(times >= window_start_s + step - 1e-6)[0])
    window = [first + stride * j for j in range(train_frames)]
    if window[-1] >= len(times):
        raise ValueError("the training window runs past the end of the run")
    predicted = list(range(window[-1] + stride, len(times), stride))
    return {"window": window, "seed": window[-frames_in:], "predicted": predicted}


def frame_metrics(df: pd.DataFrame, radius_m: float, r_large_m: float) -> tuple[float, np.ndarray]:
    """Lacey's index and the radial large-particle fraction of one frame (C17-9).

    Args:
        df: Frame with ``x``, ``y``, ``z``, ``r``.
        radius_m: Mill radius inside liners (m).
        r_large_m: Large-particle radius (m), the tracer. Frames store radii
            as float32, so the tracer is matched on the frame's own larger
            radius (as the DEM post-processing does); ``r_large_m`` only
            checks it.

    Returns:
        tuple: ``(lacey, fractions)``: Lacey **uncapped** (C18-1; slightly
        above 1 for a dense well-mixed charge) and one fraction per radial
        bin (NaN for an empty bin).
    """
    tracer = _tracer(df, r_large_m)
    lacey, _, _, _ = lacey_index_for_frame(
        df,
        METRIC_CELL_SIZE_M,
        tracer,
        METRIC_MIN_PARTICLES_PER_CELL,
        mill_cell_origin(radius_m),
        clip=False,
    )
    edges = mill_radial_bin_edges(radius_m, METRIC_RADIAL_BINS)
    profile = radial_fraction_profile(df, tracer, edges)
    return lacey, profile["fraction_large"].to_numpy(float)


def replicate_curves(
    run_dir, frames, radius_m: float, r_large_m: float, frame_file=FRAME_FILE, times=None
) -> pd.DataFrame:
    """Lacey and radial fraction of one run on the given frames.

    Args:
        run_dir: DEM run directory.
        frames: Frame numbers.
        radius_m: Mill radius inside liners (m).
        r_large_m: Large-particle radius (m).
        frame_file: Frame file pattern relative to ``run_dir`` (a prediction:
            :data:`PRED_FRAME_FILE`).
        times: Frame times (s) by frame number; ``None`` reads the run's
            ``frames_index.csv``.

    Returns:
        pandas.DataFrame: One row per frame: ``frame``, ``time``, ``lacey``
        and ``radial_0`` ... ``radial_{bins-1}``.
    """
    run_dir = Path(run_dir)
    times = frame_times(run_dir) if times is None else times
    rows = []
    for k in frames:
        df = pd.read_parquet(run_dir / frame_file.format(k=k), columns=_COLUMNS)
        lacey, radial = frame_metrics(df, radius_m, r_large_m)
        row = {"frame": int(k), "time": float(times[k]), "lacey": lacey}
        row.update({f"radial_{b}": float(v) for b, v in enumerate(radial)})
        rows.append(row)
    return pd.DataFrame(rows)


def rank_replicates(curves: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Score replicates by their distance from the replicate mean (D11).

    For Lacey and for the radial profile separately: the RMS deviation of
    each run's values from the mean of all runs (over frames, and bins for
    the profile; empty bins skipped), divided by the mean of that RMS over
    the runs. The score is the sum of the two; the smallest is the most
    representative run, a tie going to the first run given (the lower seed).

    Args:
        curves: Run name -> :func:`replicate_curves` table, all on the same
            frames (the training window), in seed order.

    Returns:
        pandas.DataFrame: ``run``, ``lacey_rms``, ``radial_rms``, ``score``,
        ``rank`` (1 = chosen), in the given order.
    """
    names = list(curves)
    lacey = np.stack([curves[n]["lacey"].to_numpy(float) for n in names])
    radial_cols = [c for c in curves[names[0]] if c.startswith("radial_")]
    radial = np.stack([curves[n][radial_cols].to_numpy(float) for n in names])
    lacey_rms = np.sqrt(np.mean((lacey - lacey.mean(axis=0)) ** 2, axis=1))
    radial_rms = np.sqrt(np.nanmean((radial - np.nanmean(radial, axis=0)) ** 2, axis=(1, 2)))
    score = _normalised(lacey_rms) + _normalised(radial_rms)
    order = sorted(range(len(names)), key=lambda i: (round(score[i], 12), i))
    rank = np.empty(len(names), int)
    rank[order] = np.arange(1, len(names) + 1)
    return pd.DataFrame(
        {
            "run": names,
            "lacey_rms": lacey_rms,
            "radial_rms": radial_rms,
            "score": score,
            "rank": rank,
        }
    )


def band(curves: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Mean and min-max envelope of the replicates at every frame (D10).

    Args:
        curves: Run name -> :func:`replicate_curves` table on the predicted
            frames.

    Returns:
        pandas.DataFrame: Long format: ``metric`` (``lacey`` or ``radial``),
        ``frame``, ``time`` (mean over runs), ``bin`` (-1 for Lacey),
        ``mean``, ``min``, ``max``, ``n_runs``.
    """
    names = list(curves)
    first = curves[names[0]]
    frames = first["frame"].to_numpy()
    time = np.mean([curves[n]["time"].to_numpy(float) for n in names], axis=0)
    columns = ["lacey"] + [c for c in first if c.startswith("radial_")]
    parts = []
    for col in columns:
        values = np.stack([curves[n][col].to_numpy(float) for n in names])
        n_runs = np.sum(np.isfinite(values), axis=0)
        with np.errstate(all="ignore"):
            stats = (np.nanmean(values, 0), np.nanmin(values, 0), np.nanmax(values, 0))
        part = pd.DataFrame(
            {
                "metric": "lacey" if col == "lacey" else "radial",
                "frame": frames,
                "time": time,
                "bin": -1 if col == "lacey" else int(col.split("_")[1]),
                "mean": stats[0],
                "min": stats[1],
                "max": stats[2],
                "n_runs": n_runs,
            }
        )
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def snapshot_metrics(
    run_dir,
    frame_t: int,
    frame_t1: int,
    radius_m: float,
    r_large_m: float,
    frame_file=FRAME_FILE,
    times=None,
) -> dict:
    """Speed quantiles per species and granular-temperature quantiles of one frame pair.

    Velocity is the position change between ``frame_t`` and ``frame_t1``
    divided by their actual time difference (C17-11).

    Args:
        run_dir: DEM run directory.
        frame_t: Earlier frame (one RNNSR step before ``frame_t1``).
        frame_t1: Snapshot frame.
        radius_m: Mill radius inside liners (m).
        r_large_m: Large-particle radius (m).
        frame_file: Frame file pattern relative to ``run_dir``.
        times: Frame times (s) by frame number; ``None`` reads the run's
            ``frames_index.csv``.

    Returns:
        dict: ``dt_s``, ``mean_speed_large`` / ``mean_speed_small`` (m/s) and
        quantiles (:data:`SNAPSHOT_QUANTILES`) of ``speed_large``,
        ``speed_small`` (m/s) and ``granular_temperature`` (m^2/s^2, per cell).
    """
    run_dir = Path(run_dir)
    times = frame_times(run_dir) if times is None else times
    read = lambda k: pd.read_parquet(run_dir / frame_file.format(k=k), columns=_COLUMNS)  # noqa: E731
    df_t, df_t1 = read(frame_t), read(frame_t1)
    dt = float(times[frame_t1] - times[frame_t])
    speed = velocity_speed_by_species(df_t, df_t1, dt, _tracer(df_t, r_large_m))
    temperature = granular_temperature_by_cell(
        df_t,
        df_t1,
        dt,
        METRIC_CELL_SIZE_M,
        METRIC_MIN_PARTICLES_PER_CELL,
        mill_cell_origin(radius_m),
    )
    q = np.array(SNAPSHOT_QUANTILES)
    return {
        "dt_s": dt,
        "mean_speed_large": float(np.mean(speed["large"])),
        "mean_speed_small": float(np.mean(speed["small"])),
        "speed_large": np.quantile(speed["large"], q),
        "speed_small": np.quantile(speed["small"], q),
        "granular_temperature": np.quantile(temperature, q),
    }


def window_radial_profile(
    run_dir, frames, radius_m: float, r_large_m: float, frame_file=FRAME_FILE
) -> dict:
    """Radial large-particle fraction pooled over several frames (C18-2).

    Counts are summed over the frames before dividing, so bins with few
    balls in a single frame do not dominate.

    Args:
        run_dir: DEM run directory.
        frames: Frame numbers (the revolution ending at a snapshot).
        radius_m: Mill radius inside liners (m).
        r_large_m: Large-particle radius (m).
        frame_file: Frame file pattern relative to ``run_dir``.

    Returns:
        dict: ``fraction`` (per bin, NaN if empty) and ``share`` (fraction of
        all particles in each bin).
    """
    run_dir = Path(run_dir)
    edges = mill_radial_bin_edges(radius_m, METRIC_RADIAL_BINS)
    n = np.zeros(METRIC_RADIAL_BINS)
    large = np.zeros(METRIC_RADIAL_BINS)
    for k in frames:
        df = pd.read_parquet(run_dir / frame_file.format(k=k), columns=_COLUMNS)
        profile = radial_fraction_profile(df, _tracer(df, r_large_m), edges)
        counts = profile["n_particles"].to_numpy(float)
        n += counts
        large += np.nan_to_num(profile["fraction_large"].to_numpy(float)) * counts
    with np.errstate(invalid="ignore"):
        fraction = np.where(n > 0, large / n, np.nan)
    return {"fraction": fraction, "share": n / n.sum()}


def revolution_frames(t_snap: float, times, predicted, revolution_s: float) -> list[int]:
    """Predicted frames in the revolution ending at a snapshot: ``(t - rev, t]``.

    Args:
        t_snap: Snapshot time (s), the time of the snapshot frame.
        times: Frame times (s), index = frame number.
        predicted: Predicted frame numbers.
        revolution_s: One mill revolution (s).

    Returns:
        list[int]: Frame numbers (fewer than a revolution's worth if the
        window starts before the first predicted frame).
    """
    t = np.asarray(times, float)[np.asarray(predicted)]
    keep = (t > t_snap - revolution_s - 1e-9) & (t <= t_snap + 1e-9)
    return [int(k) for k in np.asarray(predicted)[keep]]


def snapshot_band(
    run_dirs: dict[str, Path],
    pairs,
    radius_m: float,
    r_large_m: float,
    radial_frames=None,
) -> pd.DataFrame:
    """Envelope of the snapshot metrics over the replicates.

    Args:
        run_dirs: Run name -> run directory.
        pairs: ``(frame_t, frame_t1)`` per snapshot, one RNNSR step apart.
        radius_m: Mill radius inside liners (m).
        r_large_m: Large-particle radius (m).
        radial_frames: Optional, per snapshot, the frames of the revolution
            ending at it (:func:`revolution_frames`) for the pooled radial
            profile.

    Returns:
        pandas.DataFrame: ``metric`` (``speed_large``, ``speed_small``,
        ``granular_temperature``, ``radial``), ``frame`` (the snapshot frame),
        ``time``, ``quantile`` (NaN for radial), ``bin`` (-1 for quantile
        rows), ``mean``, ``min``, ``max``, ``share`` (radial: mean share of
        particles in the bin), ``n_runs`` (empty if no pairs).
    """
    rows = []
    for i, (frame_t, frame_t1) in enumerate(pairs):
        per_run = {
            name: snapshot_metrics(d, frame_t, frame_t1, radius_m, r_large_m)
            for name, d in run_dirs.items()
        }
        time = float(np.mean([frame_times(d)[frame_t1] for d in run_dirs.values()]))
        base = {"frame": int(frame_t1), "time": time, "n_runs": len(per_run)}
        for metric in ("speed_large", "speed_small", "granular_temperature"):
            values = np.stack([r[metric] for r in per_run.values()])
            for j, q in enumerate(SNAPSHOT_QUANTILES):
                rows.append(
                    base
                    | {"metric": metric, "quantile": q, "bin": -1, "share": np.nan}
                    | _stats(values[:, j])
                )
        if radial_frames is not None:
            profiles = [
                window_radial_profile(d, radial_frames[i], radius_m, r_large_m)
                for d in run_dirs.values()
            ]
            fractions = np.stack([p["fraction"] for p in profiles])
            share = np.mean([p["share"] for p in profiles], axis=0)
            for b in range(fractions.shape[1]):
                rows.append(
                    base
                    | {"metric": "radial", "quantile": np.nan, "bin": b, "share": share[b]}
                    | _stats(fractions[:, b])
                )
    columns = [
        "metric",
        "frame",
        "time",
        "quantile",
        "bin",
        "mean",
        "min",
        "max",
        "share",
        "n_runs",
    ]
    return pd.DataFrame(rows, columns=columns)


def snapshot_pairs(snapshot_times_s, times, predicted, stride: int) -> list[tuple[int, int]]:
    """Frame pairs for the snapshot times: the nearest predicted frame and one step before it.

    Args:
        snapshot_times_s: Snapshot times (s); fixed by the acceptance-criteria
            topic before any prediction.
        times: Frame times (s), index = frame number.
        predicted: Predicted frame numbers (:func:`frame_plan`).
        stride: Recorded frames per RNNSR step.

    Returns:
        list[tuple[int, int]]: ``(frame_t, frame_t1)`` pairs.
    """
    predicted = np.asarray(predicted)
    t_pred = np.asarray(times, float)[predicted]
    pairs = []
    for t in snapshot_times_s:
        k1 = int(predicted[np.argmin(np.abs(t_pred - t))])
        pairs.append((k1 - stride, k1))
    return pairs


# --- Private helper functions ------------------------------------------------


def _tracer(df: pd.DataFrame, r_large_m: float) -> float:
    """The frame's own large radius (float32 in the frames), checked against the scenario's."""
    tracer = detect_tracer_radius(df["r"].to_numpy())
    if not np.isclose(tracer, r_large_m, rtol=1e-5):
        raise ValueError(f"largest radius in the frame {tracer} is not the scenario's {r_large_m}")
    return tracer


def _stats(values: np.ndarray) -> dict:
    """Mean, min and max over the replicates, ignoring NaN (an empty bin)."""
    values = np.asarray(values, float)
    if not np.isfinite(values).any():
        return {"mean": np.nan, "min": np.nan, "max": np.nan}
    return {
        "mean": float(np.nanmean(values)),
        "min": float(np.nanmin(values)),
        "max": float(np.nanmax(values)),
    }


def _normalised(values: np.ndarray) -> np.ndarray:
    """Divide by the mean (all zeros stay zero)."""
    mean = float(np.mean(values))
    return values / mean if mean > 0 else np.zeros_like(values)
