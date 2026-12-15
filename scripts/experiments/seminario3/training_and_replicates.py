"""One-step training loss of the matrix models and single run vs pooled replicates.

Reads, without running anything:

- the training histories of the 0.10 s, 0.28 m models (single run ``s2_c279``
  and five pooled replicates ``pooled_s2_c279``): epochs, best epoch, MSE on
  training and validation at the best epoch (scaled coordinates, positions
  divided by the mill radius) and the validation RMSE in centimetres;
- the matrix rows of both folders (``reports/surrogate/matrix/``): verdict,
  Lacey error, last ball speed and granular temperature relative to the DEM,
  per case.

Usage (repo root)::

    python scripts/experiments/seminario3/training_and_replicates.py
"""

import json
import math

from _common import MATRIX_MODELS, mill_scale, write_report

from pm_dem_sm.config import REPO_ROOT

TAGS = ("s2_c279", "pooled_s2_c279")


def history(tag: str, model: str) -> dict:
    """Summarize one training history."""
    path = MATRIX_MODELS / tag / f"{model}.history.json"
    h = json.loads(path.read_text())
    h = h.get("history", h)
    loss, val = h["loss"], h["val_loss"]
    best = min(range(len(val)), key=val.__getitem__)
    radius, _ = mill_scale(MATRIX_MODELS / tag / f"{model}.keras")
    return {
        "epochs": len(loss),
        "best_epoch": best + 1,
        "mse_train": loss[best],
        "mse_val": val[best],
        "mse_val_first_epoch": val[0],
        "rmse_val_cm": math.sqrt(val[best]) * radius * 100,
    }


def matrix(tag: str) -> dict:
    """Return the matrix rows of one folder, keyed by case."""
    rows = json.loads((REPO_ROOT / "reports" / "surrogate" / "matrix" / f"{tag}.json").read_text())
    out = {}
    for r in rows:
        out[f"case{r['case']}"] = {
            "passed": r["verdict"],
            "lacey_rel_error": r["lacey_rel_error"],
            "lacey_share_inside": r["lacey_share_inside"],
            "ball_speed_ratio_last": r["ball_speed"][-1] / r["ball_speed_dem"][-1],
            "granular_t_ratio_last": r["granular_t"][-1] / r["granular_t_dem"][-1],
        }
    return out


if __name__ == "__main__":
    res = {
        tag: {
            "training": {m: history(tag, m) for m in ("rnnsr_rmic_s1", "rnnsr_sic_s4")},
            "matrix": matrix(tag),
        }
        for tag in TAGS
    }
    print(write_report("training_and_replicates.json", res))
