"""Verify the diameter used by the study against the imported CAD boundary."""

from __future__ import annotations

import logging
from math import isclose
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from ansys.fluent.core.fields.field_data import LiveFieldData
    from ansys.fluent.core.solver.session.solver import Solver

LOG = logging.getLogger(__name__)


def check_body_diameter(solver: Solver, wall: str, diameter_m: float) -> None:
    """Check the cylindrical wall radius on the actual mesh before setting up Fluent."""
    from ansys.fluent.core.fields.field_data import (
        SurfaceData,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

    field_data = cast("LiveFieldData", solver.fields.field_data)
    surface = field_data.get_field_data(
        SurfaceFieldDataRequest(surfaces=[wall], data_types=[SurfaceDataType.Vertices])
    )[wall]
    if (
        not isinstance(surface, SurfaceData)
        or surface.vertices is None
        or not len(surface.vertices)
    ):
        raise RuntimeError(f"Fluent returned no vertices for cylinder wall {wall!r}.")
    # This axisymmetric study uses X as the axis and +Y as the radial
    # coordinate. Both extrema should equal D/2 along the cylindrical wall.
    radial = surface.vertices[:, 1]
    diameter_bounds = (2 * float(radial.min()), 2 * float(radial.max()))
    if not all(isclose(value, diameter_m, rel_tol=1e-6) for value in diameter_bounds):
        raise ValueError(
            f"Imported wall {wall!r} has diameter bounds {diameter_bounds} m, "
            f"but the study uses {diameter_m:g} m."
        )
    LOG.info("Verified cylinder wall %s against the study diameter of %g m.", wall, diameter_m)
