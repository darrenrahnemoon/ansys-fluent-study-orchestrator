"""Nosecone mesh equations. The numeric defaults reproduce the reference study."""

from math import isfinite, sqrt

from ansys.units import Quantity

from cfd_workflow.spec import Calculation, MeshPlan

# Reference medium spacings divided by the reference 127 mm diameter. They
# express a study choice that can be compared across grids of the same case.
MEDIUM_SPACING_PER_DIAMETER = {
    "background": 24 / 127,
    "cone": 3 / 127,
    "body": 6 / 127,
    "axis": 12 / 127,
}


def make_mesh_plan(diameter: Quantity, medium_first_height: Quantity) -> MeshPlan:
    """Derive native controls and an inspection record from the same calculations."""
    diameter_mm = float(diameter.to("mm").value)
    first_height_um = float(medium_first_height.to("um").value)
    if not isfinite(diameter_mm) or diameter_mm <= 0:
        raise ValueError("Body diameter must be a finite positive length.")
    if not isfinite(first_height_um) or first_height_um <= 0:
        raise ValueError("First-layer height must be a finite positive length.")

    plan: MeshPlan = {"recipes": {}, "calculations": {}}
    for name, level in (("coarse", -1), ("medium", 0), ("fine", 1)):
        scale = sqrt(2) ** -level
        entries: list[Calculation] = []
        spacings_m = {}
        for role, fraction in MEDIUM_SPACING_PER_DIAMETER.items():
            # Retain the reference recipe precision. Coarse background and
            # axis settings were rounded to a whole millimetre in that input.
            digits = 0 if name == "coarse" and role in {"background", "axis"} else 2
            mm = round(diameter_mm * fraction * scale, digits)
            spacings_m[role] = round(float(Quantity(mm, "mm").to("m").value), 12)
            entries.append(
                {
                    "quantity": f"{role} spacing",
                    "equation": "round(D * medium_spacing_per_diameter * sqrt(2)^(-level))",
                    "substituted": f"round({diameter_mm:g} mm * {fraction:.8g} * {scale:.8g}, {digits})",
                    "value": mm,
                    "unit": "mm",
                }
            )

        # Baseline first height describes the near-wall resolution assumption.
        # Scale it by refinement and add two layers per step toward the fine
        # grid. This keeps the total requested stack thickness nearly constant.
        digits = 2 if name == "coarse" else 3
        height_um = round(first_height_um * scale, digits)
        height_m = round(float(Quantity(height_um, "um").to("m").value), 12)
        layers = 38 + 2 * level
        growth = 1.18
        thickness_um = height_um * (growth**layers - 1) / (growth - 1)
        plan["recipes"][name] = {
            "size_m": spacings_m.pop("background"),
            "sizing_m": spacings_m,
            "inflation": {
                "domain": "air",
                "walls": ["cone", "body"],
                "height_m": height_m,
                "layers": layers,
                "growth": growth,
            },
        }
        entries.extend(
            [
                {
                    "quantity": "first-layer height",
                    "equation": "round(h_medium * sqrt(2)^(-level))",
                    "substituted": f"round({first_height_um:g} um * {scale:.8g}, {digits})",
                    "value": height_um,
                    "unit": "um",
                },
                {
                    "quantity": "maximum inflation layers",
                    "equation": "N = N_medium + 2 * level",
                    "substituted": f"38 + 2 * ({level})",
                    "value": layers,
                    "unit": "layers",
                },
                {
                    "quantity": "requested full inflation stack",
                    "equation": "H = h1 * (g^N - 1) / (g - 1)",
                    "substituted": f"{height_um:g} um * ({growth:g}^{layers} - 1) / ({growth:g} - 1)",
                    "value": float(Quantity(thickness_um, "um").to("mm").value),
                    "unit": "mm",
                },
            ]
        )
        plan["calculations"][name] = entries
    return plan
