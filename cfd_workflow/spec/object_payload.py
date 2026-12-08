"""Convert study objects into values used by the native journals."""

from typing import cast

from ansys.units import Quantity

from ..model.mesh import MeshRecipe
from ..model.parameters import FluentExpression, Parameter, SolidWorksGlobal
from ..model.project import CadDriver
from ..model.solver.boundaries import MachBackflowTemperature, PressureFarField, PressureOutlet
from ..model.study import StudyModel
from .definition import Calculation, MeshPlan
from .schema import MeshConfig, OperatingPoint, ParameterConfig, SelectionConfig, StudyConfig


def study_payload(model: StudyModel) -> StudyConfig:
    """Resolve CAD names and parameters for the vendor processes."""
    project = model.project
    parameters = {}
    matrix = {}
    for parameter in model.parameters:
        validate_binding(parameter, project.cad_driver)
        parameters[parameter.id] = parameter_payload(parameter)
        default = parameter.native_value(parameter.default)
        bounds = parameters[parameter.id]
        if (
            "min" in bounds
            and default < bounds["min"]
            or "max" in bounds
            and default > bounds["max"]
        ):
            raise ValueError(f"Default for {parameter.id!r} is outside its bounds.")
        matrix[parameter.id] = [default]
    for axis in model.sweeps:
        matrix[axis.parameter.id] = [axis.parameter.native_value(value) for value in axis.values]
    smoke: list[OperatingPoint] = []
    for point in model.smoke:
        values = {param.id: param.native_value(param.default) for param in model.parameters}
        for override in point.overrides:
            values[override.parameter.id] = override.parameter.native_value(override.value)
        smoke.append(values)
    for boundary in model.boundaries:
        if isinstance(boundary, (PressureFarField, PressureOutlet)):
            boundary.gauge_pressure.to("Pa")
        if isinstance(boundary, PressureFarField):
            validate_mach(boundary.mach)
            boundary.static_temperature.to("K")
            if len(boundary.direction) != project.dimension.spatial:
                raise ValueError("Far-field direction must match the project dimension.")
        if isinstance(boundary, PressureOutlet):
            backflow = boundary.backflow_temperature
            if isinstance(backflow, MachBackflowTemperature):
                validate_mach(backflow.mach)
                backflow.static_temperature.to("K")
            elif backflow is not None:
                backflow.to("K")

    selections: dict[str, SelectionConfig] = {
        scope.id: {"kind": scope.kind.value, "names": list(scope.selection.names)}
        for scope in model.scopes
    }
    data: StudyConfig = {
        "project": {
            "name": project.name,
            "release": project.release,
            "cad": project.cad.as_posix(),
            "dimension": project.dimension.value,
            "processors": project.processors,
            "cad_parameter_prefix": project.cad_parameter_prefix,
            "named_selection_prefix": project.named_selection_prefix,
        },
        "parameters": parameters,
        "matrix": matrix,
        "selections": selections,
        "mesh": mesh_payload(model.mesh)["recipes"],
    }
    if smoke:
        data["smoke"] = smoke
    if project.fluent_setup is not None:
        data["project"]["fluent_setup"] = project.fluent_setup.as_posix()
    return data


def validate_binding(parameter: Parameter, driver: CadDriver) -> None:
    if isinstance(parameter.binding, SolidWorksGlobal) and driver is not CadDriver.SOLIDWORKS:
        raise ValueError(
            f"SolidWorks parameter {parameter.id!r} requires the SolidWorks CAD driver."
        )
    if (
        not isinstance(parameter.binding, (FluentExpression, SolidWorksGlobal))
        and driver is CadDriver.SOLIDWORKS
    ):
        raise ValueError(f"Workbench parameter {parameter.id!r} requires the Workbench CAD driver.")


def validate_mach(parameter: Parameter) -> None:
    if not isinstance(parameter.binding, FluentExpression) or parameter.binding.unit is not None:
        raise ValueError(
            f"Mach parameter {parameter.id!r} needs a dimensionless Fluent expression."
        )


def parameter_payload(parameter: Parameter) -> ParameterConfig:
    binding = parameter.binding
    payload: ParameterConfig = {
        "source": "fluent" if isinstance(binding, FluentExpression) else "cad",
        "name": binding.name,
    }
    if binding.aliases:
        payload["aliases"] = list(binding.aliases)
    if binding.unit and not isinstance(binding, SolidWorksGlobal):
        payload["unit"] = binding.unit
    if parameter.minimum is not None:
        payload["min"] = parameter.native_value(parameter.minimum)
    if parameter.maximum is not None:
        payload["max"] = parameter.native_value(parameter.maximum)
    return payload


def mesh_payload(recipes: tuple[MeshRecipe, ...]) -> MeshPlan:
    output: MeshPlan = {"recipes": {}, "calculations": {}}
    for recipe in recipes:
        config: MeshConfig = {"size_m": metres(recipe.global_size)}
        if recipe.sizing:
            config["sizing_m"] = {item.scope.id: metres(item.size) for item in recipe.sizing}
        layer = recipe.inflation
        if layer is not None:
            config["inflation"] = {
                "domain": layer.domain.id,
                "walls": [scope.id for scope in layer.walls],
                "height_m": metres(layer.first_height),
                "layers": layer.layers,
                "growth": layer.growth,
            }
        output["recipes"][recipe.id] = config
        output["calculations"][recipe.id] = [
            cast(Calculation, item.model_dump()) for item in recipe.calculations
        ]
    return output


def metres(value: Quantity) -> float:
    return float(value.to("m").value)
