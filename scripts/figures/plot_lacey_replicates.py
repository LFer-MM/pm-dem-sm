"""Lacey index of the production DEM runs, one figure per initial condition.

Usage: plot_lacey_replicates.py <runs_root> <out_dir>
Writes lacey_replicates_rmic.png and lacey_replicates_sic.png; each figure has
its own y scale (RMIC stays near 1, SIC mixes from ~0.80).
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
CONDITIONS = {
    "rmic": ("RMIC (randomly mixed start)", "#257de0", [f"sag_a_dataset_rmic_s{i}" for i in range(1, 6)], "seeds 1-5"),
    "sic": ("SIC (segregated start: rocks bottom, balls top)", "#f47230", [f"sag_a_dataset_sic_s{i}" for i in range(5)], "seeds 0-4"),
}


def plot(root, out_dir, key):
    title, color, runs, seeds = CONDITIONS[key]
    curves = [pd.read_csv(f"{root}/{r}/analysis/lacey.csv") for r in runs]
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160)
    for c in curves:
        ax.plot(c.time, c.lacey, color=color, lw=1.0, alpha=0.55)
    mean = pd.concat([c.set_index("frame").lacey for c in curves], axis=1).mean(axis=1)
    ax.plot(curves[0].time, mean.to_numpy(), color=TEXT, lw=1.4, label="mean of the 5 replicates")
    ends = [c.tail(100).lacey.mean() for c in curves]
    last = curves[0].time.iloc[-1]
    ax.annotate(f"last 5 s: {min(ends):.3f}-{max(ends):.3f}", xy=(last, mean.iloc[-1]),
                xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color=TEXT)
    ax.plot([], [], color=color, lw=1.0, alpha=0.8, label=f"each replicate ({seeds}, different random packing)")
    ax.legend(loc="lower right", frameon=False, fontsize=9, labelcolor=TEXT)
    ax.set_xlim(0, last * 1.12)
    ax.set_xlabel("time since the mill starts from rest (s)   [9.5 rpm: 1 revolution = 6.3 s]", color=TEXT2)
    ax.set_ylabel("Lacey mixing index (balls as tracer)", color=TEXT2)
    ax.set_title(f"SAG_A DEM slice, {title}: 5 replicates", loc="left", color=TEXT, fontsize=12)
    ax.grid(axis="y", color=GRID, lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT2)
    fig.text(0.01, 0.01, "3,437 steel balls + 17,270 rocks, calibrated friction (mu_p 0.3, mu_w 0.5, "
             "mu_r 0.16); Lacey on 0.3 m cubic cells", fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    out = Path(out_dir) / f"lacey_replicates_{key}.png"
    fig.savefig(out, facecolor="#ffffff")
    print(out)


if __name__ == "__main__":
    for k in CONDITIONS:
        plot(sys.argv[1], sys.argv[2], k)
