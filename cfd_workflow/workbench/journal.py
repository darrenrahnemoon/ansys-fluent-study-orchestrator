"""Assemble Workbench-native script fragments and persist the exact request."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

from ..files import write_json

if TYPE_CHECKING:
    from ansys.workbench.core.public_api import ClientWrapper

NATIVE = Path(__file__).resolve().parents[1] / "native" / "workbench"
FRAGMENTS = ("project.py", "parameters.py", "entrypoint.py")


def journal(
    client: ClientWrapper,
    directory: Path,
    action: str,
    response_path: Path | None = None,
    **request: object,
) -> dict:
    """Persist the request and exact vendor journal for inspection or replay."""
    # Keeping each action together makes its replay script and exact request
    # discoverable without interleaving them with the project sidecar.
    action_folder = directory / action
    action_folder.mkdir(parents=True, exist_ok=True)
    response = response_path or action_folder / "response.json"
    request_path = action_folder / "request.json"
    source = action_folder / "replay.wbjn"
    write_json(request_path, {**request, "action": action, "response": str(response)})
    # Workbench executes the generated .wbjn independently of this installed
    # driver. Concatenating definitions and then the entry point keeps it
    # replayable and lets all fragments share Workbench's supplied globals.
    fragments = "\n\n".join((NATIVE / name).read_text(encoding="utf-8") for name in FRAGMENTS)
    code = "request_path = u" + json.dumps(str(request_path)) + "\n" + fragments
    source.write_text(code, encoding="utf-8")
    result = client.run_script_string(code, log_level="info")
    # A failed update may leave an earlier response at the same path. Inspect
    # the current invocation before treating that response as a new success.
    if result and not result["completed"]:
        write_json(action_folder / "diagnostics.json", result)
        messages = " | ".join(result["messages"][:4])
        raise RuntimeError(f"Workbench {action} failed: {result['error']} {messages}".strip())
    if not result:
        raise RuntimeError(
            f"Workbench did not complete the {action} journal. Inspect {source} and the PyWorkbench log."
        )
    return json.loads(response.read_text(encoding="utf-8"))
