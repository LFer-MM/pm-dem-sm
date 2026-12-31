"""Tests for the backend-agnostic run checks and measurements (no YADE needed)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from pm_dem_sm.simulation import checks
from pm_dem_sm.simulation import mill_geometry as geom
from pm_dem_sm.simulation.scenario import MillGeometry

# --- Setup -------------------------------------------------------------------

D_SMALL = 0.06985


# --- Helpers -----------------------------------------------------------------


def _rows(n, dt, angle, height, speed):
    """Return ``n`` settle-log rows sampled every ``dt`` from the given functions of time."""
    return [
        {"time": k * dt, "angle_all_deg": angle(k * dt), "com_height_m": height(k * dt),
         "mean_speed_m_s": speed(k * dt)}
        for k in range(n)
    ]


def _segment_fraction(R, h_surface):
    """Return the fraction of a circle of radius ``R`` below the horizontal line ``y = h_surface``."""
    c = -h_surface  # distance from the centre to the chord, below the centre
    area_below = R * R * math.acos(c / R) - c * math.sqrt(R * R - c * c)
    return area_below / (math.pi * R * R)


def _flat_bed(R, y_top, r, depth=0.6):
    """Return spheres of radius ``r`` in a square packing inside a circle, tops at ``y_top``."""
    out = []
    y = -R + r
    while y + r <= y_top + 1e-9:
        x = -R + r
        while x <= R - r:
            if math.hypot(x, y) <= R - r:
                out.append((x, y, depth / 2, r))
            x += 2 * r
        y += 2 * r
    # Make sure the top row reaches y_top exactly.
    top = max(s[1] for s in out) + r
    return [(x, y + (y_top - top), z, rr) for x, y, z, rr in out]


# --- Tests -------------------------------------------------------------------


def test_settle_stop_stationary():
    rows = _rows(41, 0.05, lambda t: 30.0 + 0.1 * math.sin(t), lambda t: -3.0,
                 lambda t: 0.005)
    r = checks.settle_stop(rows, D_SMALL, t_start=0.0, max_time_s=20.0)
    assert r["stop"] and r["reason"] == "stationary"
    assert r["angle_change_deg"] < 0.5


def test_settle_stop_needs_a_full_window():
    rows = _rows(10, 0.05, lambda t: 30.0, lambda t: -3.0, lambda t: 0.0)
    assert checks.settle_stop(rows, D_SMALL, 0.0, 20.0)["stop"] is False


@pytest.mark.parametrize(
    ("angle", "height", "speed"),
    [
        (lambda t: 30.0 + t, lambda t: -3.0, lambda t: 0.005),  # angle drifts 1 deg/s
        (lambda t: 30.0, lambda t: -3.0 + 0.001 * t, lambda t: 0.005),  # 1 mm > 0.7 mm
        (lambda t: 30.0, lambda t: -3.0, lambda t: 0.02),  # too fast
    ],
)
def test_settle_stop_each_criterion_blocks(angle, height, speed):
    rows = _rows(41, 0.05, angle, height, speed)
    assert checks.settle_stop(rows, D_SMALL, 0.0, 20.0)["stop"] is False


def test_settle_stop_time_cap():
    rows = _rows(201, 0.05, lambda t: 30.0 + t, lambda t: -3.0, lambda t: 0.1)
    r = checks.settle_stop(rows, D_SMALL, t_start=0.0, max_time_s=10.0)
    assert r["stop"] and r["reason"] == "time_cap"


def test_settle_stop_ignores_rows_before_the_stage():
    early = _rows(40, 0.05, lambda t: 30.0 + 50 * t, lambda t: -3.0, lambda t: 0.005)
    late = [dict(r, time=r["time"] + 2.0, angle_all_deg=31.0) for r in early]
    late.append(dict(late[-1], time=late[-1]["time"] + 0.05))
    r = checks.settle_stop(early + late, D_SMALL, t_start=2.0, max_time_s=20.0)
    assert r["stop"] and r["reason"] == "stationary"


def test_pair_types():
    assert checks.pair_type(0.03, 0.03, 0.05) == "small-small"
    assert checks.pair_type(0.07, 0.03, 0.05) == "small-large"
    assert checks.pair_type(0.07, 0.07, 0.05) == "large-large"
    assert checks.pair_type(None, 0.03, 0.05) == "small-wall"
    assert checks.pair_type(0.07, None, 0.05) == "large-wall"


def test_overlap_stats():
    samples = [("small-small", v) for v in np.linspace(0.0, 0.01, 101)]
    samples += [("large-wall", 0.02)]
    s = checks.overlap_stats(samples)
    assert s["small-small"]["n"] == 101
    assert s["small-small"]["mean"] == pytest.approx(0.005)
    assert s["small-small"]["max"] == pytest.approx(0.01)
    assert s["small-small"]["p99"] == pytest.approx(0.0099)
    assert s["all"]["max"] == 0.02 and s["all"]["n"] == 102


def test_energy_balance_closes():
    # Constant 1 kW drive for 2 s; 1500 J dissipated, mechanical energy +500 J.
    rows = [
        {"time": t, "power_kW": 1.0, "kinetic_J": 100 + 250 * t, "potential_J": 0.0,
         "elastic_J": 0.0, "dissipated_J": 750 * t}
        for t in (0.0, 0.5, 1.0, 1.5, 2.0)
    ]
    b = checks.energy_balance(rows)
    assert b["drive_work_J"] == pytest.approx(2000.0)
    assert b["dissipated_J"] == pytest.approx(1500.0)
    assert b["delta_mechanical_J"] == pytest.approx(500.0)
    assert b["residual_J"] == pytest.approx(0.0, abs=1e-9)


def test_energy_balance_without_drive():
    rows = [
        {"time": 0.0, "power_kW": 0.0, "kinetic_J": 10.0, "potential_J": 0.0,
         "elastic_J": 0.0, "dissipated_J": 0.0},
        {"time": 1.0, "power_kW": 0.0, "kinetic_J": 0.0, "potential_J": -5.0,
         "elastic_J": 0.1, "dissipated_J": 14.0},
    ]
    b = checks.energy_balance(rows)
    assert b["residual_J"] == pytest.approx(0.9)
    assert b["residual_rel"] == pytest.approx(0.9 / 14.0)


def test_new_sphere_overlaps():
    old = [(0.0, 0.0, 0.0, 0.05)]
    assert checks.new_sphere_overlaps([(0.2, 0.0, 0.0, 0.05)], old) == (0, 0.0)
    n, depth = checks.new_sphere_overlaps([(0.09, 0.0, 0.0, 0.05)], old)
    assert n == 1 and depth == pytest.approx(0.01)
    # Two new spheres overlapping each other count once.
    n, _ = checks.new_sphere_overlaps([(1.0, 0, 0, 0.05), (1.05, 0, 0, 0.05)], old)
    assert n == 1


def test_point_triangle_distance():
    a, b, c = (0, 0, 0), (1, 0, 0), (0, 1, 0)
    assert checks.point_triangle_distance((0.2, 0.2, 0.5), a, b, c) == pytest.approx(0.5)
    assert checks.point_triangle_distance((-1, 0, 0), a, b, c) == pytest.approx(1.0)
    assert checks.point_triangle_distance((1, 1, 0), a, b, c) == pytest.approx(math.sqrt(0.5))
    assert checks.point_triangle_distance((0.5, -2, 0), a, b, c) == pytest.approx(2.0)


def test_sphere_wall_overlaps():
    mill = MillGeometry(depth_m=0.6)
    tris = geom.liner_triangles(mill)
    r_top = mill.lifter_top_radius_m
    inside = [(0.0, -2.0, 0.3, 0.07)]
    assert checks.sphere_wall_overlaps(inside, tris, 0.6, r_top) == (0, 0.0)
    # Pushed 1 cm into the plate surface between two lifters (5 deg off a lifter).
    a = math.radians(-90 + 5)
    r_plate = geom.plate_radius(mill)
    into_plate = [((r_plate - 0.06) * math.cos(a), (r_plate - 0.06) * math.sin(a), 0.3, 0.07)]
    n, depth = checks.sphere_wall_overlaps(into_plate, tris, 0.6, r_top)
    assert n >= 1 and depth == pytest.approx(0.01, abs=2e-3)
    # Through the end wall.
    n, depth = checks.sphere_wall_overlaps([(0.0, -2.0, 0.05, 0.07)], tris, 0.6, r_top)
    assert n == 1 and depth == pytest.approx(0.02)


def test_escaped_spheres():
    s = [(0, 0, 0.3, 0.05), (6.0, 0, 0.3, 0.05), (0, 0, -0.1, 0.05), (0, 0, 0.7, 0.05)]
    assert checks.escaped_spheres(s, shell_radius=5.4864, depth=0.6) == 3


def test_restitution():
    assert checks.restitution(-2.0, 1.0) == pytest.approx(0.5)


def test_repose_angle_of_a_synthetic_cone():
    # Spheres on the surface of a 35 deg cone of radius 1 m, plus a base layer.
    rng = np.random.default_rng(0)
    r = 0.035
    pts = []
    for _ in range(20000):
        rho, phi = 1.0 * math.sqrt(rng.random()), 2 * math.pi * rng.random()
        h = (1.0 - rho) * math.tan(math.radians(35.0))
        pts.append((rho * math.cos(phi), rho * math.sin(phi), h + r * rng.random() - r, r))
    res = checks.repose_angle(pts, base_z=0.0)
    assert res["angle_deg"] == pytest.approx(35.0, abs=1.0)
    assert res["radius_m"] == pytest.approx(1.0, abs=0.15)
    assert res["r2"] > 0.95


def test_repose_angle_sectors_of_a_synthetic_cone():
    rng = np.random.default_rng(1)
    r = 0.035
    pts = []
    for _ in range(40000):
        rho, phi = 1.0 * math.sqrt(rng.random()), 2 * math.pi * rng.random()
        h = (1.0 - rho) * math.tan(math.radians(30.0))
        pts.append((rho * math.cos(phi), rho * math.sin(phi), h + r * rng.random() - r, r))
    res = checks.repose_angle_sectors(pts, sectors=8, base_z=0.0, bin_width=r)
    assert len(res["angles_deg"]) == 8
    assert res["mean_deg"] == pytest.approx(30.0, abs=1.0)
    assert res["sd_deg"] < 1.5


def test_boundary_radius_of_circle_and_liner():
    circle = [(2 * math.cos(a), 2 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 3601)[:-1]]
    th = np.linspace(-3, 3, 7)
    assert checks.boundary_radius(th, circle) == pytest.approx(np.full(7, 2.0), abs=1e-6)
    mill = MillGeometry()
    prof = geom.liner_profile(mill)
    # On a lifter centreline (0 deg) the boundary is the lifter top; midway
    # between lifters (5 deg) the plate surface.
    rb = checks.boundary_radius(np.array([0.0, math.radians(5.0)]), prof)
    assert rb[0] == pytest.approx(mill.lifter_top_radius_m, abs=1e-6)
    assert rb[1] == pytest.approx(geom.plate_radius(mill), abs=1e-3)


@pytest.mark.parametrize("y_top", [-3.0, -1.5, 0.0])
def test_fill_level_of_a_flat_bed(y_top):
    R = 5.3564
    beds = _flat_bed(R, y_top, r=0.07)
    res = checks.fill_level(beds, R, depth=0.6, grid=0.02)
    assert res["J"] == pytest.approx(_segment_fraction(R, y_top), abs=0.004)


def test_fill_level_phi_and_lifters():
    mill = MillGeometry()
    R = geom.plate_radius(mill)
    beds = _flat_bed(R, -2.0, r=0.07)
    prof = geom.liner_profile(mill)
    res = checks.fill_level(beds, R, depth=0.6, liner_profile=prof, grid=0.02)
    circle_area = res["J"] * math.pi * R * R
    # The free bulk area is the circle part minus the lifters under the bed:
    # a surface at y = -2 m covers the lifters between about -158 and -22 deg
    # (13-14 of 36), 0.0883 m^2 each.
    lifters = (circle_area - res["free_bulk_area_m2"]) / geom.exposed_lifter_area(mill)
    assert 12.5 < lifters < 14.5
    solids = sum(4 / 3 * math.pi * s[3] ** 3 for s in beds)
    assert res["phi"] == pytest.approx(solids / (res["free_bulk_area_m2"] * 0.6))


def test_count_updates():
    assert checks.fill_converged(0.190, 0.188)
    assert not checks.fill_converged(0.195, 0.188)
    assert checks.next_ball_count(3750, J=0.20, J_target=0.188) == 3525
    # Rock share 0.08 of the bed with 14650 rocks; target share 0.088.
    assert checks.next_rock_count(14650, J=0.268, J_balls=0.188, J_target=0.276) == 16115


def test_occupied_arc_wraps_through_zero():
    # Occupied from 210 deg through 270 and 0 to 30 deg, in 1-deg bins.
    v = np.zeros(360)
    v[210:] = 1.0
    v[:30] = 1.0
    arc = checks.occupied_arc(v, 1.0, 0.5)
    assert arc["cw_end_deg"] == pytest.approx(210.0, abs=0.6)
    assert arc["ccw_end_deg"] == pytest.approx(30.0, abs=0.6)
    assert arc["span_deg"] == pytest.approx(180.0, abs=1.2)
    assert checks.occupied_arc(np.zeros(360), 1.0, 0.5)["cw_end_deg"] is None


def test_toe_shoulder_of_a_synthetic_charge():
    # Particles near the liner between the toe (214 deg) and the shoulder (27 deg),
    # through the bottom; a sparse cataract elsewhere (~20x less dense).
    rng = np.random.default_rng(3)
    frames = []
    for _ in range(20):
        a_bulk = np.radians(rng.uniform(214.0, 214.0 + 173.0, 4000))
        a_sparse = np.radians(rng.uniform(27.0, 214.0, 100))
        a = np.concatenate([a_bulk, a_sparse])
        r = rng.uniform(4.9, 5.05, a.size)
        frames.append(np.column_stack([r * np.cos(a), r * np.sin(a)]))
    # The calibration's cut (postprocess.BULK_THRESHOLD_REL): at 50 % of a
    # smoothed step the edge stays where it is.
    res = checks.toe_shoulder(frames, 4.9, 5.05, bin_deg=1.0, threshold_rel=0.5)
    assert res["toe_deg"] == pytest.approx(214.0, abs=1.0)
    assert res["shoulder_deg"] == pytest.approx(27.0, abs=1.0)
    assert res["frames"] == 20
    # A 10 % cut of the smoothed profile lands about half the 5 deg window outside.
    low = checks.toe_shoulder(frames, 4.9, 5.05, bin_deg=1.0, threshold_rel=0.1)
    assert 211.0 < low["toe_deg"] < 214.0 and 27.0 < low["shoulder_deg"] < 30.0


def test_toe_shoulder_ignores_a_single_noisy_bin():
    # One empty degree inside the charge would end the arc without smoothing.
    rng = np.random.default_rng(4)
    frames = []
    for _ in range(10):
        a = rng.uniform(214.0, 387.0, 3000) % 360.0
        a = a[(a < 240.0) | (a >= 241.0)]  # an empty bin at 240 deg
        a = np.radians(a)
        r = rng.uniform(4.9, 5.05, a.size)
        frames.append(np.column_stack([r * np.cos(a), r * np.sin(a)]))
    res = checks.toe_shoulder(frames, 4.9, 5.05, threshold_rel=0.5)
    assert res["toe_deg"] == pytest.approx(214.0, abs=1.0)
    raw = checks.toe_shoulder(frames, 4.9, 5.05, threshold_rel=0.5, smooth_deg=0.0)
    assert raw["toe_deg"] == pytest.approx(241.0, abs=1.0)


def test_liner_force_arc():
    rows = np.zeros((5, 72))
    rows[:, 44:72] = 100.0  # 220-360 deg
    rows[:, 0:4] = 100.0  # 0-20 deg
    arc = checks.liner_force_arc(rows, 5.0)
    assert arc["toe_deg"] == pytest.approx(220.0, abs=3.0)
    assert arc["shoulder_deg"] == pytest.approx(20.0, abs=3.0)


def test_quasi_steady_time():
    t = np.arange(0, 20, 0.05)
    ke = 100 * (1 - np.exp(-t / 1.0))  # within 10 % of 100 after ~2.3 s
    tq = checks.quasi_steady_time(t, ke, window_s=1.0, rel_tol=0.1)
    assert 2.0 <= tq <= 3.0
    angle = np.where(t < 5, 10 * t, 50.0)
    assert checks.quasi_steady_time(t, angle, 1.0, abs_tol=2.0) == pytest.approx(5.0)
    assert checks.quasi_steady_time(t[:30], ke[:30], 1.0) is None


def test_plateau():
    assert checks.plateau(np.r_[np.linspace(0, 0.9, 80), np.full(80, 0.9)])["plateau"]
    assert not checks.plateau(np.linspace(0, 1, 100))["plateau"]


def test_frame_inventory():
    radii = [0.03, 0.03, 0.05]
    xyz = [[0, -0.5, 0.1], [2.0, 0, 0.1], [0, 0, 0.1]]
    inv = checks.frame_inventory(radii, xyz, shell_radius=1.03, depth=0.2, r_split=0.04)
    assert inv == {"small": 2, "large": 1, "outside": 1}


# --- Periodic slice ----------------------------------------------------------


def test_new_sphere_overlaps_across_the_periodic_boundary():
    new = [(0.0, 0.0, 0.01, 0.05)]
    old = [(0.0, 0.0, 0.58, 0.05)]  # 0.03 m away through z = 0 / 0.6
    assert checks.new_sphere_overlaps(new, old)[0] == 0
    n, pen = checks.new_sphere_overlaps(new, old, period_z=0.6)
    assert n == 1 and pen == pytest.approx(0.07)
    # Unwrapped positions several periods away are the same particle image.
    n, _ = checks.new_sphere_overlaps(new, [(0.0, 0.0, 0.58 - 1.2, 0.05)], period_z=0.6)
    assert n == 1
    assert checks.new_sphere_overlaps(new, [(0.0, 0.0, 0.3, 0.05)], period_z=0.6)[0] == 0


def test_periodic_slice_has_no_end_walls_in_the_checks():
    mill = MillGeometry(end_walls="periodic")
    tris = geom.liner_triangles(mill)
    inner = geom.lifter_top_radius(mill)
    sphere = [(0.0, -1.0, 0.01, 0.05)]  # crosses z = 0
    assert checks.sphere_wall_overlaps(sphere, tris, 0.6, inner)[0] == 1
    assert checks.sphere_wall_overlaps(sphere, tris, 0.6, inner, periodic=True)[0] == 0
    assert checks.escaped_spheres([(0.0, 0.0, -2.0, 0.05)], 6.0, 0.6) == 1
    assert checks.escaped_spheres([(0.0, 0.0, -2.0, 0.05)], 6.0, None) == 0
    inv = checks.frame_inventory([0.05], [[0.0, 0.0, 3.0]], 6.0, None, 0.04)
    assert inv["outside"] == 0
