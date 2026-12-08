"""Index native design-point results and run the configured Fluent exports."""

from __future__ import annotations

import json
import math
from typing import TYPE_CHECKING, TypedDict, cast
from uuid import uuid4

from ..files import write_json
from ..fluent.exports import collect
from ..fluent.fields import resolve_name
from ..fluent.hooks import FluentHooks
from ..fluent.retained import FluentUpdate, fluent_update_info, retained_solution
from ..fluent.session import launch_fluent
from ..spec import Study
from .layout import AttemptLayout, CaseLayout
from .workspace import ProjectState

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver


class PublishedInput(TypedDict):
    value: float


def collect_design_points(
    study: Study, case: CaseLayout, attempt: AttemptLayout, state: ProjectState, hook: FluentHooks
) -> None:
    """Reopen completed points, preserving native files and recording export failures."""
    project = attempt.asset(state["project"])
    native_files = project.with_name(project.stem + "_files")
    solve = attempt.stage("solve")
    status = json.loads((solve / "design-points.json").read_text(encoding="utf-8"))
    # Publish an index only after writing the point records. A fresh batch
    # means a failed re-export can never pick up files from a previous batch.
    batch = uuid4().hex[:8]
    exports = case.results / "collections" / batch
    exports.mkdir(parents=True)
    collected = []
    solver: Solver | None = None
    try:
        for point in status["points"]:
            folder = exports / point["id"]
            folder.mkdir()
            point_manifest = folder / "result.json"
            result = {
                **point,
                "metrics": {},
                "artifacts": {},
                "errors": {},
                "record": point_manifest.relative_to(case.root).as_posix(),
            }
            collected.append(result)
            try:
                design_directory = native_files / ("dp" + point["workbench_name"])
                fluent_directory = design_directory / state["system"] / "Fluent"
                # If one point fails, Workbench can leave the project-wide status
                # stale even for points that have a completed Fluent update.
                receipt = fluent_directory / "SolutionResult.xml"
                solver_update: FluentUpdate = (
                    fluent_update_info(receipt)
                    if receipt.is_file()
                    else {"completed": point["up_to_date"]}
                )
                result["solver_update"] = solver_update
                result["solution_completed"] = solver_update["completed"]
                if not point["retained"] or not result["solution_completed"]:
                    raise RuntimeError(
                        "Workbench has no completed retained Fluent solution for this design point."
                    )
                native = retained_solution(fluent_directory, solver_update.get("iteration"))
                result["artifacts"] = {
                    kind: file.relative_to(case.root).as_posix() for kind, file in native.items()
                }
                # Preserve all native histories in place and index them. A CSV
                # or PNG is a derivative of the original Workbench result.
                progress = (
                    native_files
                    / "progress_files"
                    / design_directory.name
                    / state["system"]
                    / "Fluent"
                )
                histories = list(fluent_directory.iterdir())
                if progress.is_dir():
                    histories.extend(progress.iterdir())
                logs = [
                    file
                    for file in sorted(histories)
                    if file.is_file()
                    and file.stat().st_size
                    and (
                        file.suffix.casefold() in {".trn", ".out", ".log", ".xy", ".res"}
                        or file.name.casefold() == "solutionmonitor.gz"
                    )
                ]
                result["native_history_files"] = [
                    file.relative_to(case.root).as_posix() for file in logs
                ]
                result["native_mesh_files"] = [
                    file.relative_to(case.root).as_posix()
                    for file in sorted((design_directory / state["system"]).rglob("*"))
                    if file.is_file()
                    and file.name.casefold().endswith((".msh.h5", ".mshdb", ".msh"))
                ]
                # Reuse one solver process for retained points. The next
                # case/data read replaces the working state used for exports.
                if solver is None:
                    log_folder = attempt.logs / "collect" / batch
                    log_folder.mkdir(parents=True)
                    solver = launch_fluent(study, log_folder)
                solver.settings.file.read_case(file_name=str(native["case"]))
                solver.settings.file.read_data(file_name=str(native["data"]))
                # Check the actual case inputs before using the requested values
                # to normalize engineering outputs such as pressure coefficient.
                fluent_parameters = {
                    role: parameter
                    for role, parameter in study.data["parameters"].items()
                    if parameter["source"] == "fluent"
                }
                # The generated state type is recursive. Each published
                # expression supplies the evaluated scalar under its value key.
                published = (
                    cast(
                        "dict[str, PublishedInput]",
                        solver.settings.parameters.input_parameters.expression.get_state(),
                    )
                    if fluent_parameters
                    else {}
                )
                result["fluent_input_values"] = {}
                for role, parameter in fluent_parameters.items():
                    name = resolve_name(published, [parameter["name"]], role)
                    value = published[name]["value"]
                    result["fluent_input_values"][role] = value
                    if not parameter.get("unit") and not math.isclose(
                        value, point["values"][role], rel_tol=1e-9, abs_tol=1e-12
                    ):
                        raise RuntimeError(
                            f"Retained Fluent input {name!r} is {value}, expected {point['values'][role]}."
                        )
                residual = next(
                    (file for file in logs if file.name.casefold() == "solutionmonitor.gz"), None
                )
                if residual:
                    result["artifacts"]["residual_history"] = residual.relative_to(
                        case.root
                    ).as_posix()
                result.update(
                    collect(solver, study, folder, hook, state["zones"], point["values"], residual)
                )
            except Exception as error:
                result["errors"]["retained-solution"] = str(error)
            result["generated_files"] = [
                file.relative_to(case.root).as_posix()
                for file in sorted(folder.rglob("*"))
                if file.is_file() and file.name != "result.json" and file.suffix != ".tmp"
            ]
            write_json(point_manifest, result)
        index = {
            "attempt": attempt.root.name,
            "collection": batch,
            "points": collected,
        }
        parameter_table = solve / "parameter-set.csv"
        if parameter_table.is_file():
            index["parameter_table"] = parameter_table.relative_to(case.root).as_posix()
        write_json(case.results / "index.json", index)
    finally:
        if solver is not None:
            solver.exit()
    incomplete = [point["id"] for point in collected if point["errors"]]
    if incomplete or (solve / "update-failure.json").exists():
        raise RuntimeError(
            f"Incomplete update or collection for {project}. See {case.results / 'index.json'} "
            f"and {solve / 'update-failure.json'} when present. Points with errors: {', '.join(incomplete)}"
        )
