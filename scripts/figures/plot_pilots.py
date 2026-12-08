"""Figures of the surrogate pilots (case 1, RMIC s4) against the DEM band.

Usage: plot_pilots.py <data_root> <out_dir>
Writes pilots_lacey.png, pilots_velocity.png, pilots_section.png, pilots_training.png.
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
TEXT, TEXT2, GRID, BAND = "#191919", "#666666", "#e6e6e6", "#c9c9c9"
PILOTS = [
    (
        "Pilot 3: 1 run, Table 1 size",
        P / "case1_sr0",
        root / "models/rnnsr_rmic_s4.history.json",
        "#257de0",
    ),
    (
        "Pilot 4: 1 run, GRU 64 / Dense 32",
        P / "pilot4_gru64_case1_sr_on",
        root / "models/pilot4_gru64/rnnsr_rmic_s4.history.json",
        "#f2a600",
    ),
    (
        "Pilot 5: 5 runs pooled",
        P / "pilot5_pooled_case1_sr_on",
        root / "models/pilot5_pooled/rnnsr_rmic_pooled.history.json",
        "#00b894",
    ),
]
NO_SR = {
    "Pilot 3: 1 run, Table 1 size": (P / "diagnostic3_case1_no_sr", "#257de0"),
    "Pilot 5: 5 runs pooled": (P / "pilot5_pooled_case1_sr_off", "#00b894"),
}


def style(ax, title):
    ax.set_title(title, loc="left", color=TEXT, fontsize=11)
    ax.grid(color=GRID, lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT2)


# --- 1. Lacey over time -------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
L0 = pd.read_parquet(PILOTS[0][1] / "evaluation_lacey.parquet")
eps = 0.02 * L0["band_mean"]
ax.fill_between(
    L0["time"],
    L0["band_min"] - eps,
    L0["band_max"] + eps,
    color=BAND,
    alpha=0.45,
    lw=0,
    label="DEM band widened by 2 % (pass zone)",
)
ax.fill_between(
    L0["time"],
    L0["band_min"],
    L0["band_max"],
    color="#8a8a8a",
    alpha=0.7,
    lw=0,
    label="DEM band (5 replicates)",
)
for label, d, _, color in PILOTS:
    L = pd.read_parquet(d / "evaluation_lacey.parquet")
    ax.plot(L["time"], L["pred"], color=color, lw=1.8, label=label + " (SR on)")
for label, (d, color) in NO_SR.items():
    L = pd.read_parquet(d / "evaluation_lacey.parquet")
    ax.plot(L["time"], L["pred"], color=color, lw=1.4, ls="--", label=label + " (SR off)")
ax.set_xlabel("time (s)", color=TEXT2)
ax.set_ylabel("Lacey mixing index (uncapped)", color=TEXT2)
style(ax, "Case 1 (RMIC model predicting RMIC s4): mixing over the prediction")
ax.legend(frameon=False, fontsize=8.5, loc="lower left", labelcolor=TEXT)
fig.tight_layout()
fig.savefig(out / "pilots_lacey.png", facecolor="white")

# --- 2. Speed and granular temperature at 19.5 s ------------------------------
fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), dpi=150)
names, speed, gt = ["DEM (5 runs)"], [], []
e0 = json.loads((PILOTS[0][1] / "evaluation.json").read_text())["snapshots"]["per_snapshot"][-1]
speed.append(e0["mean_speed_large"]["dem_mean"])
gt.append(e0["granular_temperature"]["band_mean"][3])
colors = ["#8a8a8a"]
for label, d, _, color in PILOTS:
    s = json.loads((d / "evaluation.json").read_text())["snapshots"]["per_snapshot"][-1]
    names.append(label.split(":")[0])
    speed.append(s["mean_speed_large"]["pred"])
    gt.append(s["granular_temperature"]["pred"][3])
    colors.append(color)
for ax, vals, title, unit in (
    (axes[0], speed, "Mean ball speed at 19.5 s", "m/s"),
    (axes[1], gt, "Granular temperature, median cell, 19.5 s", "m²/s²"),
):
    bars = ax.bar(names, vals, color=colors, width=0.6)
    for b, v in zip(bars, vals):
        ax.text(
            b.get_x() + b.get_width() / 2,
            v,
            f"{v:.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
            color=TEXT,
        )
    ax.set_ylabel(unit, color=TEXT2)
    style(ax, title)
    ax.grid(axis="x", visible=False)
fig.tight_layout()
fig.savefig(out / "pilots_velocity.png", facecolor="white")

# --- 3. Cross-section at ~19.5 s ----------------------------------------------
target = root / "data/raw/yade_runs/sag_a_dataset_rmic_s4"
scen = SimulationScenario.from_dict(json.loads((target / "manifest.json").read_text())["scenario"])
times = pd.read_csv(target / "frames_index.csv")["time"].to_numpy()
k = 390
theta = 2 * math.pi * scen.mill.speed_rpm / 60.0 * times[k]
prof = np.array(liner_profile(scen.mill, theta))
prof = np.vstack([prof, prof[:1]])
panels = [("DEM, RMIC s4", target / "frames" / f"frame_{k:05d}.parquet")]
panels += [
    (label.split(":")[0] + " prediction", d / "pred_frames" / f"pred_frame_{k:05d}.parquet")
    for label, d, _, _ in (PILOTS[0], PILOTS[2])
]
fig, axes = plt.subplots(1, 3, figsize=(13, 4.8), dpi=150)
for ax, (title, path) in zip(axes, panels):
    df = pd.read_parquet(path)
    big = df["r"] > df["r"].min()
    ax.plot(prof[:, 0], prof[:, 1], color="#555555", lw=0.8)
    ax.scatter(
        df.loc[~big, "x"],
        df.loc[~big, "y"],
        s=0.6,
        color="#f47230",
        alpha=0.5,
        lw=0,
        label="rocks",
    )
    ax.scatter(
        df.loc[big, "x"], df.loc[big, "y"], s=1.6, color="#257de0", alpha=0.7, lw=0, label="balls"
    )
    ax.set_aspect("equal")
    ax.set_xlim(-5.6, 5.6)
    ax.set_ylim(-5.6, 5.6)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(f"{title}, t = {times[k]:.2f} s", color=TEXT, fontsize=10, loc="left")
axes[0].legend(frameon=False, fontsize=8, loc="upper left", markerscale=6, labelcolor=TEXT)
fig.tight_layout()
fig.savefig(out / "pilots_section.png", facecolor="white")

# --- 4. Training curves --------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
for label, _, hist, color in PILOTS:
    h = json.loads(Path(hist).read_text())
    ep = np.arange(1, len(h["val_loss"]) + 1)
    ax.plot(ep, h["val_loss"], color=color, lw=1.6, label=label + " (validation)")
    ax.plot(ep, h["loss"], color=color, lw=0.9, ls=":", label=label + " (training)")
ax.set_xlabel("epoch", color=TEXT2)
ax.set_ylabel("MSE (mill radii²)", color=TEXT2)
ax.set_yscale("log")
style(ax, "Training: loss per epoch (early stopping keeps the best validation epoch)")
ax.legend(frameon=False, fontsize=8, labelcolor=TEXT, ncol=2)
fig.tight_layout()
fig.savefig(out / "pilots_training.png", facecolor="white")
print("written", sorted(p.name for p in out.glob("pilots_*.png")))
