"""TEST ONLY: compare the periodic-slice test with the end-wall sensitivity baseline.

Usage (repo root, project venv)::

    PYTHONPATH=. .venv/bin/python scripts/experiments/periodic_slice/compare.py \
        data/interim/periodic_slice/test1 reports/figures/periodic_slice \
        data/raw/yade_runs/sens_baseline data/raw/yade_runs/sens_baseline_s1 \
        data/raw/yade_runs/sens_baseline_s2

Works on a finished run (frames converted to parquet first) and on one still
running (only complete record frames are read). Writes
``periodic_overview.png``, ``periodic_section.png`` and ``summary.json`` to
the output folder. Toe / shoulder use the production rule
(:func:`pm_dem_sm.simulation.postprocess.charge_shape`) on the same frames.
"""

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pm_dem_sm.simulation import postprocess  # noqa: E402
from pm_dem_sm.simulation.mill_geometry import liner_profile  # noqa: E402
from pm_dem_sm.simulation.scenario import SimulationScenario  # noqa: E402

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
WALL_C, PER_C = "#257de0", "#e0702a"  # validated pair (dataviz validator, light)
N_LAYERS = 12
LAST_FRAMES = 20


def main(per_dir, out_dir, baselines):
    per, out = Path(per_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    pman = json.loads((per / "manifest.json").read_text())
    finished = "record" in pman.get("stages", {})
    if finished:
        postprocess.convert_frames(per)
    sc = SimulationScenario.from_dict(pman["scenario"])
    d, r_split = sc.mill.depth_m, 0.5 * (sc.small.radius_m + sc.large.radius_m)

    runs = {}
    for b in baselines:
        b = Path(b)
        man = json.loads((b / "manifest.json").read_text())
        log = pd.read_csv(b / "mill_log.csv")
        t0 = man["stages"]["spinup"]["sim_time_start_s"]
        log = log[log["stage"].isin(["spinup", "record"])].copy()
        log["t"] = log["time"] - t0
        shape = json.loads((b / "analysis" / "charge_shape.json").read_text())["bulk"]
        runs[b.name] = {"kind": "wall", "log": log, "frames": _frames(b), "shape": shape}
    plog = pd.read_csv(per / "mill_log.csv")
    plog["t"] = plog["time"]
    pframes = _frames(per)
    # Toe / shoulder only once the record covers at least one revolution.
    enough = len(pframes) * pman.get("frame_interval_s", 0.05) >= 60.0 / sc.mill.speed_rpm
    pshape = (
        postprocess.charge_shape(per, [(None, None, df) for df in pframes], sc)["bulk"]
        if enough
        else None
    )
    runs["periodic"] = {"kind": "periodic", "log": plog, "frames": pframes, "shape": pshape}

    rev_s = 60.0 / sc.mill.speed_rpm
    summary = {"finished": finished, "periodic_frames": len(pframes), "runs": {}}
    for name, r in runs.items():
        rec = r["log"][r["log"]["stage"] == "record"]
        prof = _axial(r["frames"][-LAST_FRAMES:], d, r_split) if r["frames"] else None
        r["axial"] = prof
        summary["runs"][name] = {
            "kind": r["kind"],
            "toe_deg": None if r["shape"] is None else r["shape"]["toe_deg"],
            "shoulder_deg": None if r["shape"] is None else r["shape"]["shoulder_deg"],
            "record_frames": len(r["frames"]),
            "record_power_kW_mean": float(rec["power_kW"].mean()) if len(rec) else None,
            "record_power_kW_sd": float(rec["power_kW"].std()) if len(rec) > 1 else None,
            "large_fraction_by_layer": None if prof is None else prof["large_frac"].round(4).tolist(),
            "particles_by_layer": None if prof is None else prof["n"].round(1).tolist(),
        }
    last = plog.iloc[-1]
    summary["runs"]["periodic"].update(
        {
            "sim_time_s": float(last["time"]),
            "crossed_z_boundary_ever": int(last["crossed_ever"]),
            "through_liner_max": int(plog["through_liner"].max()),
            "facets_outside_cell_max": int(plog["facets_outside_cell"].max()),
            "stages": pman.get("stages"),
        }
    )
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))

    _overview(runs, plog, summary, rev_s, d, out / "periodic_overview.png", finished)
    _sections(runs, sc, out / "periodic_section.png")
    print(json.dumps({k: {kk: v[kk] for kk in ("toe_deg", "shoulder_deg", "record_power_kW_mean")}
                      for k, v in summary["runs"].items()}, indent=1))
    print("written", out / "periodic_overview.png", out / "periodic_section.png")


def _frames(run):
    fr = run / "frames"
    pq = sorted(fr.glob("frame_*.parquet"))
    if pq:
        return [pd.read_parquet(p) for p in pq]
    csvs = sorted(fr.glob("frame_*.csv"))[:-1]  # the newest may still be written
    return [pd.read_csv(p) for p in csvs]


def _axial(frames, d, r_split):
    edges = np.linspace(0, d, N_LAYERS + 1)
    n = np.zeros(N_LAYERS)
    nl = np.zeros(N_LAYERS)
    for df in frames:
        z = df["z"].to_numpy(float) % d
        big = df["r"].to_numpy(float) > r_split
        n += np.histogram(z, edges)[0]
        nl += np.histogram(z[big], edges)[0]
    k = max(len(frames), 1)
    return pd.DataFrame(
        {"z": 0.5 * (edges[:-1] + edges[1:]), "n": n / k, "large_frac": nl / np.maximum(n, 1)}
    )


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


def _overview(runs, plog, summary, rev_s, d, path, finished):
    fig, axes = plt.subplots(2, 3, figsize=(16, 8.6), dpi=150)
    walls = [n for n, r in runs.items() if r["kind"] == "wall"]

    ax = axes[0, 0]
    for i, n in enumerate(walls):
        lg = runs[n]["log"]
        ax.plot(lg["t"] / rev_s, lg["power_kW"].rolling(10, min_periods=1).mean(), color=WALL_C,
                lw=1.6 if i == 0 else 0.9, alpha=1 if i == 0 else 0.45,
                label="end walls (3 seeds)" if i == 0 else None)
    ax.plot(plog["t"] / rev_s, plog["power_kW"].rolling(10, min_periods=1).mean(), color=PER_C,
            lw=1.6, label="periodic in z")
    rec0 = plog.loc[plog["stage"] == "record", "t"]
    if len(rec0):
        ax.axvline(rec0.iloc[0] / rev_s, color="#999999", lw=1, ls="--")
        ax.text(rec0.iloc[0] / rev_s, ax.get_ylim()[1], " record", color=TEXT2, fontsize=8, va="top")
    _style(ax, "Drive power (0.5 s rolling mean)", "revolutions since spin-up start", "kW")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    for ax, key, title in ((axes[0, 1], "toe_deg", "Bulk toe"), (axes[0, 2], "shoulder_deg", "Bulk shoulder")):
        for i, n in enumerate(walls):
            v = summary["runs"][n][key]
            ax.plot(0, v, "o", ms=9, color=WALL_C, alpha=1 if i == 0 else 0.5,
                    markeredgecolor="white", markeredgewidth=2)
        vp = summary["runs"]["periodic"][key]
        if vp is not None:
            ax.plot(1, vp, "o", ms=9, color=PER_C, markeredgecolor="white", markeredgewidth=2)
            ax.annotate(f"{vp:.1f}", (1, vp), xytext=(10, 0), textcoords="offset points",
                        color=TEXT, fontsize=9, va="center")
        wv = [summary["runs"][n][key] for n in walls]
        ax.annotate(f"{np.mean(wv):.1f} ± {np.std(wv, ddof=1):.1f}", (0, np.mean(wv)),
                    xytext=(10, 0), textcoords="offset points", color=TEXT, fontsize=9, va="center")
        if vp is None:
            ax.text(1, np.mean(wv), "pending\n(< 1 revolution\nrecorded)", color=TEXT2,
                    fontsize=8.5, ha="center", va="center")
        ax.set_xlim(-0.5, 1.6)
        ax.set_xticks([0, 1], ["end walls\n(3 seeds)", "periodic\nin z"])
        _style(ax, f"{title} (record, production rule)", "", "deg")

    for ax, col, title, ylab in (
        (axes[1, 0], "large_frac", "Ball fraction by axial layer", "balls / all particles"),
        (axes[1, 1], "n", "Particles per axial layer", "particles (mean per frame)"),
    ):
        for i, n in enumerate(walls):
            p = runs[n]["axial"]
            ax.plot(p["z"], p[col], "-o", color=WALL_C, ms=4, lw=1.6 if i == 0 else 0.9,
                    alpha=1 if i == 0 else 0.45, label="end walls" if i == 0 else None)
        p = runs["periodic"]["axial"]
        if p is not None:
            ax.plot(p["z"], p[col], "-o", color=PER_C, ms=4, lw=1.6, label="periodic in z")
        for zw in (0, d):
            ax.axvline(zw, color="#bbbbbb", lw=1)
        _style(ax, f"{title} (last {LAST_FRAMES} frames)", "z (m)", ylab)
        ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    ax = axes[1, 2]
    ax.plot(plog["t"] / rev_s, plog["crossed_ever"], color=PER_C, lw=1.6,
            label="particles that crossed z = 0 / depth")
    ax.plot(plog["t"] / rev_s, plog["through_liner"], color=TEXT, lw=1.2, ls="--",
            label="particles through the liner")
    ax.axhline(plog.attrs.get("n", 0), lw=0)
    _style(ax, "Periodic boundary checks", "revolutions since spin-up start", "particles")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    st = "finished" if finished else f"RUNNING: {plog['t'].iloc[-1]:.1f} s simulated"
    fig.suptitle(
        f"Periodic-slice test vs end-wall baseline (0.6 m slice, calibrated point) — {st}",
        x=0.01, ha="left", color=TEXT, fontsize=12,
    )
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def _sections(runs, sc, path):
    wall = next(r for r in runs.values() if r["kind"] == "wall")
    per = runs["periodic"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 10.5), dpi=150,
                             gridspec_kw={"height_ratios": [1.6, 1]})
    prof = np.array(liner_profile(sc.mill) + [liner_profile(sc.mill)[0]])
    r_split = 0.5 * (sc.small.radius_m + sc.large.radius_m)
    for col, (name, r) in enumerate((("End walls (seed 0)", wall), ("Periodic in z", per))):
        if not r["frames"]:
            continue
        df = r["frames"][-1]
        big = df["r"] > r_split
        ax = axes[0, col]
        ax.plot(prof[:, 0], prof[:, 1], color="#555555", lw=0.8)
        ax.scatter(df.loc[~big, "x"], df.loc[~big, "y"], s=0.4, color="#e8956b", lw=0, label="rocks")
        ax.scatter(df.loc[big, "x"], df.loc[big, "y"], s=1.2, color="#3b78c4", lw=0, label="balls")
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(f"{name}: cross-section, last record frame", loc="left", color=TEXT, fontsize=10.5)
        if col == 0:
            ax.legend(frameon=False, fontsize=8, markerscale=6, loc="upper left")
        ax = axes[1, col]
        th = np.degrees(np.arctan2(df["y"], df["x"])) % 360
        sel = (th > 200) & (th < 340)  # the charge belly, seen along the axis
        ax.scatter(df.loc[sel & ~big, "z"], np.hypot(df.loc[sel & ~big, "x"], df.loc[sel & ~big, "y"]),
                   s=0.5, color="#e8956b", lw=0)
        ax.scatter(df.loc[sel & big, "z"], np.hypot(df.loc[sel & big, "x"], df.loc[sel & big, "y"]),
                   s=1.5, color="#3b78c4", lw=0)
        ax.set_xlim(-0.02, sc.mill.depth_m + 0.02)
        ax.set_ylim(1.5, 5.45)
        _style(ax, "Belly (200-340 deg): radius vs axial position", "z (m)", "radius (m)")
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
