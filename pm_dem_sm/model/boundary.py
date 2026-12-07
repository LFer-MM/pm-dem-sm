"""Keeping predicted particles inside the mill (C19-4; topic 19, M3).

Kishida et al. (2025b, §2.4) move particles predicted outside the domain
"to the nearest position inside the simulation domain". Their drum is a
smooth cylinder; the SAG mill has lifters that turn with it, so the
boundary depends on the mill angle. The mill turns at constant speed from
t = 0 of a dataset run, counter-clockwise about +z (YADE's rotation engine,
positive angular velocity), from the orientation the liner mesh was built
in (``liner_profile(mill, phase=0)``, the run's ``mill_liner.stl``), so

    theta(t) = theta0 + omega t,  omega = 2 pi rpm / 60,  theta0 = 0,

checked against the run's recorded angles (``preview_index.csv``) by
:meth:`MillBoundary.check_record`. A particle is corrected by rotating it
into the mill frame (by -theta) and comparing its distance from the axis
with the liner radius along its ray, less its own radius: beyond it, the
particle is moved radially inward to that limit (radial projection: the
nearest point on the plates, close to it on the sloped lifter faces). Along
the axis it is put back between the end walls (``r <= z <= depth - r``).
An overlap up to the DEM's own contact limit (2 % of the diameter, V3) is
tolerated, so a particle merely touching the liner, as in every DEM frame,
is neither moved nor counted.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
import math
from pathlib import Path

import numpy as np

from ..simulation.checks import boundary_radius
from ..simulation.mill_geometry import liner_profile
from ..simulation.scenario import SimulationScenario

# --- Constants ---------------------------------------------------------------

#: Largest allowed difference between the formula and a recorded mill angle (deg).
ANGLE_TOL_DEG = 0.1
#: Overlap with the liner or an end wall tolerated before a particle counts as
#: outside, as a fraction of its diameter: the DEM's own contact overlap limit
#: (V3, P99 <= 2 % of d, docs/scientific_rationale/16_validation_checks.md).
#: Without it, particles merely touching the liner in DEM frames (~3 %, by
#: <= 1.5 mm) would count as corrections.
OVERLAP_TOL_REL = 0.02


# --- Public classes ----------------------------------------------------------


class MillAngleMismatch(RuntimeError):
    """The angle formula does not reproduce a run's recorded mill angles."""


@dataclass
class MillBoundary:
    """The liner (plates and lifters) and end walls of one mill, turning at constant speed.

    Attributes:
        profile: Liner profile at angle 0, ``(n, 2)``, in the mill frame.
        depth_m: Slice depth (m); end walls at z = 0 and z = depth.
        omega_rad_s: Angular velocity (rad/s), positive counter-clockwise.
        theta0_rad: Mill angle at t = 0 (rad).
    """

    profile: np.ndarray
    depth_m: float
    omega_rad_s: float
    theta0_rad: float = 0.0

    @classmethod
    def from_scenario(cls, scenario: SimulationScenario, theta0_rad: float = 0.0) -> MillBoundary:
        """Build from a run's scenario: liner design, depth and speed."""
        return cls(
            profile=np.asarray(liner_profile(scenario.mill, 0.0), dtype=float),
            depth_m=scenario.mill.depth_m,
            omega_rad_s=2.0 * math.pi * scenario.mill.speed_rpm / 60.0,
            theta0_rad=theta0_rad,
        )

    def angle(self, t_s) -> np.ndarray:
        """Mill angle (rad) at time ``t_s`` (s) of the run."""
        return self.theta0_rad + self.omega_rad_s * np.asarray(t_s, dtype=float)

    def check_record(self, run_dir, tol_deg: float = ANGLE_TOL_DEG) -> dict:
        """Compare the formula with the run's recorded angles; raise if they differ.

        Args:
            run_dir: DEM run directory with ``preview_index.csv``.
            tol_deg: Largest allowed difference (deg).

        Returns:
            dict: ``n`` (recorded angles compared) and ``max_diff_deg``.

        Raises:
            MillAngleMismatch: If any recorded angle differs by more than
                ``tol_deg``, or the run has no recorded angles.
        """
        with open(Path(run_dir) / "preview_index.csv", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r.get("mill_angle_deg") not in (None, "")]
        if not rows:
            raise MillAngleMismatch(f"{run_dir}: no recorded mill angles to check against")
        t = np.array([float(r["time"]) for r in rows])
        recorded = np.array([float(r["mill_angle_deg"]) for r in rows])
        formula = np.degrees(self.angle(t)) % 360.0
        diff = np.abs((formula - recorded + 180.0) % 360.0 - 180.0)
        result = {"n": int(len(rows)), "max_diff_deg": float(diff.max())}
        if result["max_diff_deg"] > tol_deg:
            raise MillAngleMismatch(
                f"{run_dir}: mill angle formula differs from the record by "
                f"{result['max_diff_deg']:.3f} deg (> {tol_deg})"
            )
        return result

    def limit_radius(self, xy, t_s) -> np.ndarray:
        """Liner radius along each particle's ray at time ``t_s`` (m)."""
        xy = np.asarray(xy, dtype=float)
        phi = np.arctan2(xy[:, 1], xy[:, 0]) - float(self.angle(t_s))
        return boundary_radius(phi, self.profile)

    def correct(self, xyz, radii, t_s) -> tuple[np.ndarray, int, int]:
        """Move particles outside the liner or the end walls back inside.

        Args:
            xyz: Positions ``(N, 3)`` (m).
            radii: Particle radii ``(N,)`` (m).
            t_s: Time of the step (s).

        Returns:
            tuple: ``(corrected positions, n_radial, n_axial)``: how many
            particles were moved inward from the liner and back within the
            end walls.
        """
        out = np.array(xyz, dtype=float, copy=True)
        r = np.asarray(radii, dtype=float)
        tol = OVERLAP_TOL_REL * 2.0 * r
        rho = np.hypot(out[:, 0], out[:, 1])
        limit = self.limit_radius(out[:, :2], t_s) - r
        radial = rho > limit + tol
        if radial.any():
            out[radial, :2] *= (limit[radial] / rho[radial])[:, None]
        lo, hi = r, self.depth_m - r
        axial = (out[:, 2] < lo - tol) | (out[:, 2] > hi + tol)
        out[axial, 2] = np.clip(out[axial, 2], lo[axial], hi[axial])
        return out, int(radial.sum()), int(axial.sum())
