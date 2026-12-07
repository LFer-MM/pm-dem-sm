"""Tests for the trajectory period and the RNNSR time step (C17-10)."""

from __future__ import annotations

import helpers
import pytest

from pm_dem_sm.data_processing import period

# --- Tests -------------------------------------------------------------------


def test_period_of_circular_orbits_is_recovered(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run", duration_s=8.0, period_s=2.0)
    result = period.trajectory_period(run, 0.0, 8.0, 2.5e-5)
    assert result["period_s"] == pytest.approx(2.0, rel=0.02)
    assert result["period_small_s"] == pytest.approx(2.0, rel=0.02)
    assert result["period_large_s"] == pytest.approx(2.0, rel=0.02)
    assert result["span_s"] == pytest.approx(8.0)
    assert result["frames"] == [0, 159]
    assert not result["span_too_short"]


def test_span_shorter_than_the_period_is_flagged(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run", duration_s=4.0, period_s=3.0)
    result = period.trajectory_period(run, 0.0, 1.0, 2.5e-5)
    # Only the lowest non-zero frequency (1 / span) is available.
    assert result["period_s"] == pytest.approx(1.0)
    assert result["span_too_short"]


def test_too_few_frames_raise(tmp_path):
    run = helpers.write_dataset_run(tmp_path / "run")
    with pytest.raises(ValueError, match="at least 4 frames"):
        period.trajectory_period(run, 0.0, 0.1, 2.5e-5)


def test_time_step_is_the_largest_multiple_below_four_percent():
    # SAG_A: T 4.38 s, frames every 0.050009 s -> 0.175 s limit -> 3 frames.
    step = period.rnn_time_step(4.38, 0.050009)
    assert step["stride"] == 3
    assert step["dt_s"] == pytest.approx(0.150027)
    assert step["limit_s"] == pytest.approx(0.1752)
    assert step["fraction_of_period"] == pytest.approx(0.03425, rel=1e-3)


def test_time_step_never_below_one_frame():
    assert period.rnn_time_step(0.5, 0.05)["stride"] == 1
