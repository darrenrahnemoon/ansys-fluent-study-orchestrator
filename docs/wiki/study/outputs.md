# Plots, tables, reports, and metrics

[Wiki home](../README.md) · [Fluent setup](fluent.md) · [Artifact guide](../runs/artifacts.md)

Plan the outputs around the question the study should answer. Keep native histories for solver behavior, then choose fields, surfaces, and derived quantities for comparing points.

## Choose surfaces and fields

Use a registered boundary scope directly when it already has a Fluent zone. Use `ZoneSurface` to materialize a display surface from a registered zone, such as a 2D flow region. Use `NamedSurface` to reference a surface supplied by the native case or a hook, for example a plane created through PyFluent for a 3D slice. Register the surface object in `StudyModel.surfaces` and reuse it across outputs.

Use `ScalarField` for the built-in field names, including static pressure, pressure coefficient, velocity magnitude, Mach number, temperature, and wall `y⁺`. Supply `CustomField(name=...)` for other fields available in Fluent. The collector matches the native field key first, then looks for a unique display-name match. [Output objects](../../../cfd_workflow/model/results.py)

## Declare the exports

| Object | Output and options |
| --- | --- |
| `Contour` | Filled PNG contour. Choose a field, one or more surfaces, and an optional saved Fluent view. |
| `VectorPlot` | PNG vector plot. Set optional colouring, arrow spacing with `skip`, `VectorScale`, and a saved view. |
| `WallTable` | CSV of face-centred coordinates and the scalar values named by its `Column` objects. Coordinates are exported as `x_m`, `y_m`, and `z_m`. Choose column names and units that match the fields you intend to compare. |
| `ResultSettings` | Set image resolution with `image_size=(width, height)`. Set `residuals=True` to request residual history. The collector indexes the native `SolutionMonitor.gz` when present and can write `residuals.csv` if a live monitor supplies the history. |

Give each export a unique name. It is used as the output filename. Supply the export objects to `StudyModel.outputs` and the settings to `StudyModel.results`.

~~~python
from cfd_workflow.model.results import Column, Contour, ScalarField, WallTable, ZoneSurface

SECTION = ZoneSurface(id="section", name="section", scope=FLUID)
OUTPUTS = (
    Contour(name="velocity", field=ScalarField.VELOCITY_MAGNITUDE, surfaces=(SECTION,)),
    WallTable(
        name="wall-pressure",
        surfaces=(WALLS,),
        fields=(Column(name="static_pressure", field=ScalarField.STATIC_PRESSURE),),
    ),
)
~~~

This fragment assumes `FLUID` and `WALLS` are already declared. Pass `surfaces=(SECTION,)` and `outputs=OUTPUTS` to the study model. See the [channel tutorial](README.md) for a complete definition.

## Keep native reports and histories

Use `DragReport` to create a native force report over registered wall scopes. Choose the sign convention with the `direction` vector. `publish=True` requests a Workbench output parameter. Use `ReportHistory` to write a native report file for one or more of those same report objects, with a sampling interval set by `sample_every`.

Use the appropriate native Fluent reports in a setup hook for other quantities, such as pressure drop, mass-flow balance, or heat transfer. Evaluate steady results using history and output stability in addition to residual levels. [Fluent report definitions](https://ansyshelp.ansys.com/public/views/secured/corp/v261/en/flu_ug/flu_ug_sec_web_gui_solution_report_defs.html) · [Fluent monitors](https://ansyshelp.ansys.com/public/views/secured/corp/v261/en/flu_ug/flu_ug_sec_web_gui_solution_monitors.html)

## Write a custom report

The postprocess hook receives the retained solution for one design point. A hook can query the native API, write a file, register a custom field or surface for an export, or return metrics for the point record. This example shows the output contract using the channel tutorial's parameter.

~~~python
import json
from pathlib import Path


def postprocess_study(solver: Solver, context: StudyContext, folder: Path) -> dict[str, object]:
    # INLET_SPEED is the shared Parameter imported by the setup hook.
    # This value describes the plan. Query Fluent to report a measured value.
    metrics = {"planned_inlet_speed_m_per_s": context.value(INLET_SPEED)}
    (folder / "inputs-used.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics
~~~

Add these imports at the top of the hook and the function after `configure_study`. Import the shared `INLET_SPEED` and use the same postponed annotations and `TYPE_CHECKING` imports as in the [channel hook](README.md#3-bind-the-inlet-speed-in-fluent).

`collect --run-root` reruns the archived output definitions and hook in a fresh batch. Change the source study and plan again when changing the output recipe. The current CLI has a single archived definition per run. [Resume and collect](../runs/README.md#resume-or-collect-a-saved-run)
