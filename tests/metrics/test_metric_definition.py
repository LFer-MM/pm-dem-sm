"""One metric definition for the DEM post-processing and the metrics stage (C17-9)."""

from __future__ import annotations

import helpers
import numpy as np
import pandas as pd
import pytest

from pm_dem_sm.config import (
    METRIC_CELL_SIZE_M,
    METRIC_MIN_PARTICLES_PER_CELL,
    METRIC_RADIAL_BINS,
    MILL_DIAMETER_M,
    ExperimentConfig,
    MetricsOptions,
)
from pm_dem_sm.metrics import lacey_mixing_index as lacey
from pm_dem_sm.metrics import run_metrics
from pm_dem_sm.simulation import postprocess
from pm_dem_sm.simulation.scenario import SimulationScenario

# --- Helpers -----------------------------------------------------------------


def _line_frame(xs):
    """Particles on a line along x, alternating small / large radii."""
    n = len(xs)
    return pd.DataFrame({"x": xs, "y": [0.1] * n, "z": [0.1] * n, "r": [0.1, 0.2] * (n // 2)})


# --- Tests -------------------------------------------------------------------


def test_mill_cell_origin_is_the_corner_of_the_mill_square():
    assert np.allclose(lacey.mill_cell_origin(5.0), [-5.0, -5.0, 0.0])
    assert np.allclose(lacey.mill_cell_origin(5.0, center_x=1.0, center_y=2.0), [-4.0, -3.0, 0.0])


def test_fixed_origin_does_not_follow_the_frame():
    # Cells of 0.5 from x = 0: {0.1} and {0.55, 0.65, 0.9}; from the frame's
    # own minimum (0.1): {0.1, 0.55} and {0.65, 0.9}.
    df = _line_frame([0.1, 0.55, 0.65, 0.9])
    _, cells_fixed, _, _ = lacey.lacey_index_for_frame(df, 0.5, 0.2, 2, origin=(0.0, 0.0, 0.0))
    _, cells_own, _, _ = lacey.lacey_index_for_frame(df, 0.5, 0.2, 2)
    assert cells_fixed == 1
    assert cells_own == 2


def test_uncapped_lacey_keeps_values_above_one():
    # Every cell holds exactly one large in four: more even than random sampling.
    xs = np.repeat(np.arange(4) * 0.5 + 0.25, 4)
    df = pd.DataFrame({"x": xs, "y": [0.1] * 16, "z": [0.1] * 16, "r": [0.1, 0.1, 0.1, 0.2] * 4})
    capped, _, _, _ = lacey.lacey_index_for_frame(df, 0.5, 0.2, 4, origin=(0.0, 0.0, 0.0))
    raw, _, _, _ = lacey.lacey_index_for_frame(df, 0.5, 0.2, 4, origin=(0.0, 0.0, 0.0), clip=False)
    assert capped == 1.0
    assert raw > 1.0


def test_defaults_come_from_the_shared_constants():
    m = MetricsOptions()
    assert m.cell_size == METRIC_CELL_SIZE_M == 0.3
    assert m.min_particles_per_cell == METRIC_MIN_PARTICLES_PER_CELL == 15
    assert m.n_radial_bins == METRIC_RADIAL_BINS == 12
    assert m.mill_radius_m == pytest.approx(SimulationScenario().mill.diameter_m / 2.0)
    assert m.mill_radius_m == pytest.approx(MILL_DIAMETER_M / 2.0)


def test_dem_postprocess_and_metrics_stage_give_the_same_lacey(tmp_path):
    frames_dir = tmp_path / "frames"
    helpers.write_frames(frames_dir, 3)
    paths = sorted(frames_dir.glob("frame_*.parquet"))
    frames = [(k, 0.05 * k, pd.read_parquet(p)) for k, p in enumerate(paths)]
    scenario = SimulationScenario()
    config = ExperimentConfig(metrics=MetricsOptions(cell_size=2.0, min_particles_per_cell=2))

    dem = postprocess.lacey_series(frames, scenario, cell_size=2.0, min_particles=2)
    stage = run_metrics.compute_lacey_over_dir(
        frames_dir, "frame_*.parquet", lacey.GT_FRAME_RE, 0.2, config, "lacey.parquet", "GT"
    )
    assert np.allclose(dem["lacey"].to_numpy(), stage["lacey"].to_numpy())
    assert list(dem["cells"]) == list(stage["n_cells_used"])
