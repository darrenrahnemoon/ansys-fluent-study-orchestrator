"""Top-level workflow commands shared by the CLI and stage runner."""

from enum import StrEnum


class WorkflowCommand(StrEnum):
    VALIDATE = "validate"
    PLAN = "plan"
    BUILD = "build"
    RUN = "run"
    COLLECT = "collect"
