"""Why the forecast of the segregated target (cases 2 and 4) starts below the DEM.

At the first predicted frame (8.1 s) the Lacey index of the segregated target
drops below the DEM's. Three checks, on the first predicted steps:

1. Lacey of the DEM at 8.0 and 8.1 s, of the seed frame converted to local
   mean positions (Kishida Eq. 1) and of the first 4 predicted steps of each
   model, with and without the SR random motion: tells whether the drop
   comes from the seed conversion, the SR noise or the network.
2. Which coordinates of the first step lower the index: the predicted frame
   with x, y or z replaced by the DEM's, and the first-step error per
   species.
3. The first-step error in x, y per radial zone, with the ball share of each
   zone: in the segregated charge the zones hold different species, so a
   zone-dependent error moves the species differently.

Usage (repo root)::

    python scripts/experiments/seminario3/startup_diagnosis.py [s2_c279 pooled_s2_c279]

Predictions in data/interim/seminario3/startup/<models>/, summary in
reports/surrogate/seminario3/startup_<models>.json.
"""

import shutil
import sys

from _common import CASES, MATRIX_MODELS, RUNS, WORK, dem_frame, frame_time, mill_scale, write_report
import numpy as np
import pandas as pd

from pm_dem_sm.config import ExperimentConfig
from pm_dem_sm.data_processing import bands
from pm_dem_sm.data_processing.dataset import local_mean_positions
from pm_dem_sm.model import prediction

SEED, FIRST = 160, 162  # 8.0 s (last fed DEM frame) and 8.1 s (first predicted)
TARGETS = sorted({t for _, t in CASES.values()})
MODELS = sorted({m for m, _ in CASES.values()})
ZONES = ((0.0, 3.5), (3.5, 4.5), (4.5, 5.0), (5.0, 5.5))


def predict(model_dir, model, target, sr, out):
    """Predict 4 steps from the seed frame and return the predicted frames."""
    shutil.rmtree(out, ignore_errors=True)
    cfg = ExperimentConfig().with_overrides(
        model_path=model_dir / f"{model}.keras", target_run=RUNS / target, pred_out_dir=out, sr_seed=0
    )
    cfg.stochastic.enabled = sr
    cfg.prediction.predict_until_end = False
    cfg.prediction.max_steps = 4
    prediction.predict_frames(cfg)
    files = sorted((out / "pred_frames").glob("*.parquet"))
    return [pd.read_parquet(f).sort_values("id").reset_index(drop=True) for f in files]


def main(tag: str) -> None:
    """Run the three checks for one model folder of the matrix."""
    model_dir = MATRIX_MODELS / tag
    radius, r_large = mill_scale(model_dir / f"{MODELS[0]}.keras")

    def lacey(df):
        return float(bands.frame_metrics(df, radius, r_large)[0])

    res = {"models": tag}
    for target in TARGETS:
        seed, first = dem_frame(target, SEED), dem_frame(target, FIRST)
        dt = frame_time(target, FIRST) - frame_time(target, SEED)
        lm = seed.copy()
        lm[["x", "y", "z"]] = local_mean_positions(
            seed[["x", "y", "z"]].to_numpy(), seed[["vx", "vy", "vz"]].to_numpy(), dt
        )
        t = {"lacey_dem_8.0": lacey(seed), "lacey_dem_8.1": lacey(first), "lacey_seed_eq1": lacey(lm)}
        big = seed["r"].to_numpy() > 0.05
        for model in MODELS:
            for sr in (True, False):
                od = WORK / "startup" / tag / f"{target}_{model}_{'sr' if sr else 'nosr'}"
                frames = predict(model_dir, model, target, sr, od)
                t[f"{model}_{'sr' if sr else 'nosr'}_lacey_steps_1_4"] = [lacey(f) for f in frames]
                if sr:
                    continue
                pr = frames[0]
                assert (pr["id"].to_numpy() == first["id"].to_numpy()).all()
                mix_xy, mix_z = pr.copy(), pr.copy()
                mix_xy[["x", "y"]] = first[["x", "y"]].to_numpy()
                mix_z["z"] = first["z"].to_numpy()
                err = pr[["x", "y", "z"]].to_numpy() - first[["x", "y", "z"]].to_numpy()
                r = np.hypot(seed["x"], seed["y"]).to_numpy()
                zones = {}
                for lo, hi in ZONES:
                    m = (r >= lo) & (r < hi)
                    zones[f"{lo}-{hi} m"] = {
                        "n": int(m.sum()),
                        "ball_share": float(big[m].mean()),
                        "mean_error_xy_cm": (err[m, :2].mean(0) * 100).round(2).tolist(),
                    }
                t[f"{model}_first_step_nosr"] = {
                    "lacey_model": lacey(pr),
                    "lacey_model_xy_from_dem": lacey(mix_xy),
                    "lacey_model_z_from_dem": lacey(mix_z),
                    "balls_mean_error_cm": (err[big].mean(0) * 100).round(2).tolist(),
                    "balls_rms_error_cm": (np.sqrt((err[big] ** 2).mean(0)) * 100).round(2).tolist(),
                    "rock_mean_error_cm": (err[~big].mean(0) * 100).round(2).tolist(),
                    "rock_rms_error_cm": (np.sqrt((err[~big] ** 2).mean(0)) * 100).round(2).tolist(),
                    "error_by_radial_zone": zones,
                }
        res[target] = t
    print(write_report(f"startup_{tag}.json", res))


if __name__ == "__main__":
    for tag in sys.argv[1:] or ["s2_c279", "pooled_s2_c279"]:
        main(tag)
