"""Computing speed of the single-run 0.10 s model with the predictions on 10 threads.

The matrix evaluation (``evaluation.json`` of ``s2_c279``) timed the surrogate
prediction on the 24 host threads, while the DEM ran on 10. This re-runs the
prediction of cases 1 (20 s) and 2 (85 s) with TensorFlow limited to 10
intra-op threads, checks that the frames match the saved ones, and recomputes
both speed ratios with the 10-thread prediction time:

- prediction only: DEM time for the predicted span / surrogate prediction time;
- all steps: full DEM run / (short DEM run + processing + training + prediction).

Case 2's DEM time is estimated from its rate (``dem_estimated`` in the
evaluation), as in the matrix. Usage (repo root)::

    python scripts/experiments/seminario3/computing_speed_threads.py [1 2]
    python scripts/experiments/seminario3/computing_speed_threads.py --summary
"""

import json
import shutil
import sys

import numpy as np
import pandas as pd
import tensorflow as tf

tf.config.threading.set_intra_op_parallelism_threads(10)
tf.config.threading.set_inter_op_parallelism_threads(1)

from _common import CASES, MATRIX_MODELS, MATRIX_PRED, RUNS, WORK, write_report  # noqa: E402

from pm_dem_sm.config import ExperimentConfig  # noqa: E402
from pm_dem_sm.model import prediction  # noqa: E402

MODEL_DIR = MATRIX_MODELS / "s2_c279"
OUT = WORK / "threads10"


def run(case: int) -> None:
    """Re-run the prediction of one case on 10 threads."""
    model, target = CASES[case]
    od = OUT / f"case{case}"
    shutil.rmtree(od, ignore_errors=True)
    cfg = ExperimentConfig().with_overrides(
        model_path=MODEL_DIR / f"{model}.keras", target_run=RUNS / target, pred_out_dir=od, sr_seed=0
    )
    cfg.stochastic.enabled = True
    cfg.prediction.autoregressive = True
    prediction.predict_frames(cfg)


def summary(cases) -> dict:
    """Recompute the speed ratios from the 10-thread manifests and the matrix evaluations."""
    rows = {}
    for case in cases:
        ref = MATRIX_PRED / "s2_c279" / f"case{case}_sr0"
        ev = json.loads((ref / "evaluation.json").read_text())["computing_speed"]
        man = json.loads((OUT / f"case{case}" / "manifest.json").read_text())
        p10 = man["predict_seconds"]
        all10 = ev["surrogate_all_steps_s"] - ev["surrogate_predict_s"] + p10
        last = sorted((ref / "pred_frames").glob("*.parquet"))
        diff = None
        if last:
            a = pd.read_parquet(last[-1])
            b = pd.read_parquet(OUT / f"case{case}" / "pred_frames" / last[-1].name)
            diff = float(np.abs(a[["x", "y", "z"]].to_numpy() - b[["x", "y", "z"]].to_numpy()).max())
        rows[f"case{case}"] = {
            "dem_predicted_span_s": ev["dem_predicted_span_s"],
            "dem_full_run_s": ev["dem_full_run_s"],
            "dem_estimated": ev["dem_estimated"],
            "predict_s_24_threads": ev["surrogate_predict_s"],
            "predict_s_10_threads": p10,
            "all_steps_s_10_threads": all10,
            "speed_prediction_only_10": ev["dem_predicted_span_s"] / p10,
            "speed_all_steps_10": ev["dem_full_run_s"] / all10,
            "max_position_diff_vs_saved_m": diff,
        }
    return rows


if __name__ == "__main__":
    args = sys.argv[1:]
    cases = [int(a) for a in args if a.isdigit()] or [1, 2]
    if "--summary" not in args:
        for c in cases:
            run(c)
    print(write_report("computing_speed_10_threads.json", summary(cases)))
