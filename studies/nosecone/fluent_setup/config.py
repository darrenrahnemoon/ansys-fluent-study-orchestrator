"""Validate the example-specific settings shared by its Fluent hooks."""

from typing import Annotated

from pydantic import Field, PositiveInt

from cfd_workflow.model.types import DefinitionModel

type PositiveFinite = Annotated[float, Field(gt=0, allow_inf_nan=False)]
type NonnegativeFinite = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class NoseconePhysics(DefinitionModel):
    pressure_pa: PositiveFinite
    temperature_k: PositiveFinite
    diameter_m: PositiveFinite
    turbulence_intensity_percent: NonnegativeFinite
    turbulent_viscosity_ratio: PositiveFinite
    max_iterations: PositiveInt
    sample_every: PositiveInt
    residual_limit: PositiveFinite
    energy_residual_limit: PositiveFinite


def read_physics(settings: object) -> NoseconePhysics:
    """Restore the typed example settings from the archived hook payload."""
    return NoseconePhysics.model_validate(settings, strict=True)
