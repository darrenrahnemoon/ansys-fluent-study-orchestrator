"""One declaration for each CAD scope and swept input used by this example."""

from ansys.units import Quantity

from cfd_workflow.model.geometry import Edge, Face, NamedSelection
from cfd_workflow.model.parameters import FluentExpression, Parameter, SolidWorksGlobal

AIR = Face(id="air", selection=NamedSelection(name="NS_AIR"))
INLET = Edge(id="inlet", selection=NamedSelection(name="NS_INLET"))
FARFIELD = Edge(id="farfield", selection=NamedSelection(name="NS_FARFIELD"))
OUTLET = Edge(id="outlet", selection=NamedSelection(name="NS_OUTLET"))
AXIS = Edge(id="axis", selection=NamedSelection(name="NS_SYMMETRY"))
NOSE_WALL = Edge(id="cone", selection=NamedSelection(name="NS_WALL_NOSECONE"))
BODY_WALL = Edge(id="body", selection=NamedSelection(name="NS_WALL_BODY"))
WALLS = (NOSE_WALL, BODY_WALL)
SCOPES = (AIR, INLET, FARFIELD, OUTLET, AXIS, *WALLS)

# The CAD global contains the included cone angle in numeric degrees. Keeping
# its native unit on the binding also allows the author to supply radians.
CONE_ANGLE = Parameter(
    id="angle",
    default=Quantity(20, "degree"),
    minimum=15,
    maximum=25,
    binding=SolidWorksGlobal(
        name="DS_nosecone_angle",
        aliases=("DS_nosecone_angle@Equations", "nosecone_angle"),
        unit="degree",
    ),
)
MACH = Parameter(
    id="mach", default=0.3, minimum=0.05, maximum=3.0, binding=FluentExpression(name="M_inf")
)
