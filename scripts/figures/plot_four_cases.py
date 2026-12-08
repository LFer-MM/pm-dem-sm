"""Figures of the four surrogate cases at Delta t_RNN 0.10 s with 0.28 m SR cells (SR seed 0).

Usage: plot_four_cases.py <data_root> <out_dir> [<name> <title> <case1> <case2> <case3> <case4>]
Writes <name>_lacey.png, <name>_section.png, <name>_velocity.png; without the
optional arguments, name four_cases and the single-run 0.10 s predictions. Each
case's target run is read from its prediction manifest.
"""

import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pm_dem_sm.simulation.mill_geometry import liner_profile  # noqa: E402
from pm_dem_sm.simulation.scenario import SimulationScenario  # noqa: E402

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
P = root / "data/interim/predictions"
RUNS = root / "data/raw/yade_runs"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
RMIC_C, SIC_C, DEM_C = "#257de0", "#f2a600", "#8a8a8a"
MODELS = {1: ("rmic", "rmic"), 2: ("rmic", "sic"), 3: ("sic", "rmic"), 4: ("sic", "sic")}
if len(sys.argv) > 3:
    NAME, TITLE, dirs = sys.argv[3], sys.argv[4], [Path(d) for d in sys.argv[5:9]]
else:
    NAME, TITLE = "four_cases", "Four cases, Delta t_RNN 0.10 s, SR cells 0.28 m, SR seed 0"
    dirs = [
        P / "p2_stride2/case1_sr_on_cell279",
        P / "p2s2_cell279/case2_sr0",
        P / "p2s2_cell279/case3_sr0",
        P / "p2s2_cell279/case4_sr0",
    ]
CASES = [(n, *MODELS[n], d) for n, d in zip((1, 2, 3, 4), dirs)]
TARGET = {
    t: Path(json.loads((d / "manifest.json").read_text())["target_run"]).name
    for _, _, t, d in CASES
}
COLOR = {"rmic": RMIC_C, "sic": SIC_C}


def style(ax, title):
    ax.set_title(title, loc="left", color=TEXT, fontsize=10.5)
    ax.grid(color=GRID, lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT2, labelsize=8.5)


# --- 1. Lacey against each target's band ---------------------------------------
fig, axes = plt.subplots(2, 2, figsize=(12, 7.5), dpi=150)
for ax, (n, model, target, d) in zip(axes.ravel(), CASES):
    L = pd.read_parquet(d / "evaluation_lacey.parquet")
    eps = 0.02 * L["band_mean"]
    ax.fill_between(
        L["time"],
        L["band_min"] - eps,
        L["band_max"] + eps,
        color="#c9c9c9",
        alpha=0.45,
        lw=0,
        label="DEM band +/- 2 % (pass zone)",
    )
    ax.fill_between(
        L["time"],
        L["band_min"],
        L["band_max"],
        color=DEM_C,
        alpha=0.7,
        lw=0,
        label="DEM band (5 runs)",
    )
    ax.plot(L["time"], L["pred"], color=COLOR[model], lw=1.6, label=f"{model.upper()} model")
    ev = json.loads((d / "evaluation.json").read_text())
    verdict = "pass" if ev["verdict"]["lacey"] else "fail"
    style(ax, f"Case {n}: {model.upper()} model -> {target.upper()} target  (Lacey {verdict})")
    ax.set_xlabel("time (s)", color=TEXT2, fontsize=9)
    ax.set_ylabel("Lacey (uncapped)", color=TEXT2, fontsize=9)
    ax.legend(frameon=False, fontsize=7.5, loc="lower right", labelcolor=TEXT)
fig.suptitle(
    TITLE,
    x=0.01,
    ha="left",
    color=TEXT,
    fontsize=12,
)
fig.tight_layout()
fig.savefig(out / f"{NAME}_lacey.png", facecolor="white")


# --- 2. Cross-sections at the end of each prediction ---------------------------
def section(ax, df, scen, t, title):
    theta = 2 * math.pi * scen.mill.speed_rpm / 60.0 * t
    prof = np.array(liner_profile(scen.mill, theta))
    prof = np.vstack([prof, prof[:1]])
    big = df["r"] > df["r"].min()
    ax.plot(prof[:, 0], prof[:, 1], color="#555555", lw=0.8)
    ax.scatter(
        df.loc[~big, "x"],
        df.loc[~big, "y"],
        s=0.5,
        color="#f47230",
        alpha=0.5,
        lw=0,
        label="rocks",
    )
    ax.scatter(
        df.loc[big, "x"], df.loc[big, "y"], s=1.4, color="#257de0", alpha=0.7, lw=0, label="balls"
    )
    ax.set_aspect("equal")
    ax.set_xlim(-5.6, 5.6)
    ax.set_ylim(-5.6, 5.6)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, color=TEXT, fontsize=9.5, loc="left")


fig, axes = plt.subplots(2, 3, figsize=(13, 9), dpi=150)
for row, target in enumerate(("rmic", "sic")):
    run = RUNS / TARGET[target]
    scen = SimulationScenario.from_dict(
        json.loads((run / "manifest.json").read_text())["scenario"]
    )
    times = pd.read_csv(run / "frames_index.csv")["time"].to_numpy()
    preds = {m: d for n, m, t, d in CASES if t == target}
    k = min(
        int(sorted((d / "pred_frames").glob("pred_frame_*.parquet"))[-1].stem.split("_")[-1])
        for d in preds.values()
    )
    section(
        axes[row, 0],
        pd.read_parquet(run / "frames" / f"frame_{k:05d}.parquet"),
        scen,
        times[k],
        f"DEM, {target.upper()} {TARGET[target][-2:]}, t = {times[k]:.1f} s",
    )
    for col, model in enumerate(("rmic", "sic"), start=1):
        n = [c[0] for c in CASES if c[1] == model and c[2] == target][0]
        df = pd.read_parquet(preds[model] / "pred_frames" / f"pred_frame_{k:05d}.parquet")
        section(
            axes[row, col],
            df,
            scen,
            times[k],
            f"Case {n}: {model.upper()} model, t = {times[k]:.1f} s",
        )
axes[0, 0].legend(frameon=False, fontsize=8, loc="upper left", markerscale=6, labelcolor=TEXT)
fig.tight_layout()
fig.savefig(out / f"{NAME}_section.png", facecolor="white")

# --- 3. Ball speed and granular temperature per snapshot ------------------------
fig, axes = plt.subplots(2, 2, figsize=(12, 7), dpi=150)
for col, target in enumerate(("rmic", "sic")):
    ref = None
    for n, model, t, d in CASES:
        if t != target:
            continue
        snaps = json.loads((d / "evaluation.json").read_text())["snapshots"]["per_snapshot"]
        ts = [s.get("time_s", s.get("time", i)) for i, s in enumerate(snaps)]
        axes[0, col].plot(
            ts,
            [s["mean_speed_large"]["pred"] for s in snaps],
            "o-",
            color=COLOR[model],
            label=f"Case {n}: {model.upper()} model",
        )
        axes[1, col].plot(
            ts,
            [s["granular_temperature"]["pred"][3] for s in snaps],
            "o-",
            color=COLOR[model],
            label=f"Case {n}: {model.upper()} model",
        )
        ref = (ts, snaps)
    ts, snaps = ref
    axes[0, col].plot(
        ts,
        [s["mean_speed_large"]["dem_mean"] for s in snaps],
        "s--",
        color=DEM_C,
        label="DEM (5 runs)",
    )
    axes[1, col].plot(
        ts,
        [s["granular_temperature"]["band_mean"][3] for s in snaps],
        "s--",
        color=DEM_C,
        label="DEM (5 runs)",
    )
    style(axes[0, col], f"{target.upper()} target: mean ball speed")
    style(axes[1, col], f"{target.upper()} target: granular temperature, median cell")
    axes[0, col].set_ylabel("m/s", color=TEXT2, fontsize=9)
    axes[1, col].set_ylabel("m²/s²", color=TEXT2, fontsize=9)
    axes[1, col].set_xlabel("snapshot time (s)", color=TEXT2, fontsize=9)
    axes[0, col].set_ylim(bottom=0)
    axes[1, col].set_ylim(bottom=0)
    for ax in axes[:, col]:
        ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)
fig.tight_layout()
fig.savefig(out / f"{NAME}_velocity.png", facecolor="white")
print("written", sorted(p.name for p in out.glob(f"{NAME}_*.png")))
