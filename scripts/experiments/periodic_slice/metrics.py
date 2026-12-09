"""TEST ONLY: Lacey, radial profile, speed and granular temperature of the periodic test.

Applies the production metric functions (read-only) to the record frames of
the periodic-slice test and of the end-wall baseline seeds, and writes only
to the output folder::

    PYTHONPATH=. .venv/bin/python scripts/experiments/periodic_slice/metrics.py \
        data/interim/periodic_slice/test1 reports/figures/periodic_slice \
        data/raw/yade_runs/sens_baseline data/raw/yade_runs/sens_baseline_s1 \
        data/raw/yade_runs/sens_baseline_s2

Definitions are the production ones: Lacey on 0.3 m cubes anchored to the
mill (balls as tracers, >= 15 particles per cell;
``postprocess.lacey_series``), the radial ball fraction in 12 bins per layer
(``all``, ``centre``, ``near_wall`` = within one ball diameter of z = 0 or
depth; ``postprocess.segregation_profiles``), and speed and granular
temperature from positions one RNNSR step apart (3 frames = 0.15 s; 0.3 m
cells; ``velocity_metrics``), as in the reference bands. For the periodic
run the later frame's z is moved to the nearest periodic image first, so a
particle crossing the boundary between the two frames is not given a 0.6 m
jump; pairs where a particle would need more than half the cell are
counted (``ambiguous``).
"""

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pm_dem_sm.config import METRIC_CELL_SIZE_M, METRIC_MIN_PARTICLES_PER_CELL  # noqa: E402
from pm_dem_sm.metrics.lacey_mixing_index import detect_tracer_radius, mill_cell_origin  # noqa: E402
from pm_dem_sm.metrics.velocity_metrics import (  # noqa: E402
    granular_temperature_by_cell,
    velocity_speed_by_species,
)
from pm_dem_sm.simulation import postprocess  # noqa: E402
from pm_dem_sm.simulation.scenario import SimulationScenario  # noqa: E402

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
WALL_C, PER_C = "#257de0", "#e0702a"
STEP = 3  # frames per RNNSR step (0.15 s)
PAIR_EVERY = 20  # one velocity pair per second of record


def main(per_dir, out_dir, baselines):
    per, out = Path(per_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pman = json.loads((per / "manifest.json").read_text())
    sc = SimulationScenario.from_dict(pman["scenario"])
    d = sc.mill.depth_m
    R = sc.mill.diameter_m / 2.0

    runs = {Path(b).name: (Path(b), "wall") for b in baselines}
    runs["periodic"] = (per, "periodic")
    res = {}
    for name, (run, kind) in runs.items():
        frames = list(postprocess.load_frames(run))
        dt_frame = pman["frame_interval_s"]
        t = np.array([f[1] for f in frames], float)
        if np.isnan(t).all():  # the periodic test writes no frames_index.csv
            t = np.arange(len(frames)) * dt_frame
        t = t - t[0]
        frames = [(k, tt, df) for (k, _, df), tt in zip(frames, t)]
        print(name, len(frames), "frames", flush=True)

        lac = postprocess.lacey_series(frames, sc)
        prof = postprocess.segregation_profiles(frames, sc)
        rad = (
            prof.groupby(["layer", "bin"])
            .apply(lambda g: pd.Series({
                "r": g["bin_center"].iloc[0],
                "frac": np.average(g["fraction_large"].fillna(0), weights=g["n_particles"])
                if g["n_particles"].sum() else np.nan,
                "n": g["n_particles"].mean(),
            }), include_groups=False)
            .reset_index()
        )
        vel = []
        for i in range(0, len(frames) - STEP, PAIR_EVERY):
            (_, t0, a), (_, t1, b) = frames[i], frames[i + STEP]
            b = b.copy()
            amb = 0
            if kind == "periodic":
                a_z = a.set_index("id")["z"].reindex(b["id"]).to_numpy(float)
                dz = b["z"].to_numpy(float) - a_z
                shift = np.round(dz / d) * d
                amb = int((np.abs(dz - shift) > 0.5 * d - 1e-9).sum())
                b["z"] = b["z"].to_numpy(float) - shift
            tracer = detect_tracer_radius(a["r"])
            sp = velocity_speed_by_species(a, b, t1 - t0, tracer)
            gt = granular_temperature_by_cell(a, b, t1 - t0, METRIC_CELL_SIZE_M,
                                              METRIC_MIN_PARTICLES_PER_CELL, mill_cell_origin(R))
            vel.append({"t": t1, "speed_large": float(sp["large"].mean()),
                        "speed_small": float(sp["small"].mean()),
                        "gt_median": float(np.median(gt)), "ambiguous": amb})
        vel = pd.DataFrame(vel)
        res[name] = {"kind": kind, "lacey": lac, "radial": rad, "vel": vel}

    summary = {}
    for name, r in res.items():
        rad = r["radial"]
        summary[name] = {
            "kind": r["kind"],
            "lacey_mean": float(r["lacey"]["lacey"].mean()),
            "lacey_sd": float(r["lacey"]["lacey"].std()),
            "lacey_cells_mean": float(r["lacey"]["cells"].mean()),
            "speed_large_mean": float(r["vel"]["speed_large"].mean()),
            "speed_small_mean": float(r["vel"]["speed_small"].mean()),
            "granular_temperature_median_mean": float(r["vel"]["gt_median"].mean()),
            "velocity_pairs": len(r["vel"]),
            "ambiguous_crossings": int(r["vel"]["ambiguous"].sum()),
            "radial_ball_fraction": {
                layer: g.sort_values("bin")["frac"].round(4).tolist()
                for layer, g in rad.groupby("layer")
            },
        }
    (out / "metrics_summary.json").write_text(json.dumps(summary, indent=2))
    _plot(res, summary, out / "periodic_metrics.png")
    for n, s in summary.items():
        print(n, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()
                  if k != "radial_ball_fraction"})
    print("written", out / "periodic_metrics.png", out / "metrics_summary.json")


def _style(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", color=TEXT, fontsize=10.5)
    ax.grid(color=GRID, lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT2, labelsize=8.5)
    ax.set_xlabel(xlabel, color=TEXT2, fontsize=9)
    ax.set_ylabel(ylabel, color=TEXT2, fontsize=9)


def _line(ax, x, y, kind, first, label_wall, label_per, **kw):
    if kind == "wall":
        ax.plot(x, y, color=WALL_C, lw=1.6 if first else 0.9, alpha=1 if first else 0.45,
                label=label_wall if first else None, **kw)
    else:
        ax.plot(x, y, color=PER_C, lw=1.6, label=label_per, **kw)


def _plot(res, summary, path):
    fig, axes = plt.subplots(2, 3, figsize=(16, 8.6), dpi=150)
    walls = [n for n, r in res.items() if r["kind"] == "wall"]
    order = walls + ["periodic"]

    ax = axes[0, 0]
    for n in order:
        r = res[n]
        _line(ax, r["lacey"]["time"], r["lacey"]["lacey"], r["kind"], n == walls[0] or n == "periodic",
              "end walls (3 seeds)", "periodic in z")
    _style(ax, "Lacey mixing index (0.3 m cells)", "time in record (s)", "Lacey")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    for ax, layer, title in ((axes[0, 1], "all", "Radial ball fraction, whole slice"),
                             (axes[0, 2], "centre", "Radial ball fraction, centre layer")):
        for n in order:
            g = res[n]["radial"]
            g = g[g["layer"] == layer].sort_values("bin")
            _line(ax, g["r"], g["frac"], res[n]["kind"], n == walls[0] or n == "periodic",
                  "end walls", "periodic in z", marker="o", ms=3.5)
        _style(ax, f"{title} (record mean)", "radius (m)", "balls / all particles")
        ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    ax = axes[1, 0]
    for n in order:
        g = res[n]["radial"]
        g = g[g["layer"] == "near_wall"].sort_values("bin")
        _line(ax, g["r"], g["frac"], res[n]["kind"], n == walls[0] or n == "periodic",
              "end walls", "periodic in z", marker="o", ms=3.5)
    _style(ax, "Radial ball fraction, layers within 1 ball diameter of z = 0 / 0.6 m",
           "radius (m)", "balls / all particles")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    ax = axes[1, 1]
    for n in order:
        v = res[n]["vel"]
        first = n == walls[0] or n == "periodic"
        _line(ax, v["t"], v["speed_large"], res[n]["kind"], first, "balls, end walls",
              "balls, periodic", marker="o", ms=3.5)
        _line(ax, v["t"], v["speed_small"], res[n]["kind"], first, "rocks, end walls",
              "rocks, periodic", ls="--")
    _style(ax, "Mean speed over one RNNSR step (0.15 s)", "time in record (s)", "m/s")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT, ncol=2)

    ax = axes[1, 2]
    for n in order:
        v = res[n]["vel"]
        _line(ax, v["t"], v["gt_median"], res[n]["kind"], n == walls[0] or n == "periodic",
              "end walls", "periodic in z", marker="o", ms=3.5)
    _style(ax, "Granular temperature, median cell (0.3 m)", "time in record (s)", "m²/s²")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    p = summary["periodic"]
    w = [summary[n] for n in walls]
    fig.suptitle(
        "Periodic-slice test: production metrics on the record frames — Lacey "
        f"{p['lacey_mean']:.3f} vs {np.mean([s['lacey_mean'] for s in w]):.3f} (end walls)",
        x=0.01, ha="left", color=TEXT, fontsize=12,
    )
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
