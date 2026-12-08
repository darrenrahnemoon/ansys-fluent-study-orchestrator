# Run folders and result files

[Wiki home](../README.md) · [Run commands](README.md) · [Troubleshooting](troubleshooting.md)

Start with the `root` returned by `plan`. Open `run.json` to find cases, `case.json` to find the selected attempt, and `results/index.json` to find the current collection and point records.

~~~text
runs/<study>/<hash>-<smoke-or-matrix>/
  run.json
  inputs/
    input.SLDPRT
    hashes.json
    resolved-study.json
    mesh-calculations.json
    study_definition/
    fluent_setup/ or fluent_setup.py, if supplied
  logs/workbench/<session-id>/
  cases/<case-id>/
    case.json
    attempts/<attempt-id>/
      attempt.json
      native/
        <study>.wbpj
        <study>_files/
        linked-<id>.SLDPRT
      stages/
        mesh/
        setup/
        solve/
        workbench/<action>/
      logs/collect/<batch-id>/
    results/
      index.json
      collections/<batch-id>/<point-id>/
        result.json
        plots/
        reports/
~~~

## Find the native files

| Location | What to look for |
| --- | --- |
| `run.json` | Study name, run fingerprint, smoke or full mode, archive entry, and case inventory. |
| `inputs/` | One shared snapshot of the CAD, resolved definition, calculation notes, and any hook code. `hashes.json` is checked during replay. |
| `case.json` | Selected attempt ID and relative paths to its Workbench project and linked CAD. Also records the resolved Fluent zone map. |
| `attempt.json` | Build status and the build error when an attempt failed. |
| `native/` | Native `.wbpj`, its `_files/` sidecar directory with vendor data, and the linked CAD copy. Keep all three together. |
| `stages/mesh/` | Meshing script and `mesh.json` with the imported scopes and mesh counts. Look for `error.txt` when the meshing script fails. |
| `stages/setup/` | `fluent-setup.cas.h5`, `fluent-setup.set`, and the Fluent setup transcript. Use these to inspect the baseline models, zones, expressions, and reports. |
| `stages/solve/` | `design-points.json` with native point names and update/retention status. Parameterized updates can write `parameter-set.csv`. An interrupted update can leave `update-failure.json`. |
| `stages/workbench/<action>/` | Journal inputs in `request.json` and the generated `replay.wbjn`. Check the response, response pointer, or diagnostics for the attempted action. |
| `logs/` | Workbench session logs at the run level and collection transcripts within the attempt. |

Open the `.wbpj` after the automation releases it. A native Fluent restart uses the matching `.cas.h5` and `.dat.h5` listed in the result record. Use that pair for a particular point. [Fluent case and data files](https://ansyshelp.ansys.com/public/views/secured/corp/v261/en/flu_ug/flu_ug_CaseDataFiles.html)

## Read the result index

`results/index.json` identifies the attempt and latest collection batch. Each point has a `record` path to a detailed `result.json`. Artifact, record, generated-file, and native-history paths are relative to the **case directory**. Paths in the project entry of `case.json` are relative to the **selected attempt**.

| Point field | What it tells you |
| --- | --- |
| `values` | Inputs assigned by the study plan, in binding units. |
| `workbench_name` | The native Workbench point used to locate its retained files. |
| `up_to_date` and `retained` | The states reported by Workbench. |
| `solver_update` and `solution_completed` | Native update state, with final iteration and residual values when the Fluent event file provides them. |
| `fluent_input_values` | Numeric readback from published Fluent expressions, when the retained solution could be opened. |
| `artifacts` | Native case/data pair and residual history when available. |
| `native_history_files` and `native_mesh_files` | Native files retained by Workbench. |
| `generated_files`, `metrics`, and `errors` | Exported files, values returned by the study hook, and any failures. |

`plots/` contains PNG contours and vectors. `reports/` contains CSV tables and study-specific outputs. An export failure can leave other valid files in the same batch. Prior batches remain under `results/collections/` for comparison.

## Decide whether to use a result

1. Confirm that the matching native solution was retained and that the point used its intended geometry and input values.
2. Review residual and engineering histories for the behavior you require, such as stable loads or pressure drop. Check conservation and the quantities relevant to your problem.
3. Check mesh quality and sensitivity at the points that matter to your conclusions. Check that any output normalization uses the intended reference values.
4. Review `errors` before comparing plots or reporting metrics. Workbench completion and acceptable CFD results are separate checks. [Mesh comparison](../study/mesh.md#compare-meshes-before-expanding-the-sweep)
