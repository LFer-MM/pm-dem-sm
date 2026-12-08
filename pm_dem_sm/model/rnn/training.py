"""GRU training: fits the GRU and persists it with its loss history (TensorFlow imported lazily).

Training reads the processed samples of the data-processing stage
(``samples.npz``: local-mean positions in mill radii, 15 -> 1 windows, the
validation particles flagged), so Eq. 1, the scaling and the particle split
are fixed there (docs/scientific_rationale/17_data_processing.md, D6-D8).
The network and settings are Kishida et al. (2025), Table 1; training is
deterministic for a given ``train_seed`` (topic 19, M5).

No rendering happens here. ``train_and_save_rnn`` persists ``history.history``
to a ``<model_path stem>.history.json`` sibling of the saved model, so the
loss curve survives a ``do_train``-only run;
:func:`pm_dem_sm.visualization.training_curves.plot_training_history`
reads that file, gated by ``ExperimentConfig.do_visualization``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from ...config import ExperimentConfig
from .model import RNNModel


def seed_everything(train_seed: int) -> None:
    """Make TensorFlow training deterministic for ``train_seed`` (weights, batch order)."""
    import tensorflow as tf

    tf.keras.utils.set_random_seed(int(train_seed))
    tf.config.experimental.enable_op_determinism()


def max_epochs(n_train: int, batch_size: int, max_updates: int) -> int:
    """Epochs that fit in ``max_updates`` gradient updates (at least 1)."""
    per_epoch = max(1, math.ceil(n_train / batch_size))
    return max(1, max_updates // per_epoch)


def train_and_save_rnn(samples, config: ExperimentConfig):
    """Train the GRU on processed samples; save it and its loss history.

    Args:
        samples: Mapping with ``X`` ``(S, frames_in, 4)``, ``y`` ``(S, 3)``
            and ``sample_val`` ``(S,)`` (validation particles), e.g. the
            loaded ``samples.npz``.
        config: Pipeline settings (``training``, ``model_path``).

    Returns:
        tuple: ``(model, history)`` -- the trained
        :class:`~pm_dem_sm.model.rnn.model.RNNModel` and the Keras
        ``History`` object.
    """
    train = config.training
    X = np.asarray(samples["X"], dtype=np.float32)
    y = np.asarray(samples["y"], dtype=np.float32)
    val = np.asarray(samples["sample_val"], dtype=bool)

    model = RNNModel.build(
        X.shape[1],
        n_features=X.shape[-1],
        gru_units=train.gru_units,
        dense_units=train.dense_units,
        learning_rate=train.learning_rate,
    )
    model.network.summary()

    n_train, n_val = int((~val).sum()), int(val.sum())
    print(f"Fitting GRU surrogate ({n_train} training / {n_val} validation samples)...")
    epochs, callbacks = train.epochs, []
    if train.early_stopping:
        import tensorflow as tf

        epochs = max_epochs(n_train, train.batch_size, train.max_updates)
        callbacks.append(
            tf.keras.callbacks.EarlyStopping(
                monitor="val_loss", patience=train.patience, restore_best_weights=True
            )
        )
        print(f"Early stopping on val_loss (patience {train.patience}, at most {epochs} epochs)")
    history = model.network.fit(
        X[~val],
        y[~val],
        validation_data=(X[val], y[val]),
        epochs=epochs,
        batch_size=train.batch_size,
        callbacks=callbacks,
        verbose=2,
    )

    save_path = Path(config.model_path)
    if save_path.suffix != ".keras":
        save_path = save_path.with_suffix(".keras")
    model.save(save_path)
    print(f"Saved model to: {save_path}")

    history_path = save_path.with_suffix(".history.json")
    history_path.write_text(json.dumps(history.history), encoding="utf-8")
    print(f"Saved training history to: {history_path}")

    return model, history
