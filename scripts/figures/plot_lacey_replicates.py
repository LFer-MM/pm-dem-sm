"""Lacey index of the 10 production DEM runs (5 RMIC, 5 SIC) on one axis."""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
series = {
    "RMIC (randomly mixed start), seeds 1-5": ("#257de0", [f"sag_a_dataset_rmic_s{i}" for i in range(1, 6)]),
    "SIC (segregated start), seeds 0-4": ("#f47230", [f"sag_a_dataset_sic_s{i}" for i in range(5)]),
}

fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160)
for label, (color, runs) in series.items():
    curves = [pd.read_csv(f"{root}/{r}/analysis/lacey.csv") for r in runs]
    for c in curves:
        ax.plot(c.time, c.lacey, color=color, lw=1.0, alpha=0.55)
    end = pd.concat([c.tail(100).lacey for c in curves])
    last = curves[0].time.iloc[-1]
    lo, hi = min(c.tail(100).lacey.mean() for c in curves), max(c.tail(100).lacey.mean() for c in curves)
    ax.annotate(f"{label}\nlast 5 s: {lo:.3f}-{hi:.3f}", xy=(last, curves[0].lacey.iloc[-1]),
                xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color=TEXT)

ax.set_xlim(0, 118)
ax.set_xticks(range(0, 90, 10))
ax.set_xlabel("time since the mill starts from rest (s)   [9.5 rpm: 1 revolution = 6.3 s]", color=TEXT2)
ax.set_ylabel("Lacey mixing index (balls as tracer)", color=TEXT2)
ax.set_title("SAG_A DEM slice: mixing in 10 production runs (5 replicates per initial condition)",
             loc="left", color=TEXT, fontsize=12)
ax.grid(axis="y", color=GRID, lw=0.8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color("#bbbbbb")
ax.tick_params(colors=TEXT2)
fig.text(0.01, 0.01, "3,437 steel balls + 17,270 rocks, calibrated friction (mu_p 0.3, mu_w 0.5, mu_r 0.16); "
         "each line is one replicate (different random packing)", fontsize=8, color=TEXT2)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(out, facecolor="#ffffff")
print(out)
