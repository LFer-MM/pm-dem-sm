"""Tests for supervised sliding-window dataset construction."""

from __future__ import annotations

import numpy as np
import pytest

from pm_dem_sm.data_processing.dataset import (
    build_supervised_dataset,
    local_mean_positions,
    particle_split,
    split_by_particle,
    train_test_split,
)


def test_build_supervised_dataset_shapes():
    T, N, frames_in = 5, 3, 2
    pos = np.arange(T * N * 3, dtype=np.float32).reshape(T, N, 3)
    rad = np.ones((T, N, 1), dtype=np.float32)

    X, y = build_supervised_dataset(pos, rad, frames_in)

    assert X.shape == ((T - frames_in) * N, frames_in, 4)
    assert y.shape == ((T - frames_in) * N, 3)


def test_build_supervised_dataset_targets_match_next_frame():
    T, N, frames_in = 3, 2, 2
    pos = np.arange(T * N * 3, dtype=np.float32).reshape(T, N, 3)
    rad = np.zeros((T, N, 1), dtype=np.float32)

    X, y = build_supervised_dataset(pos, rad, frames_in)

    # Only one window (t0=0, t1=2): targets should be pos[2].
    assert np.allclose(y, pos[2])
    # Each window's last input frame should be pos[1] (x, y, z only).
    assert np.allclose(X[:, -1, :3], pos[1])


def test_local_mean_positions_subtracts_velocity_displacement():
    pos = np.ones((2, 3, 3), dtype=np.float32)
    vel = np.full((2, 3, 3), 2.0, dtype=np.float32)

    out = local_mean_positions(pos, vel, dt_rnn=0.05)

    # Eq. 1 in x, y: x_bar = x - v * dt_RNN = 1 - 2 * 0.05; z unchanged
    assert out.dtype == np.float32
    assert np.allclose(out[..., :2], 0.9)
    assert np.allclose(out[..., 2], 1.0)
    assert np.allclose(local_mean_positions(pos, vel, 0.05, axes=(0, 1, 2)), 0.9)


def test_train_test_split_sizes_and_reproducible_with_seed():
    X = np.arange(20).reshape(10, 2)
    y = np.arange(10)

    Xtr1, ytr1, Xval1, yval1 = train_test_split(X, y, val_fraction=0.2, seed=0)
    assert Xtr1.shape[0] == 8
    assert Xval1.shape[0] == 2

    Xtr2, ytr2, Xval2, yval2 = train_test_split(X, y, val_fraction=0.2, seed=0)
    assert np.array_equal(ytr1, ytr2)
    assert np.array_equal(yval1, yval2)


def test_particle_split_is_stratified_and_reproducible():
    radii = np.array([0.03] * 170 + [0.07] * 30)
    mask = particle_split(radii, 0.1, seed=0)
    assert mask[:170].sum() == 17
    assert mask[170:].sum() == 3
    assert np.array_equal(mask, particle_split(radii, 0.1, seed=0))
    assert not np.array_equal(mask, particle_split(radii, 0.1, seed=1))


def test_split_by_particle_keeps_every_window_of_a_particle_together():
    T, N, n_in = 20, 10, 15
    pos = np.random.default_rng(0).normal(size=(T, N, 3)).astype(np.float32)
    rad = np.tile(np.array([0.03] * 8 + [0.07] * 2, np.float32)[None, :, None], (T, 1, 1))
    X, y = build_supervised_dataset(pos, rad, n_in)
    val = np.zeros(N, bool)
    val[[2, 9]] = True
    Xtr, ytr, Xval, yval = split_by_particle(X, y, val)
    assert len(Xval) == 2 * (T - n_in) and len(Xtr) == 8 * (T - n_in)
    # every validation target is particle 2's or particle 9's, never a training particle's
    val_targets = {tuple(row) for row in yval.round(5)}
    assert val_targets == {tuple(pos[t, i].round(5)) for t in range(n_in, T) for i in (2, 9)}
    assert not val_targets & {tuple(row) for row in ytr.round(5)}


def test_split_by_particle_rejects_a_mask_of_the_wrong_length():
    X = np.zeros((10, 15, 4))
    with pytest.raises(ValueError, match="whole number of windows"):
        split_by_particle(X, np.zeros((10, 3)), np.zeros(3, bool))
