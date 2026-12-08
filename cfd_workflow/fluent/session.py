"""Launch the solver in the working directory associated with the current stage."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ..spec import Study

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver


def launch_fluent(study: Study, directory: Path) -> Solver:
    # Keep vendor imports local so validation and planning work on a machine
    # without Ansys. The hidden GUI still provides a renderer for PNG exports.
    from ansys.fluent.core import UIMode
    from ansys.fluent.core.execution.launcher.launcher import launch_fluent as launch_solver

    release = study.data["project"]["release"]
    return launch_solver(
        mode="solver",
        product_version=f"{release[:2]}.{release[2:]}",
        dimension=study.dimension,
        precision="double",
        processor_count=study.data["project"]["processors"],
        ui_mode=UIMode.HIDDEN_GUI,
        cwd=str(directory),
    )
