"""Nosecone mesh equations. The numeric defaults reproduce the reference study."""

from enum import IntEnum
from math import isfinite, sqrt

from ansys.units import Quantity

from cfd_workflow.model.mesh import Inflation, MeshCalculation, MeshRecipe, ScopedSizing

from .fluent_setup.references import AIR, AXIS, BODY_WALL, NOSE_WALL, WALLS


class Refinement(IntEnum):
    COARSE = -1
    MEDIUM = 0
    FINE = 1


def make_mesh_plan(
    diameter: Quantity[float], medium_first_height: Quantity[float]
) -> tuple[MeshRecipe, ...]:
    """Derive native controls and inspection records from the same calculations."""
    diameter_mm = float(diameter.to("mm").value)
    first_height_um = float(medium_first_height.to("um").value)
    if not isfinite(diameter_mm) or diameter_mm <= 0:
        raise ValueError("Body diameter must be a finite positive length.")
    if not isfinite(first_height_um) or first_height_um <= 0:
        raise ValueError("First-layer height must be a finite positive length.")

    # None represents the global background control. Each local sizing
    # references its actual CAD scope, including when a recipe is replayed.
    medium_fractions = (
        (None, 24 / 127),
        (NOSE_WALL, 3 / 127),
        (BODY_WALL, 6 / 127),
        (AXIS, 12 / 127),
    )
    recipes = []
    for level in Refinement:
        scale = sqrt(2) ** -level
        entries = []
        sizing = []
        background = Quantity(0, "m")
        for scope, fraction in medium_fractions:
            # Coarse background and axis settings use whole millimetres to
            # retain the precision of the original reference recipe.
            digits = 0 if level is Refinement.COARSE and (scope is None or scope is AXIS) else 2
            mm = round(float((diameter * fraction * scale).to("mm").value), digits)
            length = Quantity(round(float(Quantity(mm, "mm").to("m").value), 12), "m")
            if scope is None:
                background = length
            else:
                sizing.append(ScopedSizing(scope=scope, size=length))
            label = "background" if scope is None else scope.id
            entries.append(
                MeshCalculation(
                    quantity=f"{label} spacing",
                    equation="round(D * medium_spacing_per_diameter * sqrt(2)^(-level))",
                    substituted=f"round({diameter_mm:g} mm * {fraction:.8g} * {scale:.8g}, {digits})",
                    value=mm,
                    unit="mm",
                )
            )

        # Scale the first layer while adding two layers per refinement step.
        # This preserves nearly the same requested full stack thickness.
        digits = 2 if level is Refinement.COARSE else 3
        height_um = round(float((medium_first_height * scale).to("um").value), digits)
        height_m = round(float(Quantity(height_um, "um").to("m").value), 12)
        layers = 38 + 2 * level
        growth = 1.18
        thickness_um = height_um * (growth**layers - 1) / (growth - 1)
        entries.extend(
            (
                MeshCalculation(
                    quantity="first-layer height",
                    equation="round(h_medium * sqrt(2)^(-level))",
                    substituted=f"round({first_height_um:g} um * {scale:.8g}, {digits})",
                    value=height_um,
                    unit="um",
                ),
                MeshCalculation(
                    quantity="maximum inflation layers",
                    equation="N = N_medium + 2 * level",
                    substituted=f"38 + 2 * ({level})",
                    value=layers,
                    unit="layers",
                ),
                MeshCalculation(
                    quantity="requested full inflation stack",
                    equation="H = h1 * (g^N - 1) / (g - 1)",
                    substituted=f"{height_um:g} um * ({growth:g}^{layers} - 1) / ({growth:g} - 1)",
                    value=float(Quantity(thickness_um, "um").to("mm").value),
                    unit="mm",
                ),
            )
        )
        recipes.append(
            MeshRecipe(
                id=level.name.lower(),
                global_size=background,
                sizing=tuple(sizing),
                inflation=Inflation(
                    domain=AIR,
                    walls=WALLS,
                    first_height=Quantity(height_m, "m"),
                    layers=layers,
                    growth=growth,
                ),
                calculations=tuple(entries),
            )
        )
    return tuple(recipes)
