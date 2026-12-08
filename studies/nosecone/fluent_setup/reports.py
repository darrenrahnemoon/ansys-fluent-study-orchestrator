"""Publish native drag histories and extract per-point engineering results."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import TYPE_CHECKING, cast

from .config import NoseconePhysics, read_physics
from .physics import GAMMA, GAS_CONSTANT, SUTHERLAND_MU0, SUTHERLAND_S, SUTHERLAND_T0

if TYPE_CHECKING:
    from ansys.fluent.core.generated.v261.solver.settings import (
        drag_item,
        report_files_item,
        zone_surface_item,
    )
    from ansys.fluent.core.solver.flobject import Query
    from ansys.fluent.core.solver.session.solver import Solver

    from cfd_workflow.fluent import ZoneNames
    from cfd_workflow.spec import OperatingPoint, StudyConfig


def configure_drag_reports(solver: Solver, config: NoseconePhysics, walls: list[str]) -> None:
    """Publish the split and total wall loads to Workbench's Parameter Set."""
    solution = solver.settings.solution
    # The wall list is ordered as nose followed by cylinder. Project along
    # negative X, the same streamwise direction used at the open boundaries.
    report_definitions = solution.report_definitions
    for name, wall_zones in (
        ("drag-nose", walls[:1]),
        ("drag-cylinder", walls[1:]),
        ("drag-modeled-walls", walls),
    ):
        # Each create call returns the new named settings object.
        report = cast("drag_item", report_definitions.drag.create(name=name))
        report.zones.set_state(wall_zones)
        report.force_vector.set_state([-1.0, 0.0])
        report.report_output_type.set_state("Drag Force")
        report.output_parameter.set_state(True)
    monitor = cast("report_files_item", solution.monitor.report_files.create(name="drag-history"))
    # A relative file name lets Workbench save history alongside each solution.
    monitor.file_name.set_state("drag-history.out")
    monitor.report_defs.set_state(["drag-nose", "drag-cylinder", "drag-modeled-walls"])
    monitor.frequency.set_state(config["sample_every"])
    monitor.active.set_state(True)


def postprocess(
    solver: Solver, spec: StudyConfig, zones: ZoneNames, values: OperatingPoint, folder: Path
) -> dict[str, object]:
    """Set reference values for the retained point and report wall forces."""
    config = read_physics(spec)
    setup, results = solver.settings.setup, solver.settings.results
    # Static freestream temperature sets sound speed and the Sutherland
    # viscosity. Use the circular body cross-section as the force reference.
    temperature = config["temperature_k"]
    density = config["pressure_pa"] / (GAS_CONSTANT * temperature)
    speed = values["mach"] * math.sqrt(GAMMA * GAS_CONSTANT * temperature)
    diameter = config["diameter_m"]
    area = math.pi * diameter**2 / 4
    dynamic_pressure = 0.5 * density * speed**2
    viscosity = (
        SUTHERLAND_MU0
        * (temperature / SUTHERLAND_T0) ** 1.5
        * ((SUTHERLAND_T0 + SUTHERLAND_S) / (temperature + SUTHERLAND_S))
    )
    # Workbench changes Mach as an input parameter. Refresh reference velocity
    # per point before plotting Cp = (p-p_infinity)/q; the archived case stays
    # untouched. Native force reports avoid hand integration or a mesh-index map.
    reference = setup.reference_values
    reference.area.set_state(area)
    reference.length.set_state(diameter)
    reference.density.set_state(density)
    reference.velocity.set_state(speed)
    reference.pressure.set_state(0.0)
    reference.temperature.set_state(temperature)
    reference.viscosity.set_state(viscosity)

    # Expose the fluid section with the stable name used by the plot recipes.
    # The underlying zone still comes from the current regenerated geometry.
    surfaces = results.surfaces.zone_surface
    section = (
        surfaces["flow-section"]
        if "flow-section" in surfaces
        else cast("zone_surface_item", surfaces.create(name="flow-section"))
    )
    section.zone_name.set_state(zones["air"])
    # In axisymmetry, use Fluent's own pressure, viscous and total components.
    # Save the native response shape so no interpretation is hidden by the driver.
    # The other query arguments apply to different report options.
    get_forces = cast("Query", results.report.get_forces)
    forces = cast(
        "dict[str, object]",
        get_forces(
            option="forces",
            wall_zones=[zones["cone"], zones["body"]],
            direction_vector=[-1.0, 0.0, 0.0],
        ),
    )
    (folder / "forces.json").write_text(json.dumps(forces, indent=2) + "\n", encoding="utf-8")
    along = cast("dict[str, float]", forces["net-along-direction"])
    return {
        "freestream_speed_m_s": speed,
        "freestream_density_kg_m3": density,
        "dynamic_pressure_pa": dynamic_pressure,
        "reference_area_m2": area,
        "reynolds_number_based_on_diameter": density * speed * diameter / viscosity,
        "wall_pressure_drag_n": along["net-pressure-force-along-direction"],
        "wall_viscous_drag_n": along["net-viscous-force-along-direction"],
        "wall_total_drag_n": along["net-total-force-along-direction"],
        "wall_drag_coefficient": along["net-total-force-coeff-along-direction"],
    }
