"""TEST ONLY: figures of the surrogate test (periodic run vs end-wall baseline).

Usage (repo root, project venv)::

    PYTHONPATH=. .venv/bin/python scripts/experiments/periodic_slice/surrogate_plot.py \
        data/interim/periodic_slice/surrogate reports/figures/periodic_slice

Writes ``surrogate_metrics.png`` (Lacey against the run, ball speed and
granular temperature relative to the DEM per snapshot, correction counts)
and ``surrogate_section.png`` (DEM vs prediction at the last predicted
frame, both cases).
"""

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pm_dem_sm.data_processing import integrity  # noqa: E402
from pm_dem_sm.simulation.mill_geometry import liner_profile  # noqa: E402

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
COLOR = {"endwalls": "#257de0", "periodic": "#e0702a", "periodic_zshift": "#2a9d5c",
         "periodic_zcell": "#8a4fd0", "endwalls_p40": "#257de0"}
LABEL = {"endwalls": "end walls", "periodic": "periodic, absolute z",
         "periodic_zshift": "periodic, z shifted (prediction only)",
         "periodic_zcell": "periodic, z in the cell",
         "endwalls_p40": "end walls"}
PRED = {"endwalls": ("endwalls", "pred_sr0"), "periodic": ("periodic", "pred_sr0"),
        "periodic_zshift": ("periodic", "pred_sr0_zshift"),
        "periodic_zcell": ("periodic", "pred_sr0_zcell"),
        "endwalls_p40": ("endwalls", "pred_sr0_p40")}
#: Cases drawn: the fair pair, both trained with patience 40 (earlier cases: topic 10, git history).
SHOW = ["endwalls_p40", "periodic_zcell"]
MEDIAN = 3  # index of the 0.50 quantile in SNAPSHOT_QUANTILES


def main(base, out):
    base, out = Path(base), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cases = [c for c in SHOW if (base / PRED[c][0] / PRED[c][1] / "evaluation.json").exists()]
    pdir = {c: base / PRED[c][0] / PRED[c][1] for c in cases}
    ev = {c: json.loads((pdir[c] / "evaluation.json").read_text()) for c in cases}

    n = len(cases)
    fig, axes = plt.subplots(2, max(3, n + 1), figsize=(5.4 * max(3, n + 1), 8.6), dpi=150)
    for ax, c in zip(axes[0, :n], cases):
        L = pd.read_parquet(pdir[c] / "evaluation_lacey.parquet")
        eps = 0.02 * L["band_mean"]
        ax.fill_between(L["time"], L["band_mean"] - eps, L["band_mean"] + eps, color="#c9c9c9",
                        alpha=0.5, lw=0, label="DEM run +/- 2 % (pass zone)")
        ax.plot(L["time"], L["band_mean"], color="#8a8a8a", lw=1.2, label="DEM run")
        ax.plot(L["time"], L["pred"], color=COLOR[c], lw=1.6, label="surrogate")
        v = "pass" if ev[c]["verdict"]["lacey"] else "fail"
        err = 100 * ev[c]["lacey"]["mean_relative_error"]
        _style(ax, f"Lacey, {LABEL[c]} (mean error {err:.1f} %, {v})",
               "time from rotation start (s)", "Lacey")
        ax.legend(frameon=False, fontsize=8, labelcolor=TEXT, loc="lower left")
    lo = min(a.get_ylim()[0] for a in axes[0, :n])
    hi = max(a.get_ylim()[1] for a in axes[0, :n])
    for a in axes[0, :n]:
        a.set_ylim(lo, hi)

    ax = axes[0, n]
    for c in cases:
        cs = pd.read_csv(pdir[c] / "corrections.csv")
        ax.plot(cs["time"], cs["radial"], color=COLOR[c], lw=1.4, label=f"{LABEL[c]}: liner")
        if cs["axial"].sum():
            ax.plot(cs["time"], cs["axial"], color=COLOR[c], lw=1.0, ls="--",
                    label=f"{LABEL[c]}: end walls")
    _style(ax, "Particles moved back inside, per step", "time from rotation start (s)",
           "particles")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    for ax, key, title in (
        (axes[1, 0], "mean_speed_large", "Mean ball speed / DEM"),
        (axes[1, 1], "mean_speed_small", "Mean rock speed / DEM"),
        (axes[1, 2], "granular_temperature", "Granular temperature (median cell) / DEM"),
    ):
        for j, c in enumerate(cases):
            snaps = ev[c]["snapshots"]["per_snapshot"]
            t = np.array([s["time"] for s in snaps])
            if key == "granular_temperature":
                r = [s[key]["pred"][MEDIAN] / s[key]["band_mean"][MEDIAN] for s in snaps]
            else:
                r = [s[key]["pred"] / s[key]["dem_mean"] for s in snaps]
            off = (j - (n - 1) / 2) * 0.45
            ax.plot(t + off, r, "o", ms=9, color=COLOR[c], markeredgecolor="white",
                    markeredgewidth=2, label=LABEL[c])
            for tt, rr in zip(t, r):
                ax.annotate(f"{rr:.2f}", (tt + off, rr), xytext=(8, 0),
                            textcoords="offset points", fontsize=8, color=TEXT, va="center")
        ax.axhline(1, color="#8a8a8a", lw=1)
        ax.set_xlim(t.min() - 2, t.max() + 2.5)
        _style(ax, f"{title} (1 = DEM)", "snapshot time (s)", "ratio")
        ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)

    fig.suptitle("Surrogate test: same protocol on the periodic run and on the end-wall baseline "
                 "(train 3 s, patience 40, predict ~16 s, Table 1 network, SR seed 0)", x=0.01, ha="left",
                 color=TEXT, fontsize=12)
    for a in axes[1, 3:]:
        a.axis("off")
    fig.tight_layout()
    fig.savefig(out / "surrogate_metrics.png", facecolor="white")
    plt.close(fig)

    fig, axes = plt.subplots(n, 2, figsize=(12, 6 * n), dpi=150)
    for row, c in enumerate(cases):
        run = base / PRED[c][0] / "run_wrapped"
        sc = integrity.load_scenario(run)
        times = integrity.frame_times(run)
        last = sorted((pdir[c] / "pred_frames").glob("pred_frame_*.parquet"))[-1]
        k = int(last.stem.split("_")[-1])
        prof = np.array(liner_profile(sc.mill))
        th = 2 * np.pi * sc.mill.speed_rpm / 60 * times[k]
        rot = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        prof = np.vstack([prof, prof[:1]]) @ rot.T
        for col, (title, path) in enumerate(
            (("DEM", run / "frames" / f"frame_{k:05d}.parquet"), ("Surrogate", last))
        ):
            df = pd.read_parquet(path)
            big = df["r"] > df["r"].min() + 1e-6
            ax = axes[row, col]
            ax.plot(prof[:, 0], prof[:, 1], color="#555555", lw=0.8)
            ax.scatter(df.loc[~big, "x"], df.loc[~big, "y"], s=0.4, color="#e8956b", lw=0)
            ax.scatter(df.loc[big, "x"], df.loc[big, "y"], s=1.2, color="#3b78c4", lw=0)
            ax.set_aspect("equal")
            ax.axis("off")
            ax.set_title(f"{LABEL[c]}: {title}, t = {times[k]:.1f} s", loc="left", color=TEXT,
                         fontsize=10.5)
    fig.tight_layout()
    fig.savefig(out / "surrogate_section.png", facecolor="white")
    plt.close(fig)
    print("written", out / "surrogate_metrics.png", out / "surrogate_section.png")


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


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
