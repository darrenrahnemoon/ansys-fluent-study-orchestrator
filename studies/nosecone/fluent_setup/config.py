"""Validate the study-specific physics values consumed by the nosecone hooks."""

from typing import Annotated, TypedDict

from pydantic import Field, PositiveInt, TypeAdapter, ValidationError, with_config

from cfd_workflow.spec import StudyConfig

type PositiveFinite = Annotated[float, Field(gt=0, allow_inf_nan=False)]
type NonnegativeFinite = Annotated[float, Field(ge=0, allow_inf_nan=False)]


@with_config(extra="forbid")
class NoseconePhysics(TypedDict):
    pressure_pa: PositiveFinite
    temperature_k: PositiveFinite
    diameter_m: PositiveFinite
    turbulence_intensity_percent: NonnegativeFinite
    turbulent_viscosity_ratio: PositiveFinite
    max_iterations: PositiveInt
    sample_every: PositiveInt
    residual_limit: PositiveFinite
    energy_residual_limit: PositiveFinite


PHYSICS_CONFIG: TypeAdapter[NoseconePhysics] = TypeAdapter(NoseconePhysics)


def read_physics(spec: StudyConfig) -> NoseconePhysics:
    """Check this study's physics mapping before writing settings to Fluent."""
    if "physics" not in spec:
        raise ValueError("The nosecone study requires a physics mapping.")
    # The workflow leaves physics keys open so a different study can define
    # its own schema. Both nosecone hooks use this adapter to enforce ours.
    try:
        return PHYSICS_CONFIG.validate_python(spec["physics"], strict=True)
    except ValidationError as error:
        raise ValueError(f"Invalid nosecone physics configuration\n{error}") from error
