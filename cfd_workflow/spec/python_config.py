"""Resolve a local Python study into data that can be replayed from an archive."""

import json
import sys
from collections.abc import Iterator
from importlib.util import module_from_spec, spec_from_file_location
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from pydantic import TypeAdapter

from ..model.parameters import ParameterValues
from ..model.study import ObjectStudy
from .definition import MeshPlan, ResolvedDefinition, StudyDefinition
from .object_payload import mesh_payload, study_payload
from .plan import cad_inputs
from .schema import OperatingPoint, StudyConfig, SweepValue
from .validation import validate_config, validate_mesh

RESOLVED_NAME = "resolved-study.json"
CALCULATIONS_NAME = "mesh-calculations.json"
DEFINITION_FOLDER = "study_definition"
RESOLVED: TypeAdapter[ResolvedDefinition] = TypeAdapter(ResolvedDefinition)


def resolve_python(entry: Path) -> tuple[ResolvedDefinition, dict[Path, bytes]]:
    """Evaluate the definition and its policies using a private copy of the Python files."""
    sources = {path: path.read_bytes() for path in definition_modules(entry.parent)}
    package = "_cfd_definition_" + uuid4().hex
    # Imports in the private copy use the same bytes we will hash. Starting
    # without a bytecode cache also makes same-size edits visible immediately.
    with TemporaryDirectory(prefix="cfd-definition-") as directory:
        root = Path(directory)
        for source, content in sources.items():
            target = root / source.relative_to(entry.parent)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        spec = spec_from_file_location(
            package, root / entry.name, submodule_search_locations=[str(root)]
        )
        if spec is None or spec.loader is None:
            raise ValueError(f"Could not import Python study {entry}.")
        module = module_from_spec(spec)
        sys.modules[package] = module
        try:
            spec.loader.exec_module(module)
            define = vars(module).get("define_study")
            if not callable(define):
                raise ValueError("Define define_study() in the study module.")
            definition = define()
            if isinstance(definition, ObjectStudy):
                return resolve_objects(definition, entry), sources
            if not isinstance(definition, StudyDefinition):
                raise ValueError(
                    "define_study() must return an ObjectStudy or legacy StudyDefinition."
                )
            data = validate_config(definition.config, entry)
            resolver = definition.mesh_for_geometry
            resolved: ResolvedDefinition = {
                "version": 1,
                "entry": entry.name,
                "study": data,
                "calculations": definition.calculations,
                "geometry_meshes": [
                    {"cad": values, "plan": resolver(values.copy())}
                    for values in geometry_states(data).values()
                ]
                if resolver is not None
                else [],
            }
            return RESOLVED.validate_python(resolved, strict=True), sources
        except Exception as error:
            raise ValueError(f"Could not resolve Python study {entry}\n{error}") from error
        finally:
            for name in tuple(sys.modules):
                if name == package or name.startswith(package + "."):
                    del sys.modules[name]


def definition_modules(root: Path) -> Iterator[Path]:
    """Include neighboring modules and packages from the study directory."""
    # Descend only into Python packages. A study at the project root must
    # avoid incorporating the virtualenv or completed run snapshots.
    for child in sorted(root.iterdir()):
        if child.is_file() and child.suffix == ".py":
            yield child
        elif child.is_dir() and child.name.isidentifier() and (child / "__init__.py").is_file():
            yield from definition_modules(child)


def resolve_objects(definition: ObjectStudy, entry: Path) -> ResolvedDefinition:
    """Freeze authored objects and evaluate any mesh rule before vendor launch."""
    model = definition.model
    data = validate_config(study_payload(model), entry)
    resolved: ResolvedDefinition = {
        "version": 2,
        "entry": entry.name,
        "study": data,
        "objects": model.model_dump(mode="json"),
        "calculations": mesh_payload(model.mesh)["calculations"],
        "geometry_meshes": [],
    }
    resolver = definition.mesh_for_geometry
    if resolver is not None:
        for values in geometry_states(data).values():
            recipes = resolver(ParameterValues(values.copy()))
            model.validate_mesh(recipes)
            resolved["geometry_meshes"].append({"cad": values, "plan": mesh_payload(recipes)})
    return RESOLVED.validate_python(resolved, strict=True)


def geometry_states(data: StudyConfig) -> dict[tuple[SweepValue, ...], OperatingPoint]:
    """Enumerate distinct CAD states without expanding the operating-point axes."""
    matrix = data["matrix"]
    roles = [role for role, param in data["parameters"].items() if param["source"] == "cad"]
    states: dict[tuple[SweepValue, ...], OperatingPoint] = {
        row: dict(zip(roles, row, strict=True))
        for row in product(*(matrix[role] for role in roles))
    }
    for point in data.get("smoke", []):
        values = cad_inputs(data, point)
        states.setdefault(tuple(values.values()), values)
    return states


def index_meshes(resolved: ResolvedDefinition) -> dict[tuple[SweepValue, ...], MeshPlan]:
    """Verify that every CAD state can use the saved recipe inventory."""
    data = resolved["study"]
    names = data["mesh"].keys()
    if resolved["calculations"].keys() - names:
        raise ValueError("Study calculations name a recipe absent from mesh.")
    variants = resolved["geometry_meshes"]
    if not variants:
        return {}
    expected = geometry_states(data)
    indexed = {}
    roles = set(next(iter(expected.values())))
    for record in variants:
        if record["cad"].keys() != roles:
            raise ValueError("Resolved mesh has the wrong set of CAD parameters.")
        key = tuple(cad_inputs(data, record["cad"]).values())
        if key in indexed:
            raise ValueError(f"Duplicate resolved mesh for CAD inputs {record['cad']}.")
        plan = record["plan"]
        if plan["recipes"].keys() != names or plan["calculations"].keys() - names:
            raise ValueError("Each CAD-state mesh must return the same named recipes as the study.")
        validate_mesh({**data, "mesh": plan["recipes"]})
        indexed[key] = plan
    if indexed.keys() != expected.keys():
        raise ValueError("Resolved meshes must cover every CAD state in the matrix and smoke list.")
    return indexed


def resolved_files(resolved: ResolvedDefinition) -> dict[str, bytes]:
    """Serialize both the replay input and a readable calculation-only view."""
    calculations = {
        "recipes": resolved["calculations"],
        "geometry_meshes": [
            {"cad": record["cad"], "recipes": record["plan"]["calculations"]}
            for record in resolved["geometry_meshes"]
        ],
    }
    return {
        name: (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
        for name, value in ((RESOLVED_NAME, resolved), (CALCULATIONS_NAME, calculations))
    }
