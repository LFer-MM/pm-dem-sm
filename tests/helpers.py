"""Shared test helpers: synthetic parquet frames, DEM run folders and a small metrics config.

Importable from any test module as ``helpers`` (``tests/`` is on pytest's
``pythonpath``; see ``pyproject.toml``).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from pm_dem_sm.config import ExperimentConfig, MetricsOptions, PredictionOptions
from pm_dem_sm.simulation.scenario import load_scenario


def write_dataset_run(
    run_dir,
    *,
    n_small=40,
    n_large=10,
    duration_s=4.0,
    interval_s=0.05,
    period_s=2.0,
    seed=0,
    kinetic=None,
    validation=None,
    v7_kinetic_s=1.0,
):
    """Write a synthetic DEM ``dataset`` run folder in the smoke-test mill.

    Particles orbit the mill axis at ``period_s`` (radii 0.2-0.8 m, a phase
    each), at a fixed ``z`` inside the 0.2 m slice, so every frame has the
    same ids and the trajectory period is known. Writes ``manifest.json``
    (the smoke scenario as a ``dataset`` run with these counts, ``dt_s``
    2.5e-5), ``validation.json``, ``frames_index.csv`` (2,000 DEM steps per
    0.05 s frame), ``frames/frame_*.parquet``, ``mill_log.csv`` and
    ``analysis/`` (Lacey and radial fraction, constant).

    Args:
        run_dir: Destination run directory (created).
        n_small: Small particles (radius 0.03 m).
        n_large: Large particles (radius 0.05 m).
        duration_s: Recorded time (s).
        interval_s: Frame interval (s).
        period_s: Orbit period (s).
        seed: RNG seed for radii, phases and z.
        kinetic: Optional function of time (s) -> kinetic energy (J) for the
            mill log; constant 50 J if ``None``.
        validation: Optional ``validation.json`` content; every check
            ``pass`` if ``None``.
        v7_kinetic_s: V7 kinetic-energy quasi-steady time (s) in the
            validation file.

    Returns:
        pathlib.Path: ``run_dir``.
    """
    run_dir = Path(run_dir)
    smoke = Path(__file__).resolve().parents[1] / "configs" / "simulation" / "smoke_test.json"
    scen = load_scenario(smoke).to_dict()
    scen["run"] = {"type": "dataset", "ic_dir": "x"}
    scen["seed"] = seed
    scen["species"][0]["count"], scen["species"][1]["count"] = n_small, n_large
    (run_dir / "frames").mkdir(parents=True)
    (run_dir / "analysis").mkdir()
    manifest = {
        "scenario": scen | {"record": scen["record"] | {"duration_s": duration_s}},
        "dt_s": 2.5e-5,
        "threads": 4,
        "stages": {"record": {"wall_s": 100.0 * duration_s}},
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest))
    if validation is None:
        v7 = {"kinetic_s": v7_kinetic_s, "power_s": 1.0, "angle_s": 1.0}
        validation = {"V2": {"status": "pass"}, "V7": {"status": "pass", "value": v7}}
    (run_dir / "validation.json").write_text(json.dumps(validation))

    rng = np.random.default_rng(seed)
    n = n_small + n_large
    ids = np.arange(n)
    r = np.array([0.03] * n_small + [0.05] * n_large)
    rho = rng.uniform(0.2, 0.8, n)
    phase = rng.uniform(0, 2 * np.pi, n)
    z = rng.uniform(0.06, 0.14, n)
    w = 2 * np.pi / period_s
    n_frames = int(round(duration_s / interval_s))
    times = np.arange(n_frames) * interval_s
    for k, t in enumerate(times):
        a = phase + w * t
        xyz = np.column_stack([rho * np.cos(a), rho * np.sin(a), z])
        v = np.column_stack([-rho * w * np.sin(a), rho * w * np.cos(a), np.zeros(n)])
        write_frame(run_dir / "frames" / f"frame_{k:05d}.parquet", ids, xyz, r, v=v)
    steps = int(round(interval_s / 2.5e-5))
    index = {"frame": range(n_frames), "time": times, "iter": np.arange(n_frames) * steps}
    pd.DataFrame(index).to_csv(run_dir / "frames_index.csv", index=False)
    # Recorded mill angle every 0.5 s, turning at the scenario's speed from 0 deg.
    t_prev = np.arange(0.0, duration_s, 0.5)
    angle = (6.0 * scen["mill"]["speed_rpm"] * t_prev) % 360.0
    preview = {
        "snap": range(len(t_prev)),
        "time": t_prev,
        "stage": "record",
        "mill_angle_deg": angle,
    }
    pd.DataFrame(preview).to_csv(run_dir / "preview_index.csv", index=False)

    lt = np.arange(0.0, duration_s, 0.05)
    ke = np.full(lt.size, 50.0) if kinetic is None else np.array([kinetic(t) for t in lt])
    log = {"time": lt, "stage": "record", "kinetic_J": ke, "power_kW": 3.0, "angle_all_deg": 60.0}
    pd.DataFrame(log).to_csv(run_dir / "mill_log.csv", index=False)
    lacey = {"frame": range(n_frames), "time": times, "lacey": 0.9, "cells": 4}
    pd.DataFrame(lacey).to_csv(run_dir / "analysis" / "lacey.csv", index=False)
    radial = [
        {"frame": k, "time": t, "layer": "all", "bin": b, "bin_center": 0.05 + 0.1 * b}
        | {"fraction_large": 0.2, "n_particles": 5}
        for k, t in enumerate(times)
        for b in range(12)
    ]
    pd.DataFrame(radial).to_parquet(run_dir / "analysis" / "radial_fraction.parquet", index=False)
    return run_dir


def write_frame(path, ids, xyz, r=None, v=None):
    """Write one parquet frame with ``id``, ``x``, ``y``, ``z``, ``vx``, ``vy``, ``vz`` (and ``r``) columns.

    Args:
        path: Destination parquet path.
        ids: Particle ids, length ``N``.
        xyz: Positions of shape ``(N, 3)``.
        r: Optional radii, length ``N``; the ``r`` column is omitted if ``None``.
        v: DEM velocities of shape ``(N, 3)``; zeros if ``None``. Every frame
            carries velocity columns, as real DEM exports do.
    """
    columns = {"id": ids, "x": xyz[:, 0], "y": xyz[:, 1], "z": xyz[:, 2]}
    if r is not None:
        columns["r"] = r
    if v is None:
        v = np.zeros_like(xyz)
    columns.update(vx=v[:, 0], vy=v[:, 1], vz=v[:, 2])
    pd.DataFrame(columns).to_parquet(path, index=False)


def write_frames(frames_dir, n_frames, *, seed=0, start_idx=0, prefix="frame"):
    """Write ``n_frames`` frames of 8 bidisperse particles in linear motion.

    Four particles have radius 0.1 and four 0.2; positions start uniform in
    ``[-1, 1)`` and advance by a random velocity times 0.05 s per frame.

    Args:
        frames_dir: Destination directory (created if missing).
        n_frames: Number of frames to write.
        seed: RNG seed for initial positions and velocities.
        start_idx: Index of the first frame in the file names.
        prefix: File-name prefix, e.g. ``"frame"`` or ``"pred_frame"``.

    Returns:
        tuple: ``(ids, r)`` shared by every frame written.
    """
    frames_dir.mkdir(parents=True, exist_ok=True)
    ids = np.arange(8)
    r = np.array([0.1] * 4 + [0.2] * 4)
    rng = np.random.default_rng(seed)
    pos0 = rng.uniform(-1, 1, size=(8, 3))
    v = rng.normal(0, 0.1, size=(8, 3))
    dt = 0.05
    for step in range(n_frames):
        idx = start_idx + step
        write_frame(frames_dir / f"{prefix}_{idx:05d}.parquet", ids, pos0 + step * v * dt, r, v=v)
    return ids, r


def metrics_config(tmp_path, with_pred):
    """Build a config over 3 fresh GT frames, plus 2 predicted frames if ``with_pred``.

    Args:
        tmp_path: Scratch directory (pytest's ``tmp_path``).
        with_pred: If ``True``, also write predicted frames numbered from 10.

    Returns:
        ExperimentConfig: Config whose metrics grid puts every particle in one cell.
    """
    data_dir = tmp_path / "data"
    write_frames(data_dir, n_frames=3, seed=0)

    out_dir = tmp_path / "out"
    if with_pred:
        write_frames(
            out_dir / "pred_frames", n_frames=2, seed=1, start_idx=10, prefix="pred_frame"
        )

    return ExperimentConfig(
        data_dir=data_dir,
        prediction=PredictionOptions(pred_out_dir=out_dir),
        metrics=MetricsOptions(
            cell_size=100.0,
            min_particles_per_cell=2,
            metrics_dt=0.05,
            n_radial_bins=2,
            n_axial_bins=2,
        ),
    )


def processed_datasets(tmp_path, snapshot_times_s=()):
    """Run the data-processing stage on 2 RMIC + 2 SIC synthetic runs (T 4 s, 10 s each).

    Args:
        tmp_path: Scratch directory (pytest's ``tmp_path``).
        snapshot_times_s: Snapshot times (s) for both conditions' bands.

    Returns:
        dict: The stage summary, plus ``runs`` (run directories per condition).
    """
    from pm_dem_sm.config import ProcessingOptions
    from pm_dem_sm.data_processing.run_data_processing import process_datasets

    runs = {
        condition: [
            str(
                write_dataset_run(
                    tmp_path / f"{condition}_s{i}",
                    n_small=400,
                    n_large=100,
                    duration_s=10.0,
                    period_s=4.0,
                    seed=i + (10 if condition == "sic" else 0),
                )
            )
            for i in range(2)
        ]
        for condition in ("rmic", "sic")
    }
    opts = ProcessingOptions(
        rmic_runs=runs["rmic"],
        sic_runs=runs["sic"],
        processed_dir=tmp_path / "processed",
        name_prefix="t",
        window_start_s=1.0,
        period_start_s=1.0,
        period_end_s=9.0,
        sic_reference_span_s=1.0,
        rmic_snapshot_times_s=list(snapshot_times_s),
        sic_snapshot_times_s=list(snapshot_times_s),
    )
    summary = process_datasets(ExperimentConfig(processing=opts))
    summary["runs"] = runs
    return summary
