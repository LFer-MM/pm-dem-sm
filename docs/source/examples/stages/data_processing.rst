Data processing
===============

:mod:`pm_dem_sm.data_processing` turns DEM run folders into processed
training datasets and reference bands, and frames into a supervised dataset
for the GRU.

Processed datasets and reference bands
--------------------------------------

The pipeline's ``do_process`` stage
(:func:`~pm_dem_sm.data_processing.run_data_processing.process_datasets`)
turns the five DEM replicates of each initial condition into the files the
surrogate is trained and judged with
(``docs/scientific_rationale/17_data_processing.md``). The DEM runs already
hold parquet frames (the DEM stage converts them), so nothing is copied:

.. code-block:: python

   from pm_dem_sm import ExperimentConfig
   from pm_dem_sm.config import ProcessingOptions
   from pm_dem_sm.data_processing.run_data_processing import process_datasets

   cfg = ExperimentConfig(processing=ProcessingOptions())  # SAG_A production runs
   summary = process_datasets(cfg)
   summary["time_step"]  # stride 3 frames = 0.15 s: 4 % of T ~4.4 s
   summary["rmic"]["chosen_run"], summary["rmic"]["ranking"]

It measures the trajectory period T and the time step
(:mod:`~pm_dem_sm.data_processing.period`), gates every frame of every run
(:mod:`~pm_dem_sm.data_processing.integrity`), ranks the replicates on the
training window and builds the bands (:mod:`~pm_dem_sm.data_processing.bands`),
and writes, per condition, ``<prefix>_train_<condition>_s<seed>/``
(``window.npz``, ``samples.npz`` in mill radii
(:mod:`~pm_dem_sm.data_processing.scaling`), split by particle, and
``manifest.json``) and ``<prefix>_band_<condition>/`` (``band.parquet``,
``manifest.json``). If the top-ranked replicate is refused, the stage stops
and names the next one; set ``processing.rmic_replacement`` (or
``sic_replacement``) to train on it. From the command line:
``pm-dem-sm ml-pipeline --config <json>`` with ``"do_process": true`` and a
``"processing"`` object (the run lists are set in JSON only).

Two options are for experiments, not the base method (topic 19): with
``processing.pool_replicates`` set, the stage also writes
``<prefix>_train_<condition>_pooled/``, the training window of every
accepted replicate in one dataset (same frames, scaling and split; the
single-run folders are written as before), or call
:func:`~pm_dem_sm.data_processing.run_data_processing.write_pooled_training`
on an already processed folder. ``processing.period_fraction`` below 0.04
gives a shorter RNNSR step (0.025 -> 2 frames = 0.10 s); write such a set
to its own ``processed_dir``, since its window, seed frames and bands all
change.

The gate on its own:

.. code-block:: python

   from pm_dem_sm.data_processing import integrity

   report = integrity.check_run(
       "data/raw/yade_runs/sag_a_dataset_rmic_s1", "rmic", 6.0, 9.0
   )
   report["passed"], report["checks"]["interval"]["value"]["joins"]

Loading frames
--------------

.. code-block:: python

   from pm_dem_sm.data_processing import frames as data_io

   paths = data_io.sorted_frame_files(
       "data/processed/sic_dataset_20s_dt0p0001_parquet", "frame_*.parquet"
   )
   df = data_io.load_frame(paths[0], ["id", "x", "y", "z", "r"])

``sorted_frame_files`` sorts by file name, so zero-padded frame indices keep
time order. ``load_frame`` sorts rows by ``id``, so ``id`` must be among the
requested columns.

Building the supervised dataset
-------------------------------

What ``train_and_save`` does before fitting: stack every frame, cut sliding
windows of ``frames_in`` steps, and split off a validation set.

.. figure:: ../_images/sliding_window.png
   :alt: Twenty frames, from which five overlapping windows of fifteen input
         frames are cut, each followed by its one-frame target.
   :width: 100%

   With the 20-frame reference window and ``frames_in=15``, every particle
   gives 5 windows, one frame apart.

.. code-block:: python

   from pm_dem_sm.config import FEATURE_COLS
   from pm_dem_sm.data_processing import dataset as data_ds
   from pm_dem_sm.data_processing import frames as data_io

   pos, rad, ids = data_io.load_frames_stacked(
       "data/processed/sic_training_dataset_3s_4s_parquet",
       pattern="frame_*.parquet",
       feature_cols=FEATURE_COLS,
   )
   # pos: (T, N, 3)   rad: (T, N, 1)   ids: (N,)

   # Eq. 1: train on local mean components x - v * dt_RNN, not raw positions
   vel = data_io.load_velocities_stacked("data/processed/sic_training_dataset_3s_4s_parquet")
   pos = data_ds.local_mean_positions(pos, vel, dt_rnn=0.05)

   X, y = data_ds.build_supervised_dataset(pos, rad, frames_in=15)
   # X: ((T - 15) * N, 15, 4) windows of local-mean x, y, z, and r
   # y: ((T - 15) * N, 3)     the next local-mean x, y, z

   X_train, y_train, X_val, y_val = data_ds.train_test_split(X, y, val_fraction=0.1, seed=0)
