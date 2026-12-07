# 19 -- The surrogate model: network, prediction loop, boundaries and the SR term

The extended-RNNSR itself, between the processed data of
[17](17_data_processing.md) and the acceptance criteria of
[18](18_acceptance_criteria.md): the network and its training settings,
the prediction loop, how predicted particles are kept inside the mill, the
stochastic (SR) term, the random seeds and the software.

**Status: decided by the author 2026-12-07 (M1-M6).**

## Decision

| # | Item | Value |
|---|---|---|
| M1 | Network and training | **Kishida's Table 1 as the defaults, untuned**: GRU 20 -> Dense 15 (tanh) -> Dense 3 (linear), He initialisation, Adam (learning rate 0.01), MSE, 20 epochs, batch 500 (1,560 / 315 / 48 parameters). Training and 10 % particle-validation loss recorded every epoch and reported (as Kishida's Fig. S2); overfitting would be reported, not fixed by changing settings. The values stay configurable |
| M2 | Prediction loop | **Autoregressive with SR on, as the global defaults** (`prediction.autoregressive`, `stochastic.enabled`); the four case configurations also write both (and the seeds) so each file is a complete record. The 15 seed frames are **converted to local-mean positions with the DEM velocities (Eq. 1)** before the first step, as Kishida's Eq. 13. Teacher-forced prediction stays available as a diagnostic |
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

| Where | What |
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

## Open items / validation

- **Noise size (pilot).** sigma_v comes from instantaneous DEM velocities,
  as in Kishida; part of that fluctuation averages out over a 0.15 s step,
  so the noise may be large for this step. The earlier walkthrough
  over-mixed (Lacey 0.75 vs 0.60). If the pilot over-mixes again, the noise
  size is the first suspect, to be discussed with the author, not retuned
  silently.
- Correction counts: if a large share of particles needs correcting at
  every step, report and discuss.

## Pending code changes

| ID | Change | Current code | When |
|---|---|---|---|
| C19-1 | Install TensorFlow 2.22.0 / Keras 3.16.0 (CPU); `ml` optional dependency group, `requirements.txt`; test that the network has 1,560 / 315 / 48 parameters | not declared | First |
| C19-2 | Global defaults `autoregressive` True, `stochastic.enabled` True; docs (`stages/model.rst`, `cli.rst`, `python_pipeline.rst`) and tests updated | both False | Phase 7 |
| C19-3 | Seed frames converted with Eq. 1 (DEM velocities) before the first step | raw | Phase 7 |
| C19-4 | Boundary correction against the rotating liner and end walls (radial projection; z), theta(t) from the run's scenario with theta0 / direction fixed against `mill_liner.stl` and checked against `preview_index.csv`; correction counts per step written with the predictions | none | Phase 7 |
| C19-5 | SR grid anchored to the mill, 0.559 m in x, y and one full-depth cell in z | cubic, data-anchored | Phase 7 |
| C19-6 | Deterministic training with `train_seed`; SR generator per prediction with `sr_seed`; `dem_seed` / `train_seed` / `sr_seed` in every manifest and file name | `seed`, `stochastic_seed` | Phase 7 |
| C19-7 | Training reads `samples.npz` / `window.npz` (split by particle, scaled) and saves the model with its `MillScale`; prediction reads the target run's seed frames with stride 3, scales them and inverts the scaling, and refuses a target of another mill (C17-2, C17-3, C17-7 phase 7 parts) | one directory | Phase 7 |
