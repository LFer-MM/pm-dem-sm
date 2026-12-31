"""RNNSR training (Step 3): trains the GRU and fits the SR model on one processed dataset.

Reads a training dataset of the data-processing stage
(``config.training.dataset_dir``: ``samples.npz``, ``window.npz``,
``manifest.json``) and writes, side by side, ``<model>.keras`` (the GRU),
``<model>.history.json``, ``<model>.sr.npz`` (the SR model, fitted on the
same window's raw positions and DEM velocities on the mill-anchored grid)
and ``<model>.meta.json``: everything prediction needs (scaling constants,
time step, frame stride, seed frames) and the provenance (dataset, seeds,
code commit). Decisions: docs/scientific_rationale/19_surrogate_model.md.
"""

from __future__ import annotations

import json
from pathlib import Path
import time

import numpy as np

from ..config import ExperimentConfig
from ..data_processing.scaling import MillScale
from ..provenance import provenance, write_json
from .rnn.training import seed_everything, train_and_save_rnn
from .sr.fitting import fit_and_save_sr, mill_sr_grid


def meta_path_for(model_path) -> Path:
    """Where the metadata of a saved model lives: ``<model stem>.meta.json``."""
    return Path(model_path).with_suffix(".meta.json")


def load_meta(model_path) -> dict:
    """Read the metadata written next to a trained model.

    Raises:
        FileNotFoundError: If the model has no ``.meta.json`` (not trained on
            a processed dataset).
    """
    path = meta_path_for(model_path)
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found: train the model on a processed dataset first")
    return json.loads(path.read_text(encoding="utf-8"))


def train_and_save(config: ExperimentConfig):
    """Train the GRU and fit the SR model on ``config.training.dataset_dir``; save both.

    Args:
        config: Pipeline settings (``training``, ``stochastic``, ``model_path``).

    Returns:
        tuple: ``(model, history)`` -- the trained
        :class:`~pm_dem_sm.model.rnn.model.RNNModel` and the Keras
        ``History`` object.

    Raises:
        ValueError: If ``training.dataset_dir`` is not set.
    """
    train = config.training
    if train.dataset_dir is None:
        raise ValueError(
            "training.dataset_dir is not set: point it at a processed training dataset"
        )
    ds = Path(train.dataset_dir)
    manifest = json.loads((ds / "manifest.json").read_text(encoding="utf-8"))
    t0 = time.perf_counter()

    seed_everything(train.train_seed)
    with np.load(ds / "samples.npz") as samples:
        model, history = train_and_save_rnn(samples, config)
    with np.load(ds / "window.npz") as window:
        scale = MillScale.from_dict(manifest["mill_scale"])
        cell, origin = mill_sr_grid(scale.radius_m, scale.depth_m, config)
        sr = fit_and_save_sr(window["pos"], window["vel"], config, cell, origin)

    losses = {k: [float(v) for v in vals] for k, vals in history.history.items()}
    meta = {
        "kind": "rnnsr_model",
        **provenance(),
        "train_seconds": time.perf_counter() - t0,
        "dataset_dir": str(ds),
        "dataset": {
            "condition": manifest["condition"],
            "source_run": manifest["source_run"],
            "dem_seed": manifest["source_seed"],
            "code_commit": manifest["code_commit"],
            "created_utc": manifest["created_utc"],
        },
        "mill_scale": manifest["mill_scale"],
        "end_walls": scale.end_walls,
        "time_step": manifest["time_step"],
        "frames": manifest["frames"],
        "training": {
            "train_seed": train.train_seed,
            "early_stopping": train.early_stopping,
            "patience": train.patience,
            "max_updates": train.max_updates,
            "epochs_run": len(losses.get("loss", [])),
            "best_epoch": int(np.argmin(losses["val_loss"])) + 1
            if losses.get("val_loss")
            else None,
            "best_val_loss": min(losses["val_loss"]) if losses.get("val_loss") else None,
            "epochs": train.epochs,
            "batch_size": train.batch_size,
            "learning_rate": train.learning_rate,
            "gru_units": train.gru_units,
            "dense_units": train.dense_units,
            "final_loss": losses.get("loss", [None])[-1],
            "final_val_loss": losses.get("val_loss", [None])[-1],
        },
        "sr": {
            "cell_size_m": np.atleast_1d(sr.cell_size).tolist(),
            "origin_m": np.asarray(sr.origin).tolist(),
            "cells": len(sr.sigma_by_cell),
            "min_particles_per_cell": config.stochastic.velocity_min_particles_per_cell,
        },
    }
    write_json(meta_path_for(config.model_path), meta)
    print(f"Saved model metadata to: {meta_path_for(config.model_path)}")
    return model, history
