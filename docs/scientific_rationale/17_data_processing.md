# 17 -- Data processing for the surrogate (training, validation and test data)

First topic on the surrogate side: everything between the DEM frames of
[14](14_dataset_runs_and_recording.md) and the extended-RNNSR. The model
itself (architecture, hyperparameters, SR term, prediction loop) and the
acceptance criteria for its predictions belong to later topics; this one
fixes **which data the model sees, in what form, and which data judges it**.

**Status: proposed 2026-12-03; all decisions D1-D11 confirmed by the author 2026-12-04/06.**

## Decision

| # | Item | Value |
|---|---|---|
| D1 | Source of training data | **Both initial conditions, Kishida's four cases** (decided 2026-12-04): an RMIC-trained model (the main surrogate) and an SIC-trained model, each predicting RMIC and SIC runs. SIC training is a **planned test of Kishida's requirement** that training data be uniformly mixed (their cases 3-4 failed); expected result, stated before running: the SIC-trained model fails |
| D2 | Training window | **20 frames at Delta t_RNN = 0.15 s = 3.0 s, frames 123-180 (6.0-9.0 s)**, as both Kishida papers (20 training frames regardless of speed; ref. 37: the window follows Delta t_RNN), starting at the slowest RMIC quasi-steady time (C14-5); the **same window for both initial conditions** (Kishida: 3-4 s for both); `frames_in` 15 gives 5 windows per particle, 103,535 samples (decided 2026-12-04; replaces C14-5's 1 s window and the 0.25-revolution window decided earlier the same day) |
| D3 | Unit of testing | **Whole runs**, compared to the DEM through the metrics of [14](14_dataset_runs_and_recording.md). Every target run is seeded with its own 15 frames 138-180 (every 3rd frame, 6.90-9.00 s); prediction starts at 9.15 s (frame 183) and then runs on its own output |
| D4 | Predictions and reference | **Four predictions**, one per case: each model predicts the chosen run of each initial condition, seeded from that run's frames 138-180. Each prediction is judged against the **mean +- spread of the five DEM replicates** of the target condition (Kishida: one DEM run). Horizons: RMIC 9.15-19.96 s (73 steps), SIC 9.15-84.94 s (506 steps) (decided 2026-12-04) |
| D5 | Which runs train | **One model per initial condition** (2 models, as Kishida), trained on **the most representative replicate** (D11), not one model per seed (decided 2026-12-04). Datasets are never averaged: particles of different packings do not correspond |
| D11 | Replicate spread and choice of run | Before any training, from the DEM metrics already stored per run (`analysis/lacey.csv`, `analysis/radial_fraction.parquet`): the run closest to the five-run mean **within the training window 6.0-9.0 s** (rule in Analysis) is the training and prediction run, so no test-period data enters the choice; the five-run spread from 9.15 s on is the evaluation band (decided 2026-12-04) |
| D6 | Validation split (loss monitoring) | Inside the training window, **by particle**: 10 % of particles (all 5 of their windows), stratified by species (balls / rocks), fixed seed. Not by sample, not by time (decided 2026-12-04) |
| D7 | Features, target and time step | `x, y, z, r` in, next `x, y, z` out (Kishida Fig. 5, Table 1); positions converted to local mean components (Eq. 1) **in x and y only; z stays the actual position** (amended 2026-12-07 after the pilot, Analysis "Eq. 1 along the axis"). **Delta t_RNN = 0.150028 s** (every 3rd recorded frame; mean over the window): ref. 37's criterion Delta t_RNN <= 0.04 T with the measured mean trajectory period **T = 4.38 s** (0.04 T = 0.175 s; 0.15 s = 3.4 % of T, inside ref. 37's chosen 2.7-3.85 %) (decided 2026-12-04) |
| D8 | Scaling | **Geometric scaling, nothing fitted from particle data:** `(x, y, z - depth/2) / R`, `r / r_large`, with R = half the diameter inside liners, `depth` and `r_large` **read from the run's scenario / manifest** (SAG_A: R = 5.355 m, depth 0.6 m, r_large 0.06985 m), never written in the code; saved with the model and inverted on its output. Per-axis standardisation rejected (decided 2026-12-04) |
| D9 | Integrity gate | A run enters processing only if it passes the checks in Analysis "Integrity gate", on **every frame**; a failing run is **refused, not repaired**; a refused training run stops processing with a report, its replacement (next-ranked, D11) named explicitly; window placed on all three signals (6.0 s), runs accepted on kinetic energy in both conditions, power and angle recorded (decided 2026-12-05/06) |
| D10 | Outputs | **Pre-built** processed dataset per trained model (window, scaled training / validation arrays, manifest) and **reference-band files** per initial condition, written before any training or prediction; DEM truth and seed frames referenced, not copied; every processed folder gets a row in `docs/data_provenance.md` (decided 2026-12-06) |

## Evidence

| Source | What it says | Where | Verified |
|---|---|---|---|
| Kishida 2025 | Table 2, initial particle positions used in each step (surrogate modelling / prediction): case 1 RM / RM, case 2 RM / S, case 3 S / RM, case 4 S / S | §3, Table 2, PDF p6 | Yes |
| Kishida 2025 | One DEM run per initial condition: RM-IC 10 s, S-IC 20 s; no replicate runs mentioned | §3, PDF p6 | Yes (text search) |
| Kishida 2025 | Case 1: "The results from 4 to 10 s were predicted using the RNNSR", i.e. the rest of the run whose 3-4 s trained it; the prediction is fed back "repeatedly ... until the target prediction time" | §4.1, PDF p7; §2.1, PDF p3 | Yes |
| Kishida 2025 | Case 4: training and prediction on the S-IC run, "even though the data was continuous between training and prediction" | §4.2, PDF p10 | Yes |
| Kishida 2025 | "The initial particle position in the prediction corresponds to the target initial condition in the prediction" (that the seed frames are the target run's own frames before 4 s is implied, not stated) | §3, PDF p6-7 | Yes |
| Kishida 2025 | Case 2: "the RNNSR trained on data initiated from RM-IC could predict the change in the mixing index under S-IC"; "The results from 4 to 20 s were predicted" | §4.2, PDF p9 | Yes |
| Kishida 2025 | Case 3: "the RNNSR constructed based on the data initiated from S-IC could not predict the mixing and segregation initiated from RM-IC. This result was attributed to the uniformity of the spatial arrangement of large and small particles in the training data" | §4.2, PDF p10 | Yes |
| Kishida 2025 | Case 4 (S-IC in both steps) "significantly deviated from those of the DEM simulation, even though the data was continuous between training and prediction ... it was found that uniformly distributed training data is necessary for accurate prediction" | §4.2, PDF p10 | Yes |
| Kishida 2025 | Training data: frames every 0.05 s "between 3.0 and 4.0 s (20 frames), in which the quasi-steady state of particle kinetic energy was ensured. Subsequently, the time-series data for 15 frames were input into the RNN"; "Typical settings were employed for the RNN training" | §3, PDF p6 | Yes |
| Kishida 2025 | Table 1: GRU, dense tanh, dense linear; n = 15; Adam (learning rate 0.01); He initialisation; MSE loss; 20 epochs; batch 500 | §3, Table 1, PDF p6 | Yes |
| Kishida 2025 | Eq. 1: the local mean component is the position minus v_i Delta t_RNN; Delta t_RNN "was optimized according to a criterion reported in a previous study [37]" | §2.1, §3, PDF p3, p6 | Yes |
| Kishida 2025 | Fig. 5: input matrix of local mean positions and particle size over N particles and n frames | §2.3, PDF p5 | Yes |
| Kishida 2025 | Delta t_RNN "was set to 0.05 s. Delta t_RNN was optimized according to a criterion reported in a previous study [37]"; the 4 % value and the drum's period are not given in this paper | §3, PDF p6 | Yes |
| Kishida 2025 | Trajectory periods by FFT: "obtained for the X- and Z-components perpendicular to the rotation axis ... averaged separately for large and small particles"; the mean period changes as segregation develops (large up, small down) | §2.2.2, Fig. 3a, PDF p4-5 | Yes |
| Kishida 2025b (ref. 37) | "The criterion for the appropriate time step was 4 % of the mean period of the original particle trajectory" | Abstract, PDF p1; Conclusions, PDF p12 | Yes |
| Kishida 2025b | Delta t_RNN^C = 0.04 T; "the time step for the RNNSR should be smaller than 0.04T"; Table 3: T = 2.95 / 1.04 / 0.66 / 0.58 s and Delta t_RNN = 0.08 / 0.04 / 0.02 / 0.02 s at 10 / 30 / 50 / 70 rpm (2.71-3.85 % of T) | §4.2, Table 3, PDF p9 | Yes |
| Kishida 2025b | "20 frames of constant data were acquired regardless of the drum rotation speed. Thus, a smaller optimized time step ... resulted in a shorter time range owing to the constant number of frames"; training window starts at the kinetic-energy quasi-steady time | §4.2, PDF p9 | Yes |
| Kishida 2025b | T: per particle, the frequency at the maximum of the FFT spectrum (X and Z, perpendicular to the axis); averaged over all particles; T = 1 / mean frequency; "Three seconds of DEM simulation data ... were used for FFT analysis"; m = 20 training frames, n = 15 input frames | §3, §4.1, PDF p8 | Yes |
| Kishida 2025 SM | Fig. S2: "training and test loss values over epochs at the Step 3 in case 1" (how the test set was drawn is not stated) | PDF p2 | Yes |
| Kishida 2025 | Data scaling / normalisation: not mentioned | whole paper | Yes (text search) |

## Current state

| Where | What |
|---|---|
| `data_processing/run_data_processing.py` | `process_datasets` (phase 6, `aea958c`): T and Delta t_RNN, frame plan, gate, ranking and choice, training datasets and bands per condition (D10), with manifests; stops with a report if the chosen run is refused; replaces the CSV -> parquet stage. Config: `ProcessingOptions` (`config.py`), `do_process` |
| `data_processing/integrity.py` | `check_run` / `check_consistent` (C17-1, C17-6, `6784fe2`): every check of D9 on every frame, frame interval with one-DEM-step jitter and located extension joins |
| `data_processing/period.py` | `trajectory_period`, `rnn_time_step` (C17-10, `dd0c2ce`) |
| `data_processing/scaling.py` | `MillScale` (C17-3, `497636b`): mill radii, constants from the scenario, `same_mill` guard |
| `data_processing/dataset.py` | `particle_split`, `split_by_particle` (C17-4, `042119d`); `train_test_split` (by sample) kept for `model/rnn/training.py` until phase 7 |
| `data_processing/bands.py` | Frame plan, replicate metrics from the frames, ranking, min-max bands, speed / granular-temperature snapshots (C17-8, C17-11, `e9babe7`; float32 tracer fix `b332697`) |
| `metrics/`, `simulation/postprocess.py` | One metric definition (C17-9, `bc32543`): cells anchored to the mill (`mill_cell_origin`), radial bins 0 to R (`mill_radial_bin_edges`), constants `METRIC_*` in `config.py`. DEM runs post-processed before it binned Lacey from each frame's own corner; the bands recompute both metrics from the frames |
| `model/training.py`, `model/prediction.py` | Still read one frames directory with consecutive frames and raw metres (`config.train_data_dir`, `data_dir`, `start_frame` 126, `dt_step` 0.05): phase 7 |
| Data | RMIC s1-5: 400 frames (20 s); SIC s0-4: 1,700 frames (85 s); frame interval 0.050009 s on average (`frames_index.csv`: 2,000 or 2,001 DEM steps of 2.5e-5 s, i.e. 0.050000 or 0.050025 s; one join at 35 s in every SIC run, see Integrity gate); columns `id, x, y, z, r, m, vx, vy, vz` float32; 20,707 particles (3,437 balls r = 0.06985 m, 17,270 rocks r = 0.034925 m), same id set in the first and last frame (checked on rmic_s1, sic_s0) |

## Analysis

### All four cases (D1)

Kishida's four cases separate the initial condition used to build the
surrogate from the one it predicts. Only RM-IC training works: S-IC
training fails even on S-IC itself (case 4), because a segregated charge
never shows the model large particles in the regions they will later
reach. Their conclusion rests on one run per case in a laboratory drum.

All four cases are repeated here rather than citing the result, for three
reasons: (1) the SAG_A system differs (industrial scale, steel balls vs
ore, density ratio 2.75 on top of the 2:1 size ratio), so whether the
requirement carries over is open; (2) the SIC differs: Kishida segregated
along the drum axis, SAG_A's SIC puts the rocks at the bottom and the balls
on top ([13](13_initial_conditions.md)), and by the 6-7 s window it is
already partly mixed (Lacey ~0.84 at 10 s, [14](14_dataset_runs_and_recording.md)), so the outcome is not
known in advance; (3) a full 2 x 2 design shows the effect instead of
citing it. The data exist and training / prediction cost minutes, so the
cost is the analysis. The RMIC-trained model stays the surrogate whose
accuracy is reported; the SIC-trained model answers whether Kishida's
requirement holds here. Expected result recorded before running: it
fails.

### Testing on whole runs (D3, D4)

The extended-RNNSR is judged by what it predicts over the rest of a run
(Lacey index, radial segregation, velocity distribution, granular
temperature, computing speed), not by its one-step loss. The test data
are therefore **runs**, never samples: the DEM frames after 7.0 s of each
target run. Seeding every target at the same time as the training window
follows Kishida (training 3-4 s, every prediction from 4 s).

The five replicates per initial condition (different random packings,
everything else equal) were recorded to show that the DEM result does not
depend on the microscopic arrangement ([14](14_dataset_runs_and_recording.md)), not to multiply surrogates.
They enter the surrogate study in two places only: the choice of the
training run (D11) and the reference band (D4). The band is a firmer
reference than Kishida's single DEM run, and it sets the floor: the
surrogate cannot be expected to agree with the DEM better than two DEM
replicates agree with each other.

One model per seed (10 models, 100 predictions) was considered and
rejected: it would measure the surrogate's sensitivity to its training
run, which is not the question, at ~23 GB of predicted frames. Averaging
the datasets is not possible: particle *i* of one packing has no relation
to particle *i* of another, so an averaged run has no physics; only
metrics can be averaged. A pooled model trained on several windows is an
extension beyond Kishida, kept as an open item.

### Time step and training window (D7, D2)

Kishida et al. (2025, §3) set Delta t_RNN = 0.05 s "according to a
criterion reported in a previous study [37]"; that study (Kishida et al.
2025b) gives the criterion **Delta t_RNN <= 0.04 T**, T the mean period of
the particle trajectories, and keeps **20 training frames and 15 input
frames** at every drum speed, so the window and the input history are
fixed in units of T, not of seconds or revolutions.

**T at SAG_A** (ref. 37's method: per particle, the dominant FFT
frequency of the two coordinates perpendicular to the axis, here x and y;
mean over particles; T = 1 / mean frequency; script and runs in the
validation README when coded, C17-10):

| Data | Length | T (s) | Balls / rocks |
|---|---|---|---|
| RMIC s1, frames 120-399 (6-20 s) | 14 s | **4.38** | 4.30 / 4.38 |
| RMIC s3, frames 120-399 | 14 s | **4.37** | 4.30 / 4.38 |
| SIC s0, frames 120-1699 (6-85 s) | 79 s | 4.70 | 4.45 / 4.76 |
| RMIC s1, frames 120-179 (6-9 s, ref. 37's 3 s) | 3 s | 3.00 (artefact) | -- |

Ref. 37's 3 s of data cannot resolve T here: T is longer than 3 s, so the
FFT returns its lowest non-zero frequency (1 / 3 s) for every particle.
The longest steady RMIC span (14 s, frequency step 0.07 Hz) is used; the
two seeds agree to 0.01 s. The SIC value is longer and species-dependent
while the charge mixes, as Kishida's Fig. 3a shows for segregation.
T = 4.38 s (RMIC, the main training condition) is about 0.7 revolutions
(6.3 s).

| | Kishida 2025b (Table 3) | SAG_A |
|---|---|---|
| T | 0.58-2.95 s | 4.38 s |
| 0.04 T | -- | 0.175 s |
| Delta t_RNN chosen | 2.71-3.85 % of T | **0.150028 s** = 3 recorded frames = **3.4 % of T** (0.20 s would be 4.6 %, above the limit); 3.2 % of the SIC value |
| Training window | 20 frames | 20 frames = **3.0 s, frames 123-180, 6.0-9.0 s** (0.68 T) |
| Input history (`frames_in` 15) | 15 frames | 2.25 s = 0.51 T |
| Prediction starts | after the window | 9.15 s (frame 183) |

**Adopted vs derived.** Only Delta t_RNN is derived (from the measured T).
The 20 training frames (m) and 15 input frames (n, `frames_in`) are
**adopted constants** of both reference studies (Kishida 2025, §3 and
Table 1, PDF p6: "Typical settings were employed"; Kishida 2025b, §3,
PDF p8, kept "regardless of the drum rotation speed", §4.2, PDF p9),
stated without a derivation or a sensitivity study (probably inherited
from their first RNNSR papers, refs. [36, 42] of Kishida 2025b, not in
Zotero). The window (20 Delta t = 3.0 s) and the input history
(15 Delta t = 2.25 s) follow from them. Defence: "m = 20 and n = 15 as in
both reference studies, which keep them constant across operating
conditions and adapt only the time step to the flow"; Kishida 2025b shows
this holds over a fivefold change of T (10-70 rpm). Varying m or n is a
model-sensitivity question for the model topic.

The recorded 0.05 s would also satisfy the criterion (1.1 % of T), but
with 15 input frames the model would see 0.75 s = 0.17 T of each
trajectory, a nearly straight piece of its loop, against about half a
period in Kishida's set-ups, and the predictions would need three times
as many steps (SIC: 1,547 instead of 506), each adding error. The
0.25-revolution window decided first (32 frames at 0.05 s) followed
neither paper's rule and is replaced. Both choices are fixed by the
criterion before any training, never by comparing predictions.

Cost: the DEM must supply 9.0 s instead of 7.0 s before training (+29 %;
the 6 s start-up from rest is needed in every case); with 5 windows per
particle the training set has 103,535 samples, the same 20-frame design
as both papers.

**Same window for SIC.** Kishida used 3-4 s for both conditions and
showed the kinetic-energy steady state only for RM-IC (Fig. S1: "under
randomly mixed initial condition ... after 2.0 second"); their S-IC
window was never shown steady and its mixing clearly was not (Fig. 13
segregated at 3-4 s; Fig. 10 Lacey rising until ~10 s). At SAG_A the V7
times 7.0 s of SIC s1, s3, s4 come from the detector (`checks.py:653`:
1 s means within 10 % of the mean of the run's **last** second, at 85 s),
not from a start-up transient. Kinetic energy, 1 s means divided by the
final level (`mill_log.csv`):

| Run | 4-5 s | 5-6 s | **6-7 s** | 7-8 s | 8-9 s | 9-12 s |
|---|---|---|---|---|---|---|
| RMIC s1-s5 | 0.93-0.95 | 1.02-1.04 | **1.05-1.07** | 1.01-1.04 | 1.02-1.03 | 1.02-1.04 |
| SIC s0-s4 | 0.96-1.00 | 0.96-0.99 | **1.06-1.12** | 1.02-1.08 | 0.96-1.04 | 0.97-1.07 |

Both conditions show the same bump at 6-7 s (about one revolution,
6.3 s); SIC's is 1-5 points larger and crosses the 10 % line on three
seeds, and SIC fluctuates about +-5 % throughout while it mixes. Starting
SIC at 7.0 s would not make its window steady in mixing terms (it mixes
until 85 s) and would break the shared window, so the same 6.0-9.0 s
window is used for both, as Kishida did. With Delta t_RNN = 0.15 s
(3.2 % of the SIC period) the criterion holds for SIC too.

### Production run (2026-12-07, phase 6)

`pm-dem-sm ml-pipeline` with `do_process` on the 10 production datasets,
code `03e1d0e` (clean), ~3 min:

| | RMIC | SIC |
|---|---|---|
| Gate (D9) | 5 / 5 accepted | 5 / 5 accepted; the 35 s join of every run recorded |
| T (s) | s1-s5: 4.375, 4.363, 4.365, 4.366, 4.378; **mean 4.369** | 4.75-4.76 (recorded) |
| Delta t_RNN | **3 frames = 0.150028 s** (run mean; 3.4 % of T); the chosen window's own mean, used in Eq. 1: 0.150047 s | the same; 3.2 % of the SIC T |
| Ranking on 6.0-9.0 s (score, lower = closer to the mean) | **s4 0.829**, s1 0.851, s5 1.003, s2 1.132, s3 1.184 | **s4 1.798**, s2 1.852, s0 2.058, s3 2.139, s1 2.152 |
| Training run | `sag_a_train_rmic_s4` | `sag_a_train_sic_s4` |
| Samples | 103,535 (93,180 train, 10,355 validation; 2,071 particles: 344 balls, 1,727 rocks) | the same |
| Frames | window 123-180, seed 138-180, predicted 183-399 (73) | window 123-180, seed 138-180, predicted 183-1698 (506) |
| Lacey band (max - min of 5) | median 0.000 (all runs capped at 1.0 until ~14 s), largest 0.007; mean 1.000 -> 0.995 | median 0.013, largest 0.041; mean 0.845 -> 0.919 |

The RMIC choice is close to arbitrary, as expected (s4 and s1 within 3 %);
the SIC choice separates s4 and s2 from the rest. No snapshot band yet
(topic 18 sets the times). Folders, sizes and provenance:
`docs/data_provenance.md`, K12.

### Choosing the training run (D11)

The run is fixed **before any training, from DEM data only**, so it
cannot be suspected of being the run that made the surrogate look good.
The metrics are those the DEM stage already wrote for every run (C14-3),
so the choice reads existing files; no step is repeated. Rule, per
initial condition, over the **training window only** (frames 123-180,
6.0-9.0 s), so that nothing from the test period (9.15 s on) enters a
data choice:

1. Lacey: RMS deviation of the run's curve from the five-run mean curve,
   divided by the mean of that RMS over the five runs.
2. Radial profile (`layer` = all): the same on the large-particle
   fraction, averaged over the window.
3. The run with the smallest sum of (1) and (2) is chosen; a tie goes to
   the lower seed.

For RMIC the five runs are nearly identical in this window (Lacey
0.997-0.998), so the choice is close to arbitrary and harmless; for SIC
(Lacey ~0.83, still mixing) it avoids training on an atypical run. A rule
over the whole run was considered and rejected: the model would still
never see the test period, but the test period would have influenced a
data choice.

The same files give the evaluation band (five-run mean +- spread of each
metric over time). If one condition's spread is large compared with its
mixing / segregation change, that is reported with the band, not hidden
by the choice. Seeing the DEM metrics before modelling is not a loop
back: the DEM metrics are inputs to the evaluation; only surrogate
results must never influence data choices.

Same-seed reruns were considered and not made: with several threads the
order of the parallel force sums changes the last bits, which granular
chaos then amplifies. That divergence is already contained in the
different-seed spread, which is small.

### Validation split by particle (D6)

The GRU predicts each particle from **its own** last 15 positions and
radius; it never sees neighbours. The training window therefore holds
20,707 short time series (one per particle, 20 frames), and a sample is
"15 frames of one particle -> its 16th"; each particle gives 5 samples,
consecutive ones sharing 14 of their 15 frames. Holding out particles holds out **whole
series**, the usual split for data made of many parallel series:

| Split | Problem |
|---|---|
| Random samples (current code) | a particle's near-identical windows land on both sides: the validation loss measures memorisation |
| By time inside the window (4 windows train, the last validates) | the held-out window shares 14 frames with the last training one; leaks almost as much, and only tests one step ahead |
| **By particle (decided)** | every frame of a validation particle is unseen in training |

Stratifying by species keeps 344 of the 3,437 balls (17 % of the
particles) in validation. Neighbouring particles move together, so even
this loss is somewhat optimistic; it is used only to monitor training
(over-fitting, epochs, hyperparameters). The forward-in-time question is
answered by the evaluation (D3: hundreds to thousands of steps on the
model's own output), never by this loss.

**Why 10 % and not 20-25 %.** The 0.1 is the code's existing default
(`config.py:181`); Kishida do not state theirs. It is kept because it
holds up: the classic 70/30-80/20 splits come from small datasets in
which the held-out part *is* the verdict and must be large; here the
verdict is D3 and validation only has to give a stable loss. 10 % is
2,071 particles (344 balls), about 10,000 samples, enough for a stable
mean squared error, while the training set, which is only 3 s of one run,
keeps 90 % of the trajectories. 20 % would also work (4,141 particles,
687 balls) at 11 % fewer training trajectories. **10 % decided 2026-12-04**;
change to 20 % only if the pilot shows the ball-only validation loss too
noisy to read.

### Scaling (D8)

The GRU (tanh dense layer, He initialisation, Table 1) works best with
inputs of order one, and the loss is MSE. In metres the SAG_A charge
spans x in +-4.9 m, y in -5.3 to -1.8 m and z in 0.035-0.565 m (0.6 m
slice), against Kishida's laboratory drum (loss values ~1e-4,
Fig. S2). Scaling also sets how much an error in each direction costs,
because the MSE is computed in scaled units. Two options; spreads
measured over 6.0-7.6 s (frames 121-152):


| | Geometric (decided) | Per-axis standardisation (rejected) |
|---|---|---|
| Transform | `(x, y, z - depth/2) / R`, `r / r_large` (SAG_A: R 5.355 m, depth 0.6 m, r_large 0.06985 m) | `(c - mean_c) / std_c` fitted on the training window (RMIC s1: mean x 2.46, y -1.70, z 0.30 m; std 1.85, 2.42, 0.19 m) |
| Range | x, y in [-1, 1]; z in +-0.05; r 0.5 / 1 | each axis ~N(0, 1) |
| Cost of a 1 cm error, relative to x | the same in x, y and z: the loss is the squared **physical** distance / R^2, the error the metrics see | y 0.6 x (SIC s0: 0.4 x), z **96 x** (SIC s0: 75 x): the loss is dominated by z, and horizontal and vertical errors differ for no physical reason (the charge circulates through both) |
| Constants | the mill's dimensions, read from the scenario; identical for every run of that mill; no leakage possible | depend on the run (SIC s0's window: mean x 3.29 m, std 1.50 / 2.26 / 0.17 m); fitted on the training run only, saved with the model and reused for every target, including the other condition |

**Another mill.** The constants are parameters read from each run's
scenario (`mill.diameter_m`, `mill.depth_m`, `large.radius_m`;
`scenario.py:148`, `manifest.json`), so a fork for a different mill gets
its own scaling with no code change. The trained surrogate itself stays
mill-specific (as in Kishida, it is rebuilt from a short DEM run of the
system to predict), so the model saves its scaling constants and the
mill they came from, and prediction refuses a target run whose mill
differs, as `dataset` runs refuse an IC with a different material set
(C14-1). Positions in mill radii are also the natural starting point if
transfer between mill sizes is ever tried; per-axis statistics of one
run would not transfer.

The result metrics are radial (x-y plane, metres) and Lacey on 0.3 m
cells with only two cells across z, so a loss in physical distance is the
consistent choice. Its risk is that z errors are cheap, so particles may
drift through the end walls over a long prediction; the walls are a hard
limit that the prediction loop enforces (model topic). Per-axis
standardisation is not kept as a fallback: its cure for z drift (a loss
dominated by z, unequal x and y) is worse than the drift, which the walls
bound anyway.

**How z is scaled.** All three axes are divided by the **same** length R:
the transform is a change of unit from metres to mill radii, so
distances, angles and directions keep their meaning (1 cm = 0.0019 in
every direction). Only the origin differs: x and y are already measured
from the mill axis, while z is measured from one end wall, so depth/2
(0.3 m) is subtracted to centre the slice on 0. The shift does not
change any error (differences are unaffected); it only makes the inputs
symmetric around 0 for the tanh layers. The slice is thin compared with
the radius, so z spans only +-0.05 (0.267 / 5.355): that is the true
geometry, not a loss of information (float32 resolves ~1e-7 at that
size, a micrometre), and the GRU's input weights scale to whatever range
an input has.

### Eq. 1 along the axis (D7, amended 2026-12-07)

Eq. 1 subtracts each particle's instantaneous velocity x Delta t_RNN,
assuming that velocity describes its motion over the step. Measured on the
RMIC training window (s4, 20 frames, 0.15 s apart):

| | x | z (axis) |
|---|---|---|
| Correlation of v dt with the actual 0.15 s displacement | 0.97 | 0.31 |
| Actual displacement per 0.15 s (RMS) | -- | 2.2 cm |
| v_z dt subtracted by Eq. 1 (RMS) | -- | 4.6 cm |

In the plane of motion the assumption holds; along the axis the velocity
flips within the step (particles rattling between neighbours and the
frictionless end walls), so Eq. 1 subtracts about twice the actual axial
motion and the local-mean z is mostly noise. The pilot showed the
consequence (topic 19, "Pilot"): no one-step skill in z and a +2.7 cm
drift per step. Eq. 1 is therefore applied to **x and y only**
(`data_processing.dataset.LOCAL_MEAN_AXES`), in processing and in the
conversion of the prediction's seed frames alike; z enters as the actual
position. A documented departure from Kishida along the axis only,
justified by the measurement; their method is unchanged in the plane of
motion, where the results are judged.

### Features and Eq. 1 (D7)

`x, y, z, r` with the Eq. 1 conversion, as Kishida. `r` takes only two
values; scaled it is a species flag (0.5 / 1). Delta t_RNN (previous
section) is taken from `frames_index.csv`: the mean time between
consecutive window frames, 0.150028 s (frames are written at whole DEM
steps, 2,000 or 2,001 per 0.05 s, so one RNNSR step is 6,000-6,003 DEM
steps, 0.150000-0.150075 s), not the nominal 0.15 s; the difference
(0.02 %) is negligible but costs nothing to get right. Eq. 1 subtracts
v_i Delta t_RNN with the same value. (Corrected 2026-12-06: an earlier
draft read 3 x 0.050025 s from the first interval only.)

Scale of one step at SAG_A: at 6.3 s the median particle speed is
4.1 m/s (P99 10.4 m/s), i.e. 0.62 m (4.4 ball diameters) per 0.15 s step,
1.6 m at P99.

### Integrity gate (D9)

Most checks already ran in the DEM validation (V6 counts, V14 escapes,
V7 quasi-steady time). Processing repeats the cheap ones on what it
actually reads, because the arrays are indexed by particle id and one
missing or extra particle would shift every row:

| Check | Criterion |
|---|---|
| Run validation | `validation.json` all pass; scenario `dataset`; material-set id and mill equal across all runs used together |
| Frames | frame files 0 ... N-1 without gaps, one per `frames_index.csv` row (400 RMIC, 1,700 SIC; the SIC manifests still say 35 s, the record was extended to 85 s) |
| Intervals | regular intervals within **one DEM step** of each other (frames are written at whole DEM steps: 0.050000 / 0.050025 s); an interval further off is an **extension join** (`--extend-record`), accepted and recorded only outside the training window. Every SIC run has one, frame 699 -> 700 at 35 s (1,851 steps, 0.0463 s), in the evaluation period; velocities there use the two frames' actual times. (Amended 2026-12-06: the first draft asked for uniform within 1e-6 s, which no run can meet) |
| Particles | same id set in every frame; 3,437 balls + 17,270 rocks; exactly two radii |
| Values | all finite; every centre inside the shell (distance from the axis < R) and between the end walls |
| Window (both conditions) | **kinetic energy** settled before the window, the criterion of both reference studies: RMIC, V7 kinetic-energy time <= 6.0 s (measured 4 s on every run); SIC, each second of the window (6-9 s) within 10 % of its 9-14 s level (measured -3 to +10 %; SIC's V7 time is taken against its 85 s level, which mixing moves). **Power and charge angle are recorded in the manifest for every run, not used to refuse** (RMIC window: -4 to +5 %, +-1 deg; SIC: -9 to +11 %, -11 to +6 deg) |

**Two roles.** *Placing* the window is a design choice made once from
the measured RMIC runs: it starts at 6.0 s, after kinetic energy (4 s),
charge angle (5 s) and drive power (4-6 s) had all settled in every RMIC
run (C14-5), a conservative margin. *Accepting* a run is a per-run test
on the reference studies' criterion, kinetic energy, the only signal that
means the same in both conditions (power and shape drift with SIC's
mixing). Power does not refuse a run because the placement already covers
the runs it was measured on, and its record in the manifest makes any
future exception visible. Thesis wording: "The window starts at 6.0 s,
after kinetic energy, charge angle and drive power had all reached their
quasi-steady state in every RMIC run; each run is accepted on the
criterion of the reference studies, the quasi-steady state of kinetic
energy, and its power and charge angle in the window are reported."

**Start-up vs mixing.** A run from rest goes through two processes. The
start-up (seconds) takes the charge from rest to circulation: kinetic
energy rises, overshoots at 2-3 s (1.2-1.4 x its later level) and
settles by 3-7 s, the same in both conditions because it is mechanical.
Mixing (tens of seconds) then rearranges balls and rocks inside that
circulation; it moves the heavy steel and so changes power and the charge
shape. RMIC is mixed from the start: its window is steady on all three
signals (relative to 9-14 s: kinetic energy -2 to +5 %, power -4 to +5 %,
angle +-1 deg). SIC is still mixing: its V7 times (power 31-61 s, angle
64-82 s, against its 85 s level) and its window swings (angle -11 to
+6 deg) record mixing, not an unfinished start-up. **The SIC window is
therefore not steady, and this is stated, not hidden:** it is the
condition the SIC-trained model is meant to test (cases 3-4; Kishida's
own S-IC window was never shown steady either), the SIC seed frames
(cases 2, 4) are only a starting state, and the main surrogate
(RMIC-trained) is steady on all three signals. Kinetic energy is the start-up
test, as in both Kishida papers.

**Every frame**, not only the frames used for training: the evaluation
band uses every frame from 9.15 s on, and reading ids and positions of
1,700 frames takes seconds to minutes. **Refused, not repaired:** a
failure means the DEM run went wrong, and patching it would hide that. A
refused replicate is left out of the band and reported; with five per
condition the band survives one loss. If the refused run is the one
chosen for training (D11), processing **stops and reports** the failure
and the next-ranked replicate; it is used only when named explicitly on
the next run, and the manifest records the refusal and the replacement
(not automatic: a refused DEM run must be noticed and looked into).

### Outputs (D10)

```
data/processed/
  sag_a_train_rmic_s<k>/   one per trained model (2)
    window.npz             the 20 training frames, unscaled: id, x y z, vx vy vz, r
                           (velocities for the SR fit)
    samples.npz            scaled X (samples, 15, 4), y (samples, 3), particle id
                           per sample, train / validation flag
    manifest.json
  sag_a_train_sic_s<k>/
  sag_a_band_rmic/         one per initial condition (2)
    band.parquet           Lacey and radial: mean, min, max of the 5 replicates per
                           predicted frame; speed and granular temperature: quantiles
                           per replicate at the snapshot times
    manifest.json
```

Manifests: source runs (paths, material-set id, mill, DEM code commit);
integrity results (D9, with power and angle in the window); D11 scores of
the five replicates and the chosen run (and any refusal / named
replacement); measured T and Delta t_RNN; m = 20, n = 15, training and
seed frames; scaling constants (R, depth, r_large); split seed and
validation particle ids; the processing commit. Size: ~25 MB of samples
and ~10 MB of window per model.

**Pre-built, not rebuilt at each training:** the arrays and manifest
prove exactly what each model saw (these samples, this split, this
scaling) for 35 MB. **Bands as files:** the yardstick is fixed once,
before any prediction, so it cannot drift if the metric code changes
(C17-9) or be adjusted after seeing results. Target runs are referenced
by path and frame numbers (an 85 s SIC run is 1.4 GB of frames; no
copies). The separate `train_data_dir` copy of the window frames is then
unnecessary.

**Reference bands** (per initial condition): for each metric, the mean
and the **min-max envelope of the five DEM replicates** (with five runs a
standard deviation is a rough estimate; the envelope states exactly how
far the runs ranged). The band is the yardstick; how close a prediction
must be (the acceptance criteria) is the next topic.

| Metric | Band form | DEM values | As in Kishida |
|---|---|---|---|
| Lacey mixing index | time series at every predicted time (every 0.15 s from 9.15 s: frames 183, 186, ...; RMIC 73, SIC 506 points) | `analysis/lacey.csv` (exists) | Figs. 7, 10: over time |
| Radial large-particle fraction | time series, per radial bin (12 rings) | `analysis/radial_fraction.parquet` (exists) | Figs. 8b, 11b: profiles at chosen times |
| Speed distribution, balls / rocks | **snapshots** at chosen times (the end of each prediction, plus one intermediate time), distribution quantiles per replicate | to compute (C17-11) | Fig. 9a: distributions at 10 s |
| Granular temperature | **snapshots**, per-cell values on the Lacey cells (0.3 m, >= 15 particles), quantiles per replicate | to compute (C17-11) | Fig. 9b: boxplots at 10 s, cells of the Lacey size |

**Velocity definition (our choice, stated).** The RNNSR outputs
positions only, and neither Kishida paper states how its particle
velocities were obtained for Figs. 9 (core) and 11-12 (ref. 37); both
refer to their refs. [42, 43] for granular temperature. Velocities are
therefore defined here as the **position change over one step,
(x(t + Delta t_RNN) - x(t)) / Delta t_RNN with Delta t_RNN = 0.15 s, for
the DEM and the prediction alike** (`metrics/velocity_metrics.py:99`
already does this from two id-matched frames): the surrogate has no other
velocity, and the comparison is only like for like if the DEM is measured
the same way. Measured on RMIC s1 at 9.0 s, the choice matters little for
speeds (median: DEM instantaneous 4.09, over 0.05 s 4.03, over 0.15 s
4.02 m/s; P99 11.09 / 10.89 / 10.45 m/s: the 0.15 s average smooths the
fastest moments by ~6 %), more for granular temperature, a variance of
velocity fluctuations. The DEM bands use frames 0.15 s apart, never the
recorded instantaneous `vx, vy, vz`.

## Verdict and how to defend it

"As in Kishida et al. (2025), the surrogate is trained on 20 frames of a
DEM run after the quasi-steady state, with the same window for both
initial conditions; the time step follows their criterion (Kishida et al.
2025b): 4 % of the mean particle-trajectory period, measured at 4.4 s in
this mill, gives 0.15 s and a 3 s window. All four of their cases are
repeated: models trained on the randomly mixed and on the segregated
condition each predict both. The segregated-trained model tests, in an
industrial mill with a different segregated start, their finding that
training data must be uniformly mixed. Each model is trained on the most
representative of five DEM replicates, chosen from the DEM metrics before
any training, and predicts whole runs of both conditions from their own
DEM frames at the same time; every prediction is judged against the mean
and spread of the five replicates, a reference the original study, with
one run per condition, did not have. Validation during training holds out whole particles, because
the overlapping windows of one particle are nearly identical. Positions
are scaled by the mill radius, a fixed constant, so that the training loss
is a physical distance and no statistic of the test data enters the
model."

## Open items / validation

- ~~Window length; Delta t_RNN criterion.~~ Decided 2026-12-04 from
  Kishida et al. 2025b (now in Zotero): Delta t_RNN = 0.15 s, 20 frames,
  6.0-9.0 s, `frames_in` 15 (Analysis, "Time step and training window").
- ~~SIC seed time.~~ Decided 2026-12-04: same window as RMIC (the
  7.0 s V7 times are a 10 %-tolerance effect of the 6-7 s bump that RMIC
  shows too; Analysis, "Time step and training window").
- **Late SIC window (optional):** an SIC model trained on 80-85 s
  (Lacey ~0.92). If it works, the requirement is about how mixed the
  training window is, not about which initial condition it came from.
- **Pooled training** (several RMIC windows in one model): an extension
  beyond Kishida; only if the chosen-run model falls outside the band in a
  way that suggests it learned one packing. **Implemented as an option**
  (`processing.pool_replicates`, off by default, `9c24fee`): the training
  window of every accepted replicate in `<prefix>_train_<condition>_pooled`.
  Tried in pilot 5 and the pooled variants of topic 19 (closest results so
  far, still failing); **decided 2026-12-07: not part of the base method,
  kept as a fallback**. D5 / D11 unchanged.
- **Shorter time step (topic 19 experiments).** D7 stays 0.15 s. Within
  Kishida's <= 0.04 T, 0.10 s (`period_fraction` 0.025, own folder
  `data/processed_stride2`) improves Lacey but raises granular temperature
  and slows the single-run SIC model; 0.05 s collapses. With 20 frames
  the window shrinks to 2.0 / 1.0 s and D11 then picks RMIC s1 (SIC s4
  unchanged).
- **Kishida's velocity definition:** add their refs. [42, 43] (the first
  RNNSR papers, cited for granular temperature) to Zotero to check how
  they obtain RNNSR and DEM velocities; if they differ from ours, report
  it. Our definition stands on its own reasoning (Analysis, "Outputs").
- **Snapshot times** for the speed and granular-temperature bands: the
  end of each prediction plus one intermediate time; fix before any
  prediction (acceptance-criteria topic).
- Acceptance criteria for the predictions (per metric, against the
  replicate scatter): next topic.

## Pending code changes

| ID | Change | Current code | When |
|---|---|---|---|
| C17-1 | Integrity gate (D9) per run, refusing failing runs | Done (`6784fe2`) | First |
| C17-9 | One shared definition of the DEM and prediction metrics: `simulation/postprocess.py` (radial bins 0 to R = 5.355 m; Lacey 0.3 m / 15 written in the function) and `metrics/run_metrics.py` (radial bins 0 to the largest distance in the first frame, `segregation_profile.py:24`; Lacey from `config.metrics`) must use the same bins (0 to R) and cell settings, so the DEM band and the predictions are compared bin by bin | Done (`bc32543`) | Before C17-8 |
| C17-11 | DEM speed distributions and granular temperature for the 10 production runs at the snapshot times, from positions 0.15 s apart (same code as for predictions, `metrics/velocity_metrics.py`), into the band files | Done (`e9babe7`, `b332697`); snapshot rows written once topic 18 sets the times | With C17-8 |
| C17-8 | Replicate spread report and choice of run (D11): band per condition and metric, the chosen seed with its scores, written to the processed-data manifest | Done (`e9babe7`, `aea958c`) | After C17-1, before training |
| C17-2 | Run-based configuration: training run + window, list of target runs + seed frames, replacing `data_dir` / `train_data_dir` | Processing part done (`ProcessingOptions`, `aea958c`); training / prediction part: phase 7 | With C17-5 |
| C17-3 | Geometric scaling module (forward / inverse; R, depth and r_large read from the run's scenario / manifest, never hard-coded), used in training and prediction, saved with the model together with the mill it came from; prediction refuses a target run of a different mill | Module done (`497636b`), used by the processing stage; use in training / prediction and the guard: phase 7 | Before training |
| C17-4 | Validation split by particle, stratified by species | Done (`042119d`) | Before training |
| C17-5 | Processed-dataset writer with manifest (D10) and a `data_provenance.md` row | Done (`aea958c`); provenance rows after the production run | Before training |
| C17-6 | Delta t_RNN = 3 recorded intervals from `frames_index.csv` (checked uniform), frame stride 3, instead of the nominal `dt_step` 0.05 | Done in processing (`6784fe2`, `aea958c`; jitter of one DEM step, joins located); `config.py:219` in phase 7 | With C17-1 |
| C17-10 | Trajectory-period measurement (ref. 37's FFT on x, y; >= 14 s of steady data) written to the processed-data manifest with the resulting Delta t_RNN = largest multiple of the recording interval <= 0.04 T | Done (`dd0c2ce`) | With C17-8 |
| C17-7 | Production configs (RMIC / SIC targets) replacing the pre-calibration defaults, with the new window (training frames 123-180 every 3rd, `start_frame` 138, frame stride 3, `dt0` 9.15, `dt_step` 0.150028); drop the duplicate CSV -> parquet stage | CSV stage dropped (`aea958c`); production configs: phase 7 | Last |
