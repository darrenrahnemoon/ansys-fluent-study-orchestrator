"""Run the selected cases while sharing one Workbench session per invocation."""

import logging
from argparse import Namespace
from contextlib import ExitStack

from ..commands import WorkflowCommand
from ..spec import Study
from ..workbench.session import workbench
from .layout import RunLayout
from .run_plan import CasePlan, read_run, register_run
from .runner import execute, read_case
from .workspace import run_lock

LOG = logging.getLogger(__name__)


def drive_run(
    study: Study,
    layout: RunLayout,
    smoke: bool,
    cases: list[CasePlan],
    args: Namespace,
) -> int:
    # Keep the archive and case index consistent through vendor operations.
    # Separate run roots can use their own Workbench sessions and locks.
    with run_lock(layout.root):
        if args.run_root or args.command == WorkflowCommand.COLLECT:
            saved = {case["id"]: case for case in read_run(layout)["cases"]}
            for item in cases:
                if saved.get(item["id"]) != item:
                    raise ValueError(f"Case {item['id']!r} does not match the saved run plan.")
        entry = register_run(layout, study, smoke, cases)
        failures = 0
        with ExitStack() as session:
            client = None
            for plan in cases:
                try:
                    state = read_case(layout.case(plan["id"]), plan)
                    needs_client = args.command == WorkflowCommand.RUN or (
                        args.command == WorkflowCommand.BUILD and state["active_attempt"] is None
                    )
                    if needs_client and client is None:
                        client = session.enter_context(workbench(study, layout.root, args))
                    execute(study, layout, plan, entry, args, client)
                except Exception as error:
                    failures += 1
                    LOG.error("%s: %s", plan["id"], error)
        return min(failures, 1)
