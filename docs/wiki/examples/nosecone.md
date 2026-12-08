# Walk through the nosecone example

[Wiki home](../README.md) · [Create a study](../study/README.md) · [Run commands](../runs/README.md)

The supplied study demonstrates a CAD sweep, a Fluent operating-point sweep, multiple mesh recipes, and native and custom results. It models a cone and cylindrical section as a 2D axisymmetric fluid surface. The SolidWorks part carries the fluid domain and geometry equations. [Engineering assumptions and equations](../../../studies/nosecone/README.md)

## Read the plan

~~~powershell
uv run --no-sync python -m cfd_workflow plan --smoke --show-calculations
~~~

The default smoke run selects the `coarse` mesh recipe and uses these points.

| CAD included angle | Mach | Purpose |
| --- | --- | --- |
| 20° | 0.3 | Nominal smoke point |
| 20° | 2.0 | Checks a changed Fluent input with the same CAD |
| 25° | 2.0 | Checks a changed CAD global at the same Mach |

These points produce two native Workbench projects because the direct SolidWorks driver groups points by CAD state. The full matrix uses three included angles and 14 nonzero Mach values from 0.05 to 3.0, giving 42 points per selected recipe. The three recipes are `coarse`, `medium`, and `fine`.

## Where to make changes

| What to change | Source |
| --- | --- |
| Geometry, domain extents, and dependent dimensions | [SolidWorks part](../../../studies/nosecone/geometry/Nosecone%20CFD%20XY.SLDPRT) |
| Sweep values, smoke points, release, and processor count | [Study composition](../../../studies/nosecone/study.py) |
| Native names, CAD angle binding, and Mach expression binding | [Shared scopes and inputs](../../../studies/nosecone/fluent_setup/references.py) |
| Freestream conditions, boundaries, and numerical controls | [Study conditions](../../../studies/nosecone/conditions.py) |
| Size ratios, local targets, and inflation assumptions | [Mesh policy](../../../studies/nosecone/mesh_policy.py) |
| Native drag history, plots, vectors, and wall table | [Result plan](../../../studies/nosecone/result_plan.py) |
| Material settings, imported diameter check, and custom force metrics | [Fluent hook package](../../../studies/nosecone/fluent_setup/__init__.py) |

The pressure far-field boundaries use the published Mach expression. The imported body radius is checked in the Fluent setup hook. If you change the diameter in SolidWorks, review the declared diameter in the Python conditions, the mesh assumptions, and the reference area used for output. The drag reports cover the modeled wall span. [Study geometry, conditions, and scope](../../../studies/nosecone/README.md)

## Inspect a completed point

Open a case's `results/index.json`. Follow the `record` path to the point's `result.json` and use the `artifacts` paths to open the corresponding native Fluent solution.

| Output | What to inspect |
| --- | --- |
| `plots/velocity-magnitude.png` and `plots/velocity-vectors.png` | Flow direction and changes in speed around the modeled surfaces. |
| `plots/static-pressure.png` and `plots/mach-number.png` | Pressure and Mach gradients or sharp features. Use consistent views and scales when comparing points. |
| `reports/wall-pressure.csv` | Wall samples by zone and coordinate, with gauge pressure, pressure coefficient, and `y⁺`. |
| `reports/forces.json` | Pressure, viscous, and total force results for the modeled wall scopes and configured direction. |
| Native `drag-history.out` and `SolutionMonitor.gz`, when retained | Force stability and solver residual behavior. Paths are indexed with the native histories. |

When comparing mesh recipes, match values of angle and Mach across cases. Inspect the wall table, field features, and native histories alongside integrated loads. The [engineering notes](../../../studies/nosecone/README.md) explain the gas model, pressure references, force convention, and mesh calculations used by this example.
