# Periodic-slice test (TEST ONLY)

A temporary test of a slice periodic along the mill axis. It is **not part
of the pipeline or the production setup**: nothing in `pm_dem_sm/` or
`configs/` is changed, and the production code is only imported. Rationale
and status: `docs/scientific_rationale/10_mill_geometry.md`, "Test options:
deeper slice, periodic slice".

## What it does

`run_periodic.py` (run with YADE) loads the settled bed of an end-wall
baseline run (its `settle` checkpoint), builds the same mill in a periodic
cell (0.6 m in z, shell diameter + 2 m in x and y), with the liner cut
into 4 pieces of 0.15 m along z and no end walls, and runs the baseline's
spin-up and record durations. It writes, in mill coordinates (axis at the
origin, 0 <= z < depth):

| File | Content |
|---|---|
| `manifest.json` | cell, liner, YADE version, durations, stage times |
| `mill_log.csv` | every 0.05 s: power (torque about the axis), kinetic energy, particles that crossed z = 0 / depth, particles through the liner, facet centres outside the cell |
| `frames/` | record frames in the production format (converted to parquet by `compare.py`) |
| `settled_bed.csv` | the starting bed |
| `checkpoints/` | end of spin-up and of record |

`compare.py` compares it with the baseline seeds and draws
`periodic_overview.png` (power, toe, shoulder, axial ball fraction and
particle count, boundary checks) and `periodic_section.png`
(cross-sections and a side view of the belly), plus `summary.json`. It
also works while the run is going.

`metrics.py` applies the production metrics (Lacey, radial ball fraction
per layer, speed and granular temperature over one RNNSR step) to the
record frames of the test and the baselines, read-only, and draws
`periodic_metrics.png` plus `metrics_summary.json`. For the periodic run
the velocity pairs use the nearest periodic image in z.

`surrogate_test.py` trains and judges one surrogate on the periodic run and
one on the end-wall baseline with the same protocol (first 3 s of the
record train, ~16 s predicted, the run itself as ground truth), using the
package's processing, training, prediction and evaluation code with
test-only adjustments for the periodic z (see its docstring); outputs in
`data/interim/periodic_slice/surrogate/` and `models/periodic_slice/`.
`ONLY_CASE=periodic REUSE_MODEL=1` re-runs one case with its trained model;
adding `Z_SHIFT=1` feeds the GRU each particle's history shifted by whole
cells (latest z in the cell) and writes `pred_sr0_zshift`.
`TRAIN_SHIFT=1` also shifts the training samples by whole cells (new model in
`models/periodic_slice/periodic_zcell`, prediction `pred_sr0_zcell`);
`PATIENCE=40` overrides the early-stopping patience; `TAG=_p40` keeps a
repeat apart from earlier results (model folder, prediction folder and
results key get the suffix). `surrogate_plot.py` draws `surrogate_metrics.png`
and `surrogate_section.png` for the cases listed in its `SHOW`.

## Commands (repo root)

```bash
# run (about 7 h with 10 threads)
yadedaily -n -x -j 10 scripts/experiments/periodic_slice/run_periodic.py \
    --baseline data/raw/yade_runs/sens_baseline --out data/interim/periodic_slice/test1

# production metrics (after the run)
PYTHONPATH=. .venv/bin/python scripts/experiments/periodic_slice/metrics.py \
    data/interim/periodic_slice/test1 reports/figures/periodic_slice \
    data/raw/yade_runs/sens_baseline data/raw/yade_runs/sens_baseline_s1 \
    data/raw/yade_runs/sens_baseline_s2

# compare and plot (any time)
PYTHONPATH=. .venv/bin/python scripts/experiments/periodic_slice/compare.py \
    data/interim/periodic_slice/test1 reports/figures/periodic_slice \
    data/raw/yade_runs/sens_baseline data/raw/yade_runs/sens_baseline_s1 \
    data/raw/yade_runs/sens_baseline_s2
```

Removing the test: delete this folder, `data/interim/periodic_slice/` and
`reports/figures/periodic_slice/`.
