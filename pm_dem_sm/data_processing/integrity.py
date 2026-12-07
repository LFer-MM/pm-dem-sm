"""Integrity gate for DEM dataset runs before processing (C17-1, C17-6).

A run enters the surrogate's data processing only if every frame passes the
checks of docs/scientific_rationale/17_data_processing.md, D9. The arrays
built later are indexed by particle id, so one missing or extra particle
would shift every row; the gate therefore reads **every** frame. It reports
and never repairs: refusing a run is the caller's decision
(:func:`require_passed`).

Window check (D9, "two roles"): the training window is *placed* once at
6.0 s, after kinetic energy, charge angle and power had settled in every
RMIC run; each run is *accepted* on kinetic energy only, the criterion of
Kishida et al. (2025): for RMIC its V7 kinetic-energy time must not be later
than the window start; for SIC (still mixing, its V7 times are taken
against its 85 s level) each second of the window must be within a
tolerance of the level that follows the window. Power and charge angle in
the window are recorded, not used to refuse.

The two older helpers at the end (radius counts per file) serve the
pre-calibration CSV pipeline and go with it.
"""

from __future__ import annotations

from dataclasses import asdict
import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from ..simulation.scenario import SimulationScenario

# --- Constants ---------------------------------------------------------------

#: Validation statuses that let a run through (``validation.json``).
ACCEPTED_STATUSES = ("pass", "n/a", "reported")
#: Columns read from every frame.
FRAME_COLUMNS = ["id", "x", "y", "z", "r", "vx", "vy", "vz"]
#: Relative tolerance between the two radii of the scenario and of a frame
#: (frames are float32).
RADIUS_RTOL = 1e-5


# --- Public classes ----------------------------------------------------------


class IntegrityError(RuntimeError):
    """A run failed the integrity gate; carries the report."""

    def __init__(self, report: dict):
        """Store the failing report and name the failed checks in the message."""
        self.report = report
        failed = [k for k, c in report["checks"].items() if not c["ok"]]
        super().__init__(f"{report['run']} refused by the integrity gate: {', '.join(failed)}")


# --- Public functions --------------------------------------------------------


def load_scenario(run_dir: Path | str) -> SimulationScenario:
    """Rebuild the scenario a run was made with from its ``manifest.json``.

    Args:
        run_dir: DEM run directory.

    Returns:
        SimulationScenario: The run's scenario.
    """
    manifest = json.loads((Path(run_dir) / "manifest.json").read_text(encoding="utf-8"))
    return SimulationScenario.from_dict(manifest["scenario"])


def frame_times(run_dir: Path | str) -> np.ndarray:
    """Exact frame times from ``frames_index.csv``, ordered by frame number.

    Args:
        run_dir: DEM run directory.

    Returns:
        numpy.ndarray: Time (s) of frame ``k`` at index ``k``.
    """
    idx = pd.read_csv(Path(run_dir) / "frames_index.csv").sort_values("frame")
    return idx["time"].to_numpy(float)


def frame_interval(times, dem_dt_s: float) -> dict:
    """Recording interval, its jitter and any extension joins (C17-6).

    Frames are written at whole DEM steps, so intervals alternate by one DEM
    step (SAG_A: 2,000 or 2,001 steps of 2.5e-5 s). An interval further than
    one DEM step from the median is a **join**: where a record was extended
    from its checkpoint (``--extend-record``), e.g. the SIC runs' 35 s.

    Args:
        times: Frame times (s), increasing.
        dem_dt_s: DEM time step (s), the run manifest's ``dt_s``.

    Returns:
        dict: ``interval_s`` (mean over the regular intervals), ``jitter_s``
        (largest deviation of a regular interval from the median) and
        ``joins`` (list of ``(frame before, time, interval)``).
    """
    t = np.asarray(times, float)
    d = np.diff(t)
    med = float(np.median(d))
    regular = np.abs(d - med) <= dem_dt_s * (1.0 + 1e-6)
    joins = [(int(i), float(t[i]), float(d[i])) for i in np.flatnonzero(~regular)]
    return {
        "interval_s": float(d[regular].mean()),
        "jitter_s": float(np.abs(d[regular] - med).max()),
        "joins": joins,
    }


def check_run(
    run_dir: Path | str,
    condition: str,
    window_start_s: float,
    window_end_s: float,
    ke_tolerance: float = 0.10,
    reference_span_s: float = 5.0,
) -> dict:
    """Run every check of D9 on one dataset run and return the report.

    Args:
        run_dir: DEM run directory (``manifest.json``, ``validation.json``,
            ``frames_index.csv``, ``frames/``, ``mill_log.csv``).
        condition: ``"rmic"`` or ``"sic"``: selects the window check.
        window_start_s: Start of the training window (s); 6.0 for SAG_A.
        window_end_s: End of the training window (s).
        ke_tolerance: SIC: largest relative deviation of a one-second
            kinetic-energy mean in the window from the following level.
        reference_span_s: SIC: length (s) of the span after the window that
            sets the kinetic-energy level.

    Returns:
        dict: ``run``, ``passed``, ``interval_s``, ``checks`` (name ->
        ``ok``, ``value``, ``criterion``) and ``window_signals`` (power and
        charge angle in the window, recorded only).
    """
    if condition not in ("rmic", "sic"):
        raise ValueError(f"condition must be 'rmic' or 'sic', got {condition!r}")
    run_dir = Path(run_dir)
    scenario = load_scenario(run_dir)
    checks: dict[str, dict] = {}

    validation = json.loads((run_dir / "validation.json").read_text(encoding="utf-8"))
    failing = sorted(k for k, v in validation.items() if v.get("status") not in ACCEPTED_STATUSES)
    checks["validation"] = _check(
        not failing, failing, f"every status in {list(ACCEPTED_STATUSES)}"
    )
    checks["run_type"] = _check(
        scenario.run.type == "dataset", scenario.run.type, "run type 'dataset'"
    )

    times = frame_times(run_dir)
    paths = sorted(glob.glob(str(run_dir / "frames" / "frame_*.parquet")))
    numbers = [int(Path(p).stem.split("_")[-1]) for p in paths]
    contiguous = numbers == list(range(len(times)))
    checks["frames"] = _check(
        contiguous,
        {"files": len(paths), "index_rows": len(times)},
        "frame files 0..N-1 without gaps, one per frames_index.csv row",
    )
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    rec = frame_interval(times, float(manifest["dt_s"]))
    interval = rec["interval_s"]
    in_window = [j for j in rec["joins"] if window_start_s - interval <= j[1] <= window_end_s]
    checks["interval"] = _check(
        not in_window,
        rec,
        "regular intervals within one DEM step; extension joins only outside the training window",
    )

    checks.update(_frame_checks(paths, scenario))
    window = _window_checks(
        run_dir,
        condition,
        window_start_s,
        window_end_s,
        ke_tolerance,
        reference_span_s,
        validation,
    )
    checks["window_kinetic_energy"] = window.pop("check")

    return {
        "run": str(run_dir),
        "condition": condition,
        "passed": all(c["ok"] for c in checks.values()),
        "interval_s": interval,
        "material_set_id": scenario.material_set_id(),
        "checks": checks,
        "window_signals": window,
    }


def check_consistent(run_dirs) -> dict:
    """Check that runs used together share their material set, mill and species.

    Args:
        run_dirs: DEM run directories.

    Returns:
        dict: ``ok`` and the distinct ``material_set_id``, ``mill`` and
        ``species`` values found.
    """
    scenarios = [load_scenario(d) for d in run_dirs]
    msids = sorted({s.material_set_id() for s in scenarios})
    mills = {json.dumps(asdict(s.mill), sort_keys=True) for s in scenarios}
    species = {
        json.dumps([(sp.name, sp.radius_m, sp.count) for sp in s.species], sort_keys=True)
        for s in scenarios
    }
    return {
        "ok": len(msids) == 1 and len(mills) == 1 and len(species) == 1,
        "material_set_id": msids,
        "n_mills": len(mills),
        "n_species_sets": len(species),
    }


def require_passed(report: dict) -> dict:
    """Return ``report`` if the run passed; raise :class:`IntegrityError` otherwise."""
    if not report["passed"]:
        raise IntegrityError(report)
    return report


def particle_radius_counts_per_file(folder_path, size_column="r"):
    """Stack the value counts of ``size_column`` per parquet file.

    Args:
        folder_path: Directory of ``*.parquet`` frames.
        size_column: Column holding particle radius (default ``"r"``).

    Returns:
        pandas.DataFrame: Rows are files, columns are distinct radius values,
        cells are particle counts (missing filled with 0).
    """
    all_counts = []
    for file in glob.glob(os.path.join(folder_path, "*.parquet")):
        counts = pd.read_parquet(file)[size_column].value_counts()
        counts.name = os.path.basename(file)
        all_counts.append(counts)
    return pd.DataFrame(all_counts).fillna(0)


def report_particle_integrity(folder_path, size_column="r"):
    """Print counts/mean/std of radii across frames as an integrity check.

    Args:
        folder_path: Directory of ``*.parquet`` frames.
        size_column: Column holding particle radius (default ``"r"``).

    Returns:
        pandas.DataFrame: Per-file radius count table from
        :func:`particle_radius_counts_per_file`.
    """
    counts_df = particle_radius_counts_per_file(folder_path, size_column)
    print("\nCounts per file:\n")
    print(counts_df)
    print("\nAverage particle count per size (per file):\n")
    print(counts_df.mean())
    print("\nStandard deviation per size (should be ~0 if identical):\n")
    print(counts_df.std())
    return counts_df


# --- Private helper functions ------------------------------------------------


def _check(ok, value, criterion) -> dict:
    """One row of the report."""
    return {"ok": bool(ok), "value": value, "criterion": criterion}


def _frame_checks(paths, scenario: SimulationScenario) -> dict:
    """Particle ids, counts, radii, finiteness and position on every frame."""
    radius_in = scenario.mill.diameter_m / 2.0
    depth = scenario.mill.depth_m
    radii = np.array(sorted(sp.radius_m for sp in scenario.species))
    counts = {sp.radius_m: sp.count for sp in scenario.species}
    expected = np.array([counts[r] for r in radii])

    base_ids = None
    bad = {"ids": [], "counts": [], "radii": [], "finite": [], "inside": []}
    for p in paths:
        df = pd.read_parquet(p, columns=FRAME_COLUMNS)
        k = int(Path(p).stem.split("_")[-1])
        ids = np.sort(df["id"].to_numpy())
        if base_ids is None:
            base_ids = ids
        if (
            len(ids) != len(base_ids)
            or not np.array_equal(ids, base_ids)
            or len(np.unique(ids)) != len(ids)
        ):
            bad["ids"].append(k)
        r = df["r"].to_numpy(float)
        found = np.unique(r)
        if len(found) != len(radii) or not np.allclose(found, radii, rtol=RADIUS_RTOL):
            bad["radii"].append(k)
        else:
            n = np.array([np.isclose(r, rr, rtol=RADIUS_RTOL).sum() for rr in radii])
            if not np.array_equal(n, expected):
                bad["counts"].append(k)
        values = df[["x", "y", "z", "vx", "vy", "vz"]].to_numpy(float)
        if not np.isfinite(values).all():
            bad["finite"].append(k)
            continue
        rho = np.hypot(values[:, 0], values[:, 1])
        z = values[:, 2]
        if (rho > radius_in).any() or (z < 0.0).any() or (z > depth).any():
            bad["inside"].append(k)

    def first(frames):
        return {"failing_frames": len(frames), "first": frames[:5]}

    return {
        "ids": _check(
            not bad["ids"], first(bad["ids"]), "same id set in every frame, no duplicates"
        ),
        "radii": _check(
            not bad["radii"], first(bad["radii"]), f"exactly the radii {radii.tolist()}"
        ),
        "counts": _check(
            not bad["counts"],
            first(bad["counts"]),
            f"{expected.tolist()} particles of radii {radii.tolist()}",
        ),
        "finite": _check(
            not bad["finite"], first(bad["finite"]), "every position and velocity finite"
        ),
        "inside": _check(
            not bad["inside"],
            first(bad["inside"]),
            f"every centre within {radius_in:.4f} m of the axis and 0 <= z <= {depth} m",
        ),
    }


def _window_checks(run_dir, condition, start, end, tol, reference_span, validation) -> dict:
    """Kinetic-energy acceptance of the window; power and angle recorded."""
    log = pd.read_csv(run_dir / "mill_log.csv")
    if "stage" in log:
        log = log[log["stage"] == "record"]
    t = log["time"].to_numpy(float) - float(log["time"].iloc[0])
    ref = (t >= end) & (t < end + reference_span)
    seconds = np.arange(np.floor(start), np.ceil(end))
    signals = {}
    for name, col, relative in (
        ("kinetic_energy", "kinetic_J", True),
        ("power", "power_kW", True),
        ("charge_angle", "angle_all_deg", False),
    ):
        level = float(log[col][ref].mean())
        dev = []
        for s0 in seconds:
            mean = float(log[col][(t >= s0) & (t < s0 + 1.0)].mean())
            dev.append((mean / level - 1.0) if relative else (mean - level))
        signals[name] = {"per_second": dev, "unit": "relative" if relative else "deg"}
    v7 = validation.get("V7", {}).get("value", {})
    signals["v7_s"] = {k: v7.get(f"{k}_s") for k in ("kinetic", "power", "angle")}

    if condition == "rmic":
        ke_s = v7.get("kinetic_s")
        ok = ke_s is not None and ke_s <= start
        check = _check(ok, ke_s, f"V7 kinetic-energy time <= window start {start} s")
    else:
        worst = float(np.max(np.abs(signals["kinetic_energy"]["per_second"])))
        check = _check(
            worst <= tol,
            worst,
            f"each second of {start}-{end} s within {tol:.0%} "
            f"of the {end}-{end + reference_span} s level",
        )
    return {"check": check, **signals}
