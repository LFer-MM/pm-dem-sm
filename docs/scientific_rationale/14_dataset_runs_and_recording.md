# 14 -- Dataset runs, durations and recording

## Decision

| Item | Value |
|---|---|
| Start | Load a saved IC; damping 0; mill starts from rest at t = 0 and turns at 9.5 rpm ([11](11_mill_speed.md)) |
| Recording | From t = 0, one frame every **0.05 s** (columns `id,x,y,z,r,m,vx,vy,vz`) plus an exact frame-time index and a mill log (charge angle, power, kinetic energy, overlaps) |
| RMIC duration | **20 s** (3.2 revolutions at 9.5 rpm; Kishida: 2.5) -- decided 2026-11-02 |
| SIC duration | **85 s** (13.4 revolutions) -- 35 s (5.5 revolutions; Kishida: 5) decided 2026-11-02, extended 2026-11-11 because the mixing had not levelled off (Analysis, "Calibrated datasets") |
| Training window | 20 frames (1 s) starting **after the measured quasi-steady state** of kinetic energy / power -- not a fixed 3-4 s. **Superseded for the surrogate by [17](17_data_processing.md) (2026-12-04): 20 frames at Delta t_RNN 0.15 s (4 % of the measured trajectory period), 6.0-9.0 s** |
| Replicates | **5 per IC type, each with its own seed** (decided 2026-11-02): different random initial packings of the same charge, everything else identical; they show that the metrics do not depend on the microscopic arrangement. More if the spread is large compared with the segregation effect. Seed and thread count go into each manifest |
| Frame storage | Binary float32 (parquet), not per-frame CSV kept long term |

**Metrics** (decided 2026-11-02):

| Metric | Definition |
|---|---|
| Lacey's mixing index | Large particles (balls) as tracers; **cubic cells of 0.3 m** (2 cells across the 0.6 m slice; 0.028 D), cells with >= 15 particles |
| Granular temperature | Same 0.3 m cells |
| **Segregation result** | **Radial** fraction of large particles vs distance from the mill axis |
| Axial profile | Only as the **end-wall artefact check** ([10](10_mill_geometry.md)): near-wall layers (one ball diameter from each frictionless end wall) vs the centre layer; reported, not used as a result |

No spin-up stage before recording: spinning up first would destroy the IC.

## Evidence

| Source | What it says | Where | Verified |
|---|---|---|---|
| Kishida 2025 | "The DEM simulations ... were performed for 10 s starting from (a) the RM-IC and for 20 s starting from (b) the S-IC" | §3, PDF p6 | Yes |
| Kishida 2025 | "time step used in RNN (Delta t_RNN) was set to 0.05 s ... The raw DEM simulation data were extracted every 0.05 s between 3.0 and 4.0 s (20 frames), in which the quasi-steady state of particle kinetic energy was ensured. Subsequently, the time-series data for 15 frames were input into the RNN." | §3, PDF p6 | Yes |
| Kishida 2025 SM | "the particle kinetic energy reached quasi-steady state after 2.0 second" (Fig. S1, RM-IC) | Supplementary, PDF p1 | Yes |
| Kishida 2025 | Drum speed 15 rpm | Fig. 2(a), PDF p4 | Yes |
| Kishida 2025 | Each case uses **one** DEM run: the surrogate is built from 1 s of it and predicts the rest; no replicate runs | §3-4, PDF p6-10 | Yes |
| Kishida 2025 | Lacey: "the drum mixer was divided into cubic cells, and large particles were used as tracers ... the length of the cubic cell was set to 0.04D"; sensitivity analysis (Fig. S3): "the change in Lacey's mixing index was almost negligible at cell lengths smaller than 0.04D"; granular temperature on the same cells | §4.1, PDF p7-8 | Yes |
| Kishida 2025 | Reports radial and axial large-particle fractions; axial segregation towards its (real) end walls | Fig. 8b-c, PDF p7-8 | Yes |
| Owen & Cleary 2015 | Four centre-point repeats for error estimation | §3, Table 2, PDF p3 / j.21 | Yes |
| Boemer & Ponthot 2017 | "the system reaches the quasi-steady state after 2.5 s according to the position of the global center of gravity; 2.5 additional seconds are necessary to obtain sufficiently representative averages"; recording period 0.01 s | §3.1, PDF p8 / j.60 | Yes |
| Govender 2015 | Los Bronces SAG: "The computed power seems to stabilizes after six revolutions" | §3, PDF p14 / j.165 | Yes |
| Owen & Cleary 2015 | Charge features measured on the **steady** charge distribution | §4.1, PDF p4 / j.22 | Yes |

## PPT

| Slide | Content |
|---|---|
| 19 | "Simulaciones para Generacion de Datasets": dt = 1e-4, gravity_damping = 0.2, duracion_simulacion_sic = 20 s, duracion_simulacion_rmic = 10 s, save_particle_frames_dt = 0.05 s; F2_SIC_0..F2_SIC_400, F2_RMIC_0..F2_RMIC_200 |
| 21 | Lacey index per frame, cell 0.4732 m, min 15 particles per cell |
| 22 | RNN input (N, 15, [x, y, z, d]) |
| 30 | SIC 20 s (400 frames x 30 runs), RMIC 10 s (200 frames x 30 runs) |

## Current state

| Where | What |
|---|---|
| `config.py:210, 215, 216` | `start_frame = 126`, `dt0 = 7.05`, `dt_step = 0.05`: training window 6.0-7.0 s after the pilot's quasi-steady time (C14-5, commit `10da406`); `configs/pipeline_example.json` keeps 66 / 4.05 for the old-dataset walkthrough |
| `config.py:258-259`, `configs/pipeline_example.json` | `MetricsOptions.cell_size = 0.3` (C14-2, commit `5c194ab`), `min_particles_per_cell = 15` |
| `scenario.py` (`RunOptions`, `RUN_TYPE_STAGES`), `run_simulation.py` (`_stage_save_ic`, `_stage_load_ic`) | Three run types (C14-1, commit `69e6ea0`): `calibrate` (build, fill, settle, spinup, record), `make_ic` (build, fill, settle, save_ic: velocities zeroed; `ic/positions.csv`, `ic/scene.yade.gz`, `ic/ic.json` with seed, counts, J, phi, settle result and the material-set id in the IC's name) and `dataset` (load_ic, record from rest at t = 0; refuses an IC whose material-set id differs). `--seed N` (`run_simulation.py`, `pm-dem-sm dem-sim`) makes replicate N and appends `_sN` to the run name; `{seed}` in a dataset's `run.ic_dir` pairs it with `make_ic` replicate N. SAG_A scenarios: `configs/simulation/sag_a_make_ic_{rmic,sic}.json`, `sag_a_dataset_{rmic,sic}.json` (20 / 85 s; SIC 35 s until 2026-11-11) |
| `capture.py`, `simulation/postprocess.py` (`convert_frames`) | YADE writes one CSV per frame (its Python has no pandas / pyarrow); after a successful run `pm-dem-sm dem-sim` (or `dem-post <run-dir>`) converts them to float32 parquet (`id` int32, `m` string) and deletes the CSVs (C14-4, commit `69e6ea0`). Smoke test: 20 frames of 360 particles, 18 kB each |
| `yade_dem/capture.py` (`start_preview`), `run_simulation.py` (`_ensure_preview`) | Preview snapshots for watching a run (not training data): `record.preview_interval_s` (default 0.5 s, 0 = off) writes `preview/snap_*.csv` (frame columns) and `preview_index.csv` (time, stage, mill angle from a liner facet's orientation) in **every** stage, each file written under a temporary name and renamed; a resumed run drops the snapshots from the checkpoint time on. `pm-dem-sm dem-view` shows them with the frames (commit `8e1d4aa`) |
| `simulation/postprocess.py` (`segregation_profiles`, `lacey_series`) | `dataset` runs: radial large-particle fraction per frame (12 bins out to the radius inside liners) for the whole slice, the centre layer and the near-wall layers (one ball diameter from each end wall, V19), in `analysis/radial_fraction.parquet`; Lacey's index per frame on 0.3 m cells in `analysis/lacey.csv`; both summarised in the validation table (C14-3, commit `69e6ea0`) |
| `simulation/postprocess.py` (`validation_summary`) | V7: quasi-steady time of kinetic energy, power (10 % of the final level) and charge angle (2 deg) from the record-stage mill log, plus the Lacey plateau; passes if the quasi-steady time leaves at least the 1 s training window before the end. This is the measurement C14-5 will use to place `start_frame` / `dt0` |
| Existing dataset | Charge centre-of-mass angle: 0 deg (t = 0), 22 deg (2 s), 38 deg (4 s), 54 deg (10 s), 60 deg (20 s) -- still rising at 3-4 s |

## Analysis

Compare in revolutions, not seconds:

| | Kishida (15 rpm) | SAG (9.5 rpm) with the PPT durations | SAG with matched revolutions |
|---|---|---|---|
| RM-IC run | 10 s = 2.5 rev | 10 s = 1.6 rev | 15.8 s |
| S-IC run | 20 s = 5 rev | 20 s = 3.2 rev | 31.6 s |
| Training window | 3-4 s = 0.75-1.0 rev | 3-4 s = 0.48-0.63 rev | 4.7-6.3 s (if quasi-steady) |
| Quasi-steady KE | 2.0 s = 0.5 rev | 4.0 s = 0.63 rev (pilot; power 6.0 s = 0.95 rev) | -- |

- Copying Kishida's seconds gives the SAG run only 63 % of the revolutions.
- Kishida chose 3-4 s *because* kinetic energy was quasi-steady there. The
  criterion transfers, the numbers do not: the old SAG dataset's charge angle
  was still rising at 3-4 s. The training window must be placed after the
  measured quasi-steady time of the new runs (kinetic energy and power from
  the mill log).
- 0.05 s frames at 9.5 rpm are 0.0079 rev per frame (Kishida: 0.0125 rev), i.e.
  finer sampling per revolution; keeping 0.05 s is conservative and keeps the
  RNN Delta t identical.
- Govender's ~6 revolutions for power concerns long-term operation; mixing
  datasets do not need a stationary power, but the training window does need
  quasi-steady flow.
- **Replicates.** Kishida uses one run per case. Replicates here serve to
  show that the metrics do not depend much on the run; 5 per IC type give a
  usable mean and spread (Owen & Cleary estimated error from 4 repeats) at
  ~12 h of compute and ~4 GB of float32 frames for SAG_A's ~18,400
  particles, against ~70 h and ~22 GB for 30 + 30 (rough estimates, to be
  replaced by the pilot's timings).
- **Why different seeds, not the same run repeated.** On 1 thread YADE is
  bit-for-bit deterministic: repeating the same input gives identical runs
  and zero spread. On several threads (needed for speed) the order in which
  contact forces are summed varies, round-off differs and the chaotic
  granular flow amplifies it (test 2026-11-02: 3,000 spheres, 20,000 steps,
  4 threads, two runs: median 0.6 mm apart, 1.6 % of particles more than a
  radius apart) -- spread from uncontrolled noise. Different seeds instead
  sample, reproducibly, the arbitrary microscopic arrangement of a fixed
  macroscopic charge, give independent samples for means and confidence
  intervals, and allow run-wise train / test splits without leakage. V17
  checks determinism once on 1 thread.
- **Cell size.** 0.04 D is 0.43 m for SAG_A, which does not tile the 0.6 m
  slice. Kishida found Lacey's index insensitive to the cell size below
  0.04 D, so 0.3 m cubes (two across the slice, ~35 particles per cell on
  average) keep their method and fit the geometry.
- **Radial, not axial.** In the real mill's belly there is no end wall, so
  axial segregation in the slice is an artefact; radial segregation is the
  result, and the axial profile only checks the artefact.

### Pilot run (2026-11-06)

`sag_a_make_ic_rmic.json` then `sag_a_dataset_rmic.json`, seed 0: the SAG_A
slice with the grind-out counts (3,437 balls + 16,082 rocks), mu_r = 0.13,
friction not yet calibrated. 16 threads.

| | Result |
|---|---|
| Cost | make_ic: fill 51 min, settle 13 min (stop rule after 1.2 s); dataset: 20 s recorded in 95 min |
| Starting packing at rest | J = 0.2588, phi = 0.5845 (see [12](12_charge_fill_and_particles.md), [13](13_initial_conditions.md)) |
| Checks | V2 27.8 steps per collision; V3 mean 0.16 %, P99 1.7 %, max 8.1 % of d; V4 residual -0.2 %; V5, V6 (400 frames, constant counts), V14 pass |
| **Quasi-steady (V7)** | kinetic energy 4.0 s (0.63 rev), charge angle 5.0 s (0.79 rev), **drive power 6.0 s (0.95 rev)** |
| Lacey (V7) | plateau 0.997 (last vs previous window -0.002): the RMIC charge stays mixed over the 20 s |
| Near-wall vs centre (V19, reported) | large-particle fraction by number over the last 20 frames: centre 0.25, near-wall layers 0.12, slice 0.18. Not yet interpreted: ball centres cannot come closer than one ball radius to an end wall, so a layer one ball diameter wide holds fewer ball centres by construction |

**C14-5:** the 1 s training window starts after the slowest quasi-steady
time: **6.0-7.0 s** (0.95-1.11 rev; Kishida 3-4 s = 0.75-1.0 rev at 15 rpm).
With `frames_in` = 15 the prediction is seeded with frames 126-140
(6.30-7.00 s): **`start_frame` = 126, `dt0` = 7.05 s** (commit `10da406`).
Provisional on two counts, to confirm on the first calibrated datasets:
the calibrated friction can change the spin-up, and an SIC charge may take
longer than this RMIC one. The 20 s RMIC run leaves 13 s after the window
for prediction; SIC runs are 85 s (35 s until 2026-11-11, "Calibrated datasets").

Data (not in git): `data/raw/yade_runs/sag_a_make_ic_rmic_s0/`,
`data/raw/yade_runs/sag_a_dataset_rmic_s0/` (`validation.json`).

### Calibrated datasets (2026-11-10/12)

Phase C: 5 RMIC (seeds 1-5; `_s0` is the pilot) and 5 SIC (seeds 0-4)
datasets from the calibrated packings (mu_p 0.3, mu_w 0.5, mu_r 0.16;
3,437 balls + 17,270 rocks), 2 x 10 threads.

- **RMIC (20 s):** quasi-steady kinetic energy 4 s, power 4-6 s, charge
  angle 5 s; Lacey 0.997-0.998 at a plateau; every check passed. **C14-5
  confirmed:** the 6.0-7.0 s window starts after the slowest quasi-steady
  time (6 s on one seed, 4-5 s on the others).
- **SIC (35 s as first recorded):** the charge motion is steady within
  seconds (5-s means of the charge angle 50-51 deg, power ~1.1 MW), but the
  mixing is not: Lacey 0.85-0.88 at 35 s and still rising, V7 not met. A
  copy of seed 0 was extended in 25 s chunks (`--extend-record`, commit
  `aadae35`) to find where it levels off:

  | t (s) | 10 | 35 | 50 | 60 | 70 | 80 |
  |---|---|---|---|---|---|---|
  | Lacey (5-s means, seed 0) | 0.839 | 0.871 | 0.897 | 0.906 | 0.918 | 0.923 |

  The increments fall from ~0.01 to ~0.001 per 5 s; an exponential fit from
  15 s gives an asymptote ~0.96 (0.93-0.97) with a time constant ~50 s, so
  85 s covers ~75 % of the rise. **All five SIC datasets were extended to
  85 s** (13.4 revolutions), each from its own end-of-record checkpoint:
  Lacey 0.918-0.925 at 80-85 s, plateau and V7 met, every check passed, no
  escapes. 95 % of the rise would need ~165 s; not pursued. The SIC
  scenario now records 85 s directly.
- **Is an extension the same run? (restart test, 2026-12-31).** From the
  end-of-record checkpoint of `sag_a_dataset_rmic_p_s0` (periodic, 20,707
  particles, 9.5 rpm), with 1 thread (deterministic: the same 2,000 steps
  run twice are bit-identical): (a) 2,000 steps at once against (b) 1,000
  steps, `--extend-record` again, 1,000 more. The checkpoint itself is
  exact (load and save again: bit-identical state). One step after the
  restart, positions, velocities and all 17,801 contact forces are
  bit-identical; 4 of 23,875 bodies differ in angular velocity by
  2.2e-16 rad/s (the last bit): the collider is rebuilt on load and sums
  the contacts in another order. That rounding then grows like any
  perturbation of a granular flow: after 1,000 steps positions differ by
  <= 1.1e-10 m, velocities by <= 7e-8 m/s, contact forces by <= 1e-4 N.
  So an extension adds once a last-bit rounding of the same kind the
  multithreaded runs add every step (V17, [16](16_validation_checks.md));
  its effect on the metrics is bounded by the run-to-run spread the `_dup`
  replicates measure ([10](10_mill_geometry.md), "Periodic slice").

## Verdict and how to defend it

"Dataset runs start from the static IC and are recorded from t = 0 every
0.05 s, as in Kishida et al. (2025, §3). Durations are scaled by revolutions
(20 s and 85 s, i.e. 3.2 and 13.4 revolutions, against 2.5 and 5 in the
reference at 15 rpm; the SIC runs are longer because their mixing levels
off only after ~80 s), five replicates per initial condition show the
run-to-run spread, mixing is measured with Lacey's index on 0.3 m cubic
cells (Kishida et al. found it insensitive below 0.04 D) and segregation by
the radial fraction of large particles, and the 20-frame training window is placed after the measured quasi-steady
state of kinetic energy, the criterion used by Kishida et al. (§3, Fig. S1)."

## Open items / validation

- **End-wall artefact in segregation metrics** ([10](10_mill_geometry.md)) -- the near-wall vs centre profiles are computed (C14-3); still to be judged on the datasets:
  report the near-wall layers (~1-2 ball diameters from each frictionless
  end wall) separately from the slice centre, or show they agree;
  segregation next to the end walls has no counterpart in the real mill's
  belly.

- ~~Pilot RMIC run: measure the time to quasi-steady kinetic energy / power /
  charge angle; set `start_frame` / `dt0` from it.~~ Done (C14-5, commit `10da406`):
  6.0 s, window 6.0-7.0 s. Confirm on the first calibrated RMIC and SIC
  datasets. Confirmed on the 5 calibrated RMIC datasets (4-6 s).
- ~~Check the Lacey index curves reach their plateau within the run length
  (SIC 5 rev); extend if not.~~ Done 2026-11-11: RMIC at a plateau within
  20 s; SIC not at 35 s, extended to 85 s (Analysis, "Calibrated datasets").
- ~~Separate run types in the code: `calibrate` (spin-up, steady state),
  `make_ic`, `dataset` (record from rest).~~ Done (C14-1, commit `69e6ea0`).

## Pending code changes

| ID | Change | Current code | When |
|---|---|---|---|
| C14-1 | Run types: `dataset` (load IC, start from rest, record from t = 0 for 20 / 35 s; SIC 85 s since 2026-11-11), `calibrate` (spin-up, then record), `make_ic` | Done (`69e6ea0`) | Before datasets |
| C14-2 | `MetricsOptions.cell_size = 0.3` | Done (`5c194ab`) | With C14-3 |
| C14-3 | Radial large-particle fraction (result) and axial profile with near-wall vs centre layers (artefact check) | Done (`69e6ea0`) | Before datasets |
| C14-4 | Frames to parquet float32 at the end of each run; drop the per-frame CSVs | Done (`69e6ea0`) | Any time |
| C14-5 | `start_frame` / `dt0` from the pilot's quasi-steady time | Done (`10da406`): 126 / 7.05 | After the pilot |

