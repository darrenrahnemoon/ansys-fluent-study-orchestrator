# Parameters, units, and sweeps

[Wiki home](../README.md) · [CAD and named selections](geometry.md) · [Mesh design](mesh.md)

Declare a `Parameter` once, then pass the same object to `Sweep`, `Assignment`, and any model or hook that uses it. Every study needs at least one parameter with a default. Omit `sweeps` for a single nominal point. Set `minimum` and `maximum` to reject values outside your declared range during planning.

## Choose a vendor binding

| Binding | Authoring and runtime behavior |
| --- | --- |
| `SolidWorksGlobal` | For `CadDriver.SOLIDWORKS`. The SolidWorks Equation Manager writes an independent numeric global on a linked CAD copy, rebuilds it, and checks the value. Put the physical unit conversion in the SolidWorks equations that use the global. |
| `WorkbenchParameter` | For `CadDriver.WORKBENCH`. The associative interface must already expose the target CAD parameter in the Workbench Parameter Set. Set `Project.cad_parameter_prefix` to the filter your CAD inputs use if needed. Workbench applies the input and regenerates CAD for its design points. |
| `FluentExpression` | Available with either CAD driver. The workflow publishes a named Fluent expression as a Workbench input. The boundary or other native setting must reference the expression for changes to affect the simulation. |

The binding `name` is the vendor identifier. CAD bindings can add `aliases` for alternate imported display names. Use a distinct ID for your code, such as `inlet-speed` for a Fluent expression named `inlet_speed`. Verify the imported names in the desktop applications before running a broad sweep. [Workbench parameterization](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/pdf/Workbench_Users_Guide.pdf#page=270)

## Set units at the boundary

- Use `Quantity(value, unit)` for dimensional values. The workflow converts them to the binding's `unit`. For example, `Quantity(15, "mm")` becomes `0.015` with a binding unit of `"m"`.
- A bare number is already in the binding's native unit. Use these for dimensionless values such as Mach, with `unit` omitted, or when the interpretation is clear from the binding.
- For a direct SolidWorks global, the saved equation must start with a plain independent number. The Python binding can still use a unit such as `"degree"` so `Quantity(0.5, "rad")` is converted to numeric degrees before SolidWorks receives it.
- For compound units, use the PyAnsys Units form, such as `"m s^-1"` for velocity. A Fluent input with that binding unit is published as an expression such as `0.02 [m s^-1]`. Use `context.value(parameter)` or `values.value(parameter)` when reading a resolved scalar in a hook or mesh policy. The returned value is in native units. Wrap it in `Quantity` before further unit-aware calculations. [PyAnsys Units quantities](https://units.docs.pyansys.com/version/stable/user_guide/quantity.html)

~~~python
from ansys.units import Quantity

from cfd_workflow.model.parameters import FluentExpression, Parameter, Sweep

SPEED = Parameter(
    id="speed",
    default=Quantity(0.02, "m s^-1"),
    minimum=Quantity(0.001, "m s^-1"),
    binding=FluentExpression(name="U_in", unit="m s^-1"),
)
SPEED_SWEEP = Sweep(parameter=SPEED, values=(Quantity(0.01, "m s^-1"), Quantity(0.02, "m s^-1")))
~~~

## Pick the design points

Full runs use the Cartesian product of the `Sweep` axes. Two speeds and three geometries produce six points per selected mesh recipe. Parameters without a sweep use their defaults. Each axis needs distinct values within its bounds.

`--smoke` uses the explicit `smoke` list. Declare `CasePoint()` for nominal settings and use `Assignment` overrides for a few points that test the important bindings. A smoke point takes defaults for every parameter it omits. Running with `--smoke` requires at least one declared smoke point.

~~~python
from cfd_workflow.model.parameters import Assignment, CasePoint

SMOKE = (
    CasePoint(),
    CasePoint(overrides=(Assignment(parameter=SPEED, value=Quantity(0.01, "m s^-1")),)),
)
~~~

Keep smoke points small enough to exercise the full path before spending time on the matrix. Check `plan` to see the actual point count and recipe count. Paired or constrained point lists can be expressed with `CasePoint` in smoke mode. The full matrix always combines every axis.

## Check that each point used its assigned inputs

1. Check the effective Workbench Parameter Set and the CAD geometry for a pair of points with different inputs.
2. In the saved Fluent setup, verify that the condition references the published expression **by name**. `configure_study` runs once on the baseline of each native project. A numeric value read from its context remains fixed if written directly to a solver setting.
3. Use `result.json` to compare `values` with `fluent_input_values`, and inspect the retained Fluent condition when needed. The automatic comparison covers dimensionless Fluent expressions. For dimensional inputs, confirm the units and evaluated quantity in Fluent before comparing the numbers. A correct expression readback still requires the boundary to reference that expression.

For the grouping rules and run filters, see [Run a study](../runs/README.md). For a concrete named expression binding, see [Create a study](README.md#3-bind-the-inlet-speed-in-fluent).
