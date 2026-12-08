"""The study callback contract and loading of its archived Python sources."""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from runpy import run_path
from typing import TYPE_CHECKING, cast
from uuid import uuid4

from ..spec import OperatingPoint, StudyConfig

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

type ZoneNames = dict[str, str]
type ConfigureHook = Callable[[Solver, StudyConfig, ZoneNames], None]
type PostprocessHook = Callable[
    [Solver, StudyConfig, ZoneNames, OperatingPoint, Path], dict[str, object]
]


@dataclass(frozen=True)
class FluentHooks:
    """Callables supplied by a study's Python setup file."""

    configure: ConfigureHook
    postprocess: PostprocessHook | None = None


@contextmanager
def load_hooks(entry: Path) -> Iterator[FluentHooks]:
    """Load a standalone script or a package from the run's source snapshot.

    A private package name attaches relative imports to this copy of the hook.
    Keep that namespace alive through collection because callbacks may import
    their siblings on demand. Each geometry can then load its own snapshot
    without seeing another geometry's modules or editing the global import path.
    """
    package = "_cfd_study_" + uuid4().hex
    try:
        if entry.name == "__init__.py":
            spec = spec_from_file_location(package, entry)
            if spec is None or spec.loader is None:
                raise ImportError(f"Could not load the study hook package {entry}.")
            module = module_from_spec(spec)
            sys.modules[package] = module
            spec.loader.exec_module(module)
            namespace = vars(module)
        else:
            namespace = run_path(str(entry))
        configure = namespace.get("configure")
        if not callable(configure):
            raise ValueError(f"{entry} must define configure(solver, spec, zones).")
        postprocess = namespace.get("postprocess")
        if "postprocess" in namespace and not callable(postprocess):
            raise ValueError(f"{entry} must define postprocess as a callable when present.")
        yield FluentHooks(
            cast("ConfigureHook", configure), cast("PostprocessHook | None", postprocess)
        )
    finally:
        for name in tuple(sys.modules):
            if name == package or name.startswith(package + "."):
                del sys.modules[name]
