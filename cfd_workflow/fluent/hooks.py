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

from ..model.geometry import CadScope
from ..model.parameters import Number, Parameter, ParameterValues
from ..model.results import NamedSurface, ZoneSurface
from ..model.study import StudyModel
from ..spec import OperatingPoint, StudyConfig

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

type ZoneNames = dict[str, str]
type ConfigureHook = Callable[[Solver, StudyConfig, ZoneNames], None]
type PostprocessHook = Callable[
    [Solver, StudyConfig, ZoneNames, OperatingPoint, Path], dict[str, object]
]
type ConfigureStudyHook = Callable[[Solver, StudyContext], None]
type PostprocessStudyHook = Callable[[Solver, StudyContext, Path], dict[str, object]]


@dataclass(frozen=True)
class StudyContext:
    """Bind declared objects to the Fluent zones and parameter values of this case."""

    model: StudyModel
    zones: ZoneNames
    values: ParameterValues

    def zone(self, scope: CadScope) -> str:
        return self.zones[scope.id]

    def surface(self, scope: CadScope | ZoneSurface | NamedSurface) -> str:
        return self.zone(scope) if isinstance(scope, CadScope) else scope.name

    def value(self, parameter: Parameter) -> Number:
        return self.values.value(parameter)


@dataclass(frozen=True)
class FluentHooks:
    """Callables supplied by a study's Python setup file."""

    configure: ConfigureHook | None = None
    postprocess: PostprocessHook | None = None
    configure_study: ConfigureStudyHook | None = None
    postprocess_study: PostprocessStudyHook | None = None


@contextmanager
def load_hooks(entry: Path | None) -> Iterator[FluentHooks]:
    """Load a standalone script or a package from the run's source snapshot.

    A private package name attaches relative imports to this copy of the hook.
    Keep that namespace alive through collection because callbacks may import
    their siblings on demand. Each geometry can then load its own snapshot
    without seeing another geometry's modules or editing the global import path.
    """
    if entry is None:
        yield FluentHooks()
        return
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
        configure_study = namespace.get("configure_study")
        if not callable(configure) and not callable(configure_study):
            raise ValueError(
                f"{entry} must define configure_study(solver, context) or configure(solver, spec, zones)."
            )
        postprocess = namespace.get("postprocess")
        postprocess_study = namespace.get("postprocess_study")
        for name in ("configure", "configure_study", "postprocess", "postprocess_study"):
            if name in namespace and not callable(namespace[name]):
                raise ValueError(f"{entry} must define {name} as a callable when present.")
        yield FluentHooks(
            cast("ConfigureHook | None", configure),
            cast("PostprocessHook | None", postprocess),
            cast("ConfigureStudyHook | None", configure_study),
            cast("PostprocessStudyHook | None", postprocess_study),
        )
    finally:
        for name in tuple(sys.modules):
            if name == package or name.startswith(package + "."):
                del sys.modules[name]
