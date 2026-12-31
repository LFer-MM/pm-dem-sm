"""Tests for the geometric scaling into mill units (C17-3)."""

from __future__ import annotations

import json

import helpers
import numpy as np
import pytest

from pm_dem_sm.data_processing.scaling import MillScale
from pm_dem_sm.simulation.scenario import SimulationScenario


def test_constants_come_from_the_scenario():
    scale = MillScale.from_scenario(SimulationScenario())
    assert scale.radius_m == pytest.approx(5.3564)  # SAG_A, inside liners
    assert scale.depth_m == pytest.approx(0.6)
    assert scale.r_large_m == pytest.approx(0.06985)


def test_positions_are_mill_radii_with_the_slice_centred():
    scale = MillScale.from_scenario(SimulationScenario())
    xyz = np.array([[scale.radius_m, 0.0, 0.3], [0.0, -scale.radius_m, 0.0]])
    scaled = scale.positions(xyz)
    assert np.allclose(scaled, [[1.0, 0.0, 0.0], [0.0, -1.0, -0.3 / scale.radius_m]])
    assert np.allclose(scale.positions_inverse(scaled), xyz)


def test_one_unit_for_every_axis():
    scale = MillScale.from_scenario(SimulationScenario())
    d = scale.positions([[0.01, 0.01, 0.31]]) - scale.positions([[0.0, 0.0, 0.3]])
    assert np.allclose(d, 0.01 / scale.radius_m)


def test_radii_and_velocities():
    scale = MillScale.from_scenario(SimulationScenario())
    assert np.allclose(scale.radii([0.034925, 0.06985]), [0.5, 1.0])
    assert np.allclose(scale.velocities([[scale.radius_m, 0.0, 0.0]]), [[1.0, 0.0, 0.0]])


def test_round_trip_through_a_manifest(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run")
    scale = MillScale.from_run(run)
    again = MillScale.from_dict(json.loads(json.dumps(scale.to_dict())))
    assert again == scale
    assert scale.same_mill(again)


def test_a_different_mill_is_not_the_same():
    sag_a = MillScale.from_scenario(SimulationScenario())
    data = SimulationScenario().to_dict()
    data["mill"]["depth_m"] = 1.0
    other = MillScale.from_scenario(SimulationScenario.from_dict(data))
    assert not sag_a.same_mill(other)


def test_axial_boundary_is_part_of_the_mill():
    walled = MillScale.from_scenario(SimulationScenario())
    periodic = MillScale.from_scenario(
        SimulationScenario.from_dict({"mill": {"end_walls": "periodic"}})
    )
    assert walled.end_walls == "frictionless" and periodic.end_walls == "periodic"
    assert not walled.same_mill(periodic)
    walled.check_supported()
    with pytest.raises(NotImplementedError, match="periodic"):
        periodic.check_supported()
    # Metadata written before the option existed reads as end walls.
    old = walled.to_dict()
    del old["mill"]["end_walls"]
    assert MillScale.from_dict(old).end_walls == "frictionless"
