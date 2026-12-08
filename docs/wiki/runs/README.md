# Run, resume, and collect

[Wiki home](../README.md) · [Getting started](../getting-started.md) · [Artifact guide](artifacts.md)

Use `validate` and `plan` while authoring. Use `build` when you want to review the project before solving. Use `run` for the complete native workflow and `collect` when a retained solution already exists.

| Command | What happens |
| --- | --- |
| `validate` | Loads the Python definition, checks paths, references, and units, and resolves the mesh and sweep inputs. |
| `plan` | Prints JSON with the run root, operating points, mesh recipes, geometry groups, and cases. `--show-calculations` adds native mesh settings and recipe derivations per CAD state. |
| `build` | Creates or reuses each native Workbench project, links a CAD copy, generates and configures the baseline mesh and Fluent setup, and registers points. |
| `run` | Builds missing projects, updates pending points, and collects retained results. Workbench updates named design points one at a time. |
| `collect` | Reopens retained Fluent case and data files and writes a fresh export batch using the archived study. Collecting alone launches Fluent for reading and export. |

## Run the smallest useful job

~~~powershell
$study = "studies/channel/study.py"
uv run --no-sync python -m cfd_workflow validate --study $study
uv run --no-sync python -m cfd_workflow plan --study $study --smoke --show-calculations
uv run --no-sync python -m cfd_workflow build --study $study --smoke
uv run --no-sync python -m cfd_workflow run --study $study --smoke
~~~

Use the same study, sweep mode, and output base across commands. For the included example, omit `--study`. `--smoke` selects the study's explicit smoke points and the first declared mesh recipe by default. Omit it for the full matrix, which uses all recipes by default. Use `--refinement` to select a recipe by ID. Repeat the flag to request multiple recipes.

~~~powershell
uv run --no-sync python -m cfd_workflow plan --refinement coarse --refinement medium
uv run --no-sync python -m cfd_workflow run --refinement coarse --refinement medium
~~~

Read the plan before starting a full sweep. `points` lists the assigned inputs, `cases` lists each native project and its point IDs, and `root` shows where the run will be written. Set `--output PATH` to change the base directory under which the study and run ID are created.

## Understand the grouping

- Each selected mesh recipe has its own cases.
- A fixed geometry can share one project across the operating points for a recipe.
- With `CadDriver.SOLIDWORKS`, the workflow rebuilds a copy for each distinct CAD state and groups that geometry's operating points in one project.
- With `CadDriver.WORKBENCH`, different CAD states can share a project when their native mesh controls match. The driver splits CAD states when those controls vary.

The `metadata` in each plan entry records its CAD states and recipe. Case IDs and point IDs are labels for a particular plan. Use the assigned parameter values when comparing points across smoke and full runs.

## Resume or collect a saved run

Set `--run-root` to the exact folder containing `run.json`, as printed by `plan`. The saved manifest supplies the smoke or matrix mode and case inventory. Omit `--study` to use the archived definition and hooks. You can use `--refinement` to select a subset of the recipes recorded in the saved run.

~~~powershell
$run = "runs/nosecone/<run-id-from-plan>"
uv run --no-sync python -m cfd_workflow run --run-root $run
uv run --no-sync python -m cfd_workflow collect --run-root $run
~~~

Keep the whole run folder together. Close any open copy of its native project before resuming. Rerunning reuses a successful build and retries Workbench points that need an update. A failed build remains available for inspection and a retry can create a new attempt. A new collection preserves prior batches and writes an updated result index. Changes to the source study, CAD, hook, or workflow code can produce a different run root when planning from the source again. [Artifact guide](artifacts.md)

## Workbench sessions

Use `--show-gui` to display a newly launched Workbench session. If you already started a local PyWorkbench server, pass its port to `build` or `run` with `--workbench-port PORT`. Use a **dedicated, empty session**. The workflow resets the Workbench project during its operations and closes its client session when finished. The CLI defaults to `mtls` for an attached server. Use `--workbench-security wnua` when the server was started with that authentication mode. [PyWorkbench connection guide](https://workbench.docs.pyansys.com/version/stable/getting-started/connection.html)

For command syntax, run `uv run --no-sync python -m cfd_workflow --help`. For a failed stage or an incomplete collection, see [Troubleshooting](troubleshooting.md).
