# Create a study

[Wiki home](../README.md) · [CAD and named selections](geometry.md) · [Run commands](../runs/README.md)

This tutorial defines a planar channel with fixed CAD, two inlet speeds, one mesh recipe, and two contours. It uses the same workflow as a study that also sweeps geometry. The dimensions and settings here are illustrative. Choose your own fluid properties, boundary values, and mesh targets for an engineering study.

## 1. Prepare the part and study folder

Create a roughly 250 mm by 10 mm rectangular **fluid surface** in the global XY plane in SolidWorks. Put the inlet on the left and outlet on the right. Create the following Ansys named selections and save the part as `geometry/channel.SLDPRT` within the study folder. See [CAD and named selections](geometry.md) for the SolidWorks and Workbench import checks.

| Selection name | Entity | Contents |
| --- | --- | --- |
| `NS_FLUID` | Face | The channel interior |
| `NS_INLET` | Edge | The left edge |
| `NS_OUTLET` | Edge | The right edge |
| `NS_WALLS` | Edge | Both long edges |

~~~text
studies/channel/
  study.py
  geometry/channel.SLDPRT
  fluent_setup/
    __init__.py
    references.py
~~~

## 2. Declare the shared objects

Put this in `fluent_setup/references.py`. Each scope and parameter has one declaration. The study and hooks import the same references instead of looking up unrelated strings.

~~~python
from ansys.units import Quantity

from cfd_workflow.model.geometry import Edge, Face, NamedSelection
from cfd_workflow.model.parameters import FluentExpression, Parameter

FLUID = Face(id="fluid", selection=NamedSelection(name="NS_FLUID"))
INLET = Edge(id="inlet", selection=NamedSelection(name="NS_INLET"))
OUTLET = Edge(id="outlet", selection=NamedSelection(name="NS_OUTLET"))
WALLS = Edge(id="walls", selection=NamedSelection(name="NS_WALLS"))

INLET_SPEED = Parameter(
    id="inlet-speed",
    default=Quantity(0.01, "m s^-1"),
    minimum=Quantity(0.001, "m s^-1"),
    binding=FluentExpression(name="inlet_speed", unit="m s^-1"),
)
~~~

## 3. Bind the inlet speed in Fluent

Put this in `fluent_setup/__init__.py`. The hook links the inlet to the published expression by name. That lets Fluent evaluate the boundary condition after Workbench updates the expression at each point. [Fluent setup and hooks](fluent.md) · [Fluent named expressions](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/flu_ug/flu_ug_expressions_create_and_use.html)

~~~python
from __future__ import annotations

from typing import TYPE_CHECKING

from .references import INLET, INLET_SPEED

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

    from cfd_workflow.fluent.hooks import StudyContext


def configure_study(solver: Solver, context: StudyContext) -> None:
    setup = solver.settings.setup
    setup.models.energy.enabled.set_state(False)
    inlet = setup.boundary_conditions.velocity_inlet[context.zone(INLET)]
    inlet.momentum.velocity_specification_method.set_state("Magnitude, Normal to Boundary")
    inlet.momentum.velocity_magnitude.option.set_state("value")
    inlet.momentum.velocity_magnitude.value.set_state(INLET_SPEED.binding.name)
~~~

## 4. Compose the study

Put this in `study.py`. The example uses Fluent's default air material and stationary wall defaults, with the energy equation disabled. Check those settings in the saved setup before using the model beyond the tutorial.

~~~python
from pathlib import Path

from ansys.units import Quantity

from cfd_workflow.model import ObjectStudy, StudyModel
from cfd_workflow.model.mesh import MeshRecipe, ScopedSizing
from cfd_workflow.model.parameters import Assignment, CasePoint, Sweep
from cfd_workflow.model.project import Dimension, Project
from cfd_workflow.model.results import Contour, ResultSettings, ScalarField, ZoneSurface
from cfd_workflow.model.solver.boundaries import BoundaryType, NativeZone, PressureOutlet
from cfd_workflow.model.solver.controls import (
    Convergence,
    SolverControls,
    SolverType,
    TimeModel,
    TurbulenceModel,
)

from .fluent_setup.references import FLUID, INLET, INLET_SPEED, OUTLET, WALLS

SPEEDS = (Quantity(0.01, "m s^-1"), Quantity(0.02, "m s^-1"))
SECTION = ZoneSurface(id="channel-section", name="channel-section", scope=FLUID)


def define_study() -> ObjectStudy:
    return ObjectStudy(
        StudyModel(
            project=Project(
                name="channel",
                release="261",
                cad=Path("geometry/channel.SLDPRT"),
                fluent_setup=Path("fluent_setup/__init__.py"),
                dimension=Dimension.PLANAR,
                processors=2,
                named_selection_prefix="NS_",
            ),
            scopes=(FLUID, INLET, OUTLET, WALLS),
            parameters=(INLET_SPEED,),
            sweeps=(Sweep(parameter=INLET_SPEED, values=SPEEDS),),
            smoke=(
                CasePoint(),
                CasePoint(overrides=(Assignment(parameter=INLET_SPEED, value=SPEEDS[1]),)),
            ),
            mesh=(
                MeshRecipe(
                    id="base",
                    global_size=Quantity(1, "mm"),
                    sizing=(ScopedSizing(scope=WALLS, size=Quantity(0.5, "mm")),),
                ),
            ),
            boundaries=(
                NativeZone(scopes=(FLUID,), zone_type=BoundaryType.FLUID),
                NativeZone(scopes=(INLET,), zone_type=BoundaryType.VELOCITY_INLET),
                PressureOutlet(scopes=(OUTLET,), gauge_pressure=Quantity(0, "Pa")),
                NativeZone(scopes=(WALLS,), zone_type=BoundaryType.WALL),
            ),
            solver=SolverControls(
                type=SolverType.PRESSURE_BASED,
                time=TimeModel.STEADY,
                turbulence=TurbulenceModel.LAMINAR,
                convergence=Convergence(max_iterations=250, residual_limit=1e-5),
            ),
            surfaces=(SECTION,),
            outputs=(
                Contour(
                    name="velocity", field=ScalarField.VELOCITY_MAGNITUDE, surfaces=(SECTION,)
                ),
                Contour(
                    name="pressure", field=ScalarField.STATIC_PRESSURE, surfaces=(SECTION,)
                ),
            ),
            results=ResultSettings(residuals=True),
        ),
    )
~~~

## 5. Validate, build, and run

Use the setup in [Getting started](../getting-started.md) before running the native stages.

~~~powershell
uv run --no-sync python -m cfd_workflow validate --study studies/channel/study.py
uv run --no-sync python -m cfd_workflow plan --study studies/channel/study.py --smoke
uv run --no-sync python -m cfd_workflow build --study studies/channel/study.py --smoke
uv run --no-sync python -m cfd_workflow run --study studies/channel/study.py --smoke
~~~

Expect the plan to show one `shared--base` case with two design points. In the saved project, inspect the four named selections, the boundary zones, and the inlet expression in the Parameter Set. After solving, compare the velocity field at both points and inspect the evaluated inlet values in Fluent. `fluent_input_values` records the published readback. The collector currently asserts agreement automatically only for dimensionless inputs, so check the inlet value and units yourself. [Parameter verification](parameters.md#check-that-each-point-used-its-assigned-inputs) · [Artifact guide](../runs/artifacts.md)

## Organize a larger study

Keep `study.py` as the entry point. Move mesh calculations into `mesh_policy.py`, physics and limits into `conditions.py`, and plots and reports into `result_plan.py` as they grow. Use relative imports for these neighboring modules and use packages with `__init__.py` for nested code. Keep code needed by the runtime hooks inside the hook package so it is copied with the archived hook. [Nosecone file map](../examples/nosecone.md#where-to-make-changes)
