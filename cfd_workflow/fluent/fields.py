"""Resolve live Fluent names and export face-centred scalar samples."""

from __future__ import annotations

import csv
import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ansys.fluent.core.fields.field_data import LiveFieldData


def wall_table(
    field_data: LiveFieldData, path: Path, fields: Mapping[str, str], surfaces: list[str]
) -> None:
    """Export face-centred boundary values with their actual Fluent coordinates."""
    import numpy as np
    from ansys.fluent.core.fields.field_data import (
        ScalarFieldDataRequest,
        SurfaceData,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

    # Request both centroids and scalar values on the same boundary faces.
    # Nodal interpolation would change the sampling grid and could pair a
    # pressure value with the wrong coordinate.
    geometry = field_data.get_field_data(
        SurfaceFieldDataRequest(surfaces=[*surfaces], data_types=[SurfaceDataType.FacesCentroid])
    )
    values = {
        column: field_data.get_field_data(
            ScalarFieldDataRequest(
                surfaces=[*surfaces],
                field_name=resolve_field(field_data, field),
                node_value=False,
                boundary_value=True,
            )
        )
        for column, field in fields.items()
    }
    # Publish the table only after checking the full column alignment.
    # Keeping partial writes separate leaves a previous valid CSV available.
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["zone", "x_m", "y_m", "z_m", *fields])
        for zone in surfaces:
            surface = geometry[zone]
            if not isinstance(surface, SurfaceData) or surface.face_centroids is None:
                raise RuntimeError(f"No wall samples were returned for {zone!r}.")
            centers = surface.face_centroids
            if not len(centers):
                raise RuntimeError(f"No wall samples were returned for {zone!r}.")
            scalar_arrays = []
            for column, field in values.items():
                samples = field[zone]
                if not isinstance(samples, np.ndarray):
                    raise RuntimeError(f"Fluent did not return the scalar {column!r} on {zone!r}.")
                scalar_arrays.append(samples)
            rows = zip(centers, *scalar_arrays, strict=True)
            for point, *samples in rows:
                xyz = [*point, *([0.0] * (3 - len(point)))]
                if not all(math.isfinite(x) for x in (*xyz, *samples)):
                    raise RuntimeError(f"Non-finite wall field data on {zone!r}.")
                writer.writerow([zone, *xyz, *samples])
    temporary.replace(path)


def resolve_name(available: Iterable[str], configured: list[str], role: str) -> str:
    available = list(available)
    normalized = {item.strip().casefold() for item in configured}
    matches = [name for name in available if name.casefold() in normalized]
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected one Fluent match for {role} {configured}. Available: {available}"
        )
    return matches[0]


def resolve_field(field_data: LiveFieldData, requested: str) -> str:
    # Prefer the native field key, then require a unique display-name match.
    fields = field_data.scalar_fields()
    if requested in fields:
        return requested
    matches = [
        key
        for key, info in fields.items()
        if info["display_name"].casefold() == requested.casefold()
    ]
    if len(matches) != 1:
        raise RuntimeError(
            f"Could not resolve Fluent scalar field {requested!r}. Available: {list(fields)}"
        )
    return matches[0]
