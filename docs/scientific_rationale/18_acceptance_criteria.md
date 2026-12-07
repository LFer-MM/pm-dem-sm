# 18 -- Acceptance criteria for the surrogate's predictions

How the extended-RNNSR's predictions are judged against the DEM: which
cases, which metrics, how a prediction is compared with the reference bands
of [17](17_data_processing.md) (D10), the thresholds, the snapshot times,
the treatment of the model's randomness and the computing speed. Everything
here is fixed **before any prediction exists**.

**Status: decided by the author 2026-12-07 (E1-E7).**

## Decision

| # | Item | Value |
|---|---|---|
| E1 | Cases judged | **Cases 1 and 2** (RMIC-trained model predicting RMIC and SIC) carry the verdict on the surrogate. **Cases 3 and 4** (SIC-trained) are the planned test of Kishida's requirement ([17](17_data_processing.md), D1): the same criteria are applied and the outcome reported; failing is the expected result, passing would be the finding to discuss; they do not count against the surrogate's verdict |
| E2 | Metrics | **Judged:** Lacey's mixing index over time; radial large-particle fraction; speed distributions of balls and rocks; granular temperature (Kishida's four). **Reported only:** axial / near-wall profile (end-wall artefact, [14](14_dataset_runs_and_recording.md)); bulk toe / shoulder from the predicted positions (optional; C15-1 code); GRU training / validation loss. **Not used:** individual particle positions (chaotic; the RNNSR targets statistics); power (the surrogate has no forces) |
| E3 | Comparison | **The band widened by a tolerance:** at each comparison the prediction must lie in **[band min - eps, band max + eps]**, the band being the min-max envelope of the five DEM replicates ([17](17_data_processing.md), D10). Lacey is compared at every predicted time; the radial profile averaged over **one revolution ending at each snapshot** (both DEM and prediction), bin by bin; speed and granular temperature by their quantiles (5, 10, 25, 50, 75, 90, 95 %) at each snapshot. **Lacey uncapped** in bands and judging (values above 1 kept); plots and the DEM's V7 plateau check keep the conventional cap |
| E4 | Thresholds | See the table below; a case **passes when all four judged metrics pass** |
| E5 | Snapshot times | **RMIC: 15.0 s and 19.5 s. SIC: 20 s, 50 s and 81.5 s**, for speed, granular temperature and the radial profile alike; each mapped to the nearest predicted frame |
| E6 | Randomness (SR) | The verdict comes from **one pre-declared SR seed (0)**, as Kishida; **seeds 1-4** are also run and reported as the surrogate's own spread next to the DEM band |
| E7 | Computing speed | Kishida's **dimensionless computing speed**, prediction only and all steps, per case, same machine, thread counts recorded, `make_ic` excluded from both sides; **reported, no pass / fail target** |

**Thresholds (E4):**

| Metric | eps (beyond the band) | Pass rule | Basis |
|---|---|---|---|
| Lacey | **2 % of the DEM mean** at that time (SIC 0.017-0.018, RMIC 0.020) | inside the widened band at **>= 90 %** of predicted times (RMIC 73, SIC 506) | Kishida 2025b Fig. 9: 1.8 % error at Delta t_RNN = 4 % of T (ours 3.4 %); 90 % allows short excursions |
| Radial profile | **0.05** ball fraction (absolute) | every bin holding **>= 1 %** of the particles inside, at every snapshot | **author's judgment**: no number in Kishida; their "good agreement" profiles (core Fig. 8b) differ by up to ~0.05 in most bins; near-empty outer bins are noisy |
| Speed, balls and rocks | **5 %** of each DEM mean quantile | all seven quantiles inside, both species, every snapshot | Kishida 2025b Fig. 8: 2-7 % mean-speed error at their chosen steps, ~5 % at ours |
| Granular temperature | **10 %** of each DEM mean quantile | all seven quantiles inside, every snapshot | **author's judgment**: no number in Kishida; a velocity variance, so roughly twice the speed's relative error |

The thresholds only turn the reported comparisons into a pass / fail
line; every metric value is reported in full, and a reader can apply other
thresholds to them. They are never used to tune the model: tuning, if any,
uses the validation loss ([17](17_data_processing.md), D6), never the
predictions.

## Evidence

| Source | What it says | Where | Verified |
|---|---|---|---|
| Kishida 2025 | Accuracy stated qualitatively: "good agreement" (cases 1, 2), "significantly deviated" (case 4); no thresholds | §4.1-4.2, PDF p7-11 | Yes |
| Kishida 2025 | RM-IC mixing index from 1.0 at 0 s to ~0.65 at 10 s, predicted from 4 s; axis 0-1 | Fig. 7, PDF p6 | Yes (figure) |
| Kishida 2025 | Radial and axial large-particle fractions at 5.0 and 10.0 s (case 1) | Fig. 8b-c, PDF p7 | Yes (figure) |
| Kishida 2025 | Speed distributions of large and small particles and boxplots of granular temperature at 10 s only; granular temperature on cubic cells of the Lacey size; "almost identical" | Fig. 9, §4.1, PDF p8 | Yes |
| Kishida 2025 | Dimensionless computing speed: all RNNSR steps ~2.5 x, prediction only 240 x the DEM; "evaluated by the wall clock time of a 10 s DEM and RNNSR runs under the same hardware conditions"; data acquisition dominates | Fig. 15 (PDF p10), §4.3 (PDF p11) | Yes |
| Kishida 2025 | Lacey's index: details in their ref. [41] (Masuda, Higashitani & Yoshida, *Powder Technology Handbook*, CRC 2006); clipping not mentioned | §4.1, PDF p7 | Yes |
| Kishida 2025b | Relative error of the mean particle speed, DEM vs RNNSR, vs Delta t_RNN / T at 10-70 rpm: ~2-7 % at the chosen steps (2.7-3.85 % of T), up to ~40 % at 15 % | Fig. 8, §4.2, PDF p6, p9 | Yes (figure) |
| Kishida 2025b | Relative error of the mixing index at 30 rpm: 1.6 % at Delta t_RNN / T = 2 %, 1.8 % at 4 %, 3.2 % at 6 %, 4.2 % at 8 % | Fig. 9, §4.2, PDF p6, p9 | Yes (figure) |
| Kishida 2025b | "To generate reproducible random numbers, a fixed seed value was used for each grid" (SR model) | §2.4, PDF p6 | Yes |
| Kishida 2025b | Particles predicted outside the domain are moved "to the nearest position inside the simulation domain" (for the model topic) | §2.4, PDF p6 | Yes |
| Kishida 2025b | Mixing index, speed distributions and granular temperature at each speed, one end time | Figs. 10-12, PDF p7-8 | Yes |

## Current state

| Where | What |
|---|---|
| `data/processed/sag_a_band_{rmic,sic}/` | `band.parquet`: Lacey (uncapped) and per-frame radial profiles of the five replicates at every predicted frame; `snapshots.parquet`: speed and granular-temperature quantiles and the radial profile pooled over the revolution ending at each snapshot (C18-1, C18-2; rebuilt after the phase 6 run, see `docs/data_provenance.md`) |
| `metrics/lacey_mixing_index.py` | `lacey_index_for_frame(..., clip=True)`: the bands call it with `clip=False` (C18-1) |
| `config.py` | `ProcessingOptions.rmic_snapshot_times_s` [15.0, 19.5], `sic_snapshot_times_s` [20.0, 50.0, 81.5] (C18-2) |
| `data_processing/bands.py` | `revolution_frames`, `window_radial_profile`, radial rows in `snapshot_band` (C18-2) |
| `metrics/run_metrics.py` | Ground-truth speed / granular temperature from the last two **consecutive** frames; predictions' metrics and the criteria: not written |

## Analysis

### Cases (E1)

Cases 1-2 are the surrogate trained as Kishida recommend; the thesis claim
rests on them. Cases 3-4 answer a separate question (does training on
segregated data fail here too?) with the same yardstick, so their result is
comparable but does not decide the surrogate's verdict.

### Why a widened band (E3)

The band's mean is the reference curve; its spread says how far a genuine
DEM run lands from that mean through a different random packing alone, so a
prediction cannot be asked to be closer. A tolerance on the mean alone would
need an arbitrary width; the band alone fails where the replicates agree
almost exactly. The widened band covers both: where the replicates spread
(SIC Lacey: median width 0.013, largest 0.041), the band decides; where they
nearly coincide, eps does. The min-max envelope is used rather than mean +-
2 standard deviations because five runs give a rough standard deviation,
while the envelope states exactly what the DEM did.

### Uncapped Lacey (E3)

Lacey's index (S0^2 - S^2) / (S0^2 - Sr^2) has no upper bound: the reference
Sr^2 assumes particles fall into cells independently, but in a dense packing
a ball excludes its neighbours, so a well-mixed packing is slightly more
even than random sampling and M exceeds 1. Uncapped, on the shared grid
(C17-9):

| t (s) | 0 | 3 | 6.2 | 9 | 12 | 15 | 18 | 20 |
|---|---|---|---|---|---|---|---|---|
| RMIC s1 | 1.0065 | 1.0085 | 1.0091 | 1.0092 | 1.0059 | 1.0001 | 0.9978 | 0.9922 |
| SIC s1 | 0.819 | 0.835 | 0.841 | 0.847 | 0.849 | 0.854 | 0.836 | 0.871 |

The cap (a reporting convention in our code; Kishida do not say whether
they clip) changes nothing where M <= 1: every SIC value, RMIC after ~15 s
and every comparison with Kishida's curves, which fall from 1.0 to ~0.65 and
spend almost no time above 1. It matters only for RMIC, which stays above 1
for most of the run: capped, the five replicates are identical (1.000) and
the band has zero width; uncapped, the band holds the real run-to-run
spread and a prediction at 1.020 differs from one at 1.004. Thesis wording:
"values slightly above 1 mean the charge is more evenly distributed than
random sampling predicts, as expected in dense packings".

The physics behind the difference from Kishida is the segregation rate:
their drum (small particles, 15 rpm, cascading) segregates within seconds
(Fig. 8b: large-particle fraction 0.6 at the wall against 0.2 inside at
5 s); the SAG_A charge, stirred by the lifters at 73 % of critical speed,
only starts to segregate after ~15 s (0.992 at 20 s).

### RMIC Lacey is a weak test (E4)

RMIC Lacey moves by ~0.017 over the predicted period (1.009 -> 0.992), less
than eps (0.020): a prediction that missed the slow segregation entirely
would still pass Lacey. It is judged as Kishida judge it and stated as a
weak test (decided: option 1); in RMIC the radial profile and the velocity
metrics carry the discrimination. A trend check (the predicted fall at least
half the DEM's) was considered and not adopted: it would be a criterion of
our own with no counterpart in the reference.

### Snapshot times and the radial window (E5)

Kishida show speed and granular temperature at one (end) time and radial
profiles at two. Here all three snapshot metrics use every snapshot: RMIC
mid-run (15.0 s) and end (19.5 s); SIC early, still segregated (20 s, Lacey
~0.85), mid-mixing (50 s, ~0.89) and end (81.5 s, ~0.92). The radial profile
is averaged over **the revolution (6.3 s) ending at the snapshot**
(RMIC 15.0 s: from 9.15 s, the first predicted frame; 19.5 s: 13.2-19.5 s;
SIC: 13.7-20, 43.7-50, 75.2-81.5 s), for the DEM replicates and the
prediction alike: single-frame profiles are noisy where few balls sit.
Velocities at a snapshot come from the frame one RNNSR step before it and
the snapshot frame ([17](17_data_processing.md), "Velocity definition").

### Randomness (E6)

Each RNNSR step adds SR velocity fluctuations, so predictions with
different seeds differ as DEM replicates do. Kishida used one fixed seed.
The verdict here uses one pre-declared seed (0), so it is simple and fixed
before running; seeds 1-4 cost little (prediction is the fast step) and
answer whether another seed would change the result. If a verdict flips
across seeds, it is reported and discussed, not hidden.

### Computing speed (E7)

| | DEM time | Surrogate time |
|---|---|---|
| Prediction only | DEM wall time of the predicted span (RMIC 9.15-20 s, SIC 9.15-85 s) | prediction wall time |
| All steps | DEM wall time of the whole run (0-20 s / 0-85 s) | DEM 0-9 s (training data) + processing + training + prediction |

Same machine; DEM times from the run manifests (`wall_s` per stage; SIC:
the 35 s record plus its extension to 85 s); thread counts recorded on both
sides (DEM 10 threads; surrogate on CPU, no working GPU); `make_ic` excluded
from both, as both need the packing. Reported, not judged: the speed-up
depends on the horizon (SIC's 85 s should give far more than Kishida's
2.5 x for all steps, since 9 s of DEM is a small part of 85 s).

## Verdict and how to defend it

"The surrogate trained as the reference recommends (cases 1-2) is judged
on the four metrics of Kishida et al. (2025): the mixing index over time,
the radial segregation profile, the speed distributions and the granular
temperature. A prediction passes where it lies within the run-to-run
envelope of five DEM replicates widened by a tolerance taken from the
reference's own reported errors (2 % on the mixing index, 5 % on speeds)
or, where the reference gives none, set in advance (0.05 on the
large-particle fraction, 10 % on granular temperature). All criteria were
fixed before any prediction was made and are applied unchanged to the
segregated-trained cases, which test the reference's training-data
requirement."

## Open items / validation

- Kishida's refs. [42, 43] (granular temperature definition, carried over
  from [17](17_data_processing.md)).
- If the seed-0 verdict differs from seeds 1-4, discuss it in the results.

## Pending code changes

| ID | Change | Current code | When |
|---|---|---|---|
| C18-1 | Uncapped Lacey: a `clip` option in `lacey_index_for_frame`, off for the bands and the criteria, on for plots and the DEM's V7 check | Done (C18-1/2 commit on branch `topic-18-acceptance`) | Before the bands are rebuilt |
| C18-2 | Snapshot times per condition (RMIC 15.0 / 19.5 s, SIC 20 / 50 / 81.5 s) in `ProcessingOptions`; radial profiles averaged over the revolution ending at each snapshot in the band; rebuild the bands (uncapped Lacey, snapshot rows) | Done (same commit); bands rebuilt (`docs/data_provenance.md`, K13) | Before any prediction |
| C18-3 | Criteria evaluator: widened-band comparisons per metric, the pass rules of E4, a verdict per case, every value reported | Done (`9194ab6`; `metrics/criteria.py`) | Phase 7 |
| C18-4 | Predictions with SR seeds 0-4, verdict on seed 0 | Done (`5435b52`; `configs/surrogate/`, `scripts/surrogate/run_cases.py`) | Phase 7 |
| C18-5 | Prediction-side velocity and granular temperature from frames one RNNSR step apart, at the snapshot frames (the metrics stage now uses the last two consecutive frames) | Done in the evaluator (`9194ab6`); `run_metrics.py` unchanged | Phase 7 |
| C18-6 | Computing speed per E7 (DEM wall times from the manifests, surrogate timing, thread counts) | Done (`9194ab6`): DEM rate from the run's record wall time; the SIC extension to 85 s was not timed, so its DEM time is estimated at the rate of its first 35 s | Phase 7 |
| C18-7 | Bulk toe / shoulder from predicted positions (optional report), reusing `checks.toe_shoulder` | Done (`9194ab6`) | Phase 7 |
