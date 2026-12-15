"""Shared paths and constants for the Seminario 3 analyses (repo-relative)."""

import json
from pathlib import Path

import pandas as pd

from pm_dem_sm.config import DATA_DIR, MODELS_DIR, REPO_ROOT

RUNS = DATA_DIR / "raw" / "yade_runs"
MATRIX_MODELS = MODELS_DIR / "matrix"
MATRIX_PRED = DATA_DIR / "interim" / "predictions" / "matrix"
WORK = DATA_DIR / "interim" / "seminario3"
REPORT = REPO_ROOT / "reports" / "surrogate" / "seminario3"

# Case number -> (model trained on, target run); the four cases of topic 19.
CASES = {
    1: ("rnnsr_rmic_s1", "sag_a_dataset_rmic_s1"),
    2: ("rnnsr_rmic_s1", "sag_a_dataset_sic_s4"),
    3: ("rnnsr_sic_s4", "sag_a_dataset_rmic_s1"),
    4: ("rnnsr_sic_s4", "sag_a_dataset_sic_s4"),
}


def mill_scale(model_path: Path) -> tuple[float, float]:
    """Return (mill radius, large-particle radius) in metres from a model's meta file."""
    meta = json.loads(model_path.with_suffix(".meta.json").read_text())
    return meta["mill_scale"]["radius_m"], meta["mill_scale"]["r_large_m"]


def dem_frame(run: str, k: int) -> pd.DataFrame:
    """Read DEM frame ``k`` of a run, sorted by particle id."""
    df = pd.read_parquet(RUNS / run / "frames" / f"frame_{k:05d}.parquet")
    return df.sort_values("id").reset_index(drop=True)


def frame_time(run: str, k: int) -> float:
    """Return the simulated time of frame ``k`` of a run."""
    idx = pd.read_csv(RUNS / run / "frames_index.csv").set_index("frame")
    return float(idx.loc[k, "time"])


def write_report(name: str, obj) -> Path:
    """Write ``obj`` as JSON under reports/surrogate/seminario3/ and return the path."""
    REPORT.mkdir(parents=True, exist_ok=True)
    out = REPORT / name
    out.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    return out
