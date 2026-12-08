"""Prepare a replayable script for the Ansys Meshing editor."""

import json
import textwrap
from pathlib import Path

from ..spec import OperatingPoint, Study

SCRIPT = Path(__file__).resolve().parents[1] / "native" / "mesh.py"


def write_mesh_script(
    study: Study, recipe: str, script: Path, receipt: Path, error: Path, *, values: OperatingPoint
) -> None:
    """Write the native controls and diagnostics into the attempted build."""
    mesh_config = {
        "recipe": study.mesh_plan(values)["recipes"][recipe],
        "selections": study.data["selections"],
        "receipt": str(receipt),
    }
    # The Meshing editor accepts script text and supplies its own API globals.
    # Write a traceback inside that process because the calling journal may
    # otherwise see only that the expected mesh receipt never arrived.
    script.write_text(
        "mesh_request = u"
        + json.dumps(json.dumps(mesh_config))
        + "\nimport traceback\ntry:\n"
        + textwrap.indent(SCRIPT.read_text(encoding="utf-8"), "    ")
        + "\nexcept Exception:\n    with open(u"
        + json.dumps(str(error))
        + ', "w") as stream:\n        stream.write(traceback.format_exc())\n    raise\n',
        encoding="utf-8",
    )
