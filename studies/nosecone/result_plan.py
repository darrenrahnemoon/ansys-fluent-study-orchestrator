"""Study objects for reports, history, and visual exports."""

from cfd_workflow.model.results import (
    Column,
    Contour,
    DragReport,
    ReportHistory,
    ResultSettings,
    ScalarField,
    VectorPlot,
    WallTable,
    ZoneSurface,
)

from .conditions import FLOW_DIRECTION
from .fluent_setup.references import AIR, BODY_WALL, NOSE_WALL, WALLS

FLOW_SECTION = ZoneSurface(id="flow-section", name="flow-section", scope=AIR)
REPORTS = (
    DragReport(name="drag-nose", scopes=(NOSE_WALL,), direction=FLOW_DIRECTION),
    DragReport(name="drag-cylinder", scopes=(BODY_WALL,), direction=FLOW_DIRECTION),
    DragReport(name="drag-modeled-walls", scopes=WALLS, direction=FLOW_DIRECTION),
)
DRAG_HISTORY = ReportHistory(
    name="drag-history",
    file_name="drag-history.out",
    reports=REPORTS,
    sample_every=50,
)
RESULTS = ResultSettings(residuals=True, image_size=(1600, 900))
OUTPUTS = (
    Contour(
        name="velocity-magnitude", field=ScalarField.VELOCITY_MAGNITUDE, surfaces=(FLOW_SECTION,)
    ),
    Contour(name="static-pressure", field=ScalarField.STATIC_PRESSURE, surfaces=(FLOW_SECTION,)),
    Contour(name="mach-number", field=ScalarField.MACH_NUMBER, surfaces=(FLOW_SECTION,)),
    VectorPlot(
        name="velocity-vectors",
        field=ScalarField.VELOCITY_MAGNITUDE,
        surfaces=(FLOW_SECTION,),
        skip=6,
    ),
    WallTable(
        name="wall-pressure",
        surfaces=WALLS,
        fields=(
            Column(name="gauge_pressure_pa", field=ScalarField.STATIC_PRESSURE),
            Column(name="cp", field=ScalarField.PRESSURE_COEFFICIENT),
            Column(name="y_plus", field=ScalarField.WALL_Y_PLUS),
        ),
    ),
)
