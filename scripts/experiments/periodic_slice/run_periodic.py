r"""TEST ONLY: the sensitivity baseline rerun in a slice periodic along the mill axis.

Not part of the pipeline or the production setup (docs/scientific_rationale/10_mill_geometry.md,
"Test options: deeper slice, periodic slice"). It reuses the production code
read-only (materials, liner generator, engines, particle I/O) and changes the
scene only in this process:

- ``O.periodic = True``; cell ``L x L x depth`` with L = shell diameter + 2
  ``margin``, so no particle ever meets its periodic image in x or y (YADE's
  periodicity is always 3-D; InsertionSortCollider.allowBiggerThanPeriod).
- The mill is moved to the cell centre (c, c): every body must stay in the
  (0,0,0) period (allowBiggerThanPeriod docstring); frames and the log are
  written back in mill coordinates (axis at the origin, 0 <= z < depth).
- No end walls. The liner spans exactly the cell depth, cut into
  ``segments`` pieces along z (default 4 x 0.15 m), so every facet is much
  smaller than the period and the collider treats it like any periodic body
  (images across the boundary); ``allowBiggerThanPeriod`` stays off, so the
  collider keeps its size checks. A liner extruded beyond the cell (the
  Launchpad 702751 workaround) was tried first and refused: YADE places a
  facet at its incircle centre, which falls outside the (0,0,0) period for
  the overhanging triangles ("result undefined", allowBiggerThanPeriod
  docstring). Every facet centre is checked inside the cell.
- Start: the settled bed of the baseline run (its ``settle`` checkpoint,
  same liner phase); then the baseline's spin-up and record durations.

Run with YADE (see README.md)::

    yadedaily -n -x -j 10 scripts/experiments/periodic_slice/run_periodic.py \
        --baseline data/raw/yade_runs/sens_baseline --out data/interim/periodic_slice/test1
"""

from pathlib import Path
import sys

_SCRIPT = Path(__file__ if str(__file__).endswith("run_periodic.py") else sys.argv[0])
_REPO = _SCRIPT.resolve().parents[3]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

import argparse  # noqa: E402
import copy  # noqa: E402
import csv  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402

import yade  # noqa: E402
from yade import Sphere, Vector3  # noqa: E402
from yade.utils import facet  # noqa: E402
from yade.wrapper import O, InsertionSortCollider  # noqa: E402

from pm_dem_sm.simulation import mill_geometry  # noqa: E402
from pm_dem_sm.simulation.scenario import SimulationScenario  # noqa: E402
from pm_dem_sm.simulation.yade_dem import engines, materials, state, stl  # noqa: E402

LOG_COLUMNS = [
    "time", "stage", "revolutions", "torque_Nm", "power_kW", "kinetic_J", "mean_speed_m_s",
    "com_height_m", "crossed_ever", "outside_cell_z", "through_liner", "facets_outside_cell",
]


def main(argv):
    a = _parse(argv)
    base, out = Path(a.baseline), Path(a.out)
    (out / "frames").mkdir(parents=True, exist_ok=True)
    (out / "checkpoints").mkdir(exist_ok=True)
    man = json.loads((base / "manifest.json").read_text())
    sc = SimulationScenario.from_dict(man["scenario"])
    d = sc.mill.depth_m
    omega = sc.mill.speed_rpm * 2 * math.pi / 60.0
    rev_s = 60.0 / sc.mill.speed_rpm
    spin_s = a.spinup_s if a.spinup_s else (
        man["stages"]["spinup"]["sim_time_end_s"] - man["stages"]["spinup"]["sim_time_start_s"]
    )
    rec_s = a.record_s if a.record_s else sc.record.duration_s

    # 1. The baseline's settled bed, in mill coordinates.
    O.load(str(base / "checkpoints" / "settle.yade.gz"))
    materials.rebuild_materials_map()
    bed = out / "settled_bed.csv"
    state.save_particle_positions(str(bed))
    t_settle = float(O.time)
    O.reset()

    # 2. Periodic scene with the production materials and engines.
    tables = sc.contact_tables()
    materials.initialize_simulation_materials(tables["materials"], young_scale=sc.solver.young_scale)
    krot = sc.rolling_stiffness()
    O.periodic = True
    L = sc.mill.shell_diameter_m + 2 * a.margin
    c = L / 2.0
    O.cell.setBox(L, L, d)
    seg = copy.deepcopy(sc.mill)
    seg.depth_m = d / a.segments
    tris = [t for k in range(a.segments) for t in mill_geometry.liner_triangles(seg, z0=k * seg.depth_m)]
    liner = [
        O.bodies.append(
            facet([Vector3(v[0] + c, v[1] + c, v[2]) for v in t], material=sc.mill.liner_material,
                  color=(1, 1, 1))
        )
        for t in tris
    ]
    stl.SAG_MILL_SLICE_BODY_GROUP = liner
    engines.initialize_engines(
        contact_model=sc.contact.model,
        contact_model_params={
            "restitution": materials.pair_matchmaker(tables["restitution"]),
            "friction_angle": materials.pair_matchmaker(tables["friction"]),
            "rolling_resistance": sc.contact.rolling_resistance,
            "rolling_stiffness": krot,
        },
        rotation_engine=True,
    )
    collider = next(e for e in O.engines if isinstance(e, InsertionSortCollider))
    collider.allowBiggerThanPeriod = False
    rot = engines._get_rotation_engine()
    rot.zeroPoint = Vector3(c, c, 0)
    engines.set_dt(new_dt=sc.time_step_s())
    engines.set_gravity_damping(0.0)
    engines.assert_no_damping()

    spheres = state.load_particle_positions(str(bed))
    for i in spheres:
        O.bodies[i].state.pos += Vector3(c, c, 0)

    r_through = mill_geometry.plate_radius(sc.mill)
    info = {
        "kind": "periodic_slice_test",
        "baseline": str(base),
        "baseline_settle_time_s": t_settle,
        "yade_version": str(getattr(yade.config, "version", "unknown")),
        "cell_m": [L, L, d],
        "axis_xy_m": [c, c],
        "liner_segments_z": a.segments,
        "liner_z_m": [0.0, d],
        "liner_facets": len(liner),
        "end_walls": None,
        "allowBiggerThanPeriod": False,
        "spheres": len(spheres),
        "dt_s": O.dt,
        "threads": O.numThreads,
        "spinup_s": spin_s,
        "record_s": rec_s,
        "frame_interval_s": a.frame_interval,
        "through_liner_radius_m": r_through,
        "facets_outside_cell_at_start": _facets_outside(liner, L, d),
        "scenario": man["scenario"],
    }
    if info["facets_outside_cell_at_start"]:
        raise SystemExit("a liner facet centre lies outside the (0,0,0) period")
    _write(out / "manifest.json", info)

    # 3. Spin-up and record, logging every monitor interval.
    log_path = out / "mill_log.csv"
    with log_path.open("w", newline="") as fh:
        csv.writer(fh).writerow(LOG_COLUMNS)
    crossed = set()
    rot.angularVelocity = omega
    stages = {}
    for stage, dur in (("spinup", spin_s), ("record", rec_s)):
        t0, wall0, it0 = float(O.time), time.time(), O.iter
        n_chunks = max(1, round(dur / a.frame_interval))
        steps = max(1, round(a.frame_interval / O.dt))
        frame = len(list((out / "frames").glob("frame_*.csv"))) if stage == "record" else 0
        for k in range(n_chunks):
            O.run(steps, True)
            row = _log_row(stage, liner, spheres, c, d, L, omega, rev_s, r_through, crossed)
            with log_path.open("a", newline="") as fh:
                csv.writer(fh).writerow(row)
            if stage == "record":
                _write_frame(out / "frames" / f"frame_{frame:05d}.csv", spheres, c, d)
                frame += 1
            if k % 40 == 0:
                print(f"[{stage}] t {O.time:.2f} s  power {row[4]:.0f} kW  crossed {row[8]}  "
                      f"through liner {row[10]}  wall {time.time() - wall0:.0f} s", flush=True)
        O.save(str(out / "checkpoints" / f"{stage}.yade.gz"))
        stages[stage] = {
            "sim_time_start_s": t0, "sim_time_end_s": float(O.time),
            "iterations": O.iter - it0, "wall_s": time.time() - wall0,
            "frames": frame if stage == "record" else 0,
        }
        info["stages"] = stages
        _write(out / "manifest.json", info)
    print("DONE", json.dumps(stages))


def _log_row(stage, liner, spheres, c, d, L, omega, rev_s, r_through, crossed):
    tz = 0.0
    for i in liner:
        f = O.forces.f(i)
        p = O.bodies[i].state.pos
        tz += (p[0] - c) * f[1] - (p[1] - c) * f[0] + O.forces.t(i)[2]
    ke = msum = vsum = ysum = 0.0
    outside = through = 0
    for i in spheres:
        b = O.bodies[i]
        p, v, m = b.state.pos, b.state.vel, b.state.mass
        ke += 0.5 * m * v.squaredNorm()
        vsum += v.norm()
        msum += m
        ysum += m * (p[1] - c)
        if p[2] < 0 or p[2] >= d:
            outside += 1
            crossed.add(i)
        if math.hypot(p[0] - c, p[1] - c) > r_through:
            through += 1
    n = len(spheres)
    return [
        float(O.time), stage, float(O.time) / rev_s, tz, -tz * omega / 1000.0, ke, vsum / n,
        ysum / msum, len(crossed), outside, through, _facets_outside(liner, L, d),
    ]


def _facets_outside(liner, L, d):
    n = 0
    for i in liner:
        p = O.bodies[i].state.pos
        if not (0 <= p[0] < L and 0 <= p[1] < L and 0 <= p[2] < d):
            n += 1
    return n


def _write_frame(path, spheres, c, d):
    """Frame CSV in the production format, in mill coordinates (z wrapped into [0, depth))."""
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "x", "y", "z", "r", "m", "vx", "vy", "vz"])
        for i in spheres:
            b = O.bodies[i]
            if not isinstance(b.shape, Sphere):
                continue
            p, v = b.state.pos, b.state.vel
            w.writerow([i, p[0] - c, p[1] - c, p[2] % d, b.shape.radius, materials._mat_label(b),
                        v[0], v[1], v[2]])


def _write(path, obj):
    path.write_text(json.dumps(obj, indent=2, default=str))


def _parse(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--baseline", required=True, help="Baseline run dir (settle checkpoint).")
    p.add_argument("--out", required=True, help="Output dir (under data/interim/).")
    p.add_argument("--segments", type=int, default=4, help="Liner pieces along z.")
    p.add_argument("--margin", type=float, default=1.0, help="Cell beyond the shell in x, y (m).")
    p.add_argument("--spinup-s", type=float, default=None, help="Default: the baseline's.")
    p.add_argument("--record-s", type=float, default=None, help="Default: the baseline's.")
    p.add_argument("--frame-interval", type=float, default=0.05)
    return p.parse_args(argv)


if __name__ == "__main__":
    main(sys.argv[1:])
