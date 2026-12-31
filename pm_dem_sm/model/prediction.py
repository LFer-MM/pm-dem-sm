"""RNNSR prediction (Step 4): the GRU, the SR term and the mill boundary, step by step.

Predicts a DEM run (``config.prediction.target_run``) from its own seed
frames with a model trained by :func:`pm_dem_sm.model.training.train_and_save`
(docs/scientific_rationale/19_surrogate_model.md, M2-M5):

0. **Checks**: the target run is the model's mill (scaling constants,
   :meth:`~pm_dem_sm.data_processing.scaling.MillScale.same_mill`), and the
   mill-angle formula reproduces the run's recorded angles.
1. **Seed**: the ``frames_in`` seed frames of the model's frame plan (every
   ``stride``-th frame, ending at the training window's last frame), read
   from the target run and converted to local-mean positions with the DEM
   velocities (Eq. 1, Kishida's Eq. 13; x and y only, :data:`LOCAL_MEAN_AXES`),
   scaled into mill radii.
2. Each step to the end of the run: the GRU predicts the local mean ``x_bar``
   (unscaled back to metres); the SR term adds ``v_tilde * Delta t``
   (Eq. 4, one random generator seeded with ``sr_seed``); particles outside
   the turning liner or the end walls are moved back inside and counted
   (:class:`~pm_dem_sm.model.boundary.MillBoundary`); the frame is written
   with the run's frame number and time; the corrected positions are fed
   back (autoregressive) -- or, teacher-forced, the DEM frame is.

Writes ``pred_frames/pred_frame_<frame>.parquet`` (``id, x, y, z, r, time``),
``corrections.csv`` (per step) and ``manifest.json`` under
``prediction.pred_out_dir``.
"""

from __future__ import annotations

from collections import deque
import os
from pathlib import Path
import time

import numpy as np
import pandas as pd

from ..config import ExperimentConfig
from ..data_processing import integrity
from ..data_processing.dataset import LOCAL_MEAN_AXES, local_mean_positions
from ..data_processing.scaling import MillScale
from ..progress import track
from ..provenance import provenance, write_json
from .boundary import MillBoundary
from .rnn.loading import load_rnn
from .sr.loading import load_sr
from .training import load_meta

# --- Public classes ----------------------------------------------------------


class MillMismatch(ValueError):
    """The target run is not the mill the model was trained on."""


# --- Public functions --------------------------------------------------------


def predict_frames(config: ExperimentConfig, model=None, sr_model=None) -> dict:
    """Predict ``prediction.target_run`` from its seed frames; write the predicted frames.

    Args:
        config: Pipeline settings (``prediction``, ``stochastic``, ``model_path``).
        model: Optional :class:`~pm_dem_sm.model.rnn.model.RNNModel`; loaded
            from ``model_path`` if ``None``.
        sr_model: Optional :class:`~pm_dem_sm.model.sr.model.SRModel`; loaded
            next to ``model_path`` if ``None`` and SR is enabled.

    Returns:
        dict: The prediction manifest (also written as ``manifest.json``).

    Raises:
        ValueError: If ``target_run`` is not set.
        MillMismatch: If the target run is another mill.
        FileExistsError: If the output folder already holds predicted frames.
    """
    pred, sr_opts = config.prediction, config.stochastic
    if pred.target_run is None:
        raise ValueError("prediction.target_run is not set: point it at the DEM run to predict")
    target = Path(pred.target_run)
    meta = load_meta(config.model_path)

    scale = MillScale.from_dict(meta["mill_scale"])
    theirs = MillScale.from_run(target)
    if scale.end_walls != theirs.end_walls:
        raise MillMismatch(
            f"{target} has axial boundary {theirs.end_walls!r}; the model "
            f"{config.model_path} was trained with {scale.end_walls!r}"
        )
    if not scale.same_mill(theirs):
        raise MillMismatch(
            f"{target} is not the mill the model {config.model_path} was trained on"
        )
    scale.check_supported()
    boundary = MillBoundary.from_scenario(integrity.load_scenario(target))
    angle_check = boundary.check_record(target)

    out_dir = Path(pred.pred_out_dir)
    frames_dir = pred.pred_frames_dir
    if frames_dir.exists() and any(frames_dir.glob("pred_frame_*.parquet")):
        raise FileExistsError(
            f"{frames_dir} already holds predicted frames; use another pred_out_dir"
        )
    frames_dir.mkdir(parents=True, exist_ok=True)

    times = integrity.frame_times(target)
    stride = int(meta["time_step"]["stride"])
    dt = float(meta["time_step"]["dt_rnn_s"])
    seed_frames = [int(k) for k in meta["frames"]["seed"]]
    predicted = list(range(seed_frames[-1] + stride, len(times), stride))
    if not pred.predict_until_end:
        predicted = predicted[: pred.max_steps]

    ids, r, first = _read_frame(target, seed_frames[0])
    radius_feature = scale.radii(r).astype(np.float32)[:, None]
    window: deque = deque(maxlen=len(seed_frames))
    for k in seed_frames:
        _, _, frame = _read_frame(target, k, ids)
        window.append(
            _features(scale, local_mean_positions(frame["pos"], frame["vel"], dt), radius_feature)
        )

    if model is None:
        model = load_rnn(config.model_path)
    rng = None
    if sr_opts.enabled:
        sr_model = sr_model if sr_model is not None else load_sr(config.model_path)
        rng = np.random.default_rng(sr_opts.sr_seed)

    rows = []
    t0 = time.perf_counter()
    for step, k in enumerate(track(predicted, desc="Predicting frames", unit="frame")):
        x_in = np.stack(window, axis=1)  # (N, frames_in, 4)
        x_bar = scale.positions_inverse(model.predict(x_in, batch_size=pred.predict_batch_size))
        x = x_bar
        if rng is not None:
            x = x_bar + sr_model.sample(x_bar, rng) * dt  # Eq. 4
        x, n_radial, n_axial = boundary.correct(x, r, float(times[k]))
        pd.DataFrame(
            {"id": ids, "x": x[:, 0], "y": x[:, 1], "z": x[:, 2], "r": r, "time": float(times[k])}
        ).to_parquet(frames_dir / f"pred_frame_{k:05d}.parquet", index=False)
        rows.append(
            {
                "step": step,
                "frame": k,
                "time": float(times[k]),
                "radial": n_radial,
                "axial": n_axial,
            }
        )

        if pred.autoregressive:
            window.append(_features(scale, x, radius_feature))
        else:
            _, _, frame = _read_frame(target, k, ids)
            window.append(
                _features(
                    scale, local_mean_positions(frame["pos"], frame["vel"], dt), radius_feature
                )
            )
    seconds = time.perf_counter() - t0

    corrections = pd.DataFrame(rows, columns=["step", "frame", "time", "radial", "axial"])
    corrections.to_csv(out_dir / "corrections.csv", index=False)
    manifest = {
        "kind": "rnnsr_prediction",
        **provenance(),
        "predict_seconds": seconds,
        "model_path": str(config.model_path),
        "model": {
            "dataset_dir": meta["dataset_dir"],
            "condition": meta["dataset"]["condition"],
            "dem_seed": meta["dataset"]["dem_seed"],
            "train_seed": meta["training"]["train_seed"],
            "code_commit": meta["code_commit"],
        },
        "target_run": str(target),
        "target_dem_seed": integrity.load_scenario(target).seed,
        "autoregressive": pred.autoregressive,
        "sr_enabled": sr_opts.enabled,
        "sr_seed": sr_opts.sr_seed if sr_opts.enabled else None,
        "dt_rnn_s": dt,
        "local_mean_axes": list(LOCAL_MEAN_AXES),
        "host_threads": os.cpu_count(),
        "stride": stride,
        "seed_frames": seed_frames,
        "predicted_frames": [predicted[0], predicted[-1], len(predicted)] if predicted else [],
        "angle_check": angle_check,
        "corrections": {
            "radial_total": int(corrections["radial"].sum()),
            "axial_total": int(corrections["axial"].sum()),
            "radial_max_per_step": int(corrections["radial"].max()) if len(rows) else 0,
            "particles": int(len(ids)),
        },
    }
    write_json(out_dir / "manifest.json", manifest)
    print(f"Saved {len(predicted)} predicted frames under: {frames_dir}")
    return manifest


# --- Private helper functions ------------------------------------------------


def _read_frame(run_dir, k: int, ids=None):
    """Positions and velocities of frame ``k`` sorted by id; checks the id set."""
    df = pd.read_parquet(
        Path(run_dir) / "frames" / f"frame_{k:05d}.parquet",
        columns=["id", "x", "y", "z", "r", "vx", "vy", "vz"],
    ).sort_values("id")
    frame_ids = df["id"].to_numpy()
    if ids is not None and not np.array_equal(frame_ids, ids):
        raise ValueError(f"frame {k} of {run_dir} does not hold the seed frames' particles")
    frame = {
        "pos": df[["x", "y", "z"]].to_numpy(np.float64),
        "vel": df[["vx", "vy", "vz"]].to_numpy(np.float64),
    }
    return frame_ids, df["r"].to_numpy(np.float64), frame


def _features(scale: MillScale, xyz, radius_feature) -> np.ndarray:
    """GRU input features of one frame: positions in mill radii and the radius flag."""
    return np.concatenate([scale.positions(xyz).astype(np.float32), radius_feature], axis=1)
