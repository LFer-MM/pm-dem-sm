"""Geometric scaling of positions and radii into mill units (C17-3, D8).

Every axis is divided by the same length, the mill radius inside liners R,
so the transform is a change of unit (metres -> mill radii): distances and
directions keep their meaning and the training loss is a physical distance
over R^2. Only z is shifted, by half the slice depth, so the slice is
centred on 0 (the mill axis is the z axis through the origin). Radii are
divided by the large-particle radius (a species flag of 0.5 / 1 at SAG_A).
Nothing is fitted on particle data: the constants are read from the run's
own scenario, so another mill gets its own scaling, and a model trained on
one mill can refuse data of another (:meth:`MillScale.same_mill`).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from typing import Any

import numpy as np

from ..simulation.scenario import SimulationScenario
from .integrity import load_scenario


@dataclass(frozen=True)
class MillScale:
    """Scaling constants of one mill and the transforms that use them.

    Attributes:
        radius_m: Mill radius inside liners R (m).
        depth_m: Slice depth along z (m); z is centred on ``depth_m / 2``.
        r_large_m: Large-particle radius (m), the unit of the radius feature.
        mill: The scenario's mill parameters, for :meth:`same_mill`.
        material_set_id: The scenario's material-set id (recorded).
    """

    radius_m: float
    depth_m: float
    r_large_m: float
    mill: dict[str, Any]
    material_set_id: str

    @classmethod
    def from_scenario(cls, scenario: SimulationScenario) -> MillScale:
        """Read the constants from a scenario."""
        return cls(
            radius_m=scenario.mill.diameter_m / 2.0,
            depth_m=scenario.mill.depth_m,
            r_large_m=max(sp.radius_m for sp in scenario.species),
            mill=asdict(scenario.mill),
            material_set_id=scenario.material_set_id(),
        )

    @classmethod
    def from_run(cls, run_dir) -> MillScale:
        """Read the constants from a run's ``manifest.json``."""
        return cls.from_scenario(load_scenario(run_dir))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MillScale:
        """Rebuild from :meth:`to_dict` output (e.g. a processed-data manifest)."""
        return cls(**data)

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready constants."""
        return asdict(self)

    @property
    def end_walls(self) -> str:
        """The slice's axial boundary (``mill.end_walls``): end walls or periodic."""
        return self.mill.get("end_walls", "frictionless")

    def check_supported(self) -> None:
        """Raise unless the surrogate pipeline handles this mill's axial boundary.

        A periodic slice needs z handled across the cell boundary (unwrapped
        z for velocities, whole-cell shifts, no end-wall clamp): phase B of
        the periodic option (docs/scientific_rationale/10_mill_geometry.md,
        "Periodic slice"), not done yet.

        Raises:
            NotImplementedError: For a periodic slice.
        """
        if self.end_walls == "periodic":
            raise NotImplementedError(
                "periodic slice: the surrogate pipeline (processing, training, prediction) "
                "does not handle periodic z yet (phase B of the periodic option)"
            )

    def same_mill(self, other: MillScale) -> bool:
        """True if ``other`` describes the same mill and particle sizes.

        The mill includes its axial boundary (``end_walls``): a model trained
        on a slice with end walls never predicts a periodic one, nor the
        reverse.
        """
        mine = json.dumps(self.mill, sort_keys=True)
        theirs = json.dumps(other.mill, sort_keys=True)
        return mine == theirs and np.isclose(self.r_large_m, other.r_large_m)

    def positions(self, xyz) -> np.ndarray:
        """Metres -> mill radii: ``(x, y, z - depth/2) / R``; shape ``(..., 3)``."""
        return (np.asarray(xyz, float) - self._shift()) / self.radius_m

    def positions_inverse(self, scaled) -> np.ndarray:
        """Mill radii -> metres, the inverse of :meth:`positions`."""
        return np.asarray(scaled, float) * self.radius_m + self._shift()

    def radii(self, r) -> np.ndarray:
        """Radius feature: ``r / r_large``."""
        return np.asarray(r, float) / self.r_large_m

    def velocities(self, v) -> np.ndarray:
        """Velocities in mill radii per second (no shift): ``v / R``."""
        return np.asarray(v, float) / self.radius_m

    def _shift(self) -> np.ndarray:
        """Origin shift: the slice centre on the mill axis."""
        return np.array([0.0, 0.0, self.depth_m / 2.0])
