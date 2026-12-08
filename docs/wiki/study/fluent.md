# Fluent setup and study hooks

[Wiki home](../README.md) · [Parameters and sweeps](parameters.md) · [Plots and reports](outputs.md)

Choose the physical assumptions before filling in the Python objects. Record the material and property laws, operating or reference quantities, boundary conditions, time dependence, turbulence treatment, and criteria you will use to judge each solution. Keep the rationale in the study folder so it travels with the model source.

## Assign boundary and cell zone types

Every boundary definition takes `scopes=(...)`, using the exact objects declared in `StudyModel.scopes`.

| Object | What the workflow configures |
| --- | --- |
| `NativeZone` | Assigns a `BoundaryType`. Use it for cell zones, axes, symmetry, and conditions you will configure in a native hook, such as a velocity inlet. |
| `AdiabaticWall` | Assigns a wall and sets zero heat flux. Use `NativeZone` plus a hook for other wall treatments or when you want Fluent's wall defaults. |
| `PressureOutlet` | Sets gauge pressure. It can also set a constant backflow total temperature, a `MachBackflowTemperature` expression, or turbulence inputs. |
| `PressureFarField` | Sets gauge pressure, static temperature, direction, and a sweepable Mach expression. Its Mach parameter must use a dimensionless `FluentExpression`. Choose a compatible material model in Fluent. |

The known native zone types are defined in `BoundaryType`. `TurbulenceInputs` takes intensity in percent and a viscosity ratio. Omit turbulence inputs for a laminar model. Use explicit units for pressures and temperatures and check whether each Fluent field expects gauge or absolute pressure, or static or total temperature. A Mach-dependent backflow temperature uses `T₀ = T[1 + (γ − 1)M²/2]` with constant `γ`. [Boundary objects](../../../cfd_workflow/model/solver/boundaries.py)

## Choose solver controls

`SolverControls` can set solver type, steady or second-order unsteady time formulation, laminar or SST turbulence, pressure–velocity coupling, spatial schemes on selected equations, residual thresholds with an iteration limit, and initialization method. Include only the settings appropriate for your problem and check the effective values in the saved setup. A transient case requires additional native time-step and run controls and a study-specific way to collect the time history. The built-in collector currently selects a final retained solution per point. [Solver controls](../../../cfd_workflow/model/solver/controls.py)

## Add a setup or postprocessing hook

Set `Project.fluent_setup` to a path relative to `study.py`. Use a standalone script for a small self-contained hook, or a package entry such as `fluent_setup/__init__.py` for code with relative imports. Put supporting hook modules inside that package. The workflow archives the hook and its Python modules. Use `TYPE_CHECKING` for PyFluent type imports so `validate` and `plan` can work without the vendor packages.

If a setup path is declared, provide `configure_study(solver, context)`. A hook can define `postprocess_study(solver, context, folder)` as well. If you only need postprocessing, define a setup callback that leaves the declarative settings in place.

**Setup order**

1. The driver reads the baseline mesh, binds zones, and publishes Fluent expressions.
2. It applies declared solver models and calls `configure_study`.
3. It applies declarative boundary values and numerical controls, registers native reports, and saves the setup case and settings. Assign each setting one owner to avoid a later declarative step replacing a hook's value.
4. Workbench uses those saved settings and updates the published parameters for its design points. The setup hook receives the **baseline** values for that project. For settings that should track a swept Fluent input, use its published expression name. [Inlet example](README.md#3-bind-the-inlet-speed-in-fluent)

During collection, the driver reopens the retained case/data and materializes declared display surfaces. It calls `postprocess_study` before creating the requested plots and tables. At that point the hook's context contains the current point's planned values. Use its `folder` for custom files and return a dictionary of JSON-serializable metrics if you want them indexed. [Output hook example](outputs.md#write-a-custom-report)

| Accessor | Use |
| --- | --- |
| `context.zone(scope)` | Get the matched Fluent zone for a declared boundary or cell scope. |
| `context.surface(scope_or_surface)` | Get a Fluent name for a CAD scope or result surface. Use it when the surface has been materialized or is already present. |
| `context.value(parameter)` | Read the current planned scalar in the binding's units. Use live Fluent state to verify the actual input. |
| `context.model.hook_settings` | Read custom settings archived with the study. You can author these using a Pydantic model and revalidate the archived data in the hook. |

Use the installed PyFluent settings API for material laws, specialized boundaries, custom conditions, and settings that the workflow does not expose directly. [PyFluent solver settings](https://fluent.docs.pyansys.com/version/stable/user_guide/solver_settings/solver_settings_contents.html) · [Example setup hook](../../../studies/nosecone/fluent_setup/__init__.py)
