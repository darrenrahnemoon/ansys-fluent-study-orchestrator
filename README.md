# Workbench CFD workflow

Describe a CFD study with a SolidWorks part, a Python definition, and a PyFluent setup script. The definition declares engineering inputs with units and resolves mesh controls before Workbench opens. The driver builds a native **Geometry → Mesh → Setup → Solution** system in Ansys Workbench. Workbench owns Meshing and the Parameter Set. Open the generated `.wbpj` with its `_files` directory to inspect the native project. [PyWorkbench user guide](https://workbench.docs.pyansys.com/version/stable/user-guide.html) · [Workbench Scripting Guide](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/pdf/Workbench_Scripting_Guide.pdf)

## Run the included study

Use Windows with Ansys Workbench, Ansys Meshing, and Fluent 2026 R1. Configure the **SolidWorks Associative Geometry Interface** in Ansys CAD Configuration Manager and load its SolidWorks add-in. Use a SolidWorks release supported by that interface and licenses for the three Ansys components. Run from a normal desktop PowerShell in the repository while signed in to the SolidWorks/Ansys account that owns the desktop session. The driver can open SolidWorks through COM if the application is closed. [Ansys CAD integration](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/ref_cad/cadOverview.html) · [CAD in the project schematic](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/wb_dm/ProjSchemCad.html)

```powershell
uv sync --locked --extra ansys --no-install-project
uv run --no-sync python -m cfd_workflow validate
uv run --no-sync python -m cfd_workflow plan --smoke --show-calculations
uv run --no-sync python -m cfd_workflow build --smoke
uv run --no-sync python -m cfd_workflow run --smoke
```

| Command | What it does |
| --- | --- |
| `validate` | Check the study contract, references, source paths, and output definitions without starting a vendor program. |
| `plan` | Print the design points, recipes, and output path. Add `--show-calculations` for the resolved mesh settings and derivation for each selected CAD state. |
| `build` | Create and save the Workbench project, link a working CAD copy, apply native mesh controls, publish Fluent inputs and outputs, and register design points. |
| `run` | Build if needed, update pending design points through Workbench, then collect the available results. |
| `collect` | Reopen retained Fluent case/data and regenerate the selected exports without doing a Workbench update. |

Use `--smoke` for the three-point coarse-mesh verification. Omit it for the 42-point matrix per refinement. Add `--refinement medium` to select a recipe or repeat it to select several. `--study PATH` selects a study definition. The default is `studies/nosecone/study.py`. Use `--output PATH` to set the run root and `--show-gui` to display the launched Workbench instance. Build, run, and collect use the same output root, study sources, and smoke selection to locate each other.

Use `run --run-root PATH` or `collect --run-root PATH` to resume or re-export an earlier run using its original study sources. Point `PATH` to the `<source-hash>-<smoke-or-matrix>` directory and use the corresponding `--smoke` and `--refinement` flags.

For a Python-based run, `--run-root` locates the archived `source/resolved-study.json` automatically. You can also pass the archive path explicitly with `--study`. The driver reads the resolved controls and verifies the saved source hashes, including those of the CAD and hook. For a legacy run, pass its archived `source/study.yaml` or `source/study.toml` explicitly with `--study` and `--run-root`.

The nosecone uses the SolidWorks CAD driver. The installed Ansys connector imported its named selections and returned an empty CAD parameter set. The driver uses the SolidWorks Equation Manager to rebuild a linked part copy for each unique CAD state, then creates a Workbench project for its operating points. Use the Workbench CAD driver when the associative interface publishes all your CAD inputs. Workbench can share the Parameter Set across CAD states with the same native mesh controls. When the controls vary by CAD state, the driver splits those states into separate projects. [SOLIDWORKS associative geometry interface](https://ansyshelp.ansys.com/public/views/secured/corp/v252/en/ref_cad/cadSWassocGeo.html)

If Workbench is already running a local PyWorkbench server, pass `--workbench-port PORT` to `build` and `run`. Use a **dedicated, empty** Workbench session because the build journal resets its project before creating a new system. Use `--workbench-security wnua` only if the Workbench server was started with that authentication mode. Inspect the Ansys **Services** documentation for release-specific server options. [Connect to Workbench](https://workbench.docs.pyansys.com/version/stable/getting-started/connection.html)

## Project and result layout

```text
runs/<study>/<source-hash>-<smoke-or-matrix>/<refinement>/[cad-<id>/]
  source/
    study_definition/             Python entry point and its local policy modules
    resolved-study.json           Validated settings and any CAD-state overrides
    mesh-calculations.json        Equations, substituted values, and units
    input.SLDPRT                  Exact input CAD
    fluent_setup/                 Archived hook package or standalone setup script
    hashes.json                   Inventory used to verify the snapshot
  project.json                    Path to the successful native project
  build-<id>/
    <study>.wbpj                  Native project schematic and Parameter Set
    <study>_files/                Native CAD, mesh, setup and design-point files
    linked-<id>.SLDPRT            CAD copy that the associative connector may update
    *.wbjn, *-request.json        Workbench stages and their exact inputs
    mesh.py, mesh.json            Native mesh journal and named-selection receipt
    fluent-setup.cas.h5           Initial linked mesh and Fluent physics
    fluent-setup.set              Native Fluent settings imported by the Setup cell
    design-points.json            Requested inputs and native update/retention state
    parameter-set.csv             Workbench's parameter export
    results.json                  Index of native files and individual export status
    results/<point-id>/           Result manifest, plots, wall fields and reports
```

The run root also holds `workbench-session/pyworkbench.log` for the shared Workbench session.

Keep a `.wbpj` together with its `_files` directory and linked CAD. Rerunning an identical job reuses a successfully built project and asks Workbench to update pending points one at a time, with one solver license checkout at a time. Failed build attempts remain available for inspection. Changing the CAD, study file, setup hook, or driver selects a new run directory. Close the project in any other Workbench session before issuing a new update. A completed Workbench update records workflow state. Check residuals and output stability separately when judging the CFD solution. [Retaining design point data](https://ansyshelp.ansys.com/public/views/secured/corp/v252/en/wb2_help/wb2h_retaindpproject.html) · [Fluent project files](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_wb/flu_wb_sec_wb_file_struct.html)

## Add another study

1. Put a standalone `.SLDPRT` and `study.py` under a new `studies/` folder, and export `define_study() -> ObjectStudy`. Use relative imports for neighboring modules and paths relative to the definition directory for `Project.cad` and the optional `Project.fluent_setup`. For 2D, use a fluid surface in global XY. An axisymmetric model has its axis on X at `y = 0` and its fluid on the positive radial side. In 3D, use fluid solids. [Geometry import preferences](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/ref_cad/cadGeoPrefs.html)
2. Declare each CAD scope once as an `Edge`, `Face`, `Body`, or `Vertex` with a `NamedSelection`. Assign Fluent zone types through boundary objects or `NativeZone`. A scope for mesh sizing alone can be left out of the boundary definitions. Define each parameter once with its nominal value and a `SolidWorksGlobal`, `WorkbenchParameter`, or `FluentExpression` binding. A binding owns the vendor name, aliases, and the unit used for native values. [Named Selection Manager](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/ref_cad/cadNamedSelectionMgr.html)
3. Pass the same scope objects to `ScopedSizing` and `Inflation`. Use `Quantity` for sizing and layer height. Use `Sweep` and `CasePoint` to reference parameter objects. A smoke point uses nominal values for parameters without overrides. When a CAD input changes the mesh, provide a `mesh_for_geometry` function that reads values with `values.value(parameter)` and returns the same recipe IDs for every CAD state. Attach `MeshCalculation` records to the recipes to expose their equations and values in the plan.
4. Use `SolverControls` and the boundary objects for supported native settings. For additional material settings, geometry checks, or custom conditions, supply a `configure_study(solver, context)` hook. Use `context.zone(scope)` to get the bound Fluent zone and `context.value(parameter)` to read the current operating point. Custom settings can be a typed Pydantic model at authoring time. The hook receives their archived data through `context.model.hook_settings`. [PyFluent settings API](https://fluent.docs.pyansys.com/version/stable/user_guide/solver_settings/solver_settings_contents.html)
5. Pass scope or surface objects directly to `Contour`, `VectorPlot`, and `WallTable`. Use `ZoneSurface` when the driver should publish a display surface from a Fluent zone. For custom Fluent surfaces or fields, declare `NamedSurface` or `CustomField`. Use the same wall objects in `DragReport` and pass the report objects to `ReportHistory`. An optional `postprocess_study(solver, context, folder)` hook can produce study-specific artifacts and return metrics.

Planning validates that references point to the registered objects, quantities convert to the required units, and scoped controls fit the project dimension. Keep IDs stable when renaming a Python variable or changing a display label. A version 2 archive records references to CAD scopes, parameters, result surfaces, and report definitions by ID. Replay reconstructs those declarations once and verifies the native settings. Earlier version 1, YAML, and TOML inputs use the compatibility schemas. [PyAnsys Units](https://units.docs.pyansys.com/version/stable/user_guide/quantity.html) · [Pydantic TypeAdapter](https://docs.pydantic.dev/latest/concepts/type_adapter/)

The nosecone hook shows the typing convention for new studies. Use PyFluent's `Solver` for settings, commands, and monitors and `StudyContext` for the bound objects. Import vendor types under `TYPE_CHECKING` with postponed annotations so planning can run without PyFluent installed.

## Find the code for a stage

| Path | Responsibility |
| --- | --- |
| `cfd_workflow/model/` | Object definitions grouped by geometry, parameters, projects, mesh, results, and solver controls. `study.py` validates links between those concerns. |
| `cfd_workflow/spec/` | Load definitions and archives, resolve materialized mesh controls, and group design points. `schema/` holds the older wire types by concern, and `object_payload.py` translates the new objects for native journals. |
| `cfd_workflow/workflow/` | Run or resume a geometry group. `runner.py` selects stages, `workspace.py` archives the inputs, `build_project.py` hands the baseline between vendors, and `collect.py` indexes and exports retained points. |
| `cfd_workflow/workbench/` | Manage the PyWorkbench connection, generate replayable journals, and submit design-point updates. |
| `cfd_workflow/native/` | Code executed in the Workbench and Meshing hosts. Workbench fragments are combined into one `.wbjn` before submission so the journal can run on its own. |
| `cfd_workflow/fluent/` | Run PyFluent setup and exports. `hooks.py` defines the study interface, `setup.py` binds zones and expressions, and `exports.py` routes field tables and graphics to their respective modules. `retained.py` reads native update events and selects the case/data pair. |
| `cfd_workflow/solidworks.py` | Rebuild the run-specific CAD copy through the SolidWorks Equation Manager. |
| `studies/nosecone/` | Example composition across `study.py`, `conditions.py`, `mesh_policy.py`, and `result_plan.py`. |
| `studies/nosecone/fluent_setup/` | Declare the example's shared scopes and parameters, verify the imported diameter, apply its existing air model, and calculate case-specific reporting quantities. |

Development checks use `uv run --no-sync python -m unittest discover -s tests -v` and `uv run --no-sync ruff check cfd_workflow studies tests`. The vendor API is required only for build, run, and collect.
