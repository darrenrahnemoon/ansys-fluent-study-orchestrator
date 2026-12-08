"""Validate relationships between typed sections before a vendor process starts."""

import math

from pydantic import TypeAdapter, ValidationError

from .schema import ParameterConfig, StudyConfig, SweepValue

STUDY_CONFIG: TypeAdapter[StudyConfig] = TypeAdapter(StudyConfig)


def validate_config(raw: object, label: object) -> StudyConfig:
    """Validate the resolved contract, regardless of how the study was authored."""
    try:
        data = STUDY_CONFIG.validate_python(raw, strict=True)
    except ValidationError as error:
        raise ValueError(f"Invalid study configuration in {label}\n{error}") from error
    validate_parameters(data)
    validate_mesh(data)
    validate_outputs(data)
    return data


def validate_parameters(data: StudyConfig) -> None:
    """Match the input matrix and the smoke points to the published parameters."""
    project = data["project"]
    parameters = data["parameters"]
    matrix = data["matrix"]
    if parameters.keys() != matrix.keys():
        raise ValueError("matrix must contain exactly the study's declared parameters.")
    for role, parameter in parameters.items():
        if parameter.get("min", -math.inf) > parameter.get("max", math.inf):
            raise ValueError(f"parameters.{role}.min must be at most parameters.{role}.max.")
        # The direct Equation Manager driver sends a plain numeric global.
        # Physical units belong in the SolidWorks equations that use it.
        if (
            project.get("cad_driver") == "solidworks"
            and parameter["source"] == "cad"
            and "unit" in parameter
        ):
            raise ValueError(
                f"parameters.{role}.unit must be omitted for direct SolidWorks inputs."
            )
        values = matrix[role]
        for index, value in enumerate(values):
            validate_range(value, parameter, f"matrix.{role}.{index}")
        if len(set(values)) != len(values):
            raise ValueError(f"matrix.{role} contains duplicate values.")

    # Exact key coverage catches an underspecified smoke point before it can
    # borrow a value from an earlier CAD or Workbench design point.
    seen = set()
    for index, point in enumerate(data.get("smoke", [])):
        if point.keys() != parameters.keys():
            raise ValueError(f"smoke.{index} must specify every parameter exactly once.")
        for role, value in point.items():
            validate_range(value, parameters[role], f"smoke.{index}.{role}")
        token = tuple(sorted(point.items()))
        if token in seen:
            raise ValueError(f"smoke.{index} duplicates an earlier point.")
        seen.add(token)


def validate_mesh(data: StudyConfig) -> None:
    """Check dimension-dependent entity kinds and named-selection references."""
    is_3d = data["project"]["dimension"] == "3d"
    expected_domain = "body" if is_3d else "face"
    expected_wall = "face" if is_3d else "edge"
    selections = data["selections"]
    for role, selection in selections.items():
        kind = selection.get("fluent_type")
        if kind:
            expected = expected_domain if kind in {"fluid", "solid"} else expected_wall
            if selection["kind"] != expected:
                raise ValueError(
                    f"selections.{role}.kind must be {expected} for Fluent zone type {kind}."
                )

    for name, mesh in data["mesh"].items():
        for role in mesh.get("sizing_m", {}):
            if role not in selections:
                raise ValueError(f"Unknown sizing selection {role!r} at mesh.{name}.sizing_m.")
        if "inflation" not in mesh:
            continue
        # Inflation needs a fluid region and the walls that bound it. Check the
        # dimension and the role lookup here so a typo points back to YAML.
        layer = mesh["inflation"]
        domain = layer["domain"]
        if domain not in selections or selections[domain]["kind"] != expected_domain:
            raise ValueError(
                f"mesh.{name}.inflation.domain must name a {expected_domain} selection."
            )
        for index, wall in enumerate(layer["walls"]):
            if wall not in selections or selections[wall]["kind"] != expected_wall:
                raise ValueError(
                    f"mesh.{name}.inflation.walls.{index} must name a {expected_wall} selection."
                )


def validate_outputs(data: StudyConfig) -> None:
    """Check recipe identity and study aliases before Fluent resolves live surfaces."""
    selections = data["selections"]
    outputs = set()
    for index, output in enumerate(data.get("outputs", [])):
        name = output["name"]
        # Export names become filenames and Fluent object names within each
        # point folder. Duplicate names would overwrite an earlier artifact.
        if name in outputs:
            raise ValueError(f"outputs.{index}.name duplicates {name!r}.")
        outputs.add(name)
        for surface_index, surface in enumerate(output["surfaces"]):
            if surface.startswith("@") and surface[1:] not in selections:
                raise ValueError(
                    f"Unknown surface alias {surface} at outputs.{index}.surfaces.{surface_index}."
                )


def validate_range(value: SweepValue, parameter: ParameterConfig, field: str) -> None:
    """Apply the same parameter bounds to full-sweep and smoke values."""
    if value < parameter.get("min", -math.inf) or value > parameter.get("max", math.inf):
        raise ValueError(f"{field} value {value} is outside its configured range.")
