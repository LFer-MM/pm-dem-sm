# 19 -- The surrogate model: network, prediction loop, boundaries and the SR term

The extended-RNNSR itself, between the processed data of
[17](17_data_processing.md) and the acceptance criteria of
[18](18_acceptance_criteria.md): the network and its training settings,
the prediction loop, how predicted particles are kept inside the mill, the
stochastic (SR) term, the random seeds and the software.

**Status: decided by the author 2026-12-07 (M1-M6); M1 amended
2026-12-07 (early stopping), Eq. 1 in x, y only (topic 17, D7). Pilot
phase 2026-12-07 / 08: pilots 1-5 and the experiments below (SR cell
size, RNN time step, the four cases, a stride x cell matrix, pooled
variants). No surrogate passes yet and **no experimental setting is
adopted**: the decisions above stand (Delta t_RNN 0.15 s, SR cell 0.559 m,
single-run training); pooling is an option for later (fallback), the SR
noise calibration is parked. Summary in "Where the experiments stand".**
**Amended 2026-12-14 (author): the working setting is Delta t_RNN 0.10 s
(stride 2), SR cell 0.279 m in x, y, single-run training (`s2_c279`), the
setting presented at Seminario 3 (2026-12-10); Kishida's values (0.15 s,
0.559 m) stay as the reference method. The config defaults are not changed
yet; the working setting runs from the matrix configurations. Still no
surrogate passes. See "Working setting and Seminario 3 checks".**

## Decision

| # | Item | Value |
|---|---|---|
| M1 | Network and training | **Kishida's Table 1 as the defaults, untuned**: GRU 20 -> Dense 15 (tanh) -> Dense 3 (linear), He initialisation (designed for ReLU layers; Glorot is the usual choice for tanh, kept because Table 1 is used untuned), Adam (learning rate 0.01), MSE, batch 500 (1,560 / 315 / 48 parameters). **Training length amended 2026-12-07 (option A):** not Table 1's 20 epochs (~540,000 updates on Kishida's ~15 million samples, ~3,700 on ours) but **until the 10 % particle-validation loss stops improving** (patience 20 epochs, best-validation weights kept), capped at ~540,000 updates (2,887 epochs here); the epoch count is a reported result. Training and 10 % particle-validation loss recorded every epoch and reported (as Kishida's Fig. S2); overfitting would be reported, not fixed by changing settings. The values stay configurable |
| M2 | Prediction loop | **Autoregressive with SR on, as the global defaults** (`prediction.autoregressive`, `stochastic.enabled`); the four case configurations also write both (and the seeds) so each file is a complete record. The 15 seed frames are **converted to local-mean positions with the DEM velocities (Eq. 1)** before the first step, as Kishida's Eq. 13, in x and y only (amended 2026-12-07, [17](17_data_processing.md), D7). Teacher-forced prediction stays available as a diagnostic |
| M3 | Boundaries | After the GRU and the SR term, at every step, particles outside the mill are moved to the nearest position inside (Kishida): against the **rotating liner** (plates and lifters, `mill_geometry.liner_profile`) at that step's mill angle, radially inward to the liner minus the particle radius, and back inside the **end walls** (r <= z <= depth - r). The mill angle theta(t) = theta0 + s omega t (9.5 rpm = 57 deg/s from the run's scenario; theta0 and the direction s fixed against the run's `mill_liner.stl`), **checked against the run's recorded angles** (`preview_index.csv`) before predicting. **Correction counts per step reported** |
| M4 | SR cells | **0.559 m (4 x ball diameter, Kishida) in x and y; one cell through the full 0.6 m depth in z**; grid **anchored to the mill** (from x = -R, y = -R, z = 0), Kishida's "fixed cubic cells"; sigma_v per velocity component from the DEM velocities of the training window, rocks and balls pooled, cells with < 15 observations get none |
| M5 | Seeds | **Training seed 0**, deterministic (Keras global seed + deterministic ops), one model per condition. **SR seeds 0-4**, one random generator per prediction (seed 0 the verdict, 1-4 reported; five to match the five DEM replicates, [18](18_acceptance_criteria.md), E6). The three kinds of seed are named apart everywhere: `dem_seed`, `train_seed`, `sr_seed` |
| M6 | Software | **TensorFlow 2.22.0 with Keras 3.16.0**, pinned, on **CPU**, declared as an optional dependency group `ml`; NumPy 2.5.4 unchanged. Parameter counts checked against Table 1 after installation |

## Evidence

| Source | What it says | Where | Verified |
|---|---|---|---|
| Kishida 2025 | Table 1: GRU 1,560, Dense (tanh) 315, Dense (linear) 48 parameters; n = 15; Adam (0.01); He; MSE; 20 epochs; batch 500; "Typical settings were employed"; implemented "using TensorFlow 2.13" | §3, Table 1, PDF p6 | Yes |
| Kishida 2025 | "The simulation system was divided into fixed cubic cells, and sigma_v(x) was calculated for each cell" | §2.1, PDF p3 | Yes |
| Kishida 2025 | The SR cell "was fixed at four times the diameter of the large particle"; sigma_v "calculated regardless of the particle size" | §2.3, §3, PDF p5-6 | Yes |
| Kishida 2025 | Step 4: the predicted position "was repeatedly input into the RNN and SR models until the target prediction time" | §2.1, PDF p4 | Yes |
| Kishida 2025b | sigma_v(x) on "fixed Cartesian grids" dividing the whole domain; "spatiotemporal averaging"; zero where too few particles | §2.3.2, PDF p6 | Yes |
| Kishida 2025b | Prediction from "the last frame of the DEM data ... as initial conditions. The initial data were converted using Eq. (13) before the prediction using the RNN"; "To generate reproducible random numbers, a fixed seed value was used for each grid"; "The predicted x ... was repeatedly used as the input data"; particles outside "corrected ... to the nearest position inside the simulation domain" | §2.4, PDF p6 | Yes |
| Kishida 2025b | SR grid "four times the diameter of the particle" | §3, PDF p8 | Yes |

## Current state

Code as of 2026-12-08 (branch `eq1-in-plane`, not yet merged): the
pending changes below are done (phase 7), plus Eq. 1 in x, y only
(`6e317c6`), early stopping (`d942587`), the pooled-dataset option
(`9c24fee`, off by default) and the figure scripts
(`scripts/figures/plot_pilots.py`, `plot_four_cases.py`,
`plot_matrix.py`). The table below is the state **before** phase 7, kept
as the record of what was changed.

| Where | What (before phase 7) |
|---|---|
| `model/rnn/model.py` | Table 1 network, He initialisation, Adam, MSE (`18e38cc`, Oct 2026) |
| `model/rnn/training.py` | Eq. 1 on the training frames (`18e38cc`); trains on `config.train_data_dir` with a split by sample (phase 7: `samples.npz`) |
| `model/sr/` | `SRModel`: sigma_v per component from DEM velocities, pooled over frames (`18e38cc`, `c006e93`); grid origin at the window's lowest particle; cubic cells |
| `model/prediction.py` | Eq. 4 with SR; autoregressive and SR exist as options, **both off by default**; seed frames loaded raw (no Eq. 1); no boundary handling; one directory, consecutive frames, metres |
| `config.py` | `autoregressive` False, `stochastic.enabled` False, `velocity_cell_size` 0.5588 m (cubic) |
| Environment | TensorFlow not declared in `pyproject.toml` / `requirements.txt`, not installed |
| `docs/source/examples/walkthroughs.rst:84` | Earlier autoregressive + SR run on the pre-calibration SIC data: Lacey 0.75 against the DEM's 0.60, "it mixes too much over the rollout" |

## Analysis

### Defaults (M1, M2)

Table 1 is used untuned: every value has a citation, and no setting is
chosen by looking at results. The project is an RNNSR, so its defaults are
the RNNSR (autoregressive feedback with the SR term); teacher-forced
prediction, which feeds the DEM frame at every step, measures only one-step
accuracy and is kept as a diagnostic. The case configurations write the
settings out so a rerun does not depend on code defaults.

### One prediction step (M2, M3)

```
1. GRU:       last 15 frames (scaled, local mean) -> x_bar at t_k; unscaled to metres
2. SR:        v_tilde ~ N(0, sigma_v(x)^2);  x = x_bar + v_tilde * Delta t   (Eq. 4)
3. Boundary:  theta_k = theta0 + s omega t_k; particles rotated by -theta_k into
              the mill frame, checked against the liner at theta = 0 and the end
              walls; outside -> moved radially inside / back within z; counted
4. Save:      corrected positions = predicted frame k
5. Feed back: corrected positions (scaled) appended to the window -> step k+1
```

The boundary comes last so that both model error and SR noise are
corrected, and before saving and feeding back so that no particle inside a
lifter is propagated. Radial projection approximates "the nearest position
inside" (close but not exact on the sloped lifter faces) and is simple to
state.

### Why the liner must rotate (M3)

Kishida's drum is a smooth cylinder: its interior does not depend on the
angle, so they need no angle. The SAG_A liner has 36 lifters 0.395 m high;
one 0.15 s step turns the mill 8.6 deg, about 0.8 m at the lifter tips. A
static cylinder (inside the plates) would let particles sit inside lifters.
The mill turns at constant speed from t = 0 of a dataset run: the recorded
angle is 0.0, 28.50, 57.00, 85.50 deg at 0, 0.5, 1.0, 1.5 s (57 deg/s =
9.5 rpm; 3.02 deg at 19.0 s after wrapping), so the angle is a formula of
time, more precise at the 0.15 s steps than the 0.5 s record, which serves
as the check.

### SR cells (M4)

At 4 x ball diameter the cubic cells are 0.559 m, against a 0.6 m slice: a
mill-anchored grid would leave a 0.04 m sliver at one end wall with too few
particles, hence no noise there, an artefact. Measured on the RMIC training
window (s4, 20 frames), with 0.559 m cells in x, y:

| | Value |
|---|---|
| sigma_v across the cross-section (228 cells with >= 15 observations) | 0.03 to 5.7 m/s per component; medians 0.19 / 0.39 / 0.12 m/s |
| sigma_v between the two halves of the depth, same x, y cell (222 cells) | median difference 5 / 4 / 6 %; 90th percentile 24 / 13 / 25 % |
| sigma_v near the end walls vs the centre (axial component) | 0.24 vs 0.37 m/s |

The SR information is in the cross-section (quiet bed, cascade, near-free
flight: two orders of magnitude); across the 4.3-ball-diameter depth sigma_v
changes by ~5 %, and the clearest depth effect is the frictionless-end-wall
artefact. One full-depth cell keeps Kishida's rule where there is room for
it. Anchoring the grid to the mill is Kishida's "fixed cubic cells"; the
present grid, started at the window's lowest particle, depends on the data.

### Seeds (M5)

A single seeded generator per prediction reproduces every draw because the
particle order is fixed (by id); Kishida's seed per grid cell gives the
same reproducibility. Training-seed sensitivity is not run (Kishida did
not; the SR seeds already show the prediction's spread).

### Software (M6)

Kishida's TensorFlow 2.13 does not support Python 3.12; 2.22.0 is the
newest release that does and installs without changing NumPy (2.5.4) or
pandas, which built the processed data. Keras 3 replaced Keras 2 in
TensorFlow 2.16; the network's parameter counts are checked against
Table 1 after installation, so "the same architecture" is verified, not
assumed.

## Verdict and how to defend it

"The surrogate is the extended-RNNSR of Kishida et al. (2025) with their
network and training settings unchanged (Table 1), predicting
autoregressively with the stochastic term from the target run's last DEM
frames, converted to local-mean positions as in their Eq. 13. Particles
predicted outside the mill are moved to the nearest position inside, as in
the reference, against the rotating liner and end walls of the SAG mill;
the number of corrections is reported. The stochastic term uses the
reference's cell size in the cross-section and one cell through the thin
slice, where the measured velocity fluctuations vary by only ~5 %."

## Pilot (2026-12-07): case 1, SR seed 0

Code `5435b52`; the RMIC model (`sag_a_train_rmic_s4`, train seed 0, 20
epochs, 34 s on CPU; final loss 4.0e-4, validation 3.6e-4 in mill radii^2)
predicting RMIC s4 from 9.15 s (73 steps, 16 s). Verdict (topic 18):
**fail** -- radial passes; Lacey (9.6 % of frames inside), speed and
granular temperature fail. Computing speed: prediction only **341 x**,
all steps **2.2 x** (Kishida: 240 x and 2.5 x).

| | Pilot (SR on) | Diagnostic: SR off | DEM band |
|---|---|---|---|
| Lacey, 9.15 -> 19.95 s | 0.999 -> 0.932 | 1.003 -> 0.785 | 1.009 -> 0.995 |
| Granular temperature, median at 19.5 s (m^2/s^2) | 0.30 | 0.053 | 0.079 |
| Mean ball speed at 19.5 s (m/s) | 4.12 | 3.91 | 3.71 |
| Toe / shoulder (deg), last revolution | 244.0 / 30.6 | -- | 241.0 / 35.7 (target run) |
| Corrections, liner / end walls (73 steps x 20,707) | 49,856 / 799,801 | 40,859 / 900,540 | -- |

One-step error of the trained GRU on the validation particles (m):

| | x | y | z |
|---|---|---|---|
| RMSE | 0.112 | 0.114 | 0.074 |
| True step (RMS) | 0.434 | 0.549 | 0.069 |
| Bias per step | -0.020 | +0.017 | +0.027 |

Findings, to discuss with the author before any change:

1. **SR noise too large** (the anticipated open item): with it,
   granular temperature is ~3.5 x the DEM's; without it, below.
2. **No skill along the axis:** in z the one-step error equals the step,
   with a +2.7 cm bias per step that accumulates in the rollout; ~60 % of
   the particles are put back within the end walls at every step, which
   would explain Lacey falling (particles piled at a wall).
3. **The local-mean targets leave the slice:** Eq. 1 subtracts the
   instantaneous velocity x 0.15 s; with axial velocities up to ~1.8 m/s,
   19 % of the z targets lie outside the 0.6 m slice (-0.97 to 1.10 m).
   At this step and slice width the axial local mean is mostly noise.
4. In x, y the model has skill (error ~a quarter of the step), and the
   charge shape stays close to the DEM's.

**Decision on finding 3 (2026-12-07, option A):** Eq. 1 in x and y
only. The finding was re-measured: most of the "19 % outside the slice"
are particles touching the end walls, shifted by millimetres (15 % even at
0.05 s); the real problem is that v_z dt correlates poorly with the actual
axial motion (0.31, against 0.97 in x), so Eq. 1 adds noise along the axis
([17](17_data_processing.md), "Eq. 1 along the axis"). Options not taken:
a smaller time step (does not remove the cause), no GRU in z (drops part
of the model), a heavier z weight in the loss (the targets would stay
noise). Finding 1 (SR noise) is next.

**Re-pilot with Eq. 1 in x, y (code `6e317c6`):** fail (no metric passes).
End-wall corrections fell from 799,801 to 316,026 (from ~60 % to ~21 % of
the particles per step) and z now targets the actual 2.2 cm axial motion,
but the one-step validation errors show a **systematic bias in every axis**
(x -2.8, y +2.3, z -1.3 cm per step; z RMSE 4.2 cm, twice the axial
motion). Fed back, it accumulates: without SR, Lacey falls from 1.005 to
0.47 (the charge unmixes); with SR, to 0.865, and granular temperature is
~4 x the DEM's. **Cause: under-training.** The validation loss was still
falling ~15 % over the last 5 of the 20 epochs (both pilots). Table 1's
20 epochs were set on ~15 million samples per epoch (3 million particles x 5
windows: ~27,000 updates per epoch, ~540,000 in all); here 93,000 samples
give 187 updates per epoch, ~3,700 in all, about 145 times fewer. **Decision (option A):** train until the validation
loss stops improving (patience 20, best weights kept), capped at
Kishida's ~540,000 updates; options not taken: a fixed ~2,900 epochs
(could pass the best point without the validation check), keep 20 epochs
(under-trained). Uses the validation loss only, as topic 18 allows.

**Pilot 3 (early stopping, code `d942587`):** training stopped at epoch 99
(best 79, 150 s); best validation loss 2.58e-4 (pilot 2: 3.25e-4). One-step
bias nearly gone (x +0.8, y -0.1, z -0.2 cm; RMSE 10.6 / 10.1 / 2.9 cm).
Verdict **fail**: Lacey 63 % of frames inside, mean relative error **1.9 %**
(Kishida: 1.8 %), radial passes; speed and granular temperature fail.

| | Pilot 3 (SR on) | Diagnostic: SR off | DEM |
|---|---|---|---|
| Lacey, 9.15 -> 19.95 s | 1.004 -> 0.967 | 1.005 -> 0.576 | 1.009 -> 0.995 |
| Ball mean speed at 19.5 s (m/s) | 5.48 | 5.44 | 3.71 |
| Granular temperature, median (m^2/s^2) | 0.142 | 0.012 | 0.079 |
| Toe / shoulder (deg) | 235.7 / 52.3 | 231.4 / 61.5 | 241.0 / 35.7 |
| Corrections, liner / end walls (73 steps) | 294,777 / 234,367 | 341,673 / 147,091 | -- |

With the one-step error small and unbiased, the rollout still drifts: the
charge moves ~50 % too fast and rides too high, is thrown against the
liner (~20 % of particles corrected per step) and, without SR, unmixes.
The errors compound when the model's own output is fed back; the SR term
partly masks it (Lacey) and is itself too large (granular temperature 1.8 x).

**Pilot 4 (experiment, not adopted): a bigger network, GRU 64 / Dense 32**
(Table 1: 20 / 15; configuration only), same data and early stopping,
code `ad06a84`: 77 epochs (best 57, 305 s), best validation loss 2.52e-4
(pilot 3: 2.58e-4, only 2 % lower with ~8 x the parameters). Verdict
**fail** (no metric passes). With SR: Lacey 1.002 -> 0.839 (7.8 % error),
ball speed 4.15 m/s, shoulder 49.3 deg, liner corrections 186,785;
without SR: Lacey 0.666, ball speed 3.97 m/s. Prediction speed-up 183 x
(pilot 3: 336 x). The rollout is steadier (speeds, corrections, less
unmixing without SR) but mixing with SR is worse: capacity is not the
limit -- the small network already learns about what this data allows.
Next: more training data (the five replicates pooled).

**Pilot 5 (experiment, option A): the five RMIC replicates pooled** for
training (`processing.pool_replicates`, `sag_a_train_rmic_pooled`, 466,000
training samples; Table 1 network, early stopping; code `9c24fee`): 34
epochs (best 14, 247 s), best validation loss 2.54e-4. Verdict **fail**,
radial passes. With SR: Lacey 1.003 -> 0.922 (4.5 % error), ball speed
4.24 m/s, toe / shoulder **241.3 / 39.5 deg** (DEM 241.0 / 35.7), liner
corrections **81,012** (pilot 3: 294,777), granular temperature 0.271
(3.4 x the DEM's); without SR: Lacey 0.775, ball speed 3.92 m/s.

Across pilots 3-5 the one-step validation loss stays at ~2.5e-4 with 8 x
the parameters or 5 x the data: the remainder is the random,
collision-driven part of the motion, which a deterministic network cannot
predict and the SR term is meant to supply. Pooling makes the rollout
markedly more physical (charge shape, liner hits, speed); what fails is
the random part (granular temperature 3.4 x, mixing): the SR noise size,
the next point.

**Cell-depth test (pilot 5, SR refitted on two 0.3 m cells through the
depth):** no effect - granular temperature 0.271 -> 0.276 (DEM 0.079),
Lacey 0.922 -> 0.924, speed and corrections unchanged. The full-depth
cell (M4) stays.

**Parked (not adopted, for later): calibrating the SR noise.** Option B:
one factor k on sigma_v, chosen in short rollouts inside the training
window (DEM-seeded, SR on, fed back) so the surrogate's granular
temperature matches the DEM's there; no test-period data. Reason it might
be needed: independent per-step draws (Eq. 4) double the variance of
frame-to-frame changes, and the noise also travels through the model.
Cost: a departure from Kishida (one fitted number), and granular
temperature becomes a weaker check. The user prefers to stay with
Kishida's method for now (2026-12-07); alternatives considered: A
(sigma_v / sqrt 2, covers only the doubling), C (keep, report the excess).

**Pooling replicates: optional, not part of the base method** (decided
2026-12-07). Kishida train on one run; pooling (pilot 5) stays available
(`processing.pool_replicates`, off by default) as a fallback if nothing
within Kishida's method works, and is kept in mind for later tries. The
next tests (SR cell size in the cross-section, M2; smaller RNN time step,
P2) use the single-run dataset and pilot 3's recipe; training seed
unchanged.

**M2 (experiment): smaller SR cells in the cross-section** (pilot 3 model,
SR refitted, one 0.6 m cell through the depth; case 1, SR seed 0).
Granular temperature 15 / 19.5 s: 0.183 / 0.142 (0.559 m) -> 0.134 / 0.111
(0.419 m) -> 0.107 / 0.077 (0.279 m), DEM 0.080 / 0.079: most of the
excess was the mean flow's shear inside the cell counted as random spread.
Everything else unchanged or slightly worse (ball speed 5.45-5.48 m/s,
shoulder 52 -> 58 deg, Lacey 0.967 -> 0.950, liner corrections 295k ->
322k): less noise remixes less of the model's own unmixing.

**P2 (experiment): Delta t_RNN = 2 frames = 0.100 s = 0.023 T**
(`period_fraction` 0.025, inside Kishida's <= 0.04 T; reprocessed into
`data/processed_stride2`: 20-frame window 6.10-8.00 s, D11 picks RMIC
**s1**, 119 predicted steps from 8.10 s; single run, Table 1, early stopping:
179 epochs, best 159, 267 s, validation 1.25e-4). Case 1, SR seed 0, SR
cell 0.559 m. With SR: **Lacey passes** (0.8 % error, 1.006 -> 0.986),
radial passes, ball speed 4.76 (DEM 3.72), toe / shoulder 237.7 / 45.1 deg
(DEM 240.9 / 35.7), liner corrections 174k over 119 steps (1,466 per step;
pilot 3: 4,038), granular temperature 0.38 (4.6 x). Without SR: Lacey
0.905 (pilot 3: 0.576), ball speed 4.69, granular temperature 0.037; toe /
shoulder not detected. The smaller step cuts the model's drift
markedly; the granular temperature excess grows (per-step errors divided
by a shorter step).

**P2 + M2 combined (experiment):** the 0.10 s model with SR cells of
0.279 m. Lacey **passes** (1.3 % error, 1.006 -> 0.976), radial passes,
granular temperature 0.23 / 0.21 (DEM 0.086 / 0.082; 2.6 x, from 4.6 x),
ball speed 4.79 (DEM 3.72), toe / shoulder 237.7 / 47.8 deg, liner
corrections 200k. Fails on speed and granular temperature.

**Stride 1 (experiment): Delta t_RNN = 0.050 s = 0.011 T**
(`data/processed_stride1`: 20-frame window 6.05-7.00 s, D11 picks s1,
259 steps; 30 epochs, best 10, 47 s, validation 5.9e-5; SR cells 0.279 m).
**Collapse**: the charge settles at the bottom and segregates completely
(Lacey 1.006 -> 0.096 with SR, 0.002 without; ball speed 0.96 / 0.21 m/s;
toe / shoulder ~270 deg; 1.0-1.5 M end-wall corrections). A 1 s window
(0.22 T) and per-step moves of a few centimetres leave the network too
little motion to learn; a small systematic error per step then
accumulates over 259 steps. Stride 2 is the best of the three time steps.

**Four cases at 0.10 s with 0.279 m SR cells (experiment, SR seed 0;
single-run models, Table 1; SIC model: SIC s4, 80 epochs, best 60, 123 s,
validation 1.15e-4).** Only case 1 holds:

| Case | Lacey (error, share in band) | Ball speed, last snapshot (DEM) | Granular T, last (DEM) | Corrections radial / axial |
|---|---|---|---|---|
| 1 RMIC -> RMIC s1 | **pass** (1.3 %, 100 %); radial pass | 4.79 (3.72) | 0.21 (0.082) | 200k / 291k |
| 2 RMIC -> SIC s4 | fail (4.7 %, 35 %); radial fail | 5.38 (3.47) | 0.081 (0.075) | 2.69 M / 2.05 M |
| 3 SIC -> RMIC s1 | fail (12.6 %, 3 %) | 3.02 (3.72) | 0.25 (0.082) | 10k / 443k |
| 4 SIC -> SIC s4 | fail (12.3 %, 0.4 %) | **1.56** (3.47), falling | 0.33 (0.075) | 9k / **4.65 M** |

The RMIC model runs the charge too fast on either target; the SIC model
runs it down (speed 2.85 -> 1.83 -> 1.56 m/s on SIC, charge shape not
detected, about 6,000 end-wall corrections per step), although both models
have the same one-step quality (RMSE 7 cm in x, y, 2 cm in z; bias <= 1.4
cm). Each single-run model carries its own drift; whether the SIC
behaviour is due to the 0.10 s step is not known (SIC was not run at 0.15
s).

**Matrix (experiment): Delta t_RNN {0.15, 0.10 s} x SR cell {0.559, 0.419,
0.279 m} x four cases, SR seed 0** (single-run models, Table 1; the
networks are identical across cell sizes, only the SR is refitted; new:
the 0.15 s SIC model, 90 epochs, best 70, 120 s, validation 2.64e-4;
summaries `reports/surrogate/matrix/`, figure
`reports/figures/matrix_stride_cell.png`). **No configuration passes any
case.** Ball speed fails everywhere; radial passes only in case 1.

- **Time step.** 0.10 s improves Lacey (case 1 passes at every cell size,
  0.8-1.3 %; case 2 error 10-12 % -> 4.5 %) but raises granular
  temperature (2.5-6.6 x at 0.56 m) and makes the **SIC model too slow**
  (0.45-0.85 x DEM). At 0.15 s **every** model is too fast (1.2-1.6 x),
  the SIC model included: **the SIC collapse comes from the 0.10 s step**,
  not from the SIC data alone.
- **SR cell size.** Smaller cells lower granular temperature in every
  case; at 0.15 s with 0.279 m the last-snapshot value is 0.69-1.15 x the
  DEM's in all four cases (the check still fails on the earlier
  snapshots). It barely changes speed and makes Lacey slightly worse (less
  remixing), except that at 0.10 s less noise also slows the SIC model
  further.
- **Speed is the model's drift, not the noise**: no cell size moves it,
  and no combination of the two knobs fixes it. Within Kishida's method
  the two knobs trade Lacey (0.10 s) against granular temperature
  (0.15 s, 0.28 m).

**Pooled variants (experiment; fallback option): both time steps, SR
cells 0.279 m, four cases, SR seed 0.** Pooled RMIC / SIC models from all
five replicates of each condition (Table 1, early stopping; 0.15 s RMIC =
pilot 5's network; 0.15 s SIC 135 epochs / 1,137 s; 0.10 s RMIC 84 / 712 s,
SIC 53 / 449 s); same targets as the matrix (rows in
`reports/surrogate/matrix/pooled_*.json` and the matrix figure). **Still
no case passes.**

- **0.10 s pooled, case 1 is the closest so far**: Lacey 0.3 % error,
  radial pass, ball speed **1.09 x** (4.06 vs 3.72 m/s), toe / shoulder
  241.6 / 32.1 deg (DEM 240.9 / 35.7), liner corrections 49k; fails on
  speed (threshold 5 %) and granular temperature (2.5 x).
- **Pooling removes the 0.10 s SIC slow-down**: the pooled SIC model is
  too fast (1.17-1.37 x) like every other model, not stalling.
- At 0.15 s pooled, the SIC-trained model passes Lacey and radial on RMIC
  (case 3, 1.2 %) while the judged case 2 gets worse (23.7 %).
- Speed improves with pooling (1.09-1.38 x vs 1.19-1.60 x single-run) but
  never reaches 5 %; granular temperature at 0.28 m is 1-2.5 x. Case 2
  (RMIC model -> SIC, 85 s) fails in every configuration (Lacey 4.5-24 %,
  speed 1.28-1.60 x).

## Where the experiments stand (2026-12-08)

All runs SR seed 0, Table 1 network, early stopping; figures in
`reports/figures/` (`pilots_*`, `four_cases_*`, `pooled_s2_*`,
`pooled_s3_*`, `matrix_stride_cell.png`), matrix rows in
`reports/surrogate/matrix/`.

| Lever | Within Kishida? | Effect | Status |
|---|---|---|---|
| Eq. 1 in x, y only | amendment (D7) | end-wall corrections 60 % -> 21 % per step | adopted |
| Early stopping | amendment (M1) | removes the under-training bias (pilot 2) | adopted |
| Bigger network (GRU 64 / Dense 32) | no | validation loss -2 %, Lacey worse | rejected (pilot 4) |
| Cell depth (two 0.3 m cells) | yes | no effect | rejected; full-depth cell kept |
| SR cell 0.419 / 0.279 m in x, y | yes (cell size) | granular temperature down to the DEM's at the last snapshot (0.15 s); speed unchanged; Lacey slightly worse | tested; 0.279 m is the working setting since 2026-12-14 |
| Delta t_RNN 0.10 s (stride 2) | yes (<= 0.04 T) | Lacey of case 1 passes; less drift in the RMIC model; granular temperature up; single-run SIC model slows the charge down | tested; working setting since 2026-12-14 |
| Delta t_RNN 0.05 s (stride 1) | yes | collapse | rejected |
| Pooled replicates | no (option, fallback) | speed closer (1.09-1.38 x), right charge shape on RMIC, removes the SIC slow-down; best case: 0.10 s pooled case 1 (Lacey 0.3 %, radial pass, speed 1.09 x, granular temperature 2.5 x) | option, not base method |
| SR noise calibration (option B) | no | -- | parked |

What fails everywhere: **ball speed** (every model too fast, or too slow
in the single-run 0.10 s SIC model) and, at the 0.10 s step, **granular
temperature**; the judged **case 2** (RMIC model -> SIC, 85 s) fails in
every configuration (Lacey 4.5-24 %, speed 1.28-1.60 x). The cause is a
systematic drift of the network over many fed-back steps (one-step errors
of ~7 cm in x, y with <= 1.4 cm bias), not the noise.

## Working setting and Seminario 3 checks (2026-12-14)

**Why the working setting.** Of the settings tested, Delta t_RNN 0.10 s
(2.3 % of the period T = 4.38 s, within Kishida's <= 4 %) with SR cells of
0.279 m is the only one in which case 1 passes Lacey and the radial profile
with a single DEM run. It was the setting shown at Seminario 3, so the
presentation and this record use the same models. Pooling the five replicates
is better still on case 1 but needs five short DEM runs per condition, which
takes most of the computing gain away (below); it stays an option.

Checks made for the presentation, with the scripts in
`scripts/experiments/seminario3/` (read-only on the matrix models; summaries
in `reports/surrogate/seminario3/`).

**Single run vs five pooled replicates** (matrix rows, SR seed 0; speed and
granular temperature as model / DEM at the last snapshot;
`training_and_replicates.json`):

| Case | Single run: Lacey error, share inside | speed | granular T | Pooled: Lacey error, share inside | speed | granular T |
|---|---|---|---|---|---|---|
| 1 (RMIC -> RMIC, 20 s) | 1.3 %, 100 % (pass; radial pass) | 1.29 x | 2.56 x | 0.3 %, 100 % (pass; radial pass) | 1.09 x | 2.53 x |
| 2 (RMIC -> SIC, 85 s) | 4.7 %, 35 % | 1.55 x | 1.08 x | 4.8 %, 49 % | 1.28 x | 1.84 x |
| 3 (SIC -> RMIC, 20 s) | 12.6 %, 3 % | 0.81 x | 3.06 x | 4.3 %, 10 % | 1.17 x | 1.77 x |
| 4 (SIC -> SIC, 85 s) | 12.3 %, 0 % | 0.45 x | 4.34 x | 12.8 %, 11 % | 1.37 x | 0.65 x |

**One-step training loss** (MSE on positions scaled by the mill radius, at
the best epoch; RMSE converted to metres):

| Model | Epochs (best) | MSE train | MSE validation | RMSE validation |
|---|---|---|---|---|
| single run, RMIC | 179 (159) | 1.14e-4 | 1.25e-4 | 6.0 cm |
| single run, SIC | 80 (60) | 1.10e-4 | 1.15e-4 | 5.7 cm |
| pooled, RMIC | 84 (64) | 1.20e-4 | 1.27e-4 | 6.0 cm |
| pooled, SIC | 53 (33) | 0.90e-4 | 0.87e-4 | 5.0 cm |

No overfitting (validation within 10 % of training; validation loss a
quarter to a half of the first epoch's). The four models have nearly the same
one-step error while their long forecasts differ widely (1.09-1.55 x in
ball speed on cases 1-2): **the one-step loss does not predict the
fed-back behaviour**, which supports the drift diagnosis above. The ~6 cm
averages x, y, z; in x, y alone it is the ~7 cm quoted above (about 20 % of
a ball's advance per step at ~3.7 m/s, and about one rock diameter).

**Computing speed with the prediction on 10 threads**
(`computing_speed_10_threads.json`). The matrix timed the surrogate on the
24 host threads and the DEM on 10; re-running the predictions of the
single-run model on 10 threads gives identical frames (max difference 0.0 m)
and:

| Case | DEM, predicted span | Prediction, 10 threads | Prediction only | All steps (short DEM + training + prediction) |
|---|---|---|---|---|
| 1 (20 s) | 5,976 s | 19.3-20.1 s (two runs) | 298-310 x | 2.3 x |
| 2 (85 s, DEM time estimated from its rate) | 41,125 s | 125.7-132.4 s (two runs) | 311-327 x | 9.7 x |

On 10 threads the prediction is ~1.6 times faster than on 24 (31.3 s and
206 s). The full-process ratio is dominated by the short DEM run (the
first 8 s), so it grows with the horizon. With five pooled replicates the
short DEM is five runs, and the full process falls to about 0.5 x (20 s)
and 2 x (85 s).

**Why the forecast of the segregated target starts low** (cases 2 and 4;
`startup_s2_c279.json`, `startup_pooled_s2_c279.json`). On
`sag_a_dataset_sic_s4` the DEM's Lacey is 0.861 at 8.0 s and 0.854 at 8.1 s;
the seed converted with Eq. 1 keeps 0.854, so the conversion is not the
cause. The first predicted step drops it to 0.76-0.79 with every model,
**with or without SR** (single run: 0.780 / 0.785 without SR, 0.775 / 0.771
with), so the noise is not the cause either. Replacing the predicted x, y by
the DEM's restores 0.853-0.856, replacing z leaves 0.76-0.78: **the drop
comes from the first in-plane step of the network.** The first-step
displacement against the DEM depends on the radial zone in the same way on
both targets (inner zone, r < 3.5 m: +24 to +56 cm in x, y; outer zone,
5.0-5.5 m: -23 to -26 cm in y; these
errors are against the raw DEM positions, so they include the Eq. 1 offset
v Delta t, not only the network error). On the mixed target every zone
holds ~15 % balls and the zone pattern does not change Lacey (1.010 ->
1.009). On the segregated target the zones hold 4 % to 53 % balls, so the
same pattern moves the two species differently (mean x, y error: balls
-13 / -12 cm, rock +20 / +26 cm for the single-run RMIC model) and mixes
the charge in one step. The drift diagnosis and this one agree: the error
is systematic and depends on where the particle is, which a model trained
on the one-step MSE does not penalise.

**Lacey above 1** (`lacey_uncapped_rmic.json`). Without the cap at 1
(C17-9), the five RMIC replicates stay between 0.991 and 1.015 over all 400
frames: a well-mixed charge sits around 1 within sampling noise, so the cap
does not hide a trend.

## Open items / validation

- **Next step (author to choose, 2026-12-08):** (1) report the method as
  it stands, the matrix and pooled variants as evidence; (2) a parked
  departure from Kishida aimed at the drift; (3) the best setting with SR
  seeds 1-4 to measure how much of case 1 is chance.
- **Parked departures from Kishida** (considered, not tried): predict the
  displacement x(t+Delta t) - x(t) instead of the absolute next position
  (targets the drift); the SR noise calibration (option B, Pilot 5 notes);
  the mill (liner) angle as a network input.
- **Early-stopping patience** (from the periodic-slice surrogate test,
  topic 10, 2026-12-09): validation losses can rise for ~10 epochs before
  falling again; patience 20 stopped one model at epoch 24 with the epoch-4
  weights, and patience 40 improved a second model (Lacey error 1.1 ->
  0.6 %). To be considered for M1 (patience 20 now); not changed.
- **Late SIC window** (topic 17 open item): an SIC model trained on 80-85
  s, not yet run.
- **Noise size.** Answered in part: the excess over the DEM's granular
  temperature is mostly the mean flow's shear inside the 0.559 m cell (M2);
  at the 0.10 s step the per-step error adds to it.
- **Correction counts** are reported with every prediction (radial /
  axial totals and the largest per step); they track the drift (lowest:
  0.10 s pooled case 1, 49k radial over 119 steps).
- **Disk use.** A full SIC prediction writes ~0.5-1 GB of frames; the
  experiment folders keep only `evaluation.json`,
  `evaluation_lacey.parquet`, `manifest.json`, `corrections.csv`, frame 390
  and the last frame (thinned 2026-12-08, see `docs/data_provenance.md`).
  The full 4 x 5 run needs its frames kept or thinned after evaluation.

## Pending code changes

| ID | Change | Current code | When |
|---|---|---|---|
| C19-1 | Install TensorFlow 2.22.0 / Keras 3.16.0 (CPU); `ml` optional dependency group, `requirements.txt`; test that the network has 1,560 / 315 / 48 parameters | Done (`d9ac112`): counts verified 1,560 / 315 / 48 under Keras 3.16 | First |
| C19-2 | Global defaults `autoregressive` True, `stochastic.enabled` True; docs (`stages/model.rst`, `cli.rst`, `python_pipeline.rst`) and tests updated | Done (`ba47c43`); Sphinx pages still to update | Phase 7 |
| C19-3 | Seed frames converted with Eq. 1 (DEM velocities) before the first step | Done (`ba47c43`) | Phase 7 |
| C19-4 | Boundary correction against the rotating liner and end walls (radial projection; z), theta(t) from the run's scenario with theta0 / direction fixed against `mill_liner.stl` and checked against `preview_index.csv`; correction counts per step written with the predictions | Done (`8d96941`); overlap up to the DEM's 2 % of a diameter tolerated (V3), so DEM frames give 6 (RMIC) / 17 (SIC) corrections over all predicted frames, against > 100,000 with the angle off by 5 deg | Phase 7 |
| C19-5 | SR grid anchored to the mill, 0.559 m in x, y and one full-depth cell in z | Done (`ba47c43`) | Phase 7 |
| C19-6 | Deterministic training with `train_seed`; SR generator per prediction with `sr_seed`; `dem_seed` / `train_seed` / `sr_seed` in every manifest and file name | Done (`ba47c43`) | Phase 7 |
| C19-7 | Training reads `samples.npz` / `window.npz` (split by particle, scaled) and saves the model with its `MillScale`; prediction reads the target run's seed frames with stride 3, scales them and inverts the scaling, and refuses a target of another mill (C17-2, C17-3, C17-7 phase 7 parts) | Done (`ba47c43`, `5435b52`) | Phase 7 |
