# Data provenance: what is in `data/raw/`, when it was made, and why

`data/` is not in git; everything below lives on the machine that ran it
(`/home/pher/MCD/pm-dem-sm/data/raw/`). This file says, for every folder of
simulation and validation output, which parameters made it, when (relative
to the key moments of the calibration), what it was for, and whether it is
still current. Times are local (2026-11). Code: the commit noted, or the
`main` of that day. Reasons and results are in `docs/scientific_rationale/`.

**Storage (2026-12-09).** `data/` and `models/` are local only (neither is in
git). On the machine that ran them both are symlinks to a 1 TB USB SSD
(`/mnt/pher/pm-dem-sm/data`, `.../models`; ext4, mounted at boot), so every
path in this file and in the run manifests (`/home/pher/MCD/pm-dem-sm/data/...`)
still resolves. `data/` (20.3 GB) and `models/` (3.2 MB) were moved 2026-12-09,
both checksum-verified. The surrogate configs (`configs/surrogate/`) store
every path relative to the repository (they held a worktree's absolute path in
three unused default fields until then). The
legacy model `models/rnn_gru_sic_model/` (TensorFlow SavedModel from the
notebook pipeline, 2026-06-29, pre-calibration, no metadata so not loadable by
the phase 7 prediction) and `models/.gitkeep` were removed from git the same day.

## Parameter sets

| Set | mu_p | mu_w | mu_r | Rocks + balls | Status |
|---|---|---|---|---|---|
| **P0** pre-calibration | 0.5 | 0.5 | 0.13 (heap, 37 deg at mu_p 0.5) | 16,082 + 3,437 (grind-out at P0) | superseded |
| **G** grid / probes | 0.1-0.7 | 0.3-0.7 | 0.13 (probe B 0.08) | 16,082 + 3,437 | calibration record |
| **C16** calibrated, old count | 0.3 | 0.5 | 0.16 (heap, 37 deg at mu_p 0.3) | 16,082 + 3,437 | calibration record |
| **C** calibrated (**production**) | 0.3 | 0.5 | 0.16 | **17,270** + 3,437 (grind-out at C) | current defaults |

Smoke runs use their own 2 m mill (300 rocks + 60 balls) with the
contact values of their day.

## Key moments

| # | When | What happened | Consequence |
|---|---|---|---|
| K1 | 11-05 | Heap curve at mu_p 0.5 -> mu_r 0.13; grind-out -> 16,082 + 3,437 | set P0 (phase 4) |
| K2 | 11-06 morning | Pilot (`make_ic` + 20 s dataset) at P0; crash-stop check (J 0.277) | C14-5: training window 6-7 s |
| K3 | 11-06 15:52 | First grid point: the 10 % density cut read the shoulder at 65 deg (lifter streams) | bulk toe / shoulder rule changed to **50 %** (commit `2bea06b`); grid re-measured |
| K4 | 11-07 04:23 | **3 x 3 grid done: no friction reaches toe 214 / shoulder 27 deg**; mu_w has no effect | probes planned |
| K5 | 11-07 13:16 | Probes: only mu_p 0.1 moves the angles much, with a 23 deg ore; mu_r 0.08 moves them ~2 deg | toe / shoulder targets judged unreachable with admissible parameters |
| K6 | 11-08 | **Decision: option 1, a constrained calibration**; mu_r re-fitted to 0.16 at mu_p 0.3; calibrated point run (C16) | V12, V15 (C15-3); defaults changed to mu_p 0.3 / mu_r 0.16 (`ec44a58`) |
| K7 | 11-09 | Grind-out at the calibrated friction: 16,082 rocks too few (J 0.268) -> **17,270** (confirmed J 0.2756) | set C; calibrated point rerun at C (`a80637c`, `7ff6c9c`) |
| K8 | 11-10 00:24 | Production starts (Phase B packings at C) | mixed replicates use seeds **1-5** because the pilot keeps `_s0` (option A) |

## Folders

### Before the calibration (P0)

| Folder | Made | By | Purpose | Status |
|---|---|---|---|---|
| `grind_out_mur025/` | 11-04 23:00 - 11-05 01:27 | `grind_out.py` at mu_r 0.25 | first count attempt | superseded (mu_r placeholder); **archived** (NVMe, 2026-11-12) |
| `grind_out/` | 11-05 01:28 - 12:52 | `scripts/validation/run_grind_out.sh` | counts 3,437 + 16,082, 3 seeds (C12-3) | record of P0 counts; **archived** (NVMe, 2026-11-12) |
| `heap/` | 11-05 01:28 (copied) | heap test | working copy of the mu_r curve at mu_p 0.5 | duplicate of `validation/results/heap/`; **archived** (NVMe, 2026-11-12) |
| `validation/results/{v1,heap,smoke,build,grind_out}` | 11-05 09:20 - 12:53 (stored) | `scripts/validation/` | phases 1-4 validations (V1-V5, V13, V14, V18, C06-3, C10-4, C12-3) | record |
| `yade_runs/smoke_make_ic_s2`, `smoke_dataset_s2` | 11-05 15:36 | smoke chain (phase 5) | run types make_ic -> dataset | test; **archived** (NVMe, 2026-11-12) |
| `yade_runs/sag_a_make_ic_rmic_s0` | 11-05 21:16 - 11-06 07:56 | pilot `make_ic` (P0) | starting packing at rest (J 0.2588); **the shared IC of the grid and probe A** | calibration record; keeps `_s0` |
| `yade_runs/sag_a_dataset_rmic_s0` | 11-06 07:58 - 09:34 | pilot dataset (P0) | quasi-steady time -> C14-5 | calibration record |
| `validation/results/crash_stop/` | 11-06 10:04 | `scripts/validation/crash_stop_check.py` | J after turning: 0.2770 | record (K2) |

### Code tests of 11-06 (smoke mill)

| Folder | Made | Purpose | Status |
|---|---|---|---|
| `yade_runs/smoke_make_ic_s3` | 11-06 11:35 | IC for the shared-IC tests | test; **archived** (NVMe, 2026-11-12) |
| `yade_runs/smoke_calibrate_ic_s3` | 11-06 11:49 | test of the run type `calibrate_ic` | **obsolete**: that run type was folded into `calibrate` + `run.ic_dir` the same day; its manifest no longer loads; **archived** (NVMe, 2026-11-12) |
| `yade_runs/smoke_calibrate_from_ic_s3` | 11-06 12:14 | test of `calibrate` + `run.ic_dir` | test; **archived** (NVMe, 2026-11-12) |

### Calibration record (G, C16)

| Folder | Made | Purpose | Status |
|---|---|---|---|
| `yade_runs/cal_mup*_muw*` (9) | 11-06 12:26 - 11-07 04:23, 2 at a time | the 3 x 3 friction grid from the pilot IC | record. Post-processed first with the 10 % cut, **re-measured with the 50 % rule** (K3; first four on 11-06 ~20:50, all nine on 11-07 04:23); **archived** (NVMe, 2026-11-12) |
| `calibration/grid_summary.csv` | updated with each summary | grid table | record |
| `yade_runs/probe_mup0p1_muw0p5` | 11-07 07:37 - 12:43 | probe A, shared pilot IC | record (K5); **archived** (NVMe, 2026-11-12) |
| `yade_runs/probe_mup0p3_muw0p5_mur0p08` | 11-07 07:37 - 13:16 | probe B, own bed (mu_r is part of the IC id) | record (K5); **archived** (NVMe, 2026-11-12) |
| `validation/results/heap_probes/` | 11-07 07:37 - 10:41 | repose at the best grid point (34.0 deg) and the probes (23.3 / 29.8 deg) | record |
| `validation/results/heap_mup0p3/` | 11-08 09:33 - 10:17 | mu_r curve at mu_p 0.3 -> 0.16 | record (K6) |
| `yade_runs/cal_final_mup0p3_muw0p5_mur0p16_s0..s2` | 11-08 10:18 - 17:15 | calibrated point, C16 (16,082 rocks) | record; superseded as reported values by the rerun below; **archived** (NVMe, 2026-11-12) |
| `calibration/final_point.json` | 11-08 ~17:30 | V12 / V15 of the C16 runs | record |
| `grind_out_calibrated/` | 11-08 21:26 - 11-09 03:46 | count recheck at C: 16,082 -> J 0.268; 17,700 -> 0.279 | record (K7); **archived** (NVMe, 2026-11-12) |
| `validation/results/heap_v11e_mup0p3/`, `heap_mup0p3_all/` | 11-08 21:42 - 11-09 09:44 | V11e band at mu_p 0.3: 33 deg at mu_r 0.105, 41 deg unreachable (~40 deg plateau); combined 24-heap fit (37 deg at 0.163) | current |
| `yade_runs/sens_v10_stiffness_f13`, `_f52` | 11-09 03:46 - 09:44 | V10 stiffness x2 / x0.5 at C16 (16,082 rocks, compared with the C16 point) | record; V10 passed (f52 fails V3, expected); **archived** (NVMe, 2026-11-12) |
| `grind_out_calibrated_confirm/` | 11-09 10:11 - 13:26 | 17,270 rocks -> J 0.2756 | record (K7); **archived** (NVMe, 2026-11-12) |
| `yade_runs/cal_final_mup0p3_muw0p5_mur0p16_r17270_s0..s2` | 11-09 14:49 - 22:33 | **calibrated point at C (reported values)**: toe 240.1, shoulder 37.2 deg, power -7.9 to -0.8 % | current |
| `calibration/final_point_r17270.json` | 11-09 ~22:40 | V12 / V15 of the C runs | current |

### Production (C)

| Folder | Made | Purpose | Status |
|---|---|---|---|
| `yade_runs/sag_a_make_ic_sic_s0..s4` | 11-10 00:24 - 02:52 (Phase B, 2 x 10 threads) | segregated starting packings: J 0.285-0.286, phi 0.541-0.543 (layers do not fill each other's gaps, so above Jc at rest) | production |
| `yade_runs/sag_a_make_ic_rmic_s1..s5` | 11-10 02:03 - 06:35 (Phase B) | mixed starting packings (seeds 1-5: `_s0` is the pilot): J 0.260, phi 0.597 (dense random 2:1 packing, below Jc at rest) | production |

All ten carry material-set id `7a4fe8952ab5` (set C), settled by the
geometric rule after 1.2-1.3 s and passed every check.

| Folder | Made | Purpose | Status |
|---|---|---|---|
| `yade_runs/sag_a_dataset_rmic_s1..s5` | 11-10 06:37 - 23:10 (Phase C, 2 x 10 threads) | mixed training datasets, 20 s from rest, each loading packing `rmic_s<N>`: quasi-steady at 4-6 s (C14-5's 6-7 s window holds), Lacey 0.997-0.998, every check passed | production |
| `yade_runs/sag_a_dataset_sic_s0..s4` | recorded 11-10 06:37 - 11-11 04:22 (35 s, Phase C); seed 0 replaced by its extended copy 11-11 ~09:20; seeds 1-4 extended in place 11-11 09:27 - 11-12 01:33 (`--extend-record 50`, 2 x 10 threads) | segregated datasets, **85 s** (1,700 frames each): Lacey 0.918-0.925 at 80-85 s, plateau and V7 met, every check passed. Each keeps its 35 s end state as `checkpoints/record_t35s.yade.gz`; the extensions' checks are in `manifest.json` (`record_extensions`) | production |
| ~~`yade_runs/sag_a_dataset_sic_s0_ext`~~ | 11-11 01:22 - 08:00 | copy of `sic_s0` extended 35 -> 60 -> 85 s to find where the mixing levels off; after checking that its first 700 frames, index and checkpoints were byte-identical to the 35 s original, the original was **deleted** and this copy **renamed** to `sag_a_dataset_sic_s0` (11-11) | now `sag_a_dataset_sic_s0` |

**K9 (11-10 21:05 - 11-12 01:33):** the segregated datasets were still
mixing at 35 s (Lacey 0.85-0.88, V7 not met). One copy extended to 85 s
showed the curve flattening (0.923 at 80 s; fit asymptote ~0.96, tau
~50 s), so **all five segregated datasets were extended to 85 s** and the
SIC scenario now records 85 s (`sag_a_dataset_sic.json`, commit `324d969`).
The mixed datasets confirmed C14-5 (quasi-steady at 4-6 s).

`calibration/logs/` holds the stdout of every grid, probe, final and
production run, named after the run.

### Sensitivity set (Phase D, set C)

| Folder | Made | Purpose | Status |
|---|---|---|---|
| `yade_runs/sens_baseline` | 11-12 09:01 - 15:13 | calibrated point, one seed, 3 recorded revolutions: the reference of the sensitivity runs | current |
| `yade_runs/sens_v11_end_walls_liner`, `sens_v11b_rock_density_2650`, `sens_v11c_owen_friction`, `sens_v11d_restitution_{minus,plus}_0p1`, `sens_v11e_mu_r_{0p11,0p3}` | 11-12 09:34 - 11-13 11:09 (2 x 10 threads) | V11, V11b-e: one change each from the baseline | current; results in topic 16 "Sensitivity results"; **archived** (NVMe, 2026-11-19) |
| `yade_runs/sens_v09_dt_half_failed_pour` | 11-12 09:01 - 09:34 | first V9 run: failed in the pour (half dt halved the settling time per batch; V13 abort). Kept as the record of the failure | record; **archived** (NVMe, 2026-11-19) |
| `yade_runs/sens_v09_dt_half` | 11-13 11:40 - 18:50 (20 threads) | V9 rerun with `fill.settle_steps` 40,000 (commit `5d5577b`) | current; **archived** (NVMe, 2026-11-19) |
| `yade_runs/sens_baseline_s1`, `sens_baseline_s2` | 11-19 06:58 - 15:31 (3 x 6 threads) | baseline replicates (seeds 1, 2; 3 recorded revolutions): the replicate scatter recorded like the sensitivity runs | current |
| `yade_runs/sens_best_case_combined` | 11-19 06:58 - 15:27 | combined best case: mu_r 0.11 + restitution +0.1 (commit `5766625`) | current |
| `calibration/replicates_3rev_and_best_case.json` | 11-19 | toe, shoulder, power and segregation of the 3 baseline seeds and the best case; the 3-revolution scatter | current |
| `calibration/sensitivity_segregation.json` | 11-17 | segregation metrics (Lacey, radial large fraction, near-wall vs centre) of the baseline, V11, V11b-e and the calibrated point's three seeds (the yardstick), from the saved frames | current |

**K10 (11-12 - 11-17):** Phase D. Every modelling choice except the end
walls moves the toe / shoulder by <= ~2 deg, the power by < 2 % and the
segregation state barely; frictional end walls raise the shoulder by 29
deg (the slice artefact the setup avoids). Reported both literally (most
checks are not within the very narrow three-seed scatter) and in
substance (topic 16).

**K11 (11-19):** two more baseline seeds (3 revolutions) widen the yardstick
(shoulder +-0.37 deg, Lacey +-0.0013): V10 and V11b within on everything,
V11d nearly; a combined best case (mu_r 0.11 + e +0.1) moves the toe by
2.8 deg -- the plausible levers together cannot reach the target.

## Archive (2026-11-12)

To free the system disk (8.9 -> 17 GB free) before Phase D, the folders
marked **archived** above (26 folders, 7.5 GB: grid, probes, first
calibrated point at 16,082 rocks, V10 pair, all grind-outs, smoke runs, the
`heap/` duplicate) were moved to the 477 GB NVMe disk (NTFS, a Windows
partition shared with another account), same structure:
`/mnt/archive/pm-dem-sm-archive/data/raw/<same path>`; the list is
`/mnt/archive/pm-dem-sm-archive/ARCHIVED_ITEMS.txt`. Copied, verified byte
for byte twice (the second time after dropping the page cache, i.e. read
back from the NVMe: 0 differences, 6,220 / 6,220 files), then deleted from
the system disk. Their results stay in `calibration/`, `validation/` and the
topic files. The NVMe is mounted by hand (not in `/etc/fstab`); to reach
the archive after a reboot:

```bash
sudo mkdir -p /mnt/archive
sudo mount -t ntfs3 -o uid=1000,gid=1000 /dev/nvme0n1p2 /mnt/archive
```

(if the desktop has auto-mounted it for another user, `sudo umount` that
mount point first). Kept on the system disk: the production packings and
datasets, the pilot (`sag_a_make_ic_rmic_s0`, `sag_a_dataset_rmic_s0`), the
reported calibrated point (`cal_final_..._r17270_s0..s2`), `calibration/`,
`validation/`.

**Second archive batch (2026-11-19):** the Phase D variants (`sens_v09_*`,
`sens_v11*`; 9 folders, 4.8 GB; `sens_baseline` stays as the reference) were
copied to `/mnt/archive/pm-dem-sm-archive/data/raw/yade_runs/` (list:
`ARCHIVED_ITEMS_phase_d.txt`), verified byte for byte (0 differences,
3,810 / 3,810 files) and deleted from the system disk; after the deletion
every archived file was read back without error (2,906 parquet, 829 CSV,
25 JSON, 50 other). Their results are in topic 16 and
`calibration/sensitivity_segregation.json`.

## Processed data (`data/processed/`)

Written by the data-processing stage (topic 17, phase 6) from the
production datasets (set C). Each folder has a `manifest.json` with its
source runs, the code commit, the gate results, T and Delta t_RNN, the
frames used, the scaling constants and the validation split.

| Folder | Made | Code | From | Content |
|---|---|---|---|---|
| `sag_a_train_rmic_s4/` | 2026-12-07 15:56 UTC (K13) | `0d43976` | `yade_runs/sag_a_dataset_rmic_s4` (ranked 1 of 5 on 6.0-9.0 s) | `window.npz` (frames 123-180, positions, velocities, radii), `samples.npz` (103,535 samples, mill radii, split by particle), 28 MB |
| `sag_a_train_sic_s4/` | 2026-12-07 15:57 UTC (K13) | `0d43976` | `yade_runs/sag_a_dataset_sic_s4` (ranked 1 of 5) | the same for SIC, 28 MB |
| `sag_a_band_rmic/` | 2026-12-07 15:56 UTC (K13) | `0d43976` | `sag_a_dataset_rmic_s1..s5` (all accepted) | `band.parquet`: Lacey (uncapped) and radial profile, mean / min / max of 5 at frames 183-399 (73); `snapshots.parquet`: speed, granular temperature and the revolution-pooled radial profile at 15.0 and 19.5 s |
| `sag_a_band_sic/` | 2026-12-07 15:57 UTC (K13) | `0d43976` | `sag_a_dataset_sic_s0..s4` (all accepted) | the same at frames 183-1698 (506); snapshots at 20, 50 and 81.5 s |

**K12 (12-07):** first processing of the production datasets: all 10 runs
accepted; T = 4.369 s -> Delta t_RNN = 3 frames (0.150028 s); training runs
RMIC s4 and SIC s4. A first attempt on 12-06 stopped on float32 radii
(fixed `b332697`, nothing written); a second one wrote the same folders with
docs edited during the run (`code_dirty`), replaced by this clean run. The
snapshot band is added once topic 18 fixes the snapshot times.
**K13 (12-07, 15:56 UTC):** the four folders rebuilt with the acceptance
criteria of topic 18 (C18-1, C18-2, code `0d43976`, clean): Lacey uncapped
in the bands (RMIC 1.0087 -> 0.9952, replicate envelope 0.0037 median,
0.0075 largest, no longer zero-width; SIC unchanged, all below 1) and the
snapshot band added (radial pooled over the revolution ending at each
snapshot: 40 predicted frames at RMIC 15 s, from 9.15 s; 43 elsewhere).
Same gate results, T, time step, training runs and samples as K12; the
K12 folders were replaced (`overwrite`).
**K14 (12-07):** the four processed folders rebuilt once more (code
`5435b52`, clean) to record the processing wall time in their manifests
(RMIC 26.5 s incl. the period measurement); data identical to K13.
**K15 (12-07, 21:10 UTC):** the four folders rebuilt (code `6e317c6`,
clean) with Eq. 1 in x and y only (topic 17, D7 amended after pilot 1):
`samples.npz` targets change in z; 93,180 training / 10,355 validation
samples; bands, gate, T and training runs unchanged.

Experiment folders of the pilot phase (topic 19; not part of the base
method; each has its own manifest):

| Folder | Made (UTC) | Code | Content |
|---|---|---|---|
| `data/processed/sag_a_train_rmic_pooled/` | 12-07 23:33 | `9c24fee` | pooled training window of RMIC s1-s5 (465,900 training samples, 0.15 s), 140 MB |
| `data/processed/sag_a_train_sic_pooled/` | 12-08 01:41 | `76c8845` | the same for SIC s0-s4 |
| `data/processed_stride2/` | 12-08 00:44-01:41 | `fd37d07`, `76c8845` | Delta t_RNN 0.10 s (`period_fraction` 0.025): window 6.10-8.00 s, D11 picks **RMIC s1** and SIC s4; bands from 8.10 s; pooled RMIC / SIC sets; 330 MB |
| `data/processed_stride1/` | 12-08 00:55 | `657829b` | Delta t_RNN 0.05 s (`period_fraction` 0.015): window 6.05-7.00 s, RMIC s1 / SIC s4; collapsed in prediction; 56 MB |

## Surrogate (models and predictions)

| Item | Made | Code | Content |
|---|---|---|---|
| `models/rnnsr_rmic_s4.{keras,sr.npz,meta.json,history.json}` | 2026-12-07 21:25 | `d942587` | the RMIC model of **pilot 3** (train seed 0, early stopping: 99 epochs, best 79), from `sag_a_train_rmic_s4` (K15); not in git (`.gitignore`), reproducible from `configs/surrogate/train_rmic.json`. Replaced the pilot 1 model (moved to `models/pilot1/`) |
| `models/pilot1/`, `models/pilot2/` | 12-07 19:15 / 21:13 | `5435b52` / `6e317c6` | pilot 1 (Eq. 1 on z, 20 epochs) and pilot 2 (Eq. 1 in x, y, 20 epochs) RMIC models |
| `models/pilot4_gru64/` | 12-07 23:20 | `ad06a84` | pilot 4, GRU 64 / Dense 32 (experiment) |
| `models/pilot5_pooled/`, `pilot5_pooled_z2cells/` | 12-07 23:37 | `9c24fee` | pilot 5, pooled RMIC model; the second with the SR refitted on two 0.3 m cells through the depth |
| `models/m2_cell419/`, `m2_cell279/` | 12-07 21:25 (network) | `d942587` | pilot 3's network, SR refitted on 0.419 / 0.279 m cells |
| `models/p2_stride2/`, `p2_stride2_cell279/`, `p2_stride1/` | 12-08 00:51-01:05 | `fd37d07`, `d428e7b`, `657829b` | single-run models at 0.10 s (RMIC s1, SIC s4) and 0.05 s (RMIC s1) |
| `models/matrix/` | 12-08 00:51-02:00 | as above, `8df24f0`, `76c8845` | `base_s3/`, `base_s2/` (the single-run networks; 0.15 s SIC model new, 90 epochs, best 70) and one folder per configuration `s{3,2}_c{559,419,279}/`, `pooled_s{3,2}_c279/` (copied networks or pooled models, SR refitted per cell size) |
| `data/interim/predictions/` | 12-07 19:15 - 12-08 02:17 | per manifest | pilots (`pilot1_*`, `pilot2_*`, `case1_sr0` = pilot 3, `pilot4_gru64_*`, `pilot5_pooled_*`), diagnostics (`diagnostic*`, `celltest_*`), `m2_cell*`, `p2_stride2/`, `p2s2_cell279/`, `p2_stride1/`, `matrix/<configuration>/case<n>_sr0/`; all SR seed 0, not part of the study's 4 x 5 set. **Frames thinned 2026-12-08** after the disk filled: each folder keeps `evaluation.json`, `evaluation_lacey.parquet`, `manifest.json`, `corrections.csv`, `pred_frame_00390` and its last frame (10.2 GB freed); re-evaluation needs a rerun |
| `reports/surrogate/pilot.json` | 2026-12-07 | `5435b52` | pilot 1 summary row |
| `reports/surrogate/matrix/*.json` | 2026-12-08 | `76c8845` | one row per case for each matrix / pooled configuration (verdict, Lacey error, speeds, granular temperature, toe / shoulder, corrections) |
| `reports/figures/pilots_*`, `four_cases_*`, `pooled_s2_*`, `pooled_s3_*`, `matrix_stride_cell.png` | 2026-12-07 / 08 | scripts in `scripts/figures/` | figures of topic 19 |

## Test options (not part of the method)

| Item | Made | Code | Content |
|---|---|---|---|
| `data/interim/periodic_slice/test1/` | 2026-12-08 23:37 - 12-09 05:15 (5.6 h, 10 threads), 345 MB | `scripts/experiments/periodic_slice/` (branch `periodic-slice-test`) | periodic-slice test 1: `sens_baseline`'s settled bed in a cell periodic along z, liner in 4 pieces, no end walls; its spin-up and record durations (topic 10, "Test options"); log, frames, checkpoints; `test1.log` beside it |
| `data/interim/periodic_slice/surrogate/`, `models/periodic_slice/` | 2026-12-09 | `surrogate_test.py` | surrogate test: test copies of both runs (`run_wrapped`, `run_unwrapped`, `run_pairs`), processed window and band, predictions (thinned: every 40th frame and the last), `results.json`; models (not in git), ~400 MB |
| `reports/figures/periodic_slice/` | 2026-12-08 | `compare.py` | `periodic_overview.png`, `periodic_section.png`, `summary.json` against the three baseline seeds |

## Rules this file keeps

- A folder made with an older parameter set is never overwritten; launchers
  skip existing run directories.
- Scenario files of the calibration record keep the values they ran with;
  `make_grid_scenarios.py` reproduces the grid with `--rolling-resistance
  0.13 --rock-count 16082`.
- New phases are added here as they run (Phase C datasets, Phase D
  sensitivity set).
