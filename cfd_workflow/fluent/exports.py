"""Run each requested Fluent export independently and report partial failures."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict, cast

from ..model.parameters import ParameterValues
from ..model.results import SurfaceOutput
from ..spec import OperatingPoint, Study
from ..spec.object_payload import output_payload
from .fields import resolve_name, wall_table
from .graphics import save_plot
from .hooks import FluentHooks, StudyContext, ZoneNames
from .native_reports import setup_result_surfaces

if TYPE_CHECKING:
    from ansys.fluent.core.fields.field_data import LiveFieldData
    from ansys.fluent.core.solver.session.solver import Solver


class FluentExports(TypedDict):
    metrics: dict[str, object]
    errors: dict[str, str]


def collect(
    solver: Solver,
    study: Study,
    folder: Path,
    hook: FluentHooks,
    zones: ZoneNames,
    values: OperatingPoint,
    native_residual: Path | None = None,
) -> FluentExports:
    """Save each requested artifact independently so a plot failure is recoverable."""
    field_data = cast("LiveFieldData", solver.fields.field_data)
    # The study hook runs first so generic plots can use study-defined surfaces
    # and reference values. Retain individual failures to keep good artifacts
    # available when another recipe or the engineering report fails.
    errors = {}
    summary = {}
    context = StudyContext(study.model, zones, ParameterValues(values)) if study.model else None
    try:
        if context is not None:
            setup_result_surfaces(solver, context)
        if context is not None and hook.postprocess_study is not None:
            summary = hook.postprocess_study(solver, context, folder)
        elif hook.postprocess is not None:
            summary = hook.postprocess(solver, study.data, zones, values, folder)
    except Exception as error:
        errors["engineering-reports"] = str(error)

    if study.data.get("results", {}).get("residuals", False) and native_residual is None:
        try:
            # PyFluent's stream is also usable when a study runs Fluent in this
            # session. Reopened Workbench sessions use the native retained file.
            if "residual" not in solver.monitors.get_monitor_set_names():
                raise RuntimeError(
                    "No Workbench SolutionMonitor.gz or live residual monitor was available."
                )
            iterations, series = solver.monitors.get_monitor_set_data("residual")
            if not len(iterations) or not series:
                raise RuntimeError("The live Fluent residual monitor has no history.")
            with (folder / "residuals.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(["iteration", *series])
                writer.writerows(zip(iterations, *series.values(), strict=True))
        except Exception as error:
            errors["residuals"] = str(error)

    outputs = study.model.outputs if study.model is not None else study.data.get("outputs", [])
    for output in outputs:
        name = output.name if isinstance(output, SurfaceOutput) else output["name"]
        try:
            if isinstance(output, SurfaceOutput):
                assert context is not None
                surfaces = [context.surface(scope) for scope in output.surfaces]
                recipe = output_payload(output, surfaces)
            else:
                recipe = output
                surfaces = [
                    zones[value[1:]] if value.startswith("@") else value
                    for value in recipe["surfaces"]
                ]
            mapped = [
                resolve_name(field_data.surfaces(), [surface], surface) for surface in surfaces
            ]
            if recipe["kind"] == "wall_table":
                wall_table(field_data, folder / f"{name}.csv", recipe["fields"], mapped)
                continue
            save_plot(
                solver,
                field_data,
                folder,
                recipe,
                mapped,
                study.data.get("results", {}).get("image_size"),
            )
        except Exception as error:
            errors[name] = str(error)
    return {"metrics": summary, "errors": errors}
