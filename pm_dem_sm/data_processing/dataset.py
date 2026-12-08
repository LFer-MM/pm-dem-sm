"""Supervised sliding-window dataset construction for the RNN surrogate."""

from __future__ import annotations

import numpy as np

# --- Constants ---------------------------------------------------------------

#: Axes Eq. 1 is applied to: x and y, the plane of motion. Along the mill
#: axis the instantaneous velocity does not describe the motion over one
#: RNNSR step (correlation of v_z dt with the actual 0.15 s displacement
#: 0.31, against 0.97 in x; v_z dt RMS 4.6 cm against an actual 2.2 cm), so
#: subtracting it adds noise; z stays the actual position (decided
#: 2026-12-07, docs/scientific_rationale/17_data_processing.md, D7, and
#: 19_surrogate_model.md, "Pilot").
LOCAL_MEAN_AXES = (0, 1)


# --- Public functions --------------------------------------------------------


def local_mean_positions(pos, vel, dt_rnn, axes=LOCAL_MEAN_AXES):
    """Convert raw DEM positions to local mean components (Kishida et al. 2025, Eq. 1).

    ``x_bar_i^{t - dt} = x_i^t - v_i * dt_RNN``: the displacement implied by
    each particle's instantaneous DEM velocity (its local variability
    component) is subtracted, leaving the local mean component the RNN learns.
    Applied on ``axes`` only (:data:`LOCAL_MEAN_AXES`: x and y); the other
    components are returned unchanged.

    Args:
        pos: Position tensor of shape ``(..., 3)``.
        vel: DEM velocity tensor aligned with ``pos``.
        dt_rnn: RNN time step Delta t_RNN (seconds).
        axes: Components converted.

    Returns:
        numpy.ndarray: Local mean positions, same shape and dtype as ``pos``.
    """
    out = np.array(pos, copy=True)
    for a in axes:
        out[..., a] = pos[..., a] - vel[..., a] * dt_rnn
    return out.astype(np.asarray(pos).dtype)


def build_supervised_dataset(pos, rad, frames_in):
    """Build sliding-window ``(X, y)``: ``frames_in`` steps of ``x, y, z, r`` -> next ``x, y, z``.

    Args:
        pos: Position tensor of shape ``(T, N, 3)``.
        rad: Radius tensor of shape ``(T, N, 1)``.
        frames_in: Number of input frames in each supervised window.

    Returns:
        tuple[numpy.ndarray, numpy.ndarray]: ``X`` of shape
        ``((T - frames_in) * N, frames_in, 4)`` and ``y`` of shape
        ``((T - frames_in) * N, 3)``.
    """
    Xs, Ys = [], []
    for t0 in range(pos.shape[0] - frames_in):
        t1 = t0 + frames_in
        x_seq = np.concatenate([pos[t0:t1], rad[t0:t1]], axis=-1)  # (frames_in, N, 4)
        Xs.append(np.transpose(x_seq, (1, 0, 2)))  # (N, frames_in, 4)
        Ys.append(pos[t1])  # (N, 3)
    return np.concatenate(Xs), np.concatenate(Ys)


def particle_split(radii, val_fraction=0.1, seed=0):
    """Choose the validation particles, stratified by species (C17-4, D6).

    Each particle is one time series (the GRU sees only its own history), so
    validation holds out **whole particles**: every window of a validation
    particle is unseen in training. ``round(val_fraction * n)`` particles of
    each radius are drawn with a fixed seed.

    Args:
        radii: Radius of each particle, in the particle order of the arrays.
        val_fraction: Fraction of each species held out.
        seed: RNG seed.

    Returns:
        numpy.ndarray: Boolean mask, True for validation particles.
    """
    radii = np.round(np.asarray(radii, float), 9)
    rng = np.random.default_rng(seed)
    mask = np.zeros(len(radii), bool)
    for value in np.unique(radii):
        members = np.flatnonzero(radii == value)
        n_val = int(round(val_fraction * len(members)))
        mask[rng.choice(members, size=n_val, replace=False)] = True
    return mask


def split_by_particle(X, y, val_mask):
    """Split the samples of :func:`build_supervised_dataset` by particle.

    Samples are laid out window by window, ``N`` particles each, so sample
    ``s`` belongs to particle ``s % N``.

    Args:
        X: Inputs, first axis samples.
        y: Targets aligned with ``X``.
        val_mask: Per-particle validation mask from :func:`particle_split`.

    Returns:
        tuple: ``(X_train, y_train, X_val, y_val)``.
    """
    n = len(val_mask)
    if len(X) % n:
        raise ValueError(f"{len(X)} samples are not a whole number of windows of {n} particles")
    sample_val = np.tile(np.asarray(val_mask, bool), len(X) // n)
    return X[~sample_val], y[~sample_val], X[sample_val], y[sample_val]


def train_test_split(X, y, val_fraction=0.1, seed=0):
    """Shuffle and split arrays into train/validation subsets.

    Superseded by :func:`particle_split` / :func:`split_by_particle` (C17-4):
    a split by sample puts a particle's near-identical windows on both sides.
    Kept until training reads the processed datasets (phase 7).

    Args:
        X: Feature array (first axis is samples).
        y: Target array aligned with ``X``.
        val_fraction: Fraction of samples reserved for validation.
        seed: RNG seed for the shuffle.

    Returns:
        tuple: ``(X_train, y_train, X_val, y_val)``.
    """
    idx = np.arange(X.shape[0])
    np.random.default_rng(seed).shuffle(idx)
    split = int((1.0 - val_fraction) * len(idx))
    tr, te = idx[:split], idx[split:]
    return X[tr], y[tr], X[te], y[te]
