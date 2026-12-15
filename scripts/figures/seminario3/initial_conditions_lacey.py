"""Initial conditions and Lacey bands of the Seminario 3 deck (Spanish labels), RMIC and SIC.

Usage (repo root)::

    PYTHONPATH=. .venv/bin/python scripts/figures/seminario3/initial_conditions_lacey.py \\
        data/raw/yade_runs <out_dir>

The RMIC Lacey curves are the uncapped ones written by
``scripts/experiments/seminario3/lacey_uncapped.py`` (run it first).
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import EllipseCollection

from pm_dem_sm.config import DATA_DIR
from pm_dem_sm.visualization import run_viewer as rv

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
TEAL, ROCK, INK, SOFT, GRID = "#10566B", "#D9772B", "#1C2024", "#5A6169", "#E3E7EA"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13.5})
COND = {
    "rmic": ([f"sag_a_dataset_rmic_s{i}" for i in range(1, 6)], "sag_a_dataset_rmic_s1", "#3C8097"),
    "sic": ([f"sag_a_dataset_sic_s{i}" for i in range(5)], "sag_a_dataset_sic_s4", "#D9772B"),
}
TRAIN = (6.1, 8.0)
TEST0 = 8.1


def snapshot(run, out):
    view = rv.RunView.open(ROOT / run)
    row = list(view.frames().itertuples())[0]
    df = rv.read_frame(row.path).sort_values("z")
    outline = rv.liner_outline(view.scenario, view.row_phase(row))
    radius = float(np.abs(outline).max())
    fig, ax = plt.subplots(figsize=(3.2, 3.2), dpi=220)
    ax.fill(outline[:, 0], outline[:, 1], color="white", zorder=0)
    ax.plot(outline[:, 0], outline[:, 1], color=INK, lw=0.9, zorder=3)
    balls = np.asarray(rv._is_ball(view, df))
    d = 2.0 * df["r"].to_numpy()
    ax.add_collection(EllipseCollection(d, d, 0.0, units="xy", offsets=df[["x", "y"]].to_numpy(),
                                        offset_transform=ax.transData, facecolors=np.where(balls, TEAL, ROCK),
                                        linewidths=0, zorder=2))
    ax.set_xlim(-radius * 1.02, radius * 1.02)
    ax.set_ylim(-radius * 1.02, radius * 1.02)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def lacey(key, out):
    runs, train, col = COND[key]
    if key == "rmic":  # sin tope en 1 (misma función que las bandas, clip=False)
        unc = DATA_DIR / "interim" / "seminario3" / "lacey_uncapped"
        cur = {r: pd.read_csv(unc / f"lacey_uncapped_rmic_s{r[-1]}.csv") for r in runs}
    else:
        cur = {r: pd.read_csv(ROOT / r / "analysis" / "lacey.csv") for r in runs}
    t = cur[runs[0]].time.to_numpy()
    n = min(len(c) for c in cur.values())
    mat = np.vstack([c.lacey.to_numpy()[:n] for c in cur.values()])
    t = t[:n]
    fig, ax = plt.subplots(figsize=(6.2, 2.6), dpi=220)
    ax.axvspan(*TRAIN, color="#C9D3D8", alpha=0.55, lw=0, zorder=0, label="ventana de entrenamiento")
    ax.fill_between(t, mat.min(0), mat.max(0), color=col, alpha=0.28, lw=0, zorder=1,
                    label="banda de referencia (5 réplicas)")
    ax.plot(t, cur[train].lacey.to_numpy()[:n], color=INK, lw=1.0, zorder=2, label="réplica que entrena y se pronostica")
    ax.axvline(TEST0, color=INK, lw=1, ls=(0, (3, 2)), zorder=3)
    if key == "rmic":
        ax.axhline(1.0, color=SOFT, lw=1, ls=(0, (1, 2)), zorder=1)
        ax.text(0.2, 0.9995, "1 = mezcla al azar", ha="left", va="top", fontsize=11, color=SOFT)
    y0, y1 = ax.get_ylim()
    ax.text(TEST0 + 0.01 * t[-1], y1 - 0.03 * (y1 - y0), "pronóstico →", ha="left", va="top", fontsize=12, color=INK)
    ax.set_xlim(0, t[-1])
    ax.set_xlabel("tiempo (s)", color=SOFT)
    ax.set_ylabel("índice de Lacey", color=SOFT)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=11.5, borderaxespad=0.2, columnspacing=0.9, handlelength=1.4)
    ax.grid(axis="y", color=GRID, lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#BBBBBB")
    ax.tick_params(colors=SOFT)
    fig.savefig(out, transparent=True, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    ends = mat[:, -100:].mean(1)
    print(key, "t_end", t[-1], "start", mat[:, 0].round(3), "last5s", ends.round(3))


for k, (runs, train, _) in COND.items():
    snapshot(train, OUT / f"s11_ic_{k}.png")
    lacey(k, OUT / f"s11_lacey_{k}.png")
print("ok")
