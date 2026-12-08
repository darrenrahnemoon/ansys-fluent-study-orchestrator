# CAD and named selections

[Wiki home](../README.md) · [Create a study](README.md) · [Parameters and sweeps](parameters.md)

Prepare the region the solver will mesh. An internal-flow study uses the fluid passage. An external-flow study uses a fluid enclosure with the immersed geometry removed. Define the CAD dimensions and dependencies in SolidWorks. The Python definition binds the resulting entities and any independent CAD inputs to the workflow.

## Prepare a standalone part

1. Save a `.SLDPRT` in the study folder, for example `geometry/channel.SLDPRT`. Include the intended fluid bodies and any solid bodies the simulation needs. Check that the part rebuilds from its own features and equations when opened on its own.
2. Set `Project.dimension` to the matching value below. For 2D, check the geometry against the **global** axes and plane in SolidWorks.
3. Rebuild the part at the minimum, nominal, and maximum values of every CAD input that can change topology. At those states, check that the intended boundaries still exist and the same named selections still point to them. [Ansys geometry import preferences](https://ansyshelp.ansys.com/public/views/secured/corp/v261/en/ref_cad/cadGeoPrefs.html)

| Dimension | Fluid region | Boundary entities |
| --- | --- | --- |
| `Dimension.PLANAR` | Surface face in global XY | Edges |
| `Dimension.AXISYMMETRIC` | Meridional surface face in global XY with X as the axis, `y = 0`, and fluid on the nonnegative radial side | Edges, including an `AXIS` zone for the centreline |
| `Dimension.THREE_D` | Fluid volume body | Faces |

For a simple 2D passage, sketch one closed, nonintersecting fluid outline in XY. Use **Insert → Surface → Planar** on the sketch, then select the resulting face and its edges when creating the named selections. For a 3D passage, inspect the fluid volume and its openings before naming its faces. [SolidWorks Planar Surface help](https://help.solidworks.com/2024/English/SolidWorks/sldworks/HIDD_DVE_PLANAR_SURFACE.htm?id=95885e7de8cf46d3afac7db1423bb36a)

## Create and check the named selections

1. In SolidWorks, select the fluid face or body. Open the Ansys menu, choose **Named Selection Manager**, and use **Create** to enter a name such as `NS_FLUID`. Repeat for the inlet, outlet, walls, and any other boundary regions you plan to configure. Use separate selections wherever conditions, mesh sizes, or reports need to differ. A wall selection can contain several edges or faces if they share a purpose.
2. Create extra selections for localized meshing as needed. These can be used solely in `ScopedSizing` and left out of `boundaries`. Declare the entity class that matches the actual selection. `Vertex` is available for mesh scoping.
3. Set `Project.named_selection_prefix` to the prefix your selections use. With `named_selection_prefix="NS_"`, use matching names such as `NS_INLET`. Confirm that a manual Workbench import shows the expected names and nonempty groups before debugging Python. [Ansys Named Selection Manager](https://ansyshelp.ansys.com/public/views/secured/corp/v261/en/ref_cad/cadNamedSelectionMgr.html)

## Bind the selections in Python

Give each selection an ID that is stable inside your study. Lowercase IDs can contain letters, digits, hyphens, and underscores and start with a letter. The native name and optional aliases belong on `NamedSelection`. Matching is case-insensitive and each declared scope needs exactly one imported match. Use the same object in `StudyModel.scopes` and wherever you configure or measure that entity.

~~~python
from cfd_workflow.model.geometry import Edge, NamedSelection

WALL = Edge(id="wall", selection=NamedSelection(name="NS_WALL"))
~~~

For each entity that needs a Fluent zone assignment, use `NativeZone` or a boundary condition in `StudyModel.boundaries`. Multiple boundary assignments to the same scope fail validation. For a fluid region use `BoundaryType.FLUID` and for a modeled solid use `BoundaryType.SOLID`. Study hooks can access the matched vendor name with `context.zone(WALL)` after the driver has bound it. [Fluent setup](fluent.md)

After `build`, compare the native mesh labels in `stages/mesh/mesh.json` with the scopes in your definition. Open the saved setup case to verify that the intended Fluent zones and types were assigned. [Artifact guide](../runs/artifacts.md)
