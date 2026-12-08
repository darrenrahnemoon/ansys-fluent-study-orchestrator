# Troubleshoot a study

[Wiki home](../README.md) · [Run commands](README.md) · [Artifact guide](artifacts.md)

Start with `validate`, then run `plan --smoke --show-calculations`. If planning succeeds, use the run root from the plan to find the first failing stage. A failed attempt's artifacts remain available when you retry.

| Symptom | Where to start |
| --- | --- |
| Study import or graph validation fails | Check `define_study()` returns `ObjectStudy`. Verify that relative imports resolve and that each scope, parameter, surface, or report is declared once and reused by all references. Check path spelling and quantity dimensions. |
| SolidWorks, Workbench, or Fluent fails to launch | Check the Windows desktop session, installed release, licenses, Ansys extras, and CAD add-in. For a local server, check the port, release, and authentication mode. Read `logs/workbench/` and the stage transcript. |
| A named selection is missing, empty, or reported as the wrong kind | Open the source part in the Ansys add-in and check the selection at the failing CAD state. Verify the import prefix and expected entity type. Read the mesh error and the Workbench build diagnostics. |
| A CAD parameter is absent from the Parameter Set | Check that the Workbench CAD driver sees the name or alias and that the CAD parameter filter includes it. If the connector imports scopes but exposes zero parameters, use the direct SolidWorks driver with an independent numeric global when the part supports that binding. |
| CAD rebuild or mesh generation fails | Read `attempt.json` and `stages/mesh/error.txt` if present. Open the linked CAD copy and test the applied inputs. Inspect the resulting enclosure, selections, and any inflation or small-feature controls. |
| A Fluent boundary setting errors during build | Open the baseline setup transcript. Confirm that the required zone was imported, the correct Fluent model is enabled, and the setting is active for that model. For example, a pressure far field in this workflow needs a compatible compressible material model. |
| A sweep input changes in Workbench but the CFD condition stays fixed | Inspect the retained Fluent boundary or material setting. Make it reference its named expression if it currently uses a scalar from the baseline hook. Compare two native points' effective settings. |
| Workbench cannot open or save an existing project | Close other sessions that have opened the same project. Verify that the `.wbpj`, `_files/` directory, linked CAD, and surrounding run folder are together. |
| One point fails during a multi-point update | Read `stages/solve/update-failure.json` and `design-points.json`, then inspect the affected point's Fluent transcript. Other points can still have valid retained results. Resume with `run --run-root` after resolving the failure. |
| Collector cannot find a retained solution | Confirm that `run` finished the point and that Workbench retained its Fluent `.cas.h5` and `.dat.h5`. Check the solve status and native files before using `collect`. |
| One plot, CSV, or custom report fails | Open `results/index.json` and that point's `result.json`. Inspect the entry under `errors` and the collection transcript. Confirm the native field key and that the requested surface exists in the retained case or is created by the hook. |
| Replay rejects changed input hashes or a mismatched run plan | Restore the complete archived inputs if replaying the original study. Use `plan` on the source definition and run under its new root if you intended to make changes. |

The [artifact guide](artifacts.md) explains the relative paths and the difference between a native update, a retained solution, and an exported result. The [getting started guide](../getting-started.md) covers the vendor installation and CAD integration.
