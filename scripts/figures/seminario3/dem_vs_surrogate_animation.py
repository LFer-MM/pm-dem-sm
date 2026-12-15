"""Side-by-side GIF of the Seminario 3 deck: DEM vs surrogate, end-on view (Spanish labels).

Needs a prediction folder with every predicted frame (the matrix folders keep
only two); regenerate case 1 with
``scripts/experiments/seminario3/computing_speed_threads.py 1``. Usage (repo root)::

    PYTHONPATH=. .venv/bin/python scripts/figures/seminario3/dem_vs_surrogate_animation.py \\
        data/interim/seminario3/threads10/case1 data/raw/yade_runs/sag_a_dataset_rmic_s1 <out.gif>
"""
import glob
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import EllipseCollection
from PIL import Image

from pm_dem_sm.visualization import run_viewer as rv

PRED, RUN, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
TEAL, ROCK, INK, SOFT = "#10566B", "#D9772B", "#1C2024", "#5A6169"
plt.rcParams.update({"font.family": "DejaVu Sans"})
view = rv.RunView.open(RUN)
rows = {int(r.frame): r for r in view.frames().itertuples()}
pf = sorted(glob.glob(str(PRED / "pred_frames" / "pred_frame_*.parquet")))
ks = [int(re.search(r"(\d+)\.parquet$", f).group(1)) for f in pf]
frames = []
for k, f in zip(ks, pf):
    row = rows[k]
    dem = rv.read_frame(row.path).sort_values("z")
    import pandas as pd
    pr = pd.read_parquet(f).sort_values("z")
    outline = rv.liner_outline(view.scenario, view.row_phase(row))
    R = float(np.abs(outline).max())
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.9), dpi=80)
    for ax, df, title in ((axes[0], dem, "Simulación DEM"), (axes[1], pr, "Modelo subrogado")):
        ax.fill(outline[:, 0], outline[:, 1], color="white", zorder=0)
        ax.plot(outline[:, 0], outline[:, 1], color=INK, lw=0.8, zorder=3)
        big = df["r"].to_numpy() > 0.05
        d = 2.0 * df["r"].to_numpy()
        ax.add_collection(EllipseCollection(d, d, 0.0, units="xy", offsets=df[["x", "y"]].to_numpy(),
                                            offset_transform=ax.transData,
                                            facecolors=np.where(big, TEAL, ROCK), linewidths=0, zorder=2))
        ax.set_xlim(-R * 1.03, R * 1.03)
        ax.set_ylim(-R * 1.03, R * 1.03)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(title, fontsize=15, color=INK, fontweight="bold")
    fig.text(0.5, 0.03, f"t = {float(pr['time'].iloc[0]):5.2f} s", ha="center", fontsize=13, color=SOFT)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.92, bottom=0.07, wspace=0.04)
    fig.canvas.draw()
    im = Image.frombuffer("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba()).convert("RGB")
    plt.close(fig)
    frames.append(im.quantize(colors=24, method=Image.Quantize.MEDIANCUT))
frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=100, loop=0, optimize=True)
print("frames", len(frames), "first k", ks[0], "last k", ks[-1])
