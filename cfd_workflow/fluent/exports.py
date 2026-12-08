"""Run each requested Fluent export independently and report partial failures."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict, cast

from ..model.parameters import ParameterValues
from ..model.results import WallTable
from ..spec import OperatingPoint, Study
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
    plots = folder / "plots"
    reports = folder / "reports"
    reports.mkdir(exist_ok=True)
    # The study hook runs first so generic plots can use study-defined surfaces
    # and reference values. Retain individual failures to keep good artifacts
    # available when another recipe or the engineering report fails.
    errors = {}
    summary = {}
    context = StudyContext(study.model, zones, ParameterValues(values))
    try:
        setup_result_surfaces(solver, context)
        if hook.postprocess_study is not None:
            summary = hook.postprocess_study(solver, context, reports)
    except Exception as error:
        errors["engineering-reports"] = str(error)

    if study.model.results.residuals and native_residual is None:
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
            with (reports / "residuals.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(["iteration", *series])
                writer.writerows(zip(iterations, *series.values(), strict=True))
        except Exception as error:
            errors["residuals"] = str(error)

    for output in study.model.outputs:
        try:
            surfaces = [context.surface(scope) for scope in output.surfaces]
            mapped = [
                resolve_name(field_data.surfaces(), [surface], surface) for surface in surfaces
            ]
            if isinstance(output, WallTable):
                wall_table(field_data, reports / f"{output.name}.csv", output.fields, mapped)
                continue
            plots.mkdir(exist_ok=True)
            save_plot(solver, field_data, plots, output, mapped, study.model.results.image_size)
        except Exception as error:
            errors[output.name] = str(error)
    return {"metrics": summary, "errors": errors}
