"""Stable paths for workflow-managed artifacts, independent of the CFD backend."""

import re
from dataclasses import dataclass
from pathlib import Path


def component(value: str) -> str:
    if not re.fullmatch(r"[a-z0-9_-]+", value):
        raise ValueError(f"Invalid directory identifier {value!r}.")
    return value


@dataclass(frozen=True)
class RunLayout:
    root: Path

    @property
    def inputs(self) -> Path:
        return self.root / "inputs"

    @property
    def manifest(self) -> Path:
        return self.root / "run.json"

    def case(self, case_id: str) -> "CaseLayout":
        return CaseLayout(self.root / "cases" / component(case_id))


@dataclass(frozen=True)
class CaseLayout:
    root: Path

    @property
    def manifest(self) -> Path:
        return self.root / "case.json"

    @property
    def results(self) -> Path:
        return self.root / "results"

    def attempt(self, attempt_id: str) -> "AttemptLayout":
        return AttemptLayout(self.root / "attempts" / component(attempt_id))


@dataclass(frozen=True)
class AttemptLayout:
    root: Path

    @property
    def native(self) -> Path:
        return self.root / "native"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    def stage(self, name: str) -> Path:
        """Only stages used by a backend need to create their directories."""
        return self.root / "stages" / component(name)

    def asset(self, relative_path: str) -> Path:
        """Resolve a driver-owned manifest path without escaping this attempt."""
        root = self.root.resolve()
        location = (root / relative_path).resolve()
        if not location.is_relative_to(root) or Path(relative_path).is_absolute():
            raise ValueError(f"Invalid attempt-relative asset path {relative_path!r}.")
        return location
