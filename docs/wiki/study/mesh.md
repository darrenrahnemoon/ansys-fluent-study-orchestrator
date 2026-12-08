# Mesh sizing and refinement

[Wiki home](../README.md) · [CAD and named selections](geometry.md) · [Fluent setup](fluent.md)

The workflow hands size targets and inflation controls to **Ansys Meshing**. Author a recipe for each resolution you want to compare. Choose controls for the geometry, quantities you intend to measure, and near-wall treatment.

## Define a recipe

| Object | What to supply |
| --- | --- |
| `MeshRecipe` | A stable `id` and a positive `global_size` with length units. Use this for background spacing. |
| `ScopedSizing` | A registered named scope and a positive target `size`. Refine the regions that control your result, such as a narrow passage or a wall where gradients matter. |
| `Inflation` | One optional inflation control per recipe. Supply the fluid `domain`, boundary `walls`, `first_height`, maximum `layers`, and `growth` with `1 < growth ≤ 2`. |
| `MeshCalculation` | An optional record containing `quantity`, `equation`, `substituted`, `value`, and `unit`. These records explain the recipe in the plan and archive. |

The workflow converts length inputs to metres for the native mesher. In 2D, scope inflation to the fluid face and its wall edges. In 3D, use a fluid volume body and its wall faces. [Ansys Mesh controls](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/mech_obj/ds_Mesh_o_r.html)

## Show how the sizes were calculated

Keep the engineering relationships beside the recipe. For a starting mesh, you might divide a relevant gap into 20 nominal cells. Record the actual gap and the division so the recipe can be reviewed and adjusted.

~~~python
from ansys.units import Quantity

from cfd_workflow.model.mesh import MeshCalculation, MeshRecipe, ScopedSizing

gap = Quantity(10, "mm")
cells_across_gap = 20
target = Quantity(float(gap.to("mm").value) / cells_across_gap, "mm")
BASE = MeshRecipe(
    id="base",
    global_size=Quantity(1, "mm"),
    sizing=(ScopedSizing(scope=WALLS, size=target),),
    calculations=(
        MeshCalculation(
            quantity="Wall target size",
            equation="h = gap / N",
            substituted="10 mm / 20",
            value=float(target.to("mm").value),
            unit="mm",
        ),
    ),
)
~~~

This example assumes `WALLS` is a scope from your geometry declarations. A target size is a requested spacing. Check the generated mesh across the gap to see the achieved resolution.

For geometric inflation growth, layer `i` has requested thickness `h₁ × g^(i−1)`. A full stack of `N` layers has thickness `h₁ × (g^N − 1) / (g − 1)`. Choose the first height for the wall treatment and your expected flow. When using a wall-distance target, `y⁺ = uτ y / ν` refers to the distance to the first cell centre. Account for the difference between that distance and the full first-layer height. Inspect the generated layers and the solved wall `y⁺` because the mesher can compress or truncate the stack. [Ansys inflation controls](https://ansyshelp.ansys.com/public/views/secured/corp/v252/en/wb_msh/ds_Inflation.html)

## Recompute sizing when CAD changes

Use `ObjectStudy(model, mesh_for_geometry=mesh_for_geometry)` if a changed CAD dimension changes the mesh. The callback receives resolved CAD inputs in native units through `ParameterValues`. Return one tuple of `MeshRecipe` objects with the same recipe IDs as `model.mesh`. Keep the same registered scope objects in every returned recipe.

For example, if `GAP` is a CAD parameter with native units in millimetres, use `Quantity(values.value(GAP), "mm")` as the starting value for the gap rule above. This policy is evaluated for all declared CAD states, including smoke overrides, while the study loads. It can use declared dimensions and equations. Geometry measurements that depend on the imported model belong in a native build check.

~~~powershell
uv run --no-sync python -m cfd_workflow plan --study studies/channel/study.py --smoke --show-calculations
~~~

Look at `mesh_calculations` for the resolved controls. When you attach a `MeshCalculation` record, the substitutions also appear in the plan and in `inputs/mesh-calculations.json` after building the run.

## Compare meshes before expanding the sweep

Build the first recipe and inspect the named selections, resolution in key regions, cell quality, and inflation. The mesh receipt reports resolved selection names and total node and element counts. Use native Meshing or Fluent to inspect local resolution and quality.

At representative operating points, hold geometry, boundary conditions, and numerical methods fixed while comparing coarser and finer meshes. Track the quantities your study needs, such as pressure drop, integrated force, or peak temperature. Inspect the fields and convergence histories as well as the scalar values. If the quantities still change materially, refine or revise the mesh before interpreting a parameter trend. [NASA grid convergence tutorial](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html)
