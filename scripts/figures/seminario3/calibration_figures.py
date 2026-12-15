"""Calibration figures of the Seminario 3 deck (Spanish labels): fill, power, toe / shoulder.

Usage (repo root)::

    PYTHONPATH=. .venv/bin/python scripts/figures/seminario3/calibration_figures.py <out_dir> \\
        data/raw/yade_runs/cal_final_mup0p3_muw0p5_mur0p16_r17270_s0 \\
        data/raw/calibration/final_point_r17270.json

Writes the three panels of the deck's calibration slide: Jb / Jc on the mill,
typical vs simulated power (cone allowance 5-13 %), and the last calibration
frame with the measured and typical toe and shoulder.
"""
import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import EllipseCollection
from matplotlib.patches import Polygon

from pm_dem_sm.visualization import run_viewer as rv

OUT = Path(sys.argv[1])
RUN = Path(sys.argv[2])
CAL = Path(sys.argv[3])
TEAL, TEAL_L, ROCK, INK, SOFT, GUIDE, GOLD = "#10566B", "#3C8097", "#D9772B", "#1C2024", "#3F454C", "#8A9097", "#B88A00"
W, H, DPI = 3.7, 1.8, 220
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})


def mill_outline(r_in=1.0, n=36, lifter_h=0.07, lifter_w=6.0):
    """Contorno de revestimiento con elevadores (ángulos en grados)."""
    pts = []
    step = 360 / n
    for k in range(n):
        a0 = k * step
        for a in np.linspace(a0, a0 + step - lifter_w, 6):
            pts.append((r_in * math.cos(math.radians(a)), r_in * math.sin(math.radians(a))))
        for a in (a0 + step - lifter_w, a0 + step):
            pts.append(((r_in - lifter_h) * math.cos(math.radians(a)), (r_in - lifter_h) * math.sin(math.radians(a))))
    return np.array(pts)


def chord_height(frac, r=1.0):
    """Altura y del nivel plano que deja la fracción `frac` del círculo debajo."""
    lo, hi = -r, r
    for _ in range(60):
        y = (lo + hi) / 2
        th = 2 * math.acos(-y / r)  # ángulo del segmento bajo y
        area = r * r * (th - math.sin(th)) / 2
        lo, hi = (y, hi) if area / (math.pi * r * r) < frac else (lo, y)
    return (lo + hi) / 2


def segment(y, r=1.0, n=80):
    x = math.sqrt(max(r * r - y * y, 0))
    a0, a1 = math.atan2(y, -x), math.atan2(y, x)
    angs = np.linspace(a0 if a0 > 0 else a0 + 2 * math.pi, 2 * math.pi + a1 if a1 < 0 else a1, n)
    angs = np.linspace(math.pi - math.asin(y / r), 2 * math.pi + math.asin(y / r), n)
    return np.array([(r * math.cos(a), r * math.sin(a)) for a in angs])


def fig_llenado():
    fig, ax = plt.subplots(figsize=(W, H), dpi=DPI)
    yc, yb = chord_height(0.276), chord_height(0.188)
    ax.add_patch(Polygon(segment(yc), closed=True, fc=ROCK, ec="none", alpha=0.85))
    ax.add_patch(Polygon(segment(yb), closed=True, fc=TEAL, ec="none"))
    # coraza lisa y 36 elevadores rectangulares hacia el interior, como en los slides anteriores
    th = np.linspace(0, 2 * math.pi, 400)
    ax.plot(1.0 * np.cos(th), 1.0 * np.sin(th), color=INK, lw=1.8, solid_capstyle="round")
    for k in range(36):
        a = 2 * math.pi * k / 36
        c, s = math.cos(a), math.sin(a)
        px, py = -s, c
        hw, r0, r1 = 0.02, 0.995, 0.9
        ax.add_patch(Polygon([(r0 * c - hw * px, r0 * s - hw * py), (r0 * c + hw * px, r0 * s + hw * py),
                              (r1 * c + hw * px, r1 * s + hw * py), (r1 * c - hw * px, r1 * s - hw * py)],
                             closed=True, fc=INK, ec="none"))
    for y, ty, txt, col in ((yc, yc + 0.22, "Jc 27.6 %  total", ROCK), (yb, yb - 0.3, "Jb 18.8 %  bolas", TEAL)):
        x = math.sqrt(1 - y * y)
        ax.plot([x, 1.18, 1.26], [y, y, ty], color=col, lw=1.4)
        ax.text(1.3, ty, txt, va="center", ha="left", color=col, fontsize=12.5, fontweight="bold")
    ax.set_xlim(-1.08, 3.1)
    ax.set_ylim(-1.08, 1.08)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(OUT / "s10_llenado.png", transparent=True, bbox_inches="tight", pad_inches=0.04)


def fig_potencia():
    v15 = json.loads(CAL.read_text())["V15"]
    plant = v15["P_charge_plant_kW"] / 1000
    sims = [(c["c_cone"], c["P_mill_kW"] / 1000, c["deviation"]) for c in v15["cases"]]
    labels = ["Típica de\noperación", f"Simulada, conos {sims[0][0] * 100:.0f} %\n(Doll, 2013)", f"Simulada, conos {sims[1][0] * 100:.0f} %\n(Morrell, en Doll 2013)"]
    vals = [plant, sims[0][1], sims[1][1]]
    fig, ax = plt.subplots(figsize=(W, H), dpi=DPI)
    bars = ax.barh(range(3), vals, color=[GUIDE, TEAL, TEAL_L], height=0.62)
    for i, (b, v) in enumerate(zip(bars, vals)):
        txt = f"{v:.1f} MW" if i == 0 else f"{v:.1f} MW  ({sims[i - 1][2] * 100:+.0f} %)".replace("-", "−")
        ax.text(v - 0.25, b.get_y() + b.get_height() / 2, txt, va="center", ha="right", color="white",
                fontsize=11.5, fontweight="bold")
    ax.axvline(plant, color=INK, lw=1, ls=(0, (3, 2)))
    ax.set_yticks(range(3), labels, fontsize=10.5, color=SOFT)
    ax.invert_yaxis()
    ax.set_xlim(0, plant * 1.04)
    ax.set_xticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    fig.savefig(OUT / "s10_potencia.png", transparent=True, bbox_inches="tight", pad_inches=0.04)


def fig_angulos():
    view = rv.RunView.open(RUN)
    row = list(view.frames().itertuples())[-1]
    df = rv.read_frame(row.path).sort_values("z")
    outline = rv.liner_outline(view.scenario, view.row_phase(row))
    radius = float(np.abs(outline).max())
    fig, ax = plt.subplots(figsize=(W, H), dpi=DPI)
    ax.fill(outline[:, 0], outline[:, 1], color="white", zorder=0)
    ax.plot(outline[:, 0], outline[:, 1], color=INK, lw=0.9, zorder=3)
    balls = rv._is_ball(view, df).to_numpy() if hasattr(rv._is_ball(view, df), "to_numpy") else rv._is_ball(view, df)
    diam = 2.0 * df["r"].to_numpy()
    cols = np.where(balls, TEAL, ROCK)
    ax.add_collection(EllipseCollection(diam, diam, 0.0, units="xy", offsets=df[["x", "y"]].to_numpy(),
                                        offset_transform=ax.transData, facecolors=cols, linewidths=0, zorder=2))
    meas = {k: v for v, k in [(a, t.split("\n")[0]) for a, t in rv.measured_angles(view)]}
    for a, col, ls, lw in ((meas["toe"], GOLD, "-", 2.0), (meas["shoulder"], GOLD, "-", 2.0),
                           (rv.TOE_MID_DEG, SOFT, (0, (4, 3)), 1.3), (rv.SHOULDER_MID_DEG, SOFT, (0, (4, 3)), 1.3)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        ax.plot([0.25 * radius * c, 1.1 * radius * c], [0.25 * radius * s, 1.1 * radius * s],
                color=col, lw=lw, ls=ls, zorder=4)
    # etiquetas agrupadas: título (Hombro / Pie) y debajo simulado y típico
    for x, y, ha, name, sim, typ in (
        (1.18 * radius, 0.95 * radius, "left", "Hombro", meas["shoulder"], rv.SHOULDER_MID_DEG),
        (-1.18 * radius, -0.42 * radius, "right", "Pie", meas["toe"], rv.TOE_MID_DEG),
    ):
        ax.text(x, y, name, ha=ha, va="center", color=INK, fontsize=11.5, fontweight="bold", zorder=4)
        ax.text(x, y - 0.27 * radius, f"simulado {sim:.0f}°", ha=ha, va="center", color=GOLD, fontsize=11,
                fontweight="bold", zorder=4)
        ax.text(x, y - 0.52 * radius, f"típico {typ:.0f}°", ha=ha, va="center", color=SOFT, fontsize=11, zorder=4)
    ax.set_xlim(-radius * 2.05, radius * 2.15)
    ax.set_ylim(-radius * 1.12, radius * 1.12)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(OUT / "s10_angulos.png", transparent=True, bbox_inches="tight", pad_inches=0.04)


fig_llenado()
fig_potencia()
fig_angulos()
print("ok")
