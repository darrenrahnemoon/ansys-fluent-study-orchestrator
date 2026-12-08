"""Decide which stages to run for one case and protect the selected attempt."""

from __future__ import annotations

import logging
from argparse import Namespace
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from pydantic import TypeAdapter

from ..commands import WorkflowCommand
from ..files import write_json
from ..fluent.hooks import load_hooks
from ..spec import Study
from ..workbench.design_points import run_design_points
from ..workbench.journal import journal
from .build_project import build
from .collect import collect_design_points
from .layout import CaseLayout, RunLayout
from .run_plan import CasePlan
from .workspace import CaseState, run_lock

if TYPE_CHECKING:
    from ansys.workbench.core.public_api import ClientWrapper

LOG = logging.getLogger(__name__)
CASE_STATE: TypeAdapter[CaseState] = TypeAdapter(CaseState)


def read_case(case: CaseLayout, plan: CasePlan) -> CaseState:
    if case.manifest.exists():
        state = CASE_STATE.validate_json(case.manifest.read_bytes(), strict=True)
        if state["id"] != plan["id"] or state["metadata"] != plan["metadata"]:
            raise ValueError(f"The saved case does not match the run plan: {case.manifest}")
        if (state["active_attempt"] is None) != ("project" not in state):
            raise ValueError(f"The selected attempt is incomplete: {case.manifest}")
        return state
    return {"id": plan["id"], "metadata": plan["metadata"], "active_attempt": None}


def execute(
    study: Study,
    layout: RunLayout,
    plan: CasePlan,
    hook_entry: Path | None,
    args: Namespace,
    client: ClientWrapper | None,
) -> None:
    """Publish a native attempt only after it is ready for updates or collection."""
    case = layout.case(plan["id"])
    with run_lock(case.root):
        state = read_case(case, plan)
        active = state["active_attempt"]
        if args.command == WorkflowCommand.COLLECT and active is None:
            raise RuntimeError(f"No built project exists for {plan['id']}. Run build or run first.")
        with load_hooks(hook_entry) as hook:
            if args.command in {WorkflowCommand.BUILD, WorkflowCommand.RUN}:
                needs_build = active is None
                if needs_build or args.command == WorkflowCommand.RUN:
                    assert client is not None
                    active = active or uuid4().hex[:8]
                    attempt = case.attempt(active)
                    try:
                        if needs_build:
                            attempt.root.mkdir(parents=True)
                            write_json(case.manifest, state)
                            receipt = attempt.root / "attempt.json"
                            write_json(receipt, {"status": "building"})
                            try:
                                recipe = plan["metadata"]["refinement"]
                                if not isinstance(recipe, str):
                                    raise ValueError(
                                        "The Workbench case needs a mesh refinement ID."
                                    )
                                project = build(
                                    client,
                                    study,
                                    layout.inputs,
                                    attempt,
                                    recipe,
                                    plan["points"],
                                    hook,
                                )
                            except Exception as error:
                                write_json(receipt, {"status": "failed", "error": str(error)})
                                raise
                            write_json(receipt, {"status": "built"})
                            state["active_attempt"] = active
                            state["project"] = project
                            write_json(case.manifest, state)
                        if args.command == WorkflowCommand.RUN and "project" in state:
                            if not needs_build:
                                journal(
                                    client,
                                    attempt.stage("workbench"),
                                    "open",
                                    project=str(attempt.asset(state["project"]["project"])),
                                )
                            run_design_points(
                                client, study, attempt, state["project"], plan["points"]
                            )
                    finally:
                        # Release the native project before reading retained data.
                        journal(client, attempt.stage("workbench"), "reset")
            assert active is not None and "project" in state
            attempt = case.attempt(active)
            project = state["project"]
            if args.command in {WorkflowCommand.RUN, WorkflowCommand.COLLECT}:
                collect_design_points(study, case, attempt, project, hook)
            LOG.info("Workbench project: %s", attempt.asset(project["project"]))
