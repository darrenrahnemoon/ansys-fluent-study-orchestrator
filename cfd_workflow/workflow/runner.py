"""Decide which stages to run for one geometry group and mesh recipe."""

from __future__ import annotations

import json
import logging
from argparse import Namespace
from pathlib import Path
from typing import TYPE_CHECKING

from ..commands import WorkflowCommand
from ..files import write_json
from ..fluent.hooks import load_hooks
from ..spec import DesignPoint, Study
from ..workbench.design_points import run_design_points
from ..workbench.journal import journal
from .build_project import build
from .collect import collect_design_points
from .workspace import ProjectState, run_lock, snapshot_sources

if TYPE_CHECKING:
    from ansys.workbench.core.public_api import ClientWrapper

LOG = logging.getLogger(__name__)


def execute(
    study: Study,
    folder: Path,
    recipe: str,
    points: list[DesignPoint],
    args: Namespace,
    client: ClientWrapper | None,
) -> None:
    """Persist one project per native mesh recipe and resume completed stages."""
    # A group has one native project and one manifest, even though a study
    # can contain several independently executable geometry and mesh groups.
    with run_lock(folder):
        if args.command == WorkflowCommand.COLLECT and not (folder / "project.json").exists():
            raise RuntimeError(f"No built project exists for {recipe}. Run build or run first.")
        # Load the source snapshot even when collecting an existing project.
        # Its archived physics and reports are part of the run's input contract.
        with load_hooks(snapshot_sources(study, folder)) as hook:
            manifest = folder / "project.json"
            state: ProjectState | None
            if manifest.exists():
                state = json.loads(manifest.read_text(encoding="utf-8"))
            else:
                state = None
            if args.command in {WorkflowCommand.BUILD, WorkflowCommand.RUN}:
                needs_build = state is None
                if needs_build or args.command == WorkflowCommand.RUN:
                    assert client is not None
                    try:
                        if needs_build:
                            state = build(client, study, folder, recipe, points, hook)
                            write_json(manifest, state)
                        if args.command == WorkflowCommand.RUN:
                            if not needs_build:
                                journal(
                                    client,
                                    Path(state["project"]).parent,
                                    "open",
                                    project=state["project"],
                                )
                            run_design_points(client, study, state, points)
                    finally:
                        # Close the project's editors and release its files before
                        # postprocessing while keeping the Workbench service alive.
                        journal(client, folder, "reset")
            assert state is not None
            if args.command in {WorkflowCommand.RUN, WorkflowCommand.COLLECT}:
                collect_design_points(study, state, hook)
            LOG.info("Workbench project: %s", state["project"])
