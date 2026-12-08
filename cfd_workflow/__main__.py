"""Command line for source-driven Workbench studies."""

import argparse
import json
import logging
import sys
from pathlib import Path

from .commands import WorkflowCommand
from .spec import load_study
from .spec.plan import cad_inputs
from .workflow.driver import drive_run
from .workflow.layout import RunLayout
from .workflow.run_plan import plan_cases, read_run

DEFAULT_STUDY = Path("studies/nosecone/study.py")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", type=WorkflowCommand, choices=list(WorkflowCommand))
    parser.add_argument("--study", type=Path, help=f"Study definition (default: {DEFAULT_STUDY}).")
    parser.add_argument("--output", type=Path, default=Path("runs"))
    parser.add_argument(
        "--run-root",
        type=Path,
        help="Resume or collect an existing run with the same study inputs.",
    )
    parser.add_argument(
        "--smoke", action="store_true", help="Use the study's small verification matrix."
    )
    parser.add_argument(
        "--refinement", action="append", help="Select one or more native mesh recipes."
    )
    parser.add_argument(
        "--show-calculations", action="store_true", help="Include per-geometry mesh math in plan."
    )
    parser.add_argument(
        "--workbench-port", type=int, help="Connect to a dedicated local Workbench server."
    )
    parser.add_argument("--workbench-security", choices=["mtls", "wnua"], default="mtls")
    parser.add_argument(
        "--show-gui", action="store_true", help="Show the newly launched Workbench window."
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        if args.run_root and args.command not in {WorkflowCommand.RUN, WorkflowCommand.COLLECT}:
            raise ValueError("--run-root is available for run and collect.")
        if args.show_calculations and args.command != WorkflowCommand.PLAN:
            raise ValueError("--show-calculations is available for plan.")
        run_root = args.run_root.resolve(strict=True) if args.run_root else None
        study_path = args.study
        saved = read_run(RunLayout(run_root)) if run_root is not None else None
        if saved is not None and args.smoke and not saved["smoke"]:
            raise ValueError("The saved run uses the full matrix.")
        smoke = saved["smoke"] if saved is not None else args.smoke
        if study_path is None and run_root is not None and saved is not None:
            study_path = RunLayout(run_root).inputs / saved["input_file"]
        study = load_study(study_path or DEFAULT_STUDY)
        points = study.points(smoke)
        geometry_groups = study.geometry_groups(points)
        configured = study.data["mesh"]
        recipes = list(
            dict.fromkeys(
                args.refinement
                or (
                    [str(case["metadata"]["refinement"]) for case in saved["cases"]]
                    if saved is not None
                    else list(configured)[:1]
                    if smoke
                    else configured
                )
            )
        )
        if missing := set(recipes) - configured.keys():
            raise ValueError(
                f"Unknown refinement(s) {', '.join(sorted(missing))}. Available: {', '.join(configured)}."
            )
        project = study.data["project"]
        root = run_root or (
            args.output.resolve()
            / project["name"]
            / (study.fingerprint[:12] + ("-smoke" if smoke else "-matrix"))
        )
        cases = plan_cases(study, geometry_groups, recipes)
        if args.command == WorkflowCommand.VALIDATE:
            print(
                f"Validated {project['name']}: {study.dimension}D, {len(points)} points per recipe, {len(recipes)} mesh recipes."
            )
            return 0
        if args.command == WorkflowCommand.PLAN:
            calculations = {}
            if args.show_calculations:
                # Associative CAD points can share a project. Report each
                # distinct CAD state even when its settings are shared.
                states = {}
                for point in points:
                    cad = cad_inputs(study.data, point["values"])
                    states.setdefault(tuple(cad.values()), (cad, point["values"]))
                rows = []
                for cad, values in states.values():
                    plan = study.mesh_plan(values)
                    rows.append(
                        {
                            "cad": cad,
                            "recipes": {
                                recipe: {
                                    "settings": plan["recipes"][recipe],
                                    "calculations": plan["calculations"].get(recipe, []),
                                }
                                for recipe in recipes
                            },
                        }
                    )
                calculations["mesh_calculations"] = rows
            print(
                json.dumps(
                    {
                        "root": str(root),
                        "cad": str(study.cad),
                        "workbench_release": project["release"],
                        "mesh_recipes": recipes,
                        "geometry_groups": {
                            name: [point["id"] for point in group]
                            for name, group in geometry_groups.items()
                        },
                        "points": points,
                        "cases": [
                            {
                                "id": case["id"],
                                "metadata": case["metadata"],
                                "points": [point["id"] for point in case["points"]],
                            }
                            for case in cases
                        ],
                        **calculations,
                    },
                    indent=2,
                )
            )
            return 0
        if sys.platform != "win32":
            raise RuntimeError("The associative SolidWorks Workbench workflow runs on Windows.")
        return drive_run(study, RunLayout(root), smoke, cases, args)
    except (OSError, ValueError, KeyError, RuntimeError, TypeError) as error:
        logging.error("%s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
