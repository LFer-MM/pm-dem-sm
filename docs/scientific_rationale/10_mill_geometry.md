# 10 -- Mill geometry (slice, lifters, diameter, end walls)

## Decision

Decided 2026-10-22.

- **Mill design: SAG_A's own design, with new (unworn) liners.** Diameter,
  lifter rows, lifter height, base / top width and face angle are taken from
  the mill reports. The same data are collected for SAG_A-E to show that
  SAG_A's design is typical (as done for the operating point in
  [15](15_calibration_targets.md)); an average "generic" mill is not used,
  because the plant toe / shoulder targets are computed for SAG_A's liner.
- **SAG_A's design (received 2026-10-30; campaign start, new
  liners):** 36 ft inside shell x 19 ft **flange to flange** (vendor
  length; the belly length inside liners is somewhat shorter). Shell liner of **36 lifters** (height 395 mm
  measured from the inside shell, face angle 35 deg) alternating with **36
  flat plates** 130 mm thick (verified by the author 2026-10-30: SAG_A-D
  have flat plates, no low lifters). The lifters therefore stand
  395 - 130 = **265 mm above the plate surface**. Diameter inside liners
  **D = 10.9728 - 2 x 0.130 = 10.7128 m**. Full table and the SAG_A-E
  comparison in Analysis.
- **Geometry is generated in code** from those parameters (the author's mill
  generator, to be added to the repo), not read from an input STL file. The
  old STL (`sag_mill_40ft_m.stl`, PPT slide 1: 40 ft, 30 lifters, 11.8375 m)
  is **not SAG_A** and is retired.
- **Slice depth 0.6 m** (was 0.375 m): 4.3 diameters of the 139.7 mm balls,
  the same depth as Owen & Cleary's SAG slice, and 11.4 % of SAG_A's
  5.244 m belly length (10.4 % of the 19 ft flange-to-flange length) --
  Govender's 10 % as well (Analysis).
- **End walls frictionless** (baseline). The liner-friction case is a
  one-off sensitivity check (V11), compared on toe, shoulder, power **and
  segregation**. Periodic axial boundaries are not used.
- **Test options (2026-12-08), not adopted:** a deeper slice and a slice
  periodic along the mill axis are kept as options **for tests only**, to
  measure how much the 0.6 m slice and its end walls affect the results.
  The method above is unchanged (Analysis, "Test options").
- **Periodic slice as a production option (decided 2026-12-30):**
  `mill.end_walls: "periodic"` builds the same 0.6 m slice periodic along
  the axis (no end walls). A second, complete dataset is run with it
  (replicates, duplicates, sensitivities, calibration grid; Analysis,
  "Periodic slice"); the end-wall dataset stays as the Kishida-like
  comparison. The default stays `"frictionless"`. A surrogate is tied to
  the boundary it was trained on.
- Every diameter-based quantity uses SAG_A's diameter inside liners,
  10.7128 m (critical speed 13.01 rpm). The Lacey cell is 0.3 m, not
  0.04 D ([14](14_dataset_runs_and_recording.md)).

## Evidence

| Source | What it says | Where | Verified |
|---|---|---|---|
| Plant design data (`mill_dimensions.csv`, Zotero `pm_dem_sm/data/mill_dimensions`, attachment `ZBFFQY29`; updated 2026-11-01 21:32) | SAG_A-E at campaign start (2025-2026, new liners), the same liner state as the operational data windows. Columns: `inside_shell_diam_ft`; `ff_len_ft` (vendor flange-to-flange length); `egl_len_ft` (vendor EGL; SAG_A 17.21 ft); `lifter_qty`; `lifter_h_mm` (from the inside shell); `lifter_base_w_mm` (SAG_A 523 mm); `lifter_angle_deg` (face angle); `plate_qty`; `plate_h_mm` (flat plate thickness) | CSV | Yes (re-read 2026-11-01) |
| Owen & Cleary 2015 | "a 3D slice of a generic SAG mill": shell inner diameter 8.4 m, slice length 0.6 m "along the cylindrical belly", 56 lifters, base width 320 mm, height 50-300 mm, face angle 15-25 deg; how the slice ends are treated is not stated | §3 and Table 1, PDF p2 / j.20 | Yes |
| Owen & Cleary 2015 | Charge: balls 145 mm down to 30 mm, rocks 200 mm down to 25 mm (Table 3) -> slice = 4.1 top-ball diameters, 3.0 top-rock diameters | §3 and Table 3, PDF p3 / j.21 | Yes |
| Govender 2015 | "Fig. 30(b) depicts the charge profile for a slice of 10% of length. We notice that the pattern is very similar to the full length of the mill. Clearly the effect of the axial direction cannot just be neglected as the 2D case cannot fully reproduce the dynamics." | §3.1, PDF p16 / j.167 | Yes |
| Govender 2015 | Los Bronces SAG 10.12 m x 4.7 m, "64 rows of high low lifters"; balls 12.4 cm top size, ore 15.0 cm top size (Table 7) -> a 10 % slice (0.47 m) = 3.8 top-ball / 3.1 top-ore diameters | §3, PDF p12-14 / j.163-165 | Yes |
| Govender 2015 | ~68 % of power enters through lifters, ~18 % through the shell | §3, PDF p14 / j.165 | Yes |
| Boemer & Ponthot 2017 | Lab mill 800 x 400 mm "closed by flat end walls and a window of transparent tempered glass"; modelled with "two planes representing the flat axial end walls"; the charge in contact with the glass end wall "is obviously lifted a little higher than the charge at the center of the mill due to the contact with the end wall" | §2.1, PDF p2 / j.54; §2.2.1, PDF p3 / j.55; §3.2, PDF p11 / j.63 | Yes |
| Kishida 2025 | Drums with real end walls: large particles accumulate "near the end walls" (axial segregation, part of their result) | §3, PDF p8-9 | Yes |
| Cleary 2001 (2D) | Lifter wear (height / face angle) changes cataracting, toe and power; at N <= 70 % critical power "highly insensitive to the lifter pattern" | §7-8 and §11, PDF p16-21, p34 / j.94-99, j.112 | Yes |

## PPT

| Slide | Content |
|---|---|
| 1 | "Diametro Total = 40 ft = 12.192 m (medicion exterior molino real)"; "Diametro Interno = 11,837.5 mm (sin grosor cilindro)"; "Cantidad de Elevadores = 30 elevadores (STL y real)"; "Profundidad del Slice = 375 mm (del STL)"; "Volumen Interno = 39.4693 m^3 (STL via MeshMixer)"; "Diametro Efectivo = 11.576 m (calculado con volumen STL)"; bounding box X = 11.8227, Y = 11.8375, Z = 0.375 m. **Old 40 ft STL, not SAG_A: superseded by SAG_A's design data** |
| 21 | Lacey cell_size = 0.04 D = 0.04 x 11.83 = 0.4732 m (old STL; SAG_A: 0.4285 m) |
| 31 | Snapshot of the STL slice with lifters visible |

## Current state

| Where | What |
|---|---|
| `config.py` (`SHELL_DIAMETER_M` ... `LIFTER_FACE_ANGLE_DEG`) | SAG_A's liner design: 10.9728 m inside shell, 36 lifters, 523 mm base, 395 mm from the shell, 35 deg faces, 130 mm plates. `MILL_DIAMETER_M` = shell - 2 x plate = 10.7128 m (C10-1, commit `5c194ab`; derived since C10-4). `MetricsOptions.cell_size` does not derive from it: 0.3 m ([14](14_dataset_runs_and_recording.md), C14-2) |
| `simulation/scenario.py` (`MillGeometry`) | The design parameters are the scenario inputs (`shell_diameter_m`, `n_lifters`, `lifter_base_width_m`, `lifter_height_m`, `lifter_face_angle_deg`, `plate_thickness_m`, `plate_segments`), defaulting to SAG_A. `diameter_m` (inside liners), `lifter_top_width_m` (151.9 mm) and `lifter_top_radius_m` are read-only properties derived from them. Validation rejects zero lifters, overlapping lifters, faces that meet below the top, and a plate thicker than the lifter height. `depth_m = 0.6` (C10-3) and `end_walls = "frictionless"` (C10-2, commit `5c194ab`); `contact_tables()` derives the end-wall material from the liner (friction 0, restitution copied from the liner). The STL input is gone: `source`, `stl_path`, `config.SAGMILL_STL_PATH` and the YADE STL loader were removed, so `sag_mill_40ft_m.stl` is retired (C10-4, commit `d73d750`) |
| `simulation/mill_geometry.py` | The generator (C10-4, commit `d73d750`), following the plan below, stdlib-only. `liner_profile()` returns the closed counter-clockwise profile: plate arcs at R_shell - t (each split into `plate_segments` straight facets, vertices on the circle), then each lifter's leading face from where it meets the plate circle, the flat top at R_shell - 395 mm, and the trailing face. The vertical sides through the plate lie behind the plate surface and are not generated. `liner_triangles()` extrudes the profile to the slice depth (SAG_A: 36 x 11 edges, 792 triangles). Also: `exposed_lifter_area()` (exact, see below), `net_cross_section()`, `plate_gap()`, `mesh_hash()` (SHA-256), `geometry_summary()` and `write_stl()` |
| `simulation/yade_dem/stl.py` (`initialize_parametric_mill`), `run_simulation.py` (build stage) | The liner triangles become YADE facets (liner material) plus the two end walls (796 facets for SAG_A). The run manifest records `mill_geometry`: every input, the derived radii, width and areas, the triangle count and the mesh hash. `<run-dir>/mill_liner.stl` is written for viewing. Fill boxes stay inside the lifter-top radius |
| `simulation/scenario.py` (`warnings()`) | Warns when the slice is < 4 large diameters deep with frictional end walls, and when the free plate gap is under two ball diameters (SAG_A: 0.420 m = 3.0 d) |
| `configs/simulation/sag_slice_lifters.json` | SAG_A's liner design, 0.6 m slice, 9.5 rpm. The old `sag_slice_stl.json` (40 ft STL, file not in the repo) was deleted |
| Existing dataset | Particle centres reach 5.88 m from the axis, consistent with the old 40 ft STL (inside radius 5.92 m), not with SAG_A |

## Analysis

### Slice depth: why 0.6 m

- Wall effects (layering of particles against a flat wall, wall contacts)
  scale with particle size, so the meaningful criterion is the slice depth
  in **largest-particle diameters**; Govender's 10 % of length is an
  empirical observation ("very similar to the full length"), not a rule.
- The two reference slices are both ~3-4 largest-particle diameters deep:
  Owen & Cleary 0.6 m = 4.1 top-ball / 3.0 top-rock diameters; Govender's
  10 % slice 0.47 m = 3.8 / 3.1.
- 0.6 m here = **4.3 ball diameters**: the same absolute depth as Owen &
  Cleary and a larger ratio under either reading. This matters more here
  because every ball is at the top size, whereas in their charges the top
  size is a minority of the balls.
- SAG_A's belly length (cylindrical section between the cone junctions)
  is 5.244 m, so 0.6 m is **11.4 % of
  the length**: the slice also meets Govender's 10 %. The length is used
  only here and in the power check V15; the simulation itself works per
  slice and does not use it.
- Side benefits: the 0.6 m depth holds exactly two 0.3 m Lacey cells
  ([14](14_dataset_runs_and_recording.md)); the code's own thin-slice
  warning no longer applies.
- Cost: ~1.6 h per calibration run, ~15 h for the 9-run grid
  ([05](05_friction.md)); particle counts in
  [12](12_charge_fill_and_particles.md).

### SAG_A-E design data and why SAG_A is typical

Campaign start (2025-2026), new liners. Lifter height is measured from the
inside shell; plates are flat (SAG_A-D). D inside liners = D inside shell
- 2 x plate thickness; N_c = 42.3 / sqrt(D - d_ball).

| Mill | D shell | L | Lifters (rows / height from shell / angle) | Lifter above plate | Plates (rows / thickness) | D inside liners | N_c | Slice 0.6 m / L |
|---|---|---|---|---|---|---|---|---|
| **SAG_A** | **36 ft (10.973 m)** | **19 ft (5.791 m)** | **36 / 395 mm / 35 deg** | **265 mm** | **36 / 130 mm** | **10.713 m** | **13.01 rpm** | **10.4 %** |
| SAG_B | 36 ft | 19 ft | 36 / 396 mm / 35 deg | 273 mm | 36 / 123 mm | 10.727 m | 13.00 rpm | 10.4 % |
| SAG_C | 36 ft | 19 ft | 30 / 387 mm / 35 deg | 264 mm | 30 / 123 mm | 10.727 m | 13.00 rpm | 10.4 % |
| SAG_D | 40 ft (12.192 m) | 29 ft (8.839 m) | 30 / 530 mm / 34 deg | 300 mm | 30 / 230 mm | 11.732 m | 12.42 rpm | 6.8 % |
| SAG_E | 40 ft | 26 ft (7.925 m) | 27 / 458 mm / 30 deg | 208 mm | 27 / 250 mm (*) | 11.692 m | 12.45 rpm | 7.6 % |

L is the vendor flange-to-flange length. (*) SAG_E actually has a high-low liner; its low lifters are entered as a
250 mm plate. SAG_E is only used for comparison and is not simulated, so
this simplification does not affect any model input.

- SAG_A, B and C share one design (36 x 19 ft, ~390-395 mm lifters at
  35 deg; C has 30 instead of 36 rows). SAG_D and E are larger 40 ft mills
  with taller lifters and plates. SAG_A is therefore representative of the
  36 ft group, and D / E show the range across mill sizes.
- Comparisons of operating data between the groups use dimensionless
  quantities (% of critical speed, J, angles), not rpm
  ([11](11_mill_speed.md), [15](15_calibration_targets.md)).
- `ff_len_ft` is the vendor flange-to-flange length; SAG_A's belly length
  (cylindrical section between the cone junctions) is 5.244 m. Only the
  power check V15 and the slice-share remark use a length.
- **Lifter shape (SAG_A):** base width 523 mm **at the shell**, height
  395 mm from the shell (265 mm above the plate), both faces 35 deg
  (author, 2026-11-01). Section: **near-vertical sides through the 130 mm
  plate thickness, then 35 deg faces over the exposed 265 mm, narrow
  rounded top**; top width 523 - 2 x 265 x tan 35 deg = **152 mm** (rounded
  corners ignored at this scale). Flat plates of 130 mm fill the pitch
  between lifter bases: pi D / 36 = 0.935 m, so the gap is 0.412 m =
  2.9 ball diameters (above the code's 2-diameter packing warning).

### End walls: frictionless, and what it leaves behind

- In the mill's belly, a slice has charge on both sides, not a wall. A
  frictionless wall confines the particles without adding wall shear that
  does not exist there. With liner-friction walls the end walls would carry
  the calibrated mu_w ([05](05_friction.md)), possibly 0.7-0.9, and add
  artificial lift to the shoulder being calibrated; Boemer & Ponthot saw the
  charge lifted at their (glass) end wall.
- What remains with frictionless walls: normal contacts, the rolling
  resistance moment ([06](06_rolling_resistance.md)), and particle layering
  next to a flat wall (local, ~1-2 diameters). V11 bounds the friction part.
- **Consequence for segregation metrics:** any segregation that develops
  next to the end walls is an artefact here -- the real belly has no walls
  -- unlike Kishida's drums, where it is physical. Segregation results must
  report the near-wall layers separately from the slice centre (or show that
  they agree); see [14](14_dataset_runs_and_recording.md).

### Periodic boundaries: not used

- YADE supports periodic cells, but a rotating facet shell in a periodic
  cell leaked particles even when static (tested on yadedaily 20260115), so
  it would need development with no guarantee of success.
- Moving particles from one face to the other by script is not equivalent:
  particles near each face would have no neighbours across it, leaving an
  unconfined layer.
- Owen & Cleary do not state their slice boundary treatment in this paper;
  no source in the library documents periodic slice ends, so the choice is
  not presented as literature practice.
- **Revisited 2026-12-08 as a test option** (next section): the earlier
  leak matches what YADE documents for bodies longer than the periodic
  cell, and a liner cut into short pieces along the axis avoids it. This
  does not change the method; it makes a periodic test possible.

### Test options: deeper slice, periodic slice (2026-12-08)

Both are **for tests only**. Neither replaces the 0.6 m slice with
frictionless end walls; adopting one would be a separate decision, taken
on the test results.

**What each would change.** Contact and material parameters (topics
01-04, 07-09) and the checks V9, V10, V11b-e do not depend on the slice
and carry over. The friction calibration (mu_p 0.3, mu_w 0.5, mu_r 0.16)
is expected to carry over, because the end walls are frictionless, but
that has to be confirmed by one run at the calibrated point (3 seeds,
toe, shoulder and power per metre against the end-wall yardstick 240.0 /
37.2 +- 0.2 deg / 1,108 kW). If either option were adopted, the following
would be redone: particle counts (deeper slice only: they scale with depth
to keep J), initial conditions, the 10 production runs, processed data,
bands and all surrogate work; V11 and V15 rechecked (V15 uses L / depth).

| Option | How | Cost | Open questions |
|---|---|---|---|
| Deeper slice | `mill.depth_m` 0.9 or 1.2 m (multiples of the 0.3 m Lacey cell), counts scaled, frictionless end walls kept | ~2x particles, DEM time and disk per depth doubling (10 production runs ~36 GB at 1.2 m; the system disk has ~9 GB free) | The SR cell through the full depth (topic 19, M4) may need two or more cells in z |
| Periodic along the axis | `O.periodic`, cell 0.6 m in z and wider than the mill in x, y; no end walls; liner cut into pieces along z | ~1.4x DEM time per simulated second (smoke test), same particles and disk | Must be shown to hold particles (no leak through the liner) and to keep the calibrated toe / shoulder / power |

**What YADE says about periodic cells** (yadedaily 20260115 docstrings
and shipped examples; Launchpad question 702751, 2022):

- Periodicity is always 3-D ("if you enable periodicity, it is applied in
  3 direction, no matter what", J. Stransky); a cell much wider than the
  mill makes x and y periodic in name only.
- `InsertionSortCollider.allowBiggerThanPeriod`: "tests on bodies sizes
  will be disabled ... useful when the periodic problem include e.g. a
  floor modelized with wall/box/facet ... The result is undefined if one
  large body moves out of the (0,0,0) period." The shipped example
  `examples/PeriodicBoundaries/periodicSandPile.py` (B. Chareyre, 2012)
  uses a fixed floor 1,000 times longer than the cell; the Launchpad drum
  leaked until it was made longer than the cell. Every shipped example uses
  a fixed body; none rotates.
- Positions stay unwrapped (`State.pos`; each contact carries a
  `cellDist` shift); `O.cell.wrap()` returns the position in the cell.

**The test's liner.** A liner extruded beyond the cell (the Launchpad
workaround) puts facet centres outside the (0,0,0) period, because YADE
places a facet at its incircle centre: "undefined" per the docstring.
The test instead cuts the liner into 4 pieces of 0.15 m along z, exactly
spanning the cell. Each facet is then much smaller than the cell, so the
collider gives it periodic images like any small body and
`allowBiggerThanPeriod` stays off (the collider keeps its size checks).
The mill is moved to the cell centre, since every body must stay in the
(0,0,0) period; outputs are written back in mill coordinates.

**Test 1 (2026-12-08 / 09, done):** the sensitivity baseline
(`sens_baseline`, calibrated point, seed 0) from its own settled bed, with
its spin-up (15.8 s) and record (18.9 s, 3 revolutions); compared with the
three baseline seeds on drive power, bulk toe / shoulder (production rule),
the axial profile of balls and particles, and the boundary checks
(particles crossing z, particles through the liner, facet centres outside
the cell). Smoke test (0.3 s): 589 particles crossed the z boundary, none
went through the liner. Scripts, outputs and figures:
`scripts/experiments/periodic_slice/README.md`.

**Test 1 results** (`reports/figures/periodic_slice/`, record stage, 3
revolutions; end walls = mean +- sd of the 3 baseline seeds):

| Quantity | End walls | Periodic in z | Difference |
|---|---|---|---|
| Bulk toe (deg) | 240.0 +- 0.2 | 242.2 | +2.2 |
| Bulk shoulder (deg) | 37.4 +- 0.4 | 35.5 | -1.9 |
| Drive power (kW) | 1,111 +- 7 | 1,129 | +1.6 % |
| Particles in the outer 0.05 m layers / centre layers | ~3,100 / ~1,400 | ~1,750 / ~1,720 | wall layering gone |
| Ball fraction in the centre layers | 0.22-0.27 | 0.16-0.17 | the slice average (0.166) everywhere |
| Ball fraction in the outer 0.05 m layers | 0 | 0.16 | -- |

- **Boundary works:** 20,109 of the 20,707 particles crossed z = 0 / 0.6 m
  at least once in 5.5 revolutions; **0 went through the liner** and no
  facet centre left the cell at any logged step (every 0.05 s). The
  smoke-test checkpoint shows contacts acting across the boundary
  (sphere-sphere and liner-sphere, cell shifts +-1).
- **Charge shape and power: small effect.** Toe +2.2, shoulder -1.9 deg,
  power +1.6 %: outside the replicate scatter, of the size of V11c / V11e
  (~2 deg) and far below the frictional end walls of V11 (+28.6 deg
  shoulder). The frictionless end walls do not drive the calibration.
- **Axial composition: large effect.** The end walls pack a layer of
  rocks against each wall (twice the particle count of a centre layer, no
  balls: a 70 mm ball cannot sit within 0.05 m of the wall) and push the
  balls inward, so the slice centre holds ~45 % more balls than the charge
  as a whole (0.24 against 0.166). In the periodic slice the profile is
  flat and every layer holds the slice average. This is the V19 artefact
  ([16](16_validation_checks.md)), now measured against a slice without
  it; it bears on segregation metrics (Lacey, radial profile) more than on
  toe / shoulder.
- **Production metrics on the same record frames** (`metrics.py`,
  production definitions, read-only; `periodic_metrics.png`,
  `metrics_summary.json`):

  | Metric | End walls (3 seeds) | Periodic in z |
  |---|---|---|
  | Lacey, record mean (0.3 m cells) | 0.988-0.990 | 0.989 (same decline 1.00 -> 0.98) |
  | Radial ball fraction, whole slice | -- | the same curve (peak 0.21 at r ~3.8 m) |
  | Radial ball fraction, centre layer | peak 0.32 | peak 0.21 (= whole slice) |
  | Radial ball fraction, within 1 ball diameter of z = 0 / 0.6 m | peak 0.14 | peak 0.21 (= whole slice) |
  | Mean speed over 0.15 s, balls / rocks (m/s) | 3.66 / 4.16 | 3.65 / 4.11 |
  | Granular temperature, median 0.3 m cell (m^2/s^2) | 0.077 | 0.082 (+5 %) |

  Lacey, the whole-slice radial profile and ball speed (the quantities the
  surrogate is judged on, [18](18_acceptance_criteria.md)) are **not
  affected** by the end walls: the rock layer at the walls and the ball
  enrichment of the centre cancel over the slice, and each 0.3 m Lacey
  cell spans both. Only the centre / near-wall split (V19) differs, and in
  the periodic slice both layers equal the whole slice, so that split
  measures the end-wall artefact alone. Rock speed -1 %, granular
  temperature +5 %: small. Velocities of the periodic run use the nearest
  periodic image in z (0 of the 19 x 20,707 particle pairs ambiguous).
- **Surrogate test** (`surrogate_test.py`, 2026-12-09; same protocol on the
  periodic run and on `sens_baseline`: test copies with times from rotation
  start, the first 3 s of the record train the Table 1 network (0.15 s
  step, early stopping, train seed 0), its last 15 frames seed a ~16 s
  prediction (SR seed 0, autoregressive), judged with the production
  evaluator against **the run itself**: one run, no replicate band, so a
  diagnostic, not the study's verdict; `surrogate_metrics.png`,
  `surrogate_section.png`, `data/interim/periodic_slice/surrogate/results.json`):

  | | End walls | Periodic in z |
  |---|---|---|
  | Lacey (mean error, share in +-2 %) | 1.1 %, 96 % (pass) | 1.7 %, 70 % (fail; 0.92 at the end) |
  | Radial profile | pass | fail (degrades after ~26 s) |
  | Ball speed / DEM (22, 28, 34 s) | 1.03, 1.00, 1.00 | 1.07, 0.99, 0.96 |
  | Rock speed / DEM | 1.03, 0.97, 0.96 | 0.97, 0.80, 0.69 |
  | Granular temperature (median cell) / DEM | 5.6, 5.2, 5.6 | 4.7, 6.0, 7.5 |
  | Toe / shoulder (DEM) | 242.7 / 40.0 (239.3 / 36.7) | not found (242.3 / 35.5) |
  | Corrections, liner / end walls (per step) | ~1,000 / ~3,300 | ~2,000 -> ~50 / 0 |

  - The end-wall surrogate, trained on a steady-state window, keeps the
    speeds within 0-4 % over 16 s (the production pilots, trained on the
    6-9 s window from rest, ran 20-60 % fast: topic 19); it clamps ~16 %
    of the particles back between the end walls at every step.
  - The periodic surrogate tracks the DEM to ~26 s, then the predicted
    charge pulls away from the liner into a compact blob (liner
    corrections fall to ~0, rocks slow down). **Probable cause, not
    verified: the test's z treatment.** Without walls the predicted
    particles drift along the axis in unwrapped z (the DEM's own unwrapped
    z spans -2.6 to 4.0 m over the record) beyond the range of the 3 s
    training window, and the network takes absolute z as input. Next test:
    shift each particle's input history by whole cells so its latest z lies
    in the cell (the network then only sees z it was trained on).
  - **Cell-shift test (2026-12-09): the probable cause confirmed.** The same
    trained model, with each particle's input history shifted by whole cells
    so its latest z lies in the cell before every step (prediction shifted
    back; `Z_SHIFT=1`, `pred_sr0_zshift`): no collapse. Lacey **passes**
    (0.9 % mean error, 100 % of frames in +-2 %; end walls 1.1 %, 96 %), rock
    speed 1.02 / 1.01 / 1.02, granular temperature 4.4 / 4.3 / 4.2 x (end
    walls 5.2-5.6 x), liner corrections ~1,000 per step and **no end-wall
    corrections** (end walls: ~3,300 per step); but ball speed 1.11 / 1.15 /
    1.21 (end walls 1.03 / 1.00 / 1.00), radial profile 11 / 10 / 8 of 12 bins
    inside (end walls 10 / 10 / 10), toe / shoulder 249.0 / 29.7 deg against
    the DEM's 242.3 / 35.5. The balls drift outward along the liner, as in
    the production pilots. **Neither boundary is better on every metric:**
    the periodic surrogate mixes and moves rocks better and needs no wall
    clamp; the end-wall surrogate keeps ball speed and the charge shape. One
    run, one SR seed: a diagnostic. A consistent periodic treatment would
    also shift the training samples the same way (not done; the model was
    trained on unwrapped histories).
  - **Consistent periodic treatment and a fair training rule
    (2026-12-09).** The training samples shifted by the same whole-cell rule
    as the prediction inputs (`TRAIN_SHIFT=1`, `pred_sr0_zcell`); a first
    retraining stopped at epoch 24 with the epoch-4 weights (its validation
    loss rose between epochs 7 and 17, as for the unshifted model, and
    patience 20 ran out 3 epochs before it recovered), so both this case and
    the end-wall case were retrained with **patience 40** (test-only;
    `PATIENCE=40`, end walls `TAG=_p40`):

    | Patience 40 | End walls | Periodic, z in the cell |
    |---|---|---|
    | Epochs (best), best validation loss | 149 (109), 2.92e-4 | 192 (152), 2.35e-4 |
    | Lacey (mean error, share in +-2 %) | 0.6 %, 100 % (pass) | 0.5 %, 100 % (pass) |
    | Radial profile (bins inside, 22 / 28 / 34 s) | pass (9 / 9 / 9) | pass (12 / 11 / 11) |
    | Ball speed / DEM | 1.03, 1.06, 1.07 | 1.06, 1.04, 1.06 |
    | Rock speed / DEM | 1.01, 0.96, 0.99 | 1.04, 1.00, 0.99 |
    | Granular temperature / DEM | 4.2-4.4 | 5.2-5.7 |
    | Toe / shoulder (DEM) | 245.2 / 35.7 (239.3 / 36.7) | 246.4 / 28.8 (242.3 / 35.5) |
    | Corrections per step, liner / end walls | ~700 / **3,600 -> 5,600** | ~800 / 0 |

    **The two boundaries give surrogates of about the same quality** on this
    diagnostic: both pass Lacey and radial and keep speeds within ~7 %;
    the periodic one fits the radial profile better and needs no wall
    clamp, the end-wall one keeps the shoulder and a lower granular
    temperature; both fail granular temperature (4-6 x). The end-wall clamp
    grows during the prediction to ~27 % of the particles per step, which
    the periodic slice avoids. Side result for topic 19: patience 40
    improved the end-wall surrogate too (Lacey error 1.1 -> 0.6 %, granular
    temperature 5.2-5.6 -> 4.2-4.4 x); patience 20 can stop inside a
    temporary rise of the validation loss.
  - First evaluation of the periodic case used z wrapped in the snapshot
    pairs, which gave crossing particles a 0.6 m jump (DEM granular
    temperature 0.19 instead of 0.085); corrected by keeping each pair's
    later frame in the earlier frame's periodic image (DEM and prediction
    alike) and re-running the periodic prediction with the same model.
- **Cost:** 5.6 h wall for 34.7 s simulated (10 threads), against 4.8 h
  for the baseline: 1.17x (the smoke test's 1.4x was early-transient).
- **Status:** a test result; the method is unchanged. A periodic slice
  for the production runs would be a separate decision (it would redo the
  ICs, production runs and everything after them).

### Periodic slice: production option (2026-12-30)

**Why.** The end walls are the slice's main artefact: they layer the balls
along the axis and enrich the centre in balls (test 1: centre ball
fraction 0.24 against 0.166 periodic), a segregation the real belly does
not have. Periodic ends represent the belly better and make the
segregation results a more substantive extension of Kishida's drums,
whose walls are physical. The cost is an idealisation of its own: an
infinitely long mill, so no heads (cones) and no axial structure longer
than 0.6 m.

**Literature.**

- Boemer (2015, MSc thesis, Liège; YADE, 5.8 m cement ball mill, slices
  of 250 and 500 mm = 3.6 and 7.1 ball diameters) compares a periodic
  boundary with frictionless end walls directly (§3.3.1, Table 3.2,
  Figs. 3.9-3.11, pp. 132-135): power +2.7 % (250 mm) and +1.6 % (500 mm)
  periodic; frictionless walls organise the balls in axial rows next to
  the walls, and "since the organization of the balls decreases with the
  length of the slice, the charge motion of the previous scenario
  converges to the one with the periodic boundary condition". The
  periodic slice is "an intermediate stage between the 2D and the full 3D
  simulations" (§1.2.2, pp. 22-23), and with the analysed plate far from
  the head liner "this boundary condition seems to be consistent with the
  reality" (§3.2.2, p. 126). Its journal version: Boemer & Ponthot
  (2017), *Minerals Engineering* 109, 55-79 (slice "closed by a periodic
  boundary condition or by frictionless end walls", abstract). **Our test
  1 reproduces Boemer's comparison: power +1.6 % on a 0.6 m slice, the
  same as his +1.6 % at 500 mm, and the wall layering gone.**
- Arntz et al. (2013, *Granular Matter* 15, 25-38; abstract): periodic
  drums segregate radially, "all simulations of drums with end walls
  resulted in axial segregation" -- the end walls themselves create axial
  banding.
- Duan et al. (2026, *Processes* 14, 3778, §2.1, §2.4): a 500 mm SAG
  slice with periodic ends, length "at least 2.5 times the largest
  particle diameter" (stated as common practice, no source). Povall et
  al. (2021, *Powder Technology* 393, YADE): drum periodic along the axis,
  8 d long.
- Caveat: Third et al. (2011, *Granular Matter* 13, 75-78; abstract)
  report spurious bulk axial flow in periodic drums, which inflates axial
  dispersion; axial dispersion is not one of our metrics.
- No dedicated study of the minimum periodic length was found. 0.6 m is
  4.3 ball and 8.6 rock diameters, above the 2.5x rule and between
  Boemer's two slices; it is kept (no deeper slice), so the periodic
  and end-wall datasets differ only in the boundary.

**YADE implementation** (`stl.initialize_parametric_mill`, C10-5):

- `O.periodic = True`, cell `(D_shell + 2 m) x (D_shell + 2 m) x depth`
  (`stl.periodic_cell_size`): YADE's periodicity is always 3-D, so the
  cell is wide enough that no particle meets its own image across the
  mill.
- The liner is cut into pieces of at most 0.15 m along z
  (`mill_geometry.liner_z_pieces`, 4 x 0.15 m), so every facet is much
  shorter than the period and the collider gives it images like any
  small body; a facet as long as the period is refused. A periodic
  slice must be more than twice the largest particle diameter deep
  (no body may span half the period; Boemer p. 128), checked by
  `SimulationScenario.validate`.
- **The mill stays on the axis through the origin**, as with end walls.
  Checked 2026-12-30 against the test-1 layout (mill at the cell centre)
  from the same settled bed: after one step both have exactly the same
  contacts (47,760 sphere-sphere, 1,450 sphere-liner) and the same total
  normal force on the liner (600,804.573 N); over 0.55 s of spin-up the
  power differs by 1.8 % (chaotic divergence) and no particle passes the
  liner. So the monitor (torque about the axis), the preview and the
  surrogate's mill boundary need no offset.
- YADE integrates unwrapped positions: z drifts out of `[0, depth)`.
  Frames write `z` wrapped into the cell and an extra `zu` (unwrapped z,
  for displacements); V13 (fill overlaps) measures pairs to the nearest
  periodic image and has no end walls; V14 and V6 check the radius only;
  V19's "near-wall" layer becomes the layer at the cell boundary, which
  should equal the centre.
- The material-set id differs from the end-wall one (the liner mesh is
  cut along z), so a periodic IC never loads into a walled run, nor the
  reverse. The run manifest records `boundary` (`end_walls`, cell,
  liner pieces).
- A trained model records `end_walls` (in `mill_scale.mill` and on its
  own); prediction refuses a target with another boundary, and
  processing refuses runs of mixed boundaries. Processing, training and
  prediction of periodic runs (unwrapped z for velocities, whole-cell
  shifts, no end-wall clamp; the test-1 surrogate treatment) are **phase
  B** and refuse periodic data until then (`MillScale.check_supported`).

**What is re-run in periodic** (configs `configs/simulation/periodic/`,
written by `scripts/periodic/make_configs.py`; queue
`scripts/periodic/run_queue.py`, 2 runs x 10 threads):

| Group | Runs | Why |
|---|---|---|
| Sensitivity baseline | 3 seeds | V12 yardstick for the periodic sensitivities |
| Production | make_ic + dataset, RMIC and SIC, 5 seeds each (extendable to 10 / 30 with `--replicates`) | The periodic dataset; every IC regenerated (end-wall ICs cannot be reused) |
| Duplicates | replicate 0 of each IC again, same seed and threads (`_dup`) | Run-to-run spread of the software alone (multithreaded YADE is not bit-reproducible, V17) against the spread between seeds |
| Sensitivities | V11b density, V11c friction pairs, V11d restitution +-0.1, V11e mu_r 0.11 / 0.3 | Segregation sensitivities under the new boundary |
| Calibration | shared IC, 3 x 3 grid, probe A on it; probe B (mu_r 0.08, other material set) with its own fill | Whether the angles move with the boundary |

Not re-run: V9 time step, V10 stiffness, V1 / V2 collision tests, the
heap test (none depends on the axial boundary); V11 (liner end walls)
and V19 have no periodic counterpart.

### Diameter

Use SAG_A's **diameter inside liners** (Morrell's D: inside shell minus
2 x liner plate thickness = 10.7128 m) everywhere. The PPT's "effective"
11.576 m (a volume-equivalent diameter of the old 40 ft STL, lifters
subtracted) is not used; the word "effective" is avoided because its
meaning varies ([12](12_charge_fill_and_particles.md)).

### Geometry source

Generating the mill from the report parameters makes the geometry
documented and reproducible (the parameters go into each run manifest) and
removes the dependency on an external file. With new liners, the plant
target window for toe / shoulder must come from the period just after a
reline ([15](15_calibration_targets.md), claim 2).

### Mill generator: the author's script and the plan (2026-11-03)

The author's `create_stl.py` (received 2026-11-02) takes a liner profile
(arc length vs depth from a CSV), repeats it around the mill, extrudes it
to the slice depth and writes the triangles as an STL with `numpy-stl`.
The approach is kept; the script does not run as it stands:

| Issue | Where |
|---|---|
| `y` is never assigned (`x` is assigned twice), so the profile points fail | lines 57-58 |
| The inner loop appends whole arrays once per profile point instead of one point per step | lines 52-61 |
| The gap points between liners use the **diameter** as radius, placing them at twice the mill radius | line 67 |
| Points are converted to an array, closed, extruded, meshed and saved **inside** the per-liner loop, so the second liner fails | lines 78-111 |
| The parameter `arc_length_per_liner_mm` is ignored (the global `arclength_per_liner_mm` is used); `csv_path` is a placeholder; the function is never called | lines 22, 30, 19 |
| The liner count is derived from an arc length, whereas the design data give the counts (36 lifters, 36 plates) | line 30 |

**Plan for the implementation phase (C10-4):** a parametric generator
built from the script's structure, replacing the profile CSV with the
design parameters:
- Inputs: inside-shell diameter, number of lifters, lifter base width (at
  the shell), lifter height (from the shell), face angle (both faces),
  plate thickness, slice depth.
- Profile per pitch (360 deg / n): flat plate surface at radius
  R_shell - t; lifter with vertical sides through the plate, then faces at
  the face angle up to a flat top at R_shell - LH (top width
  base - 2 (LH - t) tan(angle) = 152 mm for SAG_A; rounded corners
  ignored).
- Extrude to the slice depth; triangulate the quads between the two
  profiles; output YADE facets directly and, optionally, an STL for
  viewing. End walls are added by the simulation (frictionless, see
  above).
- Record the input parameters (and a hash of the mesh) in each run
  manifest.
- Tests: number of lifters, radii of plate surface and lifter tops, top
  width, face angle, closed profile; the net cross-section area against
  the analytic value (cylinder area minus plates minus lifters), which
  also checks the lifter correction of the provisional particle counts
  in [12](12_charge_fill_and_particles.md).

**As implemented (C10-4, 2026-11-04).** The plan was applied as written.
One detail follows from the curved plate surface: a 35 deg face drawn
from the 523 mm base meets the plate circle (radius 5.3564 m) about
13 mm before it reaches the flat plane at R_shell - t. So the exposed
lifter section is the quadrilateral up to the plate circle plus a thin
circular segment:

- Exposed lifter section: **0.08834 m^2**, 1.2 % below the flat-base
  trapezoid 0.0894 m^2 quoted above and in
  [12](12_charge_fill_and_particles.md).
- Free plate arc between lifters: **0.420 m** = 3.0 ball diameters (0.412
  m with the flat-base width).
- Net free cross-section: pi x 5.3564^2 - 36 x 0.08834 = **86.955 m^2**.
  The generated profile (8 straight segments per plate) is within 7.5e-6 of
  it.

The tests in `tests/simulation/test_mill_geometry.py` check lifter count
and spacing, plate and top radii, top width, both face angles, the closed
counter-clockwise profile, the exact exposed area (against an independently
refined one-lifter polygon) and the net cross-section. The 1.2 %
difference is negligible for the provisional counts in 12, which the
grind-out procedure (C12-3) replaces anyway.


## Verdict and how to defend it

"The mill is modelled as a 0.6 m slice of SAG_A, generated from its design
data with new liners (36 ft x 19 ft, 36 lifters of 395 mm at 35 deg
alternating with 130 mm plates; 10.71 m inside liners); SAG_B and SAG_C
share this design and SAG_D-E show the range for larger 40 ft mills. Slice models are standard for SAG mills: Owen & Cleary (2015) use a
0.6 m slice of an 8.4 m mill, and a slice of ~10 % of the length reproduces
the full-mill charge profile whereas a 2D model does not (Govender et al.
2015, §3.1). Our slice is 4.3 ball diameters deep, at least as deep as
theirs relative to the largest particles, and 11.4 % of SAG_A's belly
length. The end walls are frictionless,
so they confine the slice without adding wall shear; a run with frictional
end walls bounds their effect, and segregation next to the end walls is
reported separately because it has no counterpart in the real mill."

## Open items / validation

- **V11 result (2026-11-12, [16](16_validation_checks.md)):** liner-friction end walls moved the shoulder **+28.6 deg** (65.9), the toe +6.8 deg, the power +1.6 %, lowered Lacey to 0.964 and lengthened the spin-up to 4.25 revolutions. In a 0.6 m slice the walls hold back the whole charge (2.4x more particles carried to 45-70 deg across the whole width, not only next to the walls). This is the slice artefact frictionless end walls avoid: the decision is confirmed.
- Design data SAG_A-E received (CSV, 2026-10-30; plates verified flat, LH
  from the inside shell; lengths flange to flange; SAG_A EGL 17.21 ft and
  lifter base width 523 mm and lifter section added 2026-11-01; belly
  length 5,244 mm between the cone junctions). Cone angle / trunnion diameter will not
  be available: V15 runs belly-only with that caveat. The CSV in Zotero was
  updated 2026-11-01 (no plate-angle column); SAG_B-E rows are complete.
- ~~Mill generator: implement C10-4 (plan above) as the primary geometry
  source, with its parameters and a mesh hash in each run manifest.~~ Done
  (C10-4, commit `d73d750`).
- V11 end-wall check ([16](16_validation_checks.md)): frictionless vs liner
  friction, 3 revolutions each; compare toe, shoulder, power and
  segregation.
- **Test options (2026-12-08):** periodic test 1 done 2026-12-09 (Analysis,
  "Test options": toe / shoulder / power within ~2 deg / 2 %, end-wall
  axial layering and the centre's ball enrichment removed; Lacey,
  whole-slice radial profile and speeds unchanged; surrogate test: end-wall
  case holds speeds within 4 % over 16 s; periodic case collapsed with
  absolute z; with z shifted into the cell in training and prediction and
  both trained with patience 40, the two surrogates are of about the same
  quality, the periodic one without any wall clamp); a deeper-slice
  test not yet run. Results go here and in
  [16](16_validation_checks.md); neither option replaces the method
  without a separate decision.

## Pending code changes

| ID | Change | Current code | When |
|---|---|---|---|
| C10-1 | `MILL_DIAMETER_M` = SAG_A diameter inside liners, 10.7128 m | Done (`5c194ab`) | Before any production run |
| C10-2 | Default `end_walls = "frictionless"` | Done (`5c194ab`) | Before calibration |
| C10-3 | Default `depth_m = 0.6` | Done (`5c194ab`) | Before calibration |
| C10-4 | Parametric generator (plan above, from the author's `create_stl.py`): SAG_A: 36 lifters, base 523 mm at the shell, vertical sides through the plate, 35 deg faces above it, top 152 mm, 395 mm high from the inside shell; alternating with 36 flat 130 mm plates. The repo's `initialize_parametric_mill` (`stl.py:49`) builds trapezoidal lifters on a shell but has no plates and no face-angle input: extend it, or add the author's generator if it covers plates; geometry parameters in the run manifest; drop the STL input and retire `sag_mill_40ft_m.stl` | Done (`d73d750`): STL input removed; liner generated from the design parameters | Before calibration |
| C10-5 | `end_walls: "periodic"`: periodic cell, liner in pieces along z, no end walls; wrapped z plus `zu` in frames; periodic V6 / V13 / V14; boundary in manifests and model metadata, mismatch refused | Done (branch `worktree-periodic-boundary`) | Before the periodic dataset |
