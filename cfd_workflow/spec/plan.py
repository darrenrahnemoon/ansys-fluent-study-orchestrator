"""Expand a validated matrix into the geometry groups the driver can execute."""

import itertools
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from ..model.project import CadDriver
from ..model.study import StudyModel
from .definition import Calculation, MeshPlan
from .schema import DesignPoint, OperatingPoint, StudyConfig, SweepValue


@dataclass(frozen=True)
class Study:
    """A study plus the exact source files identified during planning."""

    path: Path
    data: StudyConfig
    cad: Path
    hook: Path | None
    fingerprint: str
    sources: dict[str, Path]
    source_hashes: dict[str, str]
    hook_snapshot: str | None
    generated_sources: dict[str, bytes] = field(default_factory=dict)
    calculations: dict[str, list[Calculation]] = field(default_factory=dict)
    geometry_meshes: dict[tuple[SweepValue, ...], MeshPlan] = field(default_factory=dict)
    model: StudyModel | None = None

    @property
    def dimension(self) -> Literal[2, 3]:
        if self.model is not None:
            return self.model.project.dimension.spatial
        return 3 if self.data["project"]["dimension"] == "3d" else 2

    @property
    def cad_driver(self) -> CadDriver:
        if self.model is not None:
            return self.model.project.cad_driver
        return CadDriver(self.data["project"].get("cad_driver", CadDriver.WORKBENCH))

    def points(self, smoke: bool) -> list[DesignPoint]:
        """Assign stable point IDs in the order sent to Workbench."""
        if smoke:
            values = self.data.get("smoke", [])
            if not values:
                raise ValueError("This study has no points in the smoke list.")
        else:
            matrix = self.data["matrix"]
            # Geometry inputs change slowest so consecutive points can reuse the mesh.
            keys = sorted(matrix, key=lambda key: self.data["parameters"][key]["source"] != "cad")
            values = [
                dict(zip(keys, row, strict=True))
                for row in itertools.product(*(matrix[key] for key in keys))
            ]
        return [
            {"id": f"point-{index:04d}", "values": value} for index, value in enumerate(values, 1)
        ]

    def mesh_plan(self, values: OperatingPoint) -> MeshPlan:
        """Use the controls resolved for this CAD state, or the shared controls."""
        if self.geometry_meshes:
            return self.geometry_meshes[tuple(cad_inputs(self.data, values).values())]
        return {"recipes": self.data["mesh"], "calculations": self.calculations}

    def geometry_groups(self, points: list[DesignPoint]) -> dict[str, list[DesignPoint]]:
        """Group by the CAD state that must be applied before opening Workbench.

        The associative connector can keep one project when it publishes CAD
        inputs itself and the mesh settings are shared. Split into projects by
        CAD state when controls differ, since a linked project keeps the same
        native mesh controls through all of its design-point updates.
        """
        if not points or not cad_inputs(self.data, points[0]["values"]):
            return {"": points}
        if self.cad_driver is CadDriver.WORKBENCH:
            baseline = self.mesh_plan(points[0]["values"])["recipes"]
            if all(self.mesh_plan(point["values"])["recipes"] == baseline for point in points):
                return {"": points}
        groups: dict[tuple[SweepValue, ...], list[DesignPoint]] = {}
        for point in points:
            key = tuple(cad_inputs(self.data, point["values"]).values())
            groups.setdefault(key, []).append(point)
        return {f"cad-{index:03d}": group for index, group in enumerate(groups.values(), 1)}


def cad_inputs(data: StudyConfig, values: OperatingPoint) -> OperatingPoint:
    """Pick the geometry inputs in parameter declaration order."""
    return {
        role: values[role] for role, param in data["parameters"].items() if param["source"] == "cad"
    }
