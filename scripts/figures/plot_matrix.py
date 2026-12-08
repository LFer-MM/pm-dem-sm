"""Heatmaps of the stride x SR-cell matrix over the four cases (SR seed 0).

Usage: plot_matrix.py <summary_dir> <out_png>
Reads <summary_dir>/s<stride>_c<cell>.json (one row per case).
"""

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
from matplotlib.colors import TwoSlopeNorm  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

src, out = Path(sys.argv[1]), Path(sys.argv[2])
TEXT, TEXT2 = "#191919", "#666666"
configs = [(3, 559, ""), (3, 419, ""), (3, 279, ""), (2, 559, ""), (2, 419, ""), (2, 279, "")]
configs += [(3, 279, "pooled_"), (2, 279, "pooled_")]
configs = [c for c in configs if (src / f"{c[2]}s{c[0]}_c{c[1]:03d}.json").exists()]
rows = {c: json.loads((src / f"{c[2]}s{c[0]}_c{c[1]:03d}.json").read_text()) for c in configs}
labels = [f"{0.05 * s:.2f} s, {c / 1000:.2f} m" + (", pooled" if p else "") for s, c, p in configs]
cases = [
    f"Case {r['case']}\n{r['model'].upper()}->{r['target'].upper()}" for r in rows[configs[0]]
]


def grid(fn):
    return np.array([[fn(r) for r in rows[c]] for c in configs], dtype=float)


panels = [
    ("Lacey mean error (%)", grid(lambda r: 100 * r["lacey_rel_error"]), "lacey", "{:.1f}", None),
    (
        "Ball speed / DEM, last snapshot",
        grid(lambda r: r["ball_speed"][-1] / r["ball_speed_dem"][-1]),
        "speed",
        "{:.2f}",
        1.0,
    ),
    (
        "Granular temperature / DEM, last snapshot",
        grid(lambda r: r["granular_t"][-1] / r["granular_t_dem"][-1]),
        "granular_temperature",
        "{:.2f}",
        1.0,
    ),
    (
        "Radial profile",
        grid(lambda r: 1.0 if r["verdict"]["radial"] else 0.0),
        "radial",
        None,
        None,
    ),
]
fig, axes = plt.subplots(1, 4, figsize=(17, 6.4), dpi=150)
for ax, (title, val, key, fmt, centre) in zip(axes, panels):
    passed = grid(lambda r, k=key: 1.0 if r["verdict"][k] else 0.0)
    if key == "radial":
        ax.imshow(val, cmap="Greens", vmin=-0.3, vmax=1.3, aspect="auto")
    elif centre is not None:
        lv = np.log2(val)
        lim = max(abs(lv).max(), 0.1)
        ax.imshow(lv, cmap="RdBu_r", norm=TwoSlopeNorm(0, -lim, lim), aspect="auto")
    else:
        ax.imshow(val, cmap="Oranges", vmin=0, vmax=val.max() * 1.1, aspect="auto")
    for i in range(val.shape[0]):
        for j in range(val.shape[1]):
            txt = ("pass" if passed[i, j] else "fail") if fmt is None else fmt.format(val[i, j])
            if fmt is not None and passed[i, j]:
                txt += "\npass"
            ax.text(
                j,
                i,
                txt,
                ha="center",
                va="center",
                fontsize=8.5,
                color=TEXT,
                fontweight="bold" if passed[i, j] else "normal",
            )
    ax.set_xticks(range(len(cases)), cases, fontsize=8, color=TEXT2)
    ax.set_yticks(
        range(len(labels)),
        labels if ax is axes[0] else [""] * len(labels),
        fontsize=8.5,
        color=TEXT2,
    )
    ax.axhline(2.5, color="white", lw=3)
    if len(configs) > 6:
        ax.axhline(5.5, color="white", lw=3)
    ax.set_title(title, loc="left", fontsize=10.5, color=TEXT)
    for s in ax.spines.values():
        s.set_visible(False)
axes[0].set_ylabel("RNN time step, SR cell size", color=TEXT2)
fig.suptitle(
    "Stride x SR cell matrix, four cases, SR seed 0 (Table 1 network; single-run models unless pooled). "
    "Speed / granular temperature: blue = too low, red = too high",
    x=0.01,
    ha="left",
    fontsize=11,
    color=TEXT,
)
fig.tight_layout()
fig.savefig(out, facecolor="white")
print("written", out)
