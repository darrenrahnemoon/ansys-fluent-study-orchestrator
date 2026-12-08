"""Lower study objects into the stable payload used by native journals and older archives."""

from typing import cast

from ansys.units import Quantity

from ..model.geometry import CadScope
from ..model.mesh import MeshRecipe
from ..model.parameters import FluentExpression, Parameter, SolidWorksGlobal
from ..model.project import CadDriver
from ..model.results import Contour, CustomField, FieldRef, Output, VectorPlot
from ..model.solver.boundaries import MachBackflowTemperature, PressureFarField, PressureOutlet
from ..model.study import StudyModel
from .definition import Calculation, MeshPlan
from .schema import (
    ContourOutputConfig,
    MeshConfig,
    OperatingPoint,
    OutputConfig,
    ParameterConfig,
    ResultsConfig,
    SelectionConfig,
    StudyConfig,
    VectorScaleConfig,
)


def study_payload(model: StudyModel) -> StudyConfig:
    """Convert object links to IDs only where the vendor/legacy contract needs them."""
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
    zone_types = {
        scope.id: boundary.zone_type for boundary in model.boundaries for scope in boundary.scopes
    }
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

    selections: dict[str, SelectionConfig] = {}
    for scope in model.scopes:
        selection: SelectionConfig = {
            "kind": scope.kind.value,
            "names": list(scope.selection.names),
        }
        if scope.id in zone_types:
            selection["fluent_type"] = zone_types[scope.id].value
        selections[scope.id] = selection
    results: ResultsConfig = {"residuals": model.results.residuals}
    if model.results.image_size is not None:
        results["image_size"] = list(model.results.image_size)
    data: StudyConfig = {
        "project": {
            "name": project.name,
            "release": project.release,
            "cad": project.cad.as_posix(),
            "dimension": project.dimension.value,
            "processors": project.processors,
            "cad_driver": project.cad_driver.value,
            "cad_parameter_prefix": project.cad_parameter_prefix,
            "named_selection_prefix": project.named_selection_prefix,
        },
        "parameters": parameters,
        "matrix": matrix,
        "selections": selections,
        "mesh": mesh_payload(model.mesh)["recipes"],
        "results": results,
        "outputs": [output_payload(output) for output in model.outputs],
        "physics": model.model_dump(mode="json")["hook_settings"],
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


def field_name(field: FieldRef) -> str:
    return field.name if isinstance(field, CustomField) else field.value


def output_payload(output: Output, surfaces: list[str] | None = None) -> OutputConfig:
    # Older manifests use @role to distinguish CAD zones from display names.
    # The object-based export route supplies its already bound live names.
    if surfaces is None:
        surfaces = [
            f"@{item.id}" if isinstance(item, CadScope) else item.name for item in output.surfaces
        ]
    if isinstance(output, Contour):
        contour: ContourOutputConfig = {
            "name": output.name,
            "kind": "contour",
            "surfaces": surfaces,
            "field": field_name(output.field),
        }
        if output.view is not None:
            contour["view"] = output.view
        return contour
    if isinstance(output, VectorPlot):
        result: OutputConfig = {
            "name": output.name,
            "kind": "vector",
            "surfaces": surfaces,
            "skip": output.skip,
        }
        if output.field is not None:
            result["field"] = field_name(output.field)
        if output.view is not None:
            result["view"] = output.view
        if output.scale is not None:
            scale: VectorScaleConfig = {}
            if output.scale.auto_scale is not None:
                scale["auto_scale"] = output.scale.auto_scale
            if output.scale.scale_f is not None:
                scale["scale_f"] = output.scale.scale_f
            result["scale"] = scale
        return result
    return {
        "name": output.name,
        "kind": "wall_table",
        "surfaces": surfaces,
        "fields": {column.name: field_name(column.field) for column in output.fields},
    }
