"""The data-processing stage: processed datasets and reference bands (topic 17, phase 6).

:func:`process_datasets` turns the DEM replicates of both initial conditions
into the files the surrogate is trained and judged with
(docs/scientific_rationale/17_data_processing.md, D1-D11):

1. **Time step** (D7, C17-10): the mean trajectory period T is measured on
   every RMIC replicate (FFT of x, y over ``period_start_s``-``period_end_s``);
   Delta t_RNN is the largest multiple of the recording interval not above
   ``period_fraction`` x T; T of each SIC replicate is measured and recorded
   too.
2. **Frame plan** (D2, D3): the 20-frame training window from one step
   after ``window_start_s``, its last ``frames_in`` frames as the seed, and
   every later step as a predicted frame.
3. **Integrity gate** (D9, C17-1): every frame of every run, the window's
   kinetic energy; runs used together must share material set, mill and
   species.
4. **Choice of run** (D11, C17-8): replicates ranked on the training window
   only; the top one trains. If it was refused the stage stops and names the
   next-ranked accepted run, which is used only when set as
   ``rmic_replacement`` / ``sic_replacement``.
5. **Training dataset** (D5-D8, D10, C17-3/4/5): ``window.npz`` (the window
   frames, unscaled, with velocities for the SR fit), ``samples.npz`` (Eq. 1
   local-mean positions, scaled into mill radii, 15 -> 1 windows, split by
   particle) and ``manifest.json``, in ``<prefix>_train_<condition>_s<seed>``.
6. **Reference band** (D4, D10, C17-8/11): mean and min-max of the accepted
   replicates at every predicted frame (Lacey, radial profile) in
   ``band.parquet``, the snapshot band in ``snapshots.parquet`` once the
   snapshot times are set, and ``manifest.json``, in
   ``<prefix>_band_<condition>``.

Every manifest records the processing commit. Nothing is written for a
condition whose chosen run was refused.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import time

import numpy as np
import pandas as pd

from ..config import REPO_ROOT, ExperimentConfig
from ..provenance import provenance, write_json
from . import bands, integrity, period
from .dataset import (
    LOCAL_MEAN_AXES,
    build_supervised_dataset,
    local_mean_positions,
    particle_split,
)
from .scaling import MillScale

# --- Constants ---------------------------------------------------------------

#: Initial conditions, in processing order.
CONDITIONS = ("rmic", "sic")
#: Frame-level checks: a run failing only other checks can still be ranked.
FRAME_CHECKS = ("frames", "ids", "radii", "counts", "finite", "inside")


# --- Public classes ----------------------------------------------------------


class ProcessingStopped(RuntimeError):
    """The stage stopped before writing a condition; ``report`` says why."""

    def __init__(self, message: str, report: dict):
        """Keep the report next to the message."""
        super().__init__(message)
        self.report = report


# --- Public functions --------------------------------------------------------


def process_datasets(config: ExperimentConfig) -> dict:
    """Build the processed training datasets and reference bands of both conditions.

    Args:
        config: Pipeline settings; uses ``processing`` and ``frames_in``.

    Returns:
        dict: Per condition: ``train_dir``, ``band_dir``, ``chosen_run``,
        ``ranking`` and the refused runs; plus ``period`` and ``time_step``.

    Raises:
        ProcessingStopped: If runs are inconsistent, the time step depends
            on a refused run, or a chosen run was refused without a named
            replacement.
        FileExistsError: If an output folder exists and ``overwrite`` is off.
    """
    opts = config.processing
    runs = {
        "rmic": [_resolve(p) for p in opts.rmic_runs],
        "sic": [_resolve(p) for p in opts.sic_runs],
    }
    all_runs = runs["rmic"] + runs["sic"]
    consistency = integrity.check_consistent(all_runs)
    if not consistency["ok"]:
        raise ProcessingStopped("runs differ in material set, mill or species", consistency)
    dem_dt = _dem_dt(all_runs[0])

    t_period = time.perf_counter()
    print("Measuring the trajectory period T on the RMIC replicates...")
    periods = {
        str(d): period.trajectory_period(d, opts.period_start_s, opts.period_end_s, dem_dt)
        for d in runs["rmic"]
    }
    short = [d for d, p in periods.items() if p["span_too_short"]]
    if short:
        raise ProcessingStopped("the period span is shorter than T", {"runs": short})
    interval = integrity.frame_interval(integrity.frame_times(runs["rmic"][0]), dem_dt)[
        "interval_s"
    ]
    t_mean = float(np.mean([p["period_s"] for p in periods.values()]))
    step = period.rnn_time_step(t_mean, interval, opts.period_fraction)
    print(f"T = {t_mean:.3f} s -> Delta t_RNN = {step['stride']} frames = {step['dt_s']:.6f} s")
    period_seconds = time.perf_counter() - t_period

    summary: dict = {
        "period": {"rmic": periods, "mean_s": t_mean},
        "time_step": step,
        "consistency": consistency,
    }
    for condition in CONDITIONS:
        t0 = time.perf_counter()
        summary[condition] = _process_condition(
            condition, runs[condition], config, step, interval, dem_dt, summary
        )
        seconds = period_seconds + time.perf_counter() - t0
        summary[condition]["processing_seconds"] = seconds
        _record_seconds(summary[condition], seconds)
        if opts.pool_replicates:
            summary[condition]["pooled_dir"] = str(write_pooled_training(condition, config))
    return summary


def write_pooled_training(condition: str, config: ExperimentConfig) -> Path:
    """Write a training dataset pooling the window of every accepted replicate (experiment).

    Uses the frame plan, time step and scaling of the condition's single-run
    training dataset and the accepted runs of its band (both written by
    :func:`process_datasets`), so it needs no new gate or ranking. Each
    replicate contributes its own training window (same frame numbers),
    converted (Eq. 1 in x, y), scaled and split by particle exactly as the
    single-run dataset; ``window.npz`` stacks the replicates' windows (for
    the SR fit). The prediction targets are unchanged.

    Args:
        condition: ``"rmic"`` or ``"sic"``.
        config: Uses ``processing`` (folders, prefix, split) and ``frames_in``.

    Returns:
        pathlib.Path: ``<processed>/<prefix>_train_<condition>_pooled``.
    """
    opts = config.processing
    t0 = time.perf_counter()
    found = sorted(opts.processed_dir.glob(f"{opts.name_prefix}_train_{condition}_s*"))
    if len(found) != 1:
        raise FileNotFoundError(f"expected one single-run {condition} dataset, found {found}")
    single = json.loads((found[0] / "manifest.json").read_text(encoding="utf-8"))
    band_dir = opts.processed_dir / f"{opts.name_prefix}_band_{condition}"
    runs = json.loads((band_dir / "manifest.json").read_text(encoding="utf-8"))["runs"]
    scale = MillScale.from_dict(single["mill_scale"])
    frames = single["frames"]["window"]
    out = _prepare(
        opts.processed_dir / f"{opts.name_prefix}_train_{condition}_pooled", opts.overwrite
    )

    pos_all, vel_all, Xs, ys, vals, parts = [], [], [], [], [], []
    seeds = []
    for i, run in enumerate(runs):
        run = Path(run)
        seeds.append(integrity.load_scenario(run).seed)
        times = integrity.frame_times(run)
        pos, vel, ids, r = _window_frames(run, frames)
        dt_rnn = float(np.mean(np.diff(times[frames])))
        scaled = scale.positions(local_mean_positions(pos, vel, dt_rnn)).astype(np.float32)
        rad = np.broadcast_to(scale.radii(r)[None, :, None], (len(frames), len(r), 1))
        X, y = build_supervised_dataset(scaled, rad.astype(np.float32), config.frames_in)
        val_mask = particle_split(r, opts.validation_fraction, opts.split_seed)
        particle = np.tile(np.arange(len(r), dtype=np.int32), len(X) // len(r))
        Xs.append(X)
        ys.append(y)
        vals.append(val_mask[particle])
        parts.append(particle + i * len(r))
        pos_all.append(pos)
        vel_all.append(vel)
    X, y = np.concatenate(Xs), np.concatenate(ys)
    sample_val, sample_particle = np.concatenate(vals), np.concatenate(parts)
    np.savez_compressed(
        out / "window.npz",
        frames=np.asarray(frames),
        pos=np.concatenate(pos_all).astype(np.float32),
        vel=np.concatenate(vel_all).astype(np.float32),
    )
    np.savez_compressed(
        out / "samples.npz", X=X, y=y, sample_particle=sample_particle, sample_val=sample_val
    )
    manifest = {
        **single,
        "kind": "training_pooled",
        **provenance(),
        "pooled_runs": [str(r) for r in runs],
        "source_seed": seeds,
        "samples": {
            "X_shape": list(X.shape),
            "y_shape": list(y.shape),
            "layout": "replicate by replicate, then window by window; particle index run * N + id",
            "local_mean_axes": list(LOCAL_MEAN_AXES),
            "n_train": int((~sample_val).sum()),
            "n_val": int(sample_val.sum()),
        },
        "processing_seconds": time.perf_counter() - t0,
    }
    write_json(out / "manifest.json", manifest)
    print(f"[{condition}] pooled training dataset: {out} ({len(X)} samples, {len(runs)} runs)")
    return out


# --- Private helper functions ------------------------------------------------


def _window_frames(run_dir: Path, frames):
    """Positions, velocities (frames, N, 3), ids and radii of a run's window, sorted by id."""
    pos, vel, ids, r = [], [], None, None
    for k in frames:
        df = pd.read_parquet(run_dir / "frames" / f"frame_{k:05d}.parquet").sort_values("id")
        pos.append(df[["x", "y", "z"]].to_numpy(np.float64))
        vel.append(df[["vx", "vy", "vz"]].to_numpy(np.float64))
        ids, r = df["id"].to_numpy(np.int64), df["r"].to_numpy(np.float64)
    return np.stack(pos), np.stack(vel), ids, r


def _process_condition(condition, run_dirs, config, step, interval, dem_dt, summary) -> dict:
    """Gate, rank and write one initial condition."""
    opts = config.processing
    stride = step["stride"]
    times = integrity.frame_times(run_dirs[0])
    plan = bands.frame_plan(
        times, opts.window_start_s, stride, opts.train_frames, config.frames_in
    )
    window_end = float(times[plan["window"][-1]])
    print(f"[{condition}] gating {len(run_dirs)} runs (every frame)...")
    reports = {
        str(d): integrity.check_run(
            d,
            condition,
            opts.window_start_s,
            window_end,
            opts.sic_ke_tolerance,
            opts.sic_reference_span_s,
        )
        for d in run_dirs
    }
    for d in run_dirs:
        if len(integrity.frame_times(d)) != len(times):
            raise ProcessingStopped(f"{d} has a different number of frames", reports[str(d)])

    rankable = [
        d for d in run_dirs if all(reports[str(d)]["checks"][c]["ok"] for c in FRAME_CHECKS)
    ]
    scale = MillScale.from_run(run_dirs[0])
    scale.check_supported()
    for d in run_dirs[1:]:
        if not scale.same_mill(MillScale.from_run(d)):
            raise ProcessingStopped(
                f"{d} is another mill or axial boundary than {run_dirs[0]}", reports[str(d)]
            )
    window_curves = {
        str(d): bands.replicate_curves(d, plan["window"], scale.radius_m, scale.r_large_m)
        for d in rankable
    }
    ranking = bands.rank_replicates(window_curves).sort_values("rank")
    accepted = [d for d in run_dirs if reports[str(d)]["passed"]]
    refused = [str(d) for d in run_dirs if not reports[str(d)]["passed"]]
    chosen, replacement = _choose(condition, ranking, reports, opts)

    extra = {}
    if condition == "sic":
        extra["sic_period"] = {
            str(d): period.trajectory_period(
                d, opts.period_start_s, float(times[-1]) + 1e-6, dem_dt
            )
            for d in accepted
        }
        for p in extra["sic_period"].values():
            p["dt_fraction_of_period"] = step["dt_s"] / p["period_s"]

    train_dir = _write_training(
        condition, chosen, plan, scale, config, step, reports, ranking, replacement, summary
    )
    band_dir = _write_band(condition, accepted, refused, plan, scale, config, step, reports, extra)
    return {
        "train_dir": str(train_dir),
        "band_dir": str(band_dir),
        "chosen_run": str(chosen),
        "replacement": replacement,
        "ranking": ranking.to_dict("records"),
        "refused": refused,
    }


def _record_seconds(result: dict, seconds: float) -> None:
    """Add the condition's processing wall time (with the period measurement) to its manifests."""
    for folder in (result["train_dir"], result["band_dir"]):
        path = Path(folder) / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["processing_seconds"] = seconds
        write_json(path, manifest)


def _choose(condition, ranking, reports, opts):
    """The top-ranked run, or the named replacement if the top one was refused."""
    top = ranking.iloc[0]["run"]
    if reports[top]["passed"]:
        return Path(top), None
    named = opts.rmic_replacement if condition == "rmic" else opts.sic_replacement
    passing = [r for r in ranking["run"] if reports[r]["passed"]]
    next_ranked = passing[0] if passing else None
    if named is not None:
        named = str(_resolve(named))
        if named not in reports or not reports[named]["passed"]:
            raise ProcessingStopped(
                f"[{condition}] the named replacement {named} is not an accepted run", reports
            )
        return Path(named), {"refused_top_ranked": top, "replacement": named}
    failed = [k for k, c in reports[top]["checks"].items() if not c["ok"]]
    key = f"{condition}_replacement"
    raise ProcessingStopped(
        f"[{condition}] the top-ranked replicate {top} was refused ({', '.join(failed)}); "
        f"next-ranked accepted replicate: {next_ranked}. Look into the refused run; to train on "
        f"the next one, set processing.{key} to it.",
        {"top": reports[top], "next_ranked": next_ranked, "ranking": ranking.to_dict("records")},
    )


def _write_training(
    condition, run_dir, plan, scale, config, step, reports, ranking, replacement, summary
) -> Path:
    """window.npz, samples.npz and manifest.json of the chosen run."""
    opts = config.processing
    seed = integrity.load_scenario(run_dir).seed
    out = _prepare(
        opts.processed_dir / f"{opts.name_prefix}_train_{condition}_s{seed}", opts.overwrite
    )
    times = integrity.frame_times(run_dir)
    frames = plan["window"]
    pos, vel, ids, r = [], [], None, None
    for k in frames:
        df = pd.read_parquet(run_dir / "frames" / f"frame_{k:05d}.parquet").sort_values("id")
        pos.append(df[["x", "y", "z"]].to_numpy(np.float64))
        vel.append(df[["vx", "vy", "vz"]].to_numpy(np.float64))
        ids, r = df["id"].to_numpy(np.int64), df["r"].to_numpy(np.float64)
    pos, vel = np.stack(pos), np.stack(vel)
    window_times = times[frames]
    dt_rnn = float(np.mean(np.diff(window_times)))
    np.savez_compressed(
        out / "window.npz",
        ids=ids,
        frames=np.asarray(frames),
        times=window_times,
        pos=pos.astype(np.float32),
        vel=vel.astype(np.float32),
        r=r.astype(np.float32),
    )

    local_mean = local_mean_positions(pos, vel, dt_rnn)  # Eq. 1 in x, y; metres
    scaled = scale.positions(local_mean).astype(np.float32)
    rad = np.broadcast_to(scale.radii(r)[None, :, None], (len(frames), len(r), 1)).astype(
        np.float32
    )
    X, y = build_supervised_dataset(scaled, rad, config.frames_in)
    val_mask = particle_split(r, opts.validation_fraction, opts.split_seed)
    n_windows = len(X) // len(r)
    sample_particle = np.tile(np.arange(len(r), dtype=np.int32), n_windows)
    sample_val = val_mask[sample_particle]
    np.savez_compressed(
        out / "samples.npz",
        X=X,
        y=y,
        sample_particle=sample_particle,
        sample_val=sample_val,
        ids=ids,
        val_mask=val_mask,
    )

    large = r > r.min()
    manifest = {
        "kind": "training",
        "condition": condition,
        **provenance(),
        "source_run": str(run_dir),
        "source_seed": seed,
        "replacement": replacement,
        "ranking": ranking.to_dict("records"),
        "integrity": reports[str(run_dir)],
        "mill_scale": scale.to_dict(),
        "period": summary["period"],
        "time_step": {**step, "dt_rnn_s": dt_rnn},
        "frames": {
            "train_frames": opts.train_frames,
            "frames_in": config.frames_in,
            "window": plan["window"],
            "window_times_s": window_times.tolist(),
            "seed": plan["seed"],
            "predicted_first": plan["predicted"][0],
            "predicted_count": len(plan["predicted"]),
        },
        "samples": {
            "X_shape": list(X.shape),
            "y_shape": list(y.shape),
            "layout": "window by window, particle s % N; positions Eq. 1 local mean, mill radii",
            "local_mean_axes": list(LOCAL_MEAN_AXES),
            "n_train": int((~sample_val).sum()),
            "n_val": int(sample_val.sum()),
        },
        "validation": {
            "fraction": opts.validation_fraction,
            "seed": opts.split_seed,
            "n_particles": int(val_mask.sum()),
            "n_large": int(val_mask[large].sum()),
            "n_small": int(val_mask[~large].sum()),
            "ids": ids[val_mask].tolist(),
        },
    }
    write_json(out / "manifest.json", manifest)
    print(f"[{condition}] training dataset: {out} ({X.shape[0]} samples)")
    return out


def _write_band(condition, accepted, refused, plan, scale, config, step, reports, extra) -> Path:
    """band.parquet (and snapshots.parquet) and manifest.json of the accepted runs."""
    opts = config.processing
    out = _prepare(opts.processed_dir / f"{opts.name_prefix}_band_{condition}", opts.overwrite)
    print(f"[{condition}] band over {len(accepted)} runs, {len(plan['predicted'])} frames...")
    curves = {
        str(d): bands.replicate_curves(d, plan["predicted"], scale.radius_m, scale.r_large_m)
        for d in accepted
    }
    bands.band(curves).to_parquet(out / "band.parquet", index=False)
    times = integrity.frame_times(accepted[0])
    snapshot_times = (
        opts.rmic_snapshot_times_s if condition == "rmic" else opts.sic_snapshot_times_s
    )
    revolution_s = integrity.load_scenario(accepted[0]).revolution_s()
    pairs = bands.snapshot_pairs(snapshot_times, times, plan["predicted"], step["stride"])
    radial_frames = [
        bands.revolution_frames(float(times[k1]), times, plan["predicted"], revolution_s)
        for _, k1 in pairs
    ]
    if pairs:
        print(f"[{condition}] snapshots at {snapshot_times} s...")
        snap = bands.snapshot_band(
            {str(d): d for d in accepted},
            pairs,
            scale.radius_m,
            scale.r_large_m,
            radial_frames,
        )
        snap.to_parquet(out / "snapshots.parquet", index=False)
    manifest = {
        "kind": "band",
        "condition": condition,
        **provenance(),
        "runs": [str(d) for d in accepted],
        "refused": refused,
        "mill_scale": scale.to_dict(),
        "time_step": step,
        "predicted_frames": plan["predicted"],
        "snapshots": {
            "times_s": list(snapshot_times),
            "pairs": pairs,
            "radial_window_frames": [[f[0], f[-1], len(f)] if f else [] for f in radial_frames],
            "revolution_s": revolution_s,
        },
        "lacey": "uncapped (C18-1)",
        "envelope": "mean and min-max of the accepted replicates (D10)",
        "integrity": {
            k: {"passed": v["passed"], "window_signals": v["window_signals"]}
            for k, v in reports.items()
        },
        **extra,
    }
    write_json(out / "manifest.json", manifest)
    print(f"[{condition}] band: {out}")
    return out


def _resolve(path) -> Path:
    """Relative paths are taken from the repository root."""
    p = Path(path)
    return p if p.is_absolute() else REPO_ROOT / p


def _dem_dt(run_dir) -> float:
    """The DEM time step of a run (manifest ``dt_s``)."""
    manifest = json.loads((Path(run_dir) / "manifest.json").read_text(encoding="utf-8"))
    return float(manifest["dt_s"])


def _prepare(path: Path, overwrite: bool) -> Path:
    """Create an empty output folder; refuse an existing one unless ``overwrite``."""
    path = Path(path)
    if path.exists():
        if not overwrite:
            raise FileExistsError(f"{path} exists; set processing.overwrite to replace it")
        shutil.rmtree(path)
    path.mkdir(parents=True)
    return path
