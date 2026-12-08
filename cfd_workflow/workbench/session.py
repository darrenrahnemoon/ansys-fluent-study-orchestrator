"""Manage the local PyWorkbench service shared by the selected groups."""

from __future__ import annotations

import logging
from argparse import Namespace
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from ..spec import Study

if TYPE_CHECKING:
    from ansys.workbench.core.public_api import ClientWrapper

LOG = logging.getLogger(__name__)


@contextmanager
def workbench(study: Study, folder: Path, args: Namespace) -> Iterator[ClientWrapper]:
    # Load the Workbench client here. Collect-only runs open the retained
    # Fluent files directly and skip the project editing session.
    from ansys.workbench.core.public_api import connect_workbench, launch_workbench

    # Both processes must see the same local filesystem for associative CAD.
    # A user-supplied port must point to a dedicated, empty Workbench session.
    work = folder / "logs" / "workbench" / uuid4().hex[:8]
    # Give each invocation its own vendor working directory and log.
    work.mkdir(parents=True, exist_ok=True)
    if args.workbench_port:
        client = connect_workbench(
            port=args.workbench_port, client_workdir=str(work), security=args.workbench_security
        )
    else:
        LOG.info("Launching Workbench %s", study.data["project"]["release"])
        client = launch_workbench(
            version=study.data["project"]["release"],
            show_gui=args.show_gui,
            server_workdir=str(work),
            client_workdir=str(work),
        )
    try:
        if client.server_version != int(study.data["project"]["release"]):
            raise RuntimeError(
                f"Connected to Workbench {client.server_version}, expected {study.data['project']['release']}."
            )
        client.set_log_file(str(work / "pyworkbench.log"))
        yield client
    finally:
        try:
            client.exit()
        finally:
            client.reset_log_file()
