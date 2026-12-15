# Seminario 3 analyses (read-only checks of the matrix models)

Small analyses made while preparing the Seminario 3 presentation
(2026-12-10). They are **not part of the pipeline**: nothing in `pm_dem_sm/`
or `configs/` is changed, and the production code is only imported. They
read the matrix models (`models/matrix/s2_c279`, `models/matrix/pooled_s2_c279`:
Delta t_RNN 0.10 s, SR cell 0.279 m) and the DEM runs, and write small JSON
summaries to `reports/surrogate/seminario3/`; any predicted frames go to
`data/interim/seminario3/`. Findings and how they are used:
`docs/scientific_rationale/19_surrogate_model.md`, "Working setting and
Seminario 3 checks (2026-12-14)".

| Script | What it does | Runs predictions? |
|---|---|---|
| `training_and_replicates.py` | One-step training loss (MSE on scaled positions, best epoch, validation RMSE in cm) of the single-run and pooled 0.10 s models, and the matrix rows of both side by side, per case | No |
| `computing_speed_threads.py` | Re-runs the predictions of cases 1 and 2 with TensorFlow on 10 threads (the DEM's count; the matrix timed 24) and recomputes the two speed ratios; checks the frames match the saved ones. `--summary` only recomputes from earlier outputs | Yes (~2.5 min) |
| `startup_diagnosis.py` | Why the forecast of the segregated target starts below the DEM: Lacey of the seed frame after Eq. 1 and of the first 4 steps with and without SR; which coordinates lower it; first-step error per radial zone and species | Yes (16 x 4 steps per model folder) |
| `lacey_uncapped.py` | Lacey without the cap at 1 for the five RMIC replicates, every frame | No |

`_common.py` holds the repo-relative paths (through `pm_dem_sm.config`, so
`data/` and `models/` resolve through their links to the USB SSD) and the
four cases.

## Commands (repo root)

```bash
PYTHONPATH=. .venv/bin/python scripts/experiments/seminario3/training_and_replicates.py
PYTHONPATH=. .venv/bin/python scripts/experiments/seminario3/lacey_uncapped.py
PYTHONPATH=. .venv/bin/python scripts/experiments/seminario3/startup_diagnosis.py  # s2_c279 pooled_s2_c279
PYTHONPATH=. .venv/bin/python scripts/experiments/seminario3/computing_speed_threads.py  # cases 1 2
```

The USB SSD must be mounted (`/mnt/pher`), and a new worktree needs the
`data` and `models` links (see `AGENTS.md`).
