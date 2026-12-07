"""Tests for keeping predicted particles inside the turning mill (C19-4)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from pm_dem_sm.model.boundary import MillAngleMismatch, MillBoundary
from pm_dem_sm.simulation.scenario import SimulationScenario

# --- Helpers -----------------------------------------------------------------


def _boundary(theta0=0.0):
    """SAG_A mill boundary (9.5 rpm, 0.6 m slice)."""
    return MillBoundary.from_scenario(SimulationScenario(), theta0_rad=theta0)


def _plate_ray_angle(b):
    """An angle (rad) in the mill frame that hits a plate, half-way between lifters."""
    return math.radians(5.0)  # lifters every 10 deg, centred on 0, 10, 20, ...


# --- Tests -------------------------------------------------------------------


def test_angle_turns_at_the_mill_speed():
    b = _boundary()
    assert math.degrees(b.angle(1.0)) == pytest.approx(57.0)  # 9.5 rpm
    assert math.degrees(b.angle(0.0)) == 0.0


def test_particle_beyond_the_plates_is_moved_radially_inside():
    b = _boundary()
    a = _plate_ray_angle(b)
    r = 0.05
    plate = b.limit_radius(np.array([[math.cos(a), math.sin(a)]]), 0.0)[0]
    xyz = np.array([[(plate + 0.2) * math.cos(a), (plate + 0.2) * math.sin(a), 0.3]])
    out, n_radial, n_axial = b.correct(xyz, [r], 0.0)
    assert (n_radial, n_axial) == (1, 0)
    assert np.hypot(*out[0, :2]) == pytest.approx(plate - r)
    assert math.atan2(out[0, 1], out[0, 0]) == pytest.approx(a)  # same direction
    assert out[0, 2] == 0.3


def test_touching_within_the_dem_overlap_is_left_alone():
    b = _boundary()
    a = _plate_ray_angle(b)
    r = 0.05
    plate = b.limit_radius(np.array([[math.cos(a), math.sin(a)]]), 0.0)[0]
    rho = plate - r + 0.01 * 2 * r  # 1 % of the diameter into the plate (< 2 %)
    xyz = np.array([[rho * math.cos(a), rho * math.sin(a), r - 0.001]])
    out, n_radial, n_axial = b.correct(xyz, [r], 0.0)
    assert (n_radial, n_axial) == (0, 0)
    assert np.allclose(out, xyz)


def test_lifters_turn_with_the_mill():
    b = _boundary()
    # A lifter centred at 0 deg at t = 0 sits at 57 deg after 1 s.
    lifter = b.limit_radius(np.array([[1.0, 0.0]]), 0.0)[0]
    plate = b.limit_radius(np.array([[math.cos(0.0873), math.sin(0.0873)]]), 0.0)[0]
    assert lifter < plate - 0.25  # 0.395 m from the shell = 0.265 m above the 0.13 m plates
    turned = np.array([[math.cos(math.radians(57.0)), math.sin(math.radians(57.0))]])
    assert b.limit_radius(turned, 1.0)[0] == pytest.approx(lifter)


def test_particle_beyond_an_end_wall_is_put_back():
    b = _boundary()
    out, n_radial, n_axial = b.correct(
        np.array([[0.0, -3.0, 0.7], [0.0, -3.0, -0.1]]), [0.05, 0.03], 0.0
    )
    assert (n_radial, n_axial) == (0, 2)
    assert out[:, 2].tolist() == pytest.approx([0.55, 0.03])


def test_check_record_accepts_the_right_formula_and_refuses_a_wrong_one(tmp_path):
    t = np.arange(0.0, 5.0, 0.5)
    angles = (57.0 * t) % 360.0
    pd.DataFrame({"snap": range(len(t)), "time": t, "mill_angle_deg": angles}).to_csv(
        tmp_path / "preview_index.csv", index=False
    )
    assert _boundary().check_record(tmp_path)["max_diff_deg"] < 1e-9
    with pytest.raises(MillAngleMismatch, match="differs"):
        _boundary(theta0=math.radians(1.0)).check_record(tmp_path)
