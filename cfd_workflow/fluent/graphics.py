"""Render contours and vectors using Fluent's own graphics objects."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, cast

from ..files import require_file
from ..spec import PlotOutputConfig
from .fields import resolve_field

if TYPE_CHECKING:
    from ansys.fluent.core.fields.field_data import LiveFieldData
    from ansys.fluent.core.generated.v261.solver.settings import contour_item, vector_1_item
    from ansys.fluent.core.solver.flobject import DictStateType
    from ansys.fluent.core.solver.session.solver import Solver


def save_plot(
    solver: Solver,
    field_data: LiveFieldData,
    folder: Path,
    recipe: PlotOutputConfig,
    mapped: list[str],
    size: list[int] | None,
) -> None:
    """Bind the selected surfaces and field, then save the rendered view."""
    # Get or create a named Fluent object so an existing plot in a retained
    # case can be refreshed without accumulating duplicates.
    graphics = solver.settings.results.graphics
    name = recipe["name"]
    object_name = "workflow-" + name
    plot: contour_item | vector_1_item
    if recipe["kind"] == "contour":
        contours = graphics.contour
        plot = (
            contours[object_name]
            if object_name in contours
            else cast("contour_item", contours.create(name=object_name))
        )
    else:
        vectors = graphics.vector
        plot = (
            vectors[object_name]
            if object_name in vectors
            else cast("vector_1_item", vectors.create(name=object_name))
        )
    plot.surfaces_list.set_state(mapped)
    if "field" in recipe:
        plot.field.set_state(resolve_field(field_data, recipe["field"]))
    if recipe["kind"] == "contour":
        cast("contour_item", plot).filled.set_state(True)
    else:
        vector = cast("vector_1_item", plot)
        vector.skip.set_state(recipe.get("skip", 0))
        if "scale" in recipe:
            vector.scale.set_state(cast("DictStateType", recipe["scale"]))
    plot.display()
    if view := recipe.get("view"):
        graphics.views.restore_view(view_name=view)
    else:
        graphics.views.auto_scale()
    file = folder / f"{name}.png"
    file.unlink(missing_ok=True)
    picture = graphics.picture
    if size:
        picture.use_window_resolution.set_state(False)
        picture.x_resolution.set_state(size[0])
        picture.y_resolution.set_state(size[1])
    picture.save_picture(file_name=str(file))
    require_file(file)
