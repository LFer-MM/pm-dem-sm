"""Mean trajectory period T and the RNNSR time step (C17-10).

Kishida et al. (2025b, Powder Technol. 452, 120584, §4.1) define T as the
reciprocal of the mean, over all particles, of each particle's dominant
FFT frequency of its two coordinates perpendicular to the rotation axis,
and set the time step by Delta t_RNN <= 0.04 T (§4.2). The axis is z here,
so the components are x and y. Their 3 s of data cannot resolve T at
SAG_A (T ~4.4 s): the span must be longer than T, and the function flags a
span that is not (docs/scientific_rationale/17_data_processing.md).
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from .integrity import frame_interval, frame_times

# --- Constants ---------------------------------------------------------------

#: Kishida et al. (2025b): Delta t_RNN <= 0.04 T.
PERIOD_FRACTION = 0.04
#: Components perpendicular to the mill axis (z).
IN_PLANE = ("x", "y")


# --- Public functions --------------------------------------------------------


def trajectory_period(run_dir: Path | str, start_s: float, end_s: float, dem_dt_s: float) -> dict:
    """Measure the mean trajectory period T of a run over ``[start_s, end_s)``.

    Args:
        run_dir: DEM run directory (``frames/``, ``frames_index.csv``).
        start_s: First frame time used (s).
        end_s: End of the span (s), exclusive.
        dem_dt_s: DEM time step (s), to separate the recording jitter from
            extension joins.

    Returns:
        dict: ``period_s``, ``period_small_s`` / ``period_large_s`` (per
        species), ``span_s``, ``resolution_hz``, ``frames`` (first, last) and
        ``span_too_short`` (True if T is not shorter than the span, so the FFT
        cannot resolve it).
    """
    run_dir = Path(run_dir)
    times = frame_times(run_dir)
    interval = frame_interval(times, dem_dt_s)["interval_s"]
    frames = np.flatnonzero((times >= start_s - 1e-9) & (times < end_s - 1e-9))
    if len(frames) < 4:
        raise ValueError(f"need at least 4 frames in {start_s}-{end_s} s, found {len(frames)}")

    coords, radii = [], None
    for k in frames:
        df = pd.read_parquet(
            run_dir / "frames" / f"frame_{k:05d}.parquet", columns=["id", "r", *IN_PLANE]
        )
        df = df.sort_values("id")
        coords.append(df[list(IN_PLANE)].to_numpy(float))
        radii = df["r"].to_numpy(float)
    series = np.stack(coords)  # (frames, particles, 2)
    n = series.shape[0]
    freqs = np.fft.rfftfreq(n, interval)
    peak = []
    for axis in range(series.shape[2]):
        s = series[:, :, axis] - series[:, :, axis].mean(axis=0)
        amp = np.abs(np.fft.rfft(s, axis=0))
        amp[0] = 0.0
        peak.append(freqs[amp.argmax(axis=0)])
    peak = np.stack(peak)  # (2, particles)
    large = radii > radii.min()

    span = n * interval
    period = 1.0 / float(peak.mean())
    return {
        "period_s": period,
        "period_small_s": 1.0 / float(peak[:, ~large].mean()),
        "period_large_s": 1.0 / float(peak[:, large].mean()) if large.any() else None,
        "span_s": span,
        "resolution_hz": 1.0 / span,
        "frames": [int(frames[0]), int(frames[-1])],
        "span_too_short": bool(period >= span * (1.0 - 1e-9)),
    }


def rnn_time_step(period_s: float, interval_s: float, fraction: float = PERIOD_FRACTION) -> dict:
    """Largest multiple of the recording interval not above ``fraction * T``.

    Args:
        period_s: Mean trajectory period T (s).
        interval_s: Recording interval (s).
        fraction: Upper limit of Delta t_RNN as a fraction of T (0.04).

    Returns:
        dict: ``stride`` (frames per RNNSR step), ``dt_s`` (stride x interval),
        ``limit_s`` (fraction x T) and ``fraction_of_period`` (dt / T).
    """
    limit = fraction * period_s
    stride = max(1, math.floor(limit / interval_s + 1e-9))
    dt = stride * interval_s
    return {
        "stride": stride,
        "dt_s": dt,
        "limit_s": limit,
        "fraction_of_period": dt / period_s,
    }
