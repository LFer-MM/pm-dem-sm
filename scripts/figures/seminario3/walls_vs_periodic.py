"""End walls vs periodic slice (Seminario 3 deck, Spanish labels): side animation and axial profile.

Usage (repo root)::

    PYTHONPATH=. .venv/bin/python scripts/figures/seminario3/walls_vs_periodic.py <out_dir>

Reads the end-wall baseline runs and the periodic-slice test frames
(``scripts/experiments/periodic_slice``).
"""
import glob
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from pm_dem_sm.config import DATA_DIR

WALL = DATA_DIR / "raw" / "yade_runs"
PER = DATA_DIR / "interim" / "periodic_slice" / "test1" / "frames"
OUT = Path(sys.argv[1])
TEAL, ROCK, INK, SOFT, GRID = "#10566B", "#D9772B", "#1C2024", "#5A6169", "#E3E7EA"
DEPTH, RB = 0.6, 0.05
plt.rcParams.update({"font.family": "DejaVu Sans"})


def files(d):
    return sorted(glob.glob(str(d / "frame_*.parquet")))


def belly(df):
    ang = np.degrees(np.arctan2(df.y, df.x)) % 360
    m = (ang > 200) & (ang < 340)
    return df[m], np.hypot(df.x[m], df.y[m])


wall_f = files(WALL / "sens_baseline" / "frames")
per_f = files(PER)
n = min(len(wall_f), len(per_f))

# --- animación: últimos 60 cuadros (3 s)
frames = []
for i in range(n - 60, n):
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.9), dpi=80, sharey=True)
    for ax, f, title in ((axes[0], wall_f[i], "Con paredes laterales"), (axes[1], per_f[i], "Fronteras periódicas")):
        df = pd.read_parquet(f)
        df = df.assign(z=df.z % DEPTH)
        b, r = belly(df)
        big = b.r.to_numpy() > RB
        ax.scatter(b.z[~big], r[~big], s=1.2, color=ROCK, lw=0)
        ax.scatter(b.z[big], r[big], s=4, color=TEAL, lw=0)
        ax.set_xlim(-0.01, 0.61)
        ax.set_ylim(2.6, 5.45)
        ax.set_title(title, fontsize=14, color=INK, fontweight="bold")
        ax.set_xlabel("posición a lo largo del eje, z (m)", fontsize=11, color=SOFT)
        if f is wall_f[i]:
            ax.axvline(0, color=INK, lw=3)
            ax.axvline(DEPTH, color=INK, lw=3)
        else:
            for x in (0, DEPTH):
                ax.axvline(x, color=SOFT, lw=1.5, ls=(0, (4, 3)))
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(colors=SOFT, labelsize=9)
    axes[0].set_ylabel("radio (m)", fontsize=11, color=SOFT)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.9, bottom=0.17, wspace=0.06)
    fig.canvas.draw()
    im = Image.frombuffer("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba()).convert("RGB")
    plt.close(fig)
    frames.append(im.quantize(colors=24, method=Image.Quantize.MEDIANCUT))
frames[0].save(OUT / "paredes_vs_periodico.gif", save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)

# --- distribución axial (últimos 20 cuadros)
edges = np.linspace(0, DEPTH, 13)
mid = (edges[:-1] + edges[1:]) / 2


def profile(fl):
    frac, cnt = [], []
    for f in fl[-20:]:
        df = pd.read_parquet(f)
        z = df.z.to_numpy() % DEPTH
        big = df.r.to_numpy() > RB
        a, _ = np.histogram(z, edges)
        bb, _ = np.histogram(z[big], edges)
        cnt.append(a)
        frac.append(bb / np.maximum(a, 1))
    return np.mean(frac, 0), np.mean(cnt, 0)


walls = [profile(files(WALL / s / "frames")) for s in ("sens_baseline", "sens_baseline_s1", "sens_baseline_s2")]
per = profile(per_f)
plt.rcParams.update({"font.size": 12})
fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), dpi=200)
for j, (ax, ylab) in enumerate(zip(axes, ("fracción de bolas", "partículas por capa"))):
    for k, w in enumerate(walls):
        ax.plot(mid, w[j], "-o", color="#257DE0", lw=1.0 if k else 1.8, ms=3 if k else 5, alpha=0.45 if k else 1,
                label="con paredes (3 semillas)" if k == 0 else None)
    ax.plot(mid, per[j], "-o", color="#E07B39", lw=1.8, ms=5, label="fronteras periódicas")
    ax.set_xlabel("posición a lo largo del eje, z (m)", color=SOFT)
    ax.set_ylabel(ylab, color=SOFT)
    ax.grid(color=GRID, lw=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=SOFT)
axes[0].legend(frameon=False, fontsize=10.5, loc="lower center")
fig.tight_layout()
fig.savefig(OUT / "perfil_axial.png", transparent=True)
print("ok", n, [round(v, 3) for v in per[0]], [round(v, 3) for v in walls[0][0]])
