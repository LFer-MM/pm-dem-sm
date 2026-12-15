"""Lacey index without the cap at 1 for the five RMIC replicates, every frame.

The bands cap Lacey at 1 (C17-9); a well-mixed charge can sit slightly above
1 by sampling noise. This writes the uncapped curves with the same per-frame
function as the bands, to show how far above 1 the mixed replicates go.

Usage (repo root)::

    python scripts/experiments/seminario3/lacey_uncapped.py

Writes data/interim/seminario3/lacey_uncapped/lacey_uncapped_rmic_s<i>.csv and
reports/surrogate/seminario3/lacey_uncapped_rmic.json (min, max per replicate).
"""

from _common import MATRIX_MODELS, RUNS, WORK, mill_scale, write_report
import pandas as pd

from pm_dem_sm.data_processing import bands

if __name__ == "__main__":
    radius, r_large = mill_scale(MATRIX_MODELS / "s2_c279" / "rnnsr_rmic_s1.keras")
    out = WORK / "lacey_uncapped"
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for i in range(1, 6):
        run = RUNS / f"sag_a_dataset_rmic_s{i}"
        frames = pd.read_csv(run / "frames_index.csv")["frame"].astype(int).tolist()
        df = bands.replicate_curves(run, frames, radius, r_large)
        df[["frame", "time", "lacey"]].to_csv(out / f"lacey_uncapped_rmic_s{i}.csv", index=False)
        summary[run.name] = {"frames": len(df), "min": float(df["lacey"].min()), "max": float(df["lacey"].max())}
    print(write_report("lacey_uncapped_rmic.json", summary))
