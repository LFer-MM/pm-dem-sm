# Seminario 3 figures (Spanish labels)

Figures and animations of the Seminario 3 deck (2026-12-10) that are drawn from
project data, kept so they can be redrawn for the thesis or the final defence.
Labels are in Spanish, as presented. Decorative illustrations, icons and
schematics of the deck are not here (presentation material only); the Lacey
plot of the four cases is `scripts/figures/plot_four_cases.py`.

| Script | Output | Inputs |
|---|---|---|
| `calibration_figures.py` | `s10_llenado.png`, `s10_potencia.png`, `s10_angulos.png`: fill levels, typical vs simulated power, toe / shoulder on the last calibration frame | a `cal_final_*` run and `data/raw/calibration/final_point_r17270.json` |
| `initial_conditions_lacey.py` | `s11_ic_{rmic,sic}.png`, `s11_lacey_{rmic,sic}.png`: initial condition of the trained replicate and Lacey of the five replicates with the training window | `data/raw/yade_runs`; RMIC uncapped Lacey from `scripts/experiments/seminario3/lacey_uncapped.py` |
| `dem_vs_surrogate_animation.py` | side-by-side GIF, DEM vs surrogate, case 1 from 8.1 to 20 s | a prediction folder with every frame (`computing_speed_threads.py 1` writes `data/interim/seminario3/threads10/case1`) and the target run |
| `walls_vs_periodic.py` | `paredes_vs_periodico.gif`, `perfil_axial.png`: end walls vs periodic slice | baseline runs and `data/interim/periodic_slice/test1` |

Each script's docstring has the command (repo root, `PYTHONPATH=. .venv/bin/python`).
Checked 2026-12-15: the four scripts reproduce the deck's PNG files byte for byte.
